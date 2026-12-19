import argparse
import json
import unicodedata
from pathlib import Path

from language_model import WORD_PATTERN
from spellcheck import (
    DEFAULT_WORD_LIST,
    WordDictionary,
    edit_distance,
    load_dictionary,
)


DEFAULT_OUTPUT = Path(__file__).parent / "data" / "evaluation_samples.jsonl"
DEFAULT_TRAIN_CORPUS = Path(__file__).parent / "data" / "amharic_wikipedia_train.txt"
DEFAULT_HELDOUT_CORPUS = Path(__file__).parent / "data" / "amharic_wikipedia_heldout.txt"

ERROR_QUOTAS = {
    "single_edit_ambiguous": 40,
    "homophone_h_series": 20,
    "homophone_s_series": 20,
    "homophone_a_series": 20,
    "two_character": 40,
    "out_of_vocabulary": 30,
    "in_vocabulary_collision": 30,
}

HOMOPHONE_GROUPS = {
    "homophone_h_series": "ሀሐኀ",
    "homophone_s_series": "ሰሠ",
    "homophone_a_series": "አዐ",
}


def allowed_distance(word: str) -> int:
    return 1 if len(word) <= 4 else 2


def edit_candidates(word: str, dictionary: set[str]) -> list[str]:
    if isinstance(dictionary, WordDictionary):
        possible_candidates = dictionary.nearby_words(
            word, allowed_distance(word)
        )
    else:
        possible_candidates = dictionary
    matches = [
        (edit_distance(word, candidate), candidate)
        for candidate in possible_candidates
        if candidate != word
        and abs(len(word) - len(candidate)) <= allowed_distance(word)
    ]
    return [
        candidate
        for distance, candidate in sorted(matches)
        if distance <= allowed_distance(word)
    ]


def closest_candidates(word: str, dictionary: set[str]) -> list[str]:
    candidates = edit_candidates(word, dictionary)
    if not candidates:
        return []
    best_distance = edit_distance(word, candidates[0])
    return [
        candidate
        for candidate in candidates
        if edit_distance(word, candidate) == best_distance
    ]


def one_edit_variants(word: str, alphabet: list[str]):
    seen = set()
    for index, character in enumerate(word):
        deletion = word[:index] + word[index + 1 :]
        if deletion and deletion not in seen:
            seen.add(deletion)
            yield deletion
        for replacement in alphabet:
            if replacement == character:
                continue
            variant = word[:index] + replacement + word[index + 1 :]
            if variant not in seen:
                seen.add(variant)
                yield variant
    for index in range(len(word) + 1):
        for character in alphabet:
            variant = word[:index] + character + word[index:]
            if variant not in seen:
                seen.add(variant)
                yield variant


def find_ambiguous_variant(
    correct: str, dictionary: set[str], alphabet: list[str]
) -> tuple[str, list[str]] | None:
    for typo in one_edit_variants(correct, alphabet):
        if typo in dictionary:
            continue
        closest = closest_candidates(typo, dictionary)
        if len(closest) >= 2 and correct in closest:
            return typo, closest
    return None


def two_character_typo(
    word: str, alphabet: list[str], dictionary: set[str]
) -> str | None:
    for first_index in range(len(word)):
        for second_index in range(first_index + 1, len(word)):
            for first_replacement in alphabet:
                if first_replacement == word[first_index]:
                    continue
                for second_replacement in alphabet:
                    if second_replacement == word[second_index]:
                        continue
                    variant = (
                        word[:first_index]
                        + first_replacement
                        + word[first_index + 1 : second_index]
                        + second_replacement
                        + word[second_index + 1 :]
                    )
                    if (
                        variant not in dictionary
                        and edit_distance(word, variant) == 2
                    ):
                        return variant
    return None


def homophone_typo(word: str, group: str) -> str | None:
    for index, character in enumerate(word):
        if character in group:
            replacement = next(
                (other for other in group if other != character), None
            )
            if replacement:
                return word[:index] + replacement + word[index + 1 :]
    return None


def collision_variant(word: str, dictionary: set[str]) -> str | None:
    candidates = edit_candidates(word, dictionary)
    return candidates[0] if candidates else None


def make_example(
    sentence_tokens: list[str],
    token_index: int,
    misspelled: str,
    error_type: str,
    source_line: int,
    dictionary: set[str],
) -> dict:
    correct = sentence_tokens[token_index]
    corrected_tokens = list(sentence_tokens)
    corrected_tokens[token_index] = misspelled
    return {
        "id": "",
        "source": "amharic_wikipedia_page_holdout",
        "source_line": source_line,
        "error_type": error_type,
        "sentence": " ".join(corrected_tokens),
        "correct_sentence": " ".join(sentence_tokens),
        "token_index": token_index,
        "misspelled": misspelled,
        "correct": correct,
        "edit_distance": edit_distance(correct, misspelled),
        "correct_in_dictionary": correct in dictionary,
        "valid_candidates": edit_candidates(misspelled, dictionary),
        "closest_candidates": closest_candidates(misspelled, dictionary),
    }


def iter_corpus_lines(path: Path):
    with path.open(encoding="utf-8") as corpus:
        yield from enumerate(corpus, start=1)


def collect_candidate_pools(
    train_path: Path, heldout_path: Path, dictionary: set[str]
) -> dict[str, list[dict]]:
    with train_path.open(encoding="utf-8") as training_corpus:
        train_sentences = {
            unicodedata.normalize("NFC", line.strip())
            for line in training_corpus
            if line.strip()
        }
    alphabet = sorted(set("".join(dictionary)) | set("ሀሐኀሰሠአዐ"))
    pools = {error_type: [] for error_type in ERROR_QUOTAS}
    pool_limits = {error_type: quota * 8 for error_type, quota in ERROR_QUOTAS.items()}
    oov_typos = {}
    ambiguous_cache = {}
    two_character_cache = {}
    collision_cache = {}
    seen_heldout = set()

    for source_line, line in iter_corpus_lines(heldout_path):
        normalized_line = unicodedata.normalize("NFC", line.strip())
        if (
            not normalized_line
            or normalized_line in train_sentences
            or normalized_line in seen_heldout
        ):
            continue
        seen_heldout.add(normalized_line)
        tokens = WORD_PATTERN.findall(normalized_line)
        if len(tokens) < 5:
            continue

        selectors = {
            "single_edit_ambiguous": (
                ambiguous_cache,
                lambda word: find_ambiguous_variant(word, dictionary, alphabet),
            ),
            "in_vocabulary_collision": (
                collision_cache,
                lambda word: collision_variant(word, dictionary),
            ),
        }
        for error_type, (cache, find_variant) in selectors.items():
            if len(pools[error_type]) >= pool_limits[error_type]:
                continue
            for token_index, word in enumerate(tokens):
                if word not in dictionary:
                    continue
                if word not in cache:
                    cache[word] = find_variant(word)
                variant = cache[word]
                typo = variant[0] if error_type == "single_edit_ambiguous" and variant else variant
                if typo and tokens.count(word) == 1:
                    pools[error_type].append(
                        make_example(
                            tokens, token_index, typo, error_type, source_line, dictionary
                        )
                    )
                    break

        for error_type, group in HOMOPHONE_GROUPS.items():
            if len(pools[error_type]) >= pool_limits[error_type]:
                continue
            for token_index, word in enumerate(tokens):
                typo = homophone_typo(word, group)
                if typo and tokens.count(word) == 1:
                    pools[error_type].append(
                        make_example(
                            tokens, token_index, typo, error_type, source_line, dictionary
                        )
                    )
                    break

        if len(pools["out_of_vocabulary"]) < pool_limits["out_of_vocabulary"]:
            for token_index, word in enumerate(tokens):
                if word in dictionary or tokens.count(word) != 1:
                    continue
                if word not in oov_typos:
                    oov_typos[word] = next(
                        (
                            typo
                            for typo in one_edit_variants(word, alphabet)
                            if typo not in dictionary
                        ),
                        None,
                    )
                typo = oov_typos[word]
                if typo:
                    pools["out_of_vocabulary"].append(
                        make_example(
                            tokens,
                            token_index,
                            typo,
                            "out_of_vocabulary",
                            source_line,
                            dictionary,
                        )
                    )
                    break

        if len(pools["two_character"]) < pool_limits["two_character"]:
            for token_index, word in enumerate(tokens):
                if word not in dictionary or len(word) < 5:
                    continue
                if word not in two_character_cache:
                    two_character_cache[word] = two_character_typo(
                        word, alphabet, dictionary
                    )
                typo = two_character_cache[word]
                if typo and tokens.count(word) == 1:
                    pools["two_character"].append(
                        make_example(
                            tokens,
                            token_index,
                            typo,
                            "two_character",
                            source_line,
                            dictionary,
                        )
                    )
                    break

    return pools


def create_examples(
    train_path: Path, heldout_path: Path, dictionary: set[str]
) -> list[dict]:
    pools = collect_candidate_pools(train_path, heldout_path, dictionary)
    examples = []
    used_source_lines = set()
    used_sentences = set()
    for error_type, quota in ERROR_QUOTAS.items():
        selected = 0
        for example in pools[error_type]:
            if (
                example["source_line"] in used_source_lines
                or example["sentence"] in used_sentences
            ):
                continue
            if error_type == "single_edit_ambiguous":
                if (
                    len(example["closest_candidates"]) < 2
                    or example["correct"] not in example["closest_candidates"]
                ):
                    continue
            if error_type == "two_character" and example["edit_distance"] != 2:
                continue
            if (
                error_type == "out_of_vocabulary"
                and example["correct_in_dictionary"]
            ):
                continue
            example["id"] = f"heldout-{len(examples) + 1:03d}"
            examples.append(example)
            used_source_lines.add(example["source_line"])
            used_sentences.add(example["sentence"])
            selected += 1
            if selected == quota:
                break
        if selected != quota:
            raise ValueError(
                f"Could only select {selected} of {quota} "
                f"{error_type} examples from the held-out corpus."
            )
    return examples


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a held-out Amharic spelling evaluation set."
    )
    parser.add_argument(
        "output_file",
        nargs="?",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"JSONL output path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--train-corpus",
        type=Path,
        default=DEFAULT_TRAIN_CORPUS,
        help="training corpus used to exclude overlapping sentences",
    )
    parser.add_argument(
        "--heldout-corpus",
        type=Path,
        default=DEFAULT_HELDOUT_CORPUS,
        help="page-level held-out corpus used for examples",
    )
    args = parser.parse_args()

    try:
        dictionary = load_dictionary(DEFAULT_WORD_LIST)
        examples = create_examples(
            args.train_corpus, args.heldout_corpus, dictionary
        )
        if len(examples) != 200:
            raise ValueError(f"Expected 200 examples, generated {len(examples)}.")
        args.output_file.parent.mkdir(parents=True, exist_ok=True)
        with args.output_file.open("w", encoding="utf-8", newline="\n") as output:
            for example in examples:
                output.write(json.dumps(example, ensure_ascii=False) + "\n")
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    print(f"Wrote {len(examples)} examples to {args.output_file}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
