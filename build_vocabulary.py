import argparse
import unicodedata
from collections import Counter
from pathlib import Path

from language_model import WORD_PATTERN


ROOT = Path(__file__).parent
DEFAULT_CORPUS = ROOT / "data" / "amharic_wikipedia_train.txt"
DEFAULT_OUTPUT = ROOT / "data" / "amharic_vocabulary.txt"


def build_vocabulary(
    corpus_path: Path, output_path: Path, minimum_frequency: int = 2
) -> tuple[int, int, int]:
    if minimum_frequency < 2:
        raise ValueError("Minimum frequency must be at least 2.")

    frequencies = Counter()
    with corpus_path.open(encoding="utf-8") as corpus:
        for line in corpus:
            frequencies.update(
                unicodedata.normalize("NFC", word)
                for word in WORD_PATTERN.findall(line)
            )

    vocabulary = sorted(
        word for word, frequency in frequencies.items()
        if frequency >= minimum_frequency
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as output:
        output.writelines(word + "\n" for word in vocabulary)
    return sum(frequencies.values()), len(frequencies), len(vocabulary)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build an Amharic vocabulary from the training corpus."
    )
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--minimum-frequency", type=int, default=2)
    args = parser.parse_args()

    try:
        tokens, unique_words, kept_words = build_vocabulary(
            args.corpus, args.output, args.minimum_frequency
        )
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    print(
        f"Counted {tokens} tokens ({unique_words} unique); "
        f"kept {kept_words} words with frequency >= {args.minimum_frequency} "
        f"in {args.output}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
