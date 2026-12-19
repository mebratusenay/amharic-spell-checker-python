import argparse
from pathlib import Path

from language_model import NGramLanguageModel


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train an Amharic n-gram model from a UTF-8 text corpus."
    )
    parser.add_argument("corpus_file", type=Path, help="UTF-8 corpus, one sentence per line")
    parser.add_argument("model_file", type=Path, help="Path for the trained JSON model")
    parser.add_argument(
        "--order",
        type=int,
        choices=(2, 3),
        default=3,
        help="n-gram order (default: 3)",
    )
    args = parser.parse_args()

    try:
        with args.corpus_file.open(encoding="utf-8") as corpus:
            model = NGramLanguageModel.train(corpus, order=args.order)
        if not model.vocabulary:
            parser.error("The corpus contains no Amharic words.")
        model.save(args.model_file)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    print(
        f"Saved order-{model.order} model with "
        f"{len(model.vocabulary)} words to {args.model_file}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
