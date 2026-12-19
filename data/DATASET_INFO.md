# Datasheet: Amharic Wikipedia Corpus and Evaluation Set

## Summary

This project uses a cleaned Amharic Wikipedia article dump to train a word
frequency vocabulary and a count-based trigram language model. A separate
page-level holdout supplies source sentences for a small, synthetically
corrupted evaluation set. This is an educational prototype corpus, not a
representative sample of all Amharic writing.

## Motivation and intended use

The corpus was assembled to prototype Amharic spelling detection and
suggestions. It is intended for educational and research use, and for
reproducible experiments with this project. It is not a general-purpose
Amharic reference corpus, gold-standard lexicon, or source for high-stakes
decisions.

## Source, collection, and license

- **Source:** Amharic Wikipedia article dump:
  [Wikimedia dumps](https://dumps.wikimedia.org/amwiki/latest/).
- **Archive:** `amwiki-latest-pages-articles.xml.bz2`.
- **Snapshot recorded by the preparation notes:** archive last modified
  2026-12-01; fetched 2026-12-18.
- **Collection:** `prepare_corpus.py` downloads the dump over HTTPS, parses the
  XML incrementally, and extracts namespace-0 article revision text. The raw
  dump is not retained in this workspace; the prepared train and holdout files
  are.
- **License:** Wikipedia text is generally available under
  [Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/),
  subject to source-specific notices and exceptions. Anyone redistributing the
  source, prepared text, or artifacts derived from it should provide
  appropriate attribution, preserve applicable notices, follow share-alike
  requirements where they apply, and verify the terms for the actual dump and
  articles used. See also the
  [Wikimedia Terms of Use](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use).

## Composition and scale

- **Prepared corpus files:** `amharic_wikipedia_train.txt` and
  `amharic_wikipedia_heldout.txt`.
- **Current split:** 155,639 training lines and 36,648 held-out lines.
- **Training vocabulary build:** 1,527,579 tokens and 190,412 unique normalized
  word forms were counted in the training partition; 82,322 forms were retained
  at frequency at least two in `amharic_vocabulary.txt`.
- **Content:** cleaned article text, represented as lines of Amharic word
  tokens. Sentence punctuation and most non-Amharic text are not retained in
  the prepared corpus.
- **Personal data:** no user-submitted text is part of this corpus. Wikipedia
  articles may contain names, biographical details, or other information about
  identifiable people; public availability does not remove privacy or
  sensitivity considerations.

## Collection and preprocessing

`prepare_corpus.py` performs the following steps:

1. Downloads the current Amharic Wikipedia pages-articles XML dump.
2. Selects namespace-0 pages and extracts their revision text and page ID.
3. Removes comments, references, simple nested templates, HTML tags, and
   common formatting markup. It keeps link display text where possible and
   removes file, image, and category links; external links keep their label
   when one exists. HTML entities are unescaped.
4. Splits text on selected Ethiopic and common sentence punctuation. A segment
   is retained only if it contains at least two matches of the project's
   Ethiopic word pattern; retained segments are written as space-separated
   tokens.
5. Assigns whole pages deterministically to an 80% training split or 20%
   holdout using the page ID's SHA-256 hash. The holdout is not used to train
   the model or construct the vocabulary.

The cleanup is deliberately lightweight: it is not a full MediaWiki parser,
syntactic sentence segmenter, or proofreader. Some markup artifacts, fragments,
or tokenization errors can remain.

## Derived vocabulary, model, and evaluation data

- `build_vocabulary.py` counts NFC-normalized tokens in the training corpus and
  retains forms occurring at least twice.
- `train_model.py` trains the n-gram model only on the training corpus.
- `generate_evaluation_set.py` selects 200 sentences from the page-level
  holdout and introduces one controlled token error per sentence. The
  categories are 40 ambiguous one-edit errors; 20 each for ሀ/ሐ/ኀ, ሰ/ሠ, and
  አ/ዐ confusions; 40 two-character errors; 30 corrections whose right answer
  is absent from the vocabulary; and 30 errors that collide with another
  in-vocabulary word.
- The generator records the original sentence, altered sentence, token index,
  correction, and candidate metadata. The evaluator checks the example's
  source line and rejects exact sentence overlap with training text.

These are synthetic corruptions of naturally occurring holdout sentences, not
human-authored mistakes or independently collected user writing.

## Known biases and limitations

- Wikipedia is formal, edited, and encyclopedic. It underrepresents everyday
  conversation, informal writing, regional varieties, and some subject areas.
- Article coverage reflects Wikipedia editor, sourcing, topic, and publication
  biases; their effects on this vocabulary and model have not been measured.
- The word list reflects frequency in this corpus, not normative correctness.
  Proper names, loanwords, newer terms, dialect forms, and rare but valid words
  may be absent.
- Lightweight cleaning and tokenization can preserve extraction noise or
  remove useful punctuation and context.
- Page-level separation and exact sentence-overlap checks reduce leakage, but
  do not make this 200-example synthetic evaluation representative of real
  spelling errors.

## Maintenance

To reproduce the prepared corpus, vocabulary, and evaluation set, run the
commands in the project README. Re-downloading `latest` may produce a different
snapshot and different results; retain the dump date, preparation parameters,
and generated artifacts for reproducibility.
