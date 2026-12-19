import argparse
import bz2
import hashlib
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from language_model import WORD_PATTERN


WIKIPEDIA_DUMP_URL = (
    "https://dumps.wikimedia.org/amwiki/latest/"
    "amwiki-latest-pages-articles.xml.bz2"
)
TEMPLATE_PATTERN = re.compile(r"\{\{[^{}]*\}\}")
COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
REFERENCE_PATTERN = re.compile(r"<ref\b[^>]*>.*?</ref\s*>", re.IGNORECASE | re.DOTALL)
TAG_PATTERN = re.compile(r"<[^>]+>")
LINK_PATTERN = re.compile(r"\[\[([^\]]+)\]\]")
EXTERNAL_LINK_PATTERN = re.compile(r"\[https?://\S+(?:\s+([^\]]+))?\]")
SENTENCE_PATTERN = re.compile(r"[።፤፧!?;。\n]+")


def clean_wikitext(text: str) -> list[str]:
    text = COMMENT_PATTERN.sub(" ", text)
    text = REFERENCE_PATTERN.sub(" ", text)
    previous_text = None
    while previous_text != text:
        previous_text = text
        text = TEMPLATE_PATTERN.sub(" ", text)
    text = LINK_PATTERN.sub(
        lambda match: match.group(1).split("|")[-1]
        if not match.group(1).startswith(("File:", "Image:", "Category:"))
        else " ",
        text,
    )
    text = EXTERNAL_LINK_PATTERN.sub(
        lambda match: match.group(1) or " ", text
    )
    text = TAG_PATTERN.sub(" ", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"^\s*[=|!{}*#;:-]+\s*", " ", text, flags=re.MULTILINE)
    text = html.unescape(text)

    sentences = []
    for segment in SENTENCE_PATTERN.split(text):
        words = WORD_PATTERN.findall(segment)
        if len(words) >= 2:
            sentences.append(" ".join(words))
    return sentences


def element_text(element, name: str) -> str:
    for child in element.iter():
        if child.tag.rsplit("}", 1)[-1] == name:
            return child.text or ""
    return ""


def prepare_corpus(
    train_path: Path, heldout_path: Path, holdout_percent: int = 20
) -> tuple[int, int]:
    if train_path.resolve() == heldout_path.resolve():
        raise ValueError("Training and held-out outputs must be different files.")
    if not 1 <= holdout_percent <= 50:
        raise ValueError("Holdout percentage must be between 1 and 50.")

    train_path.parent.mkdir(parents=True, exist_ok=True)
    heldout_path.parent.mkdir(parents=True, exist_ok=True)
    train_sentences = heldout_sentences = 0

    request = urllib.request.Request(
        WIKIPEDIA_DUMP_URL,
        headers={"User-Agent": "AmharicSpellChecker/0.1 (educational corpus preparation)"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        with bz2.BZ2File(response) as dump:
            with train_path.open(
                "w", encoding="utf-8", newline="\n"
            ) as train_corpus:
                with heldout_path.open(
                    "w", encoding="utf-8", newline="\n"
                ) as heldout_corpus:
                    for _, page in ET.iterparse(dump, events=("end",)):
                        if page.tag.rsplit("}", 1)[-1] != "page":
                            continue
                        if element_text(page, "ns") == "0":
                            page_id = element_text(page, "id")
                            revision_text = element_text(page, "text")
                            sentences = clean_wikitext(revision_text)
                            if sentences:
                                heldout_bucket = int.from_bytes(
                                    hashlib.sha256(
                                        page_id.encode("utf-8")
                                    ).digest()[:4],
                                    "big",
                                ) % 100
                                if heldout_bucket < holdout_percent:
                                    heldout_corpus.write(
                                        "\n".join(sentences) + "\n"
                                    )
                                    heldout_sentences += len(sentences)
                                else:
                                    train_corpus.write("\n".join(sentences) + "\n")
                                    train_sentences += len(sentences)
                        page.clear()

    return train_sentences, heldout_sentences


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and split Amharic Wikipedia article text."
    )
    parser.add_argument(
        "train_file",
        type=Path,
        nargs="?",
        default=Path("data") / "amharic_wikipedia_train.txt",
        help="training corpus path (default: data/amharic_wikipedia_train.txt)",
    )
    parser.add_argument(
        "--heldout-file",
        type=Path,
        default=Path("data") / "amharic_wikipedia_heldout.txt",
        help="held-out corpus path (default: data/amharic_wikipedia_heldout.txt)",
    )
    parser.add_argument(
        "--holdout-percent",
        type=int,
        default=20,
        help="percentage of article pages assigned to holdout (default: 20)",
    )
    args = parser.parse_args()

    try:
        train_count, heldout_count = prepare_corpus(
            args.train_file, args.heldout_file, args.holdout_percent
        )
    except (OSError, UnicodeError, ET.ParseError, ValueError) as error:
        parser.error(str(error))

    if train_count == 0 or heldout_count == 0:
        parser.error("The dump did not produce both training and held-out sentences.")
    print(f"Training: {train_count} sentences -> {args.train_file}")
    print(f"Held out: {heldout_count} sentences -> {args.heldout_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
