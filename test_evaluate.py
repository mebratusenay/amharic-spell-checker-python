from pathlib import Path
import unittest

from collections import Counter

from evaluate import (
    DEFAULT_DATASET,
    DEFAULT_TRAIN_CORPUS,
    ensure_heldout,
    evaluate_system,
    load_examples,
)
from spellcheck import DEFAULT_WORD_LIST, load_dictionary


class EvaluationTests(unittest.TestCase):
    def test_heldout_set_has_200_examples_in_expected_categories(self):
        dictionary = load_dictionary(DEFAULT_WORD_LIST)
        stored_examples = load_examples(DEFAULT_DATASET, dictionary)
        ensure_heldout(
            stored_examples,
            DEFAULT_TRAIN_CORPUS,
            Path(__file__).with_name("data") / "amharic_wikipedia_heldout.txt",
        )

        self.assertEqual(len(stored_examples), 200)
        self.assertEqual(
            Counter(example["error_type"] for example in stored_examples),
            {
                "single_edit_ambiguous": 40,
                "homophone_h_series": 20,
                "homophone_s_series": 20,
                "homophone_a_series": 20,
                "two_character": 40,
                "out_of_vocabulary": 30,
                "in_vocabulary_collision": 30,
            },
        )
        self.assertEqual(
            len({example["sentence"] for example in stored_examples}), 200
        )

    def test_detection_and_correction_counts(self):
        examples = [
            {
                "sentence": "ቤህ ነው።",
                "correct_sentence": "ቤት ነው።",
                "misspelled": "ቤህ",
                "correct": "ቤት",
                "token_index": 0,
            }
        ]
        metrics = evaluate_system(examples, {"ቤት", "ነው"})

        self.assertEqual(
            (metrics["tp"], metrics["fp"], metrics["fn"], metrics["tn"]),
            (1, 0, 0, 1),
        )
        self.assertEqual(metrics["top1"], 1.0)
        self.assertEqual(metrics["top3"], 1.0)


if __name__ == "__main__":
    unittest.main()
