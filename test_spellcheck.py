from pathlib import Path
import tempfile
import unittest

from build_vocabulary import build_vocabulary
from language_model import NGramLanguageModel
from prepare_corpus import clean_wikitext
from spellcheck import (
    WordDictionary,
    check_text,
    edit_distance,
    load_dictionary,
    nearby_dictionary_words,
    suggest_corrections,
)


class SpellcheckTests(unittest.TestCase):
    def test_dictionary_loads_utf8_words(self):
        dictionary = load_dictionary(Path(__file__).with_name("amharic_words.txt"))

        self.assertIn("አማርኛ", dictionary)

    def test_finds_unknown_word_and_suggests_nearby_word(self):
        findings = check_text("ሰላሚ\nሰላም", {"ሰላም"})

        self.assertEqual(findings, [(1, "ሰላሚ", ["ሰላም"])])

    def test_edit_distance(self):
        self.assertEqual(edit_distance("ሰላም", "ሰላም"), 0)
        self.assertEqual(edit_distance("ሰላም", "ሰላሚ"), 1)

    def test_suggestions_are_distance_ordered_and_limited(self):
        self.assertEqual(
            suggest_corrections(
                "ሰላማ", {"ሰላም", "ሰላሚ", "ሰላሩ", "ሰላሴ", "ቤት"}
            ),
            ["ሰላሚ", "ሰላም", "ሰላሩ"],
        )

    def test_language_model_ranks_candidates_using_context(self):
        model = NGramLanguageModel.train(
            ["እኔ ሰላም ነኝ"] * 8 + ["እኔ ሰላሚ ነኝ"]
        )

        findings = check_text(
            "እኔ ሰላማ ነኝ",
            {"እኔ", "ሰላም", "ሰላሚ", "ነኝ"},
            language_model=model,
        )

        self.assertEqual(findings, [(1, "ሰላማ", ["ሰላም", "ሰላሚ"])])

    def test_language_model_round_trips(self):
        model = NGramLanguageModel.train(["እኔ ሰላም ነኝ"])
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model.json.gz"
            model.save(model_path)
            loaded_model = NGramLanguageModel.load(model_path)

        self.assertEqual(
            loaded_model.score_replacement(["እኔ"], "ሰላም", ["ነኝ"]),
            model.score_replacement(["እኔ"], "ሰላም", ["ነኝ"]),
        )

    def test_similar_sounding_letters_remain_distinct(self):
        findings = check_text("ሀ", {"ሐ"})

        self.assertEqual(findings, [(1, "ሀ", ["ሐ"])])

    def test_homophone_candidate_is_prioritized(self):
        suggestions = suggest_corrections("ሀላም", {"ሐላም", "ሀላሚ"})

        self.assertEqual(suggestions[0], "ሐላም")

    def test_trigram_flags_contextually_unlikely_dictionary_word(self):
        model = NGramLanguageModel.train(["እኔ ሰላም ነኝ"] * 8)

        findings = check_text(
            "እኔ ሰላሚ ነኝ",
            {"እኔ", "ሰላም", "ሰላሚ", "ነኝ"},
            language_model=model,
            real_word_margin=0,
        )

        self.assertEqual(findings, [(1, "ሰላሚ", ["ሰላም"])])

    def test_deletion_index_matches_brute_force_nearby_words(self):
        dictionary = WordDictionary({"ሰላም", "ሰላሚ", "ሰላማ", "ቤት", "እኔ"})
        expected = {
            candidate
            for candidate in dictionary
            if edit_distance("ሰላማ", candidate) <= 2
        }

        self.assertEqual(nearby_dictionary_words("ሰላማ", dictionary, 2), expected)

    def test_vocabulary_keeps_only_words_at_frequency_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "train.txt"
            output = Path(directory) / "vocabulary.txt"
            corpus.write_text("ሰላም ሰላም ቤት\n", encoding="utf-8")

            totals = build_vocabulary(corpus, output, minimum_frequency=2)

            self.assertEqual(totals, (3, 2, 1))
            self.assertEqual(output.read_text(encoding="utf-8"), "ሰላም\n")

    def test_wikitext_cleanup_extracts_amharic_sentence(self):
        sentences = clean_wikitext(
            "{{Infobox|ማውጫ}}\n[[ሰላም|ዓለም]] ጥሩ ነው።"
        )

        self.assertEqual(sentences, ["ዓለም ጥሩ ነው"])


if __name__ == "__main__":
    unittest.main()
