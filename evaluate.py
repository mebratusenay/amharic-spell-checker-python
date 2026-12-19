import argparse
import json
import unicodedata
from pathlib import Path

from language_model import NGramLanguageModel, WORD_PATTERN
from spellcheck import (
    DEFAULT_WORD_LIST,
    DEFAULT_REAL_WORD_MARGIN,
    check_tokens,
    edit_distance,
    load_dictionary,
)


ROOT = Path(__file__).parent
DEFAULT_DATASET = ROOT / "data" / "evaluation_samples.jsonl"
DEFAULT_MODEL = ROOT / "models" / "amharic_trigram.json.gz"
DEFAULT_TRAIN_CORPUS = ROOT / "data" / "amharic_wikipedia_train.txt"
DEFAULT_HELDOUT_CORPUS = ROOT / "data" / "amharic_wikipedia_heldout.txt"
HOMOPHONE_GROUPS = {
    "homophone_h_series": set("ሀሐኀ"),
    "homophone_s_series": set("ሰሠ"),
    "homophone_a_series": set("አዐ"),
}


def load_examples(path: Path, dictionary: set[str]) -> list[dict]:
    examples = []
    with path.open(encoding="utf-8") as dataset:
        for line_number, line in enumerate(dataset, start=1):
            if not line.strip():
                continue
            try:
                example = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path}:{line_number}: invalid JSON: {error}"
                ) from error
            required_fields = {
                "id",
                "source",
                "source_line",
                "error_type",
                "sentence",
                "correct_sentence",
                "token_index",
                "misspelled",
                "correct",
                "edit_distance",
                "correct_in_dictionary",
                "valid_candidates",
                "closest_candidates",
            }
            if not isinstance(example, dict) or not required_fields.issubset(example):
                raise ValueError(f"{path}:{line_number}: missing required fields")

            string_fields = (
                "id",
                "source",
                "error_type",
                "sentence",
                "correct_sentence",
                "misspelled",
                "correct",
            )
            if not all(isinstance(example[field], str) for field in string_fields):
                raise ValueError(f"{path}:{line_number}: text fields must be strings")
            integer_fields = ("source_line", "token_index", "edit_distance")
            if not all(
                isinstance(example[field], int) and not isinstance(example[field], bool)
                for field in integer_fields
            ):
                raise ValueError(f"{path}:{line_number}: index and distance fields must be integers")
            if not isinstance(example["correct_in_dictionary"], bool):
                raise ValueError(
                    f"{path}:{line_number}: correct_in_dictionary must be boolean"
                )
            if not all(
                isinstance(example[field], list)
                and all(isinstance(word, str) for word in example[field])
                for field in ("valid_candidates", "closest_candidates")
            ):
                raise ValueError(f"{path}:{line_number}: candidate fields must be string lists")

            sentence = example["sentence"]
            correct_sentence = example["correct_sentence"]
            misspelled = example["misspelled"]
            correct = example["correct"]
            observed_tokens = [
                unicodedata.normalize("NFC", word)
                for word in WORD_PATTERN.findall(sentence)
            ]
            correct_tokens = [
                unicodedata.normalize("NFC", word)
                for word in WORD_PATTERN.findall(correct_sentence)
            ]
            if len(observed_tokens) != len(correct_tokens):
                raise ValueError(f"{path}:{line_number}: token counts differ")
            if (
                not 0 <= example["token_index"] < len(observed_tokens)
                or observed_tokens[example["token_index"]] != misspelled
                or correct_tokens[example["token_index"]] != correct
                or sum(
                    observed != expected
                    for observed, expected in zip(observed_tokens, correct_tokens)
                )
                != 1
                or example["edit_distance"] != edit_distance(misspelled, correct)
                or example["correct_in_dictionary"] != (correct in dictionary)
                or example["source"] != "amharic_wikipedia_page_holdout"
                or not set(example["valid_candidates"]).issubset(dictionary)
                or not set(example["closest_candidates"]).issubset(
                    example["valid_candidates"]
                )
            ):
                raise ValueError(
                    f"{path}:{line_number}: invalid answer, source, or typo metadata"
                )
            if (
                example["error_type"] == "single_edit_ambiguous"
                and (
                    len(example["closest_candidates"]) < 2
                    or correct not in example["closest_candidates"]
                )
            ):
                raise ValueError(
                    f"{path}:{line_number}: ambiguous case lacks multiple gold candidates"
                )
            if (
                example["error_type"] == "two_character"
                and example["edit_distance"] != 2
            ):
                raise ValueError(f"{path}:{line_number}: expected a two-character error")
            if (
                example["error_type"] == "out_of_vocabulary"
                and example["correct_in_dictionary"]
            ):
                raise ValueError(
                    f"{path}:{line_number}: expected a correction missing from the dictionary"
                )
            if example["error_type"] == "in_vocabulary_collision" and (
                misspelled not in dictionary or correct not in dictionary
            ):
                raise ValueError(
                    f"{path}:{line_number}: expected both words in the dictionary"
                )
            if example["error_type"] in HOMOPHONE_GROUPS:
                differing_letters = [
                    (observed, expected)
                    for observed, expected in zip(misspelled, correct)
                    if observed != expected
                ]
                if (
                    len(misspelled) != len(correct)
                    or len(differing_letters) != 1
                    or differing_letters[0][0] not in HOMOPHONE_GROUPS[example["error_type"]]
                    or differing_letters[0][1] not in HOMOPHONE_GROUPS[example["error_type"]]
                ):
                    raise ValueError(
                        f"{path}:{line_number}: invalid homophone-letter confusion"
                    )
            examples.append(example)
    if not examples:
        raise ValueError(f"{path}: evaluation set is empty")
    return examples


def ensure_heldout(
    examples: list[dict], train_path: Path, heldout_path: Path
) -> None:
    with train_path.open(encoding="utf-8") as training_corpus:
        training_sentences = {
            unicodedata.normalize("NFC", line.strip())
            for line in training_corpus
            if line.strip()
        }
    heldout_sentences = {}
    with heldout_path.open(encoding="utf-8") as corpus:
        for line_number, line in enumerate(corpus, start=1):
            heldout_sentences[line_number] = unicodedata.normalize(
                "NFC", line.strip()
            )

    overlaps = []
    misplaced = []
    for example in examples:
        correct_sentence = unicodedata.normalize(
            "NFC", example["correct_sentence"]
        )
        if correct_sentence in training_sentences:
            overlaps.append(example["id"])
        if heldout_sentences.get(example["source_line"]) != correct_sentence:
            misplaced.append(example["id"])
    if overlaps:
        raise ValueError(
            "Evaluation examples overlap the training corpus: "
            + ", ".join(overlaps[:5])
        )
    if misplaced:
        raise ValueError(
            "Evaluation examples do not match held-out source lines: "
            + ", ".join(misplaced[:5])
        )


def metrics_for_examples(
    examples: list[dict],
    dictionary: set[str],
    language_model: NGramLanguageModel | None,
    real_word_margin: float = DEFAULT_REAL_WORD_MARGIN,
    predictions: dict[str, dict[int, list[str]]] | None = None,
) -> dict[str, float | int]:
    true_positives = false_positives = false_negatives = true_negatives = 0
    top1_correct = top3_correct = 0

    for example in examples:
        tokens = [
            unicodedata.normalize("NFC", word)
            for word in WORD_PATTERN.findall(example["sentence"])
        ]
        typo_index = example["token_index"]
        findings = (
            predictions[example["sentence"]]
            if predictions is not None
            else {
                index: suggestions
                for index, _, suggestions in check_tokens(
                    tokens, dictionary, language_model, real_word_margin
                )
            }
        )
        is_detected = typo_index in findings
        true_positives += int(is_detected)
        false_negatives += int(not is_detected)

        for index, word in enumerate(tokens):
            if index == typo_index:
                continue
            if index in findings:
                false_positives += 1
            else:
                true_negatives += 1

        corrections = findings.get(typo_index, [])
        top1_correct += int(bool(corrections) and corrections[0] == example["correct"])
        top3_correct += int(example["correct"] in corrections[:3])

    total_tokens = true_positives + false_positives + false_negatives + true_negatives
    predicted_positive = true_positives + false_positives
    actual_positive = true_positives + false_negatives
    precision = true_positives / predicted_positive if predicted_positive else 0.0
    recall = true_positives / actual_positive if actual_positive else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "examples": len(examples),
        "tp": true_positives,
        "fp": false_positives,
        "fn": false_negatives,
        "tn": true_negatives,
        "accuracy": (true_positives + true_negatives) / total_tokens,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "top1": top1_correct / len(examples),
        "top3": top3_correct / len(examples),
    }


def evaluate_system(
    examples: list[dict],
    dictionary: set[str],
    language_model: NGramLanguageModel | None = None,
    real_word_margin: float = DEFAULT_REAL_WORD_MARGIN,
    predictions: dict[str, dict[int, list[str]]] | None = None,
) -> dict[str, float | int]:
    return metrics_for_examples(
        examples, dictionary, language_model, real_word_margin, predictions
    )


def predict_examples(
    examples: list[dict],
    dictionary: set[str],
    language_model: NGramLanguageModel | None,
    real_word_margin: float,
) -> dict[str, dict[int, list[str]]]:
    predictions = {}
    for example in examples:
        tokens = [
            unicodedata.normalize("NFC", word)
            for word in WORD_PATTERN.findall(example["sentence"])
        ]
        predictions[example["sentence"]] = {
            index: suggestions
            for index, _, suggestions in check_tokens(
                tokens, dictionary, language_model, real_word_margin
            )
        }
    return predictions


def print_results(name: str, metrics: dict[str, float | int]) -> None:
    print(f"{name} (n={metrics['examples']})")
    print(
        "  Detection: "
        f"accuracy={metrics['accuracy']:.1%}, "
        f"precision={metrics['precision']:.1%}, "
        f"recall={metrics['recall']:.1%}, "
        f"F1={metrics['f1']:.1%}"
    )
    print(
        f"  Detection counts: TP={metrics['tp']} FP={metrics['fp']} "
        f"FN={metrics['fn']} TN={metrics['tn']}"
    )
    print(
        f"  Correction: top-1={metrics['top1']:.1%}, "
        f"top-3={metrics['top3']:.1%}"
    )


def print_by_error_type(
    examples: list[dict],
    dictionary: set[str],
    language_model: NGramLanguageModel | None,
    real_word_margin: float,
    predictions: dict[str, dict[int, list[str]]],
) -> None:
    error_types = sorted({example["error_type"] for example in examples})
    for error_type in error_types:
        subset = [
            example for example in examples if example["error_type"] == error_type
        ]
        metrics = metrics_for_examples(
            subset, dictionary, language_model, real_word_margin, predictions
        )
        print(
            f"  {error_type} (n={metrics['examples']}): "
            f"detect P/R/F1={metrics['precision']:.1%}/"
            f"{metrics['recall']:.1%}/{metrics['f1']:.1%}; "
            f"correct top-1/top-3={metrics['top1']:.1%}/{metrics['top3']:.1%}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare spelling correction on a held-out Amharic test set."
    )
    parser.add_argument(
        "--dataset", type=Path, default=DEFAULT_DATASET, help="JSONL test set"
    )
    parser.add_argument(
        "--word-list", type=Path, default=DEFAULT_WORD_LIST, help="Amharic dictionary"
    )
    parser.add_argument(
        "--model", type=Path, default=DEFAULT_MODEL, help="trained trigram model"
    )
    parser.add_argument(
        "--train-corpus",
        type=Path,
        default=DEFAULT_TRAIN_CORPUS,
        help="training corpus used to verify no exact held-out sentence overlap",
    )
    parser.add_argument(
        "--heldout-corpus",
        type=Path,
        default=DEFAULT_HELDOUT_CORPUS,
        help="held-out corpus used to verify evaluation sentence provenance",
    )
    parser.add_argument(
        "--real-word-margin",
        type=float,
        default=DEFAULT_REAL_WORD_MARGIN,
        help="minimum trigram score margin for flagging in-vocabulary words",
    )
    args = parser.parse_args()
    if args.real_word_margin < 0:
        parser.error("--real-word-margin must be non-negative")

    try:
        dictionary = load_dictionary(args.word_list)
        examples = load_examples(args.dataset, dictionary)
        ensure_heldout(examples, args.train_corpus, args.heldout_corpus)
        language_model = NGramLanguageModel.load(args.model)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    print(f"Evaluation set: {len(examples)} held-out sentences")
    print("Non-target tokens are treated as correct; OOV tokens count as false positives.")
    print(f"Real-word detection margin: {args.real_word_margin:.2f}")
    baseline_predictions = predict_examples(
        examples, dictionary, None, args.real_word_margin
    )
    baseline = evaluate_system(
        examples, dictionary, predictions=baseline_predictions
    )
    print_results("Word-list-only baseline:", baseline)
    print("  By error type:")
    print_by_error_type(
        examples, dictionary, None, args.real_word_margin, baseline_predictions
    )
    combined_predictions = predict_examples(
        examples, dictionary, language_model, args.real_word_margin
    )
    combined = evaluate_system(
        examples,
        dictionary,
        language_model,
        args.real_word_margin,
        combined_predictions,
    )
    print_results(
        "Word list + trigram model:", combined
    )
    print("  By error type:")
    print_by_error_type(
        examples,
        dictionary,
        language_model,
        args.real_word_margin,
        combined_predictions,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
