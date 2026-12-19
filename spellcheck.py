from __future__ import annotations

import argparse
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from language_model import NGramLanguageModel, WORD_PATTERN

DEFAULT_WORD_LIST = Path(__file__).parent / "data" / "amharic_vocabulary.txt"
DEFAULT_REAL_WORD_MARGIN = 2.0
HOMOPHONE_GROUPS = (set("ሀሐኀ"), set("ሰሠ"), set("አዐ"))


def deletion_variants(word: str, max_distance: int) -> set[str]:
    variants = {word}
    frontier = {word}
    for _ in range(max_distance):
        frontier = {
            current[:index] + current[index + 1 :]
            for current in frontier
            for index in range(len(current))
        }
        variants.update(frontier)
    return variants


class WordDictionary(set[str]):
    def __init__(self, words=()):
        super().__init__(words)
        self._deletion_index = None

    def nearby_words(self, word: str, max_distance: int) -> set[str]:
        if self._deletion_index is None:
            index = defaultdict(list)
            for candidate in self:
                for variant in deletion_variants(candidate, 2):
                    index[variant].append(candidate)
            self._deletion_index = index

        candidates = set()
        for variant in deletion_variants(word, max_distance):
            candidates.update(self._deletion_index.get(variant, ()))
        return candidates


def load_dictionary(path: Path) -> set[str]:
    words = set()
    with path.open(encoding="utf-8") as word_file:
        for line in word_file:
            word = line.strip()
            if word and not word.startswith("#"):
                words.add(unicodedata.normalize("NFC", word))
    return WordDictionary(words)


def edit_distance(left: str, right: str) -> int:
    if len(left) < len(right):
        left, right = right, left

    previous_row = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current_row = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            current_row.append(
                min(
                    current_row[-1] + 1,
                    previous_row[right_index] + 1,
                    previous_row[right_index - 1] + (left_char != right_char),
                )
            )
        previous_row = current_row
    return previous_row[-1]


def is_homophone_confusion(left: str, right: str) -> bool:
    if len(left) != len(right):
        return False
    differing = [
        (left_char, right_char)
        for left_char, right_char in zip(left, right)
        if left_char != right_char
    ]
    return (
        len(differing) == 1
        and any(
            differing[0][0] in group and differing[0][1] in group
            for group in HOMOPHONE_GROUPS
        )
    )


def nearby_dictionary_words(
    word: str, dictionary: set[str], max_distance: int
) -> set[str]:
    if isinstance(dictionary, WordDictionary):
        return dictionary.nearby_words(word, max_distance)
    return {
        candidate
        for candidate in dictionary
        if abs(len(word) - len(candidate)) <= max_distance
    }


def suggest_corrections(
    word: str,
    dictionary: set[str],
    limit: int | None = 3,
    language_model: NGramLanguageModel | None = None,
    left_context: list[str] | None = None,
    right_context: list[str] | None = None,
) -> list[str]:
    max_distance = 1 if len(word) <= 4 else 2
    candidates = nearby_dictionary_words(word, dictionary, max_distance)
    for index, character in enumerate(word):
        for group in HOMOPHONE_GROUPS:
            if character not in group:
                continue
            for replacement in group:
                if replacement == character:
                    continue
                variant = word[:index] + replacement + word[index + 1 :]
                if variant in dictionary:
                    candidates.add(variant)
    matches = [
        (
            edit_distance(word, candidate),
            int(is_homophone_confusion(word, candidate)),
            language_model.score_replacement(
                left_context or [], candidate, right_context or []
            )
            if language_model
            else 0.0,
            candidate,
        )
        for candidate in candidates
        if candidate != word
        if abs(len(word) - len(candidate)) <= max_distance
    ]
    ranked = [
        candidate
        for distance, _, _, candidate in sorted(
            matches, key=lambda match: (match[0], -match[1], -match[2], match[3])
        )
        if distance <= max_distance
    ]
    return ranked if limit is None else ranked[:limit]


def check_tokens(
    tokens: list[str],
    dictionary: set[str],
    language_model: NGramLanguageModel | None = None,
    real_word_margin: float = DEFAULT_REAL_WORD_MARGIN,
) -> list[tuple[int, str, list[str]]]:
    normalized_tokens = [unicodedata.normalize("NFC", word) for word in tokens]
    findings = []
    for index, word in enumerate(normalized_tokens):
        left_context = normalized_tokens[:index]
        right_context = normalized_tokens[index + 1 :]
        if word not in dictionary:
            findings.append(
                (
                    index,
                    word,
                    suggest_corrections(
                        word,
                        dictionary,
                        language_model=language_model,
                        left_context=left_context,
                        right_context=right_context,
                    ),
                )
            )
        elif language_model:
            ranked_candidates = suggest_corrections(
                word,
                dictionary,
                limit=None,
                language_model=language_model,
                left_context=left_context,
                right_context=right_context,
            )
            if ranked_candidates:
                original_score = language_model.score_replacement(
                    left_context, word, right_context
                )
                best_score = max(
                    language_model.score_replacement(
                        left_context, candidate, right_context
                    )
                    for candidate in ranked_candidates
                )
                if best_score - original_score >= real_word_margin:
                    findings.append((index, word, ranked_candidates[:3]))
    return findings


def check_text(
    text: str,
    dictionary: set[str],
    language_model: NGramLanguageModel | None = None,
    real_word_margin: float = DEFAULT_REAL_WORD_MARGIN,
) -> list[tuple[int, str, list[str]]]:
    findings = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        tokens = [match.group() for match in WORD_PATTERN.finditer(line)]
        findings.extend(
            (line_number, word, suggestions)
            for _, word, suggestions in check_tokens(
                tokens, dictionary, language_model, real_word_margin
            )
        )
    return findings


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Check Amharic words in a UTF-8 text file."
    )
    parser.add_argument("text_file", type=Path, help="UTF-8 text file to check")
    parser.add_argument(
        "-w",
        "--word-list",
        type=Path,
        default=DEFAULT_WORD_LIST,
        help=f"dictionary file (default: {DEFAULT_WORD_LIST.name})",
    )
    parser.add_argument(
        "-m",
        "--model",
        type=Path,
        help="optional trained n-gram model JSON file for context-aware ranking",
    )
    parser.add_argument(
        "--real-word-margin",
        type=float,
        default=DEFAULT_REAL_WORD_MARGIN,
        help="minimum trigram score margin to flag an in-vocabulary word",
    )
    args = parser.parse_args()

    try:
        dictionary = load_dictionary(args.word_list)
        text = args.text_file.read_text(encoding="utf-8")
        language_model = NGramLanguageModel.load(args.model) if args.model else None
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    findings = check_text(
        text, dictionary, language_model, args.real_word_margin
    )
    if not findings:
        print("No likely spelling errors found.")
        return 0

    for line_number, word, suggestions in findings:
        choices = ", ".join(suggestions) if suggestions else "no suggestions"
        print(f"Line {line_number}: {word} -> {choices}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
