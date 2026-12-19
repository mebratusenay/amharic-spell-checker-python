import gzip
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path


WORD_PATTERN = re.compile(r"[\u1200-\u135A\u135D-\u135F]+")


class NGramLanguageModel:
    def __init__(self, order: int = 3):
        if order not in (2, 3):
            raise ValueError("The language model order must be 2 or 3.")
        self.order = order
        self.counts = [Counter() for _ in range(order + 1)]
        self.vocabulary: set[str] = set()
        self.total_unigrams = 0

    @classmethod
    def train(cls, lines, order: int = 3):
        model = cls(order)
        for line in lines:
            words = [
                unicodedata.normalize("NFC", word)
                for word in WORD_PATTERN.findall(line)
            ]
            model.vocabulary.update(words)
            for index in range(len(words)):
                for ngram_order in range(1, min(order, index + 1) + 1):
                    ngram = tuple(words[index - ngram_order + 1 : index + 1])
                    model.counts[ngram_order][ngram] += 1
        model.total_unigrams = sum(model.counts[1].values())
        return model

    def score_replacement(
        self, left_context: list[str], candidate: str, right_context: list[str]
    ) -> float:
        left = left_context[-(self.order - 1) :]
        right = right_context[: self.order - 1]
        surrounding = left + [candidate] + right
        candidate_index = len(left)
        score = 0.0
        for index in range(candidate_index, len(surrounding)):
            history = surrounding[max(0, index - self.order + 1) : index]
            score += math.log(self._probability(history, surrounding[index]))
        return score

    def _probability(self, history: list[str], word: str) -> float:
        vocabulary_size = max(len(self.vocabulary), 1)
        alpha = 0.1
        unigram_probability = (
            self.counts[1][(word,)] + alpha
        ) / (self.total_unigrams + alpha * vocabulary_size)

        probabilities = [(0.2, unigram_probability)]
        if history:
            bigram_history = (history[-1],)
            bigram_total = self.counts[1][bigram_history]
            bigram_probability = (
                self.counts[2][bigram_history + (word,)] + alpha
            ) / (bigram_total + alpha * vocabulary_size)
            probabilities.append((0.3, bigram_probability))

        if self.order >= 3 and len(history) >= 2:
            trigram_history = tuple(history[-2:])
            trigram_total = self.counts[2][trigram_history]
            trigram_probability = (
                self.counts[3][trigram_history + (word,)] + alpha
            ) / (trigram_total + alpha * vocabulary_size)
            probabilities.append((0.5, trigram_probability))

        weight_total = sum(weight for weight, _ in probabilities)
        return sum(weight * probability for weight, probability in probabilities) / weight_total

    def save(self, path: Path) -> None:
        payload = {
            "order": self.order,
            "counts": {
                str(order): [
                    [" ".join(ngram), count]
                    for ngram, count in sorted(counter.items())
                ]
                for order, counter in enumerate(self.counts)
                if order > 0
            },
            "vocabulary": sorted(self.vocabulary),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".gz":
            with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as model_file:
                json.dump(
                    payload, model_file, ensure_ascii=False, separators=(",", ":")
                )
        else:
            with path.open("w", encoding="utf-8") as model_file:
                json.dump(
                    payload, model_file, ensure_ascii=False, separators=(",", ":")
                )

    @classmethod
    def load(cls, path: Path):
        if path.suffix == ".gz":
            with gzip.open(path, "rt", encoding="utf-8") as model_file:
                payload = json.load(model_file)
        else:
            with path.open(encoding="utf-8") as model_file:
                payload = json.load(model_file)
        if not isinstance(payload, dict) or payload.get("order") not in (2, 3):
            raise ValueError("Invalid n-gram model file.")

        model = cls(payload["order"])
        vocabulary = payload.get("vocabulary")
        serialized_counts = payload.get("counts")
        if not isinstance(vocabulary, list) or not isinstance(serialized_counts, dict):
            raise ValueError("Invalid n-gram model file.")
        model.vocabulary = set(vocabulary)

        for order in range(1, model.order + 1):
            entries = serialized_counts.get(str(order))
            if not isinstance(entries, list):
                raise ValueError("Invalid n-gram model file.")
            for entry in entries:
                if (
                    not isinstance(entry, list)
                    or len(entry) != 2
                    or not isinstance(entry[0], str)
                    or not isinstance(entry[1], int)
                    or entry[1] < 1
                ):
                    raise ValueError("Invalid n-gram model file.")
                ngram = tuple(entry[0].split())
                if len(ngram) != order:
                    raise ValueError("Invalid n-gram model file.")
                model.counts[order][ngram] = entry[1]
        model.total_unigrams = sum(model.counts[1].values())
        return model
