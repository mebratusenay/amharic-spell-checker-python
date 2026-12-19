# Amharic Spell Checker

A prototype Amharic spelling checker with a Python command-line interface and
a local Flask web interface. It combines a frequency-filtered vocabulary,
edit-distance correction candidates, homophone-letter candidate ranking, and
an optional trigram language model. It suggests corrections; it does not
automatically change text.

## Requirements and installation

Use Python 3.10 or later. The command-line checker and model tools use the
standard library; Flask is required for the web interface.

```powershell
python -m pip install -r requirements.txt
```

The bundled vocabulary, model, and corpus files are used by default. To rebuild
them from a fresh Wikipedia dump, see [Rebuilding the data and model](#rebuilding-the-data-and-model).

## Command-line usage

Check a UTF-8 text file using the bundled vocabulary:

```powershell
python spellcheck.py sample.txt
```

Use the trigram model for context-aware ranking and in-vocabulary error
detection:

```powershell
python spellcheck.py sample.txt --model models/amharic_trigram.json.gz
```

The checker reports likely misspellings and up to three suggestions. Its
default edit-distance limit is one for words of four characters or fewer and
two for longer words. The model flags an in-vocabulary word when a nearby
candidate's context score exceeds its score by at least 2.0; change the
threshold with `--real-word-margin`. This threshold is heuristic, not
calibrated. Ethiopic homophone groups (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ) are kept distinct.

To use the small starter list instead of the generated vocabulary:

```powershell
python spellcheck.py sample.txt --word-list amharic_words.txt
```

## Web interface

Start the local Flask development server:

```powershell
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000), paste Amharic text, and
select **Check spelling**. Likely errors are underlined; select an underlined
word to view suggestions. The interface displays suggestions only and never
auto-corrects. The default server binds to localhost; if deployed remotely,
the text is sent to that server.

## Rebuilding the data and model

These commands download the current Amharic Wikipedia dump, create the
page-disjoint 80/20 train/holdout split, build a vocabulary using only the
training data, and train the trigram model:

```powershell
python prepare_corpus.py
python build_vocabulary.py --minimum-frequency 2
python train_model.py data/amharic_wikipedia_train.txt models/amharic_trigram.json.gz
```

The dump, prepared corpus, vocabulary, and model can change over time. The
prepared corpus currently contains 155,639 training lines and 36,648 holdout
lines. The vocabulary contains 82,322 words retained at frequency at least
two. See the [dataset datasheet](data/DATASET_INFO.md) for collection,
preprocessing, licensing, and limitations.

## Evaluation

Regenerate the 200-example synthetic held-out set and compare the word-list
baseline with the combined system:

```powershell
python generate_evaluation_set.py
python evaluate.py
```

The evaluation reports detection precision, recall, F1, and accuracy, plus
correction top-1 and top-3 accuracy, overall and by error type. The current
results are documented in the [model card](MODEL_CARD.md) and
[evaluation notes](data/EVALUATION_INFO.md). Run the tests with:

```powershell
python -m unittest
```

## Data and license

The training source is the [Amharic Wikipedia dump](https://dumps.wikimedia.org/amwiki/latest/).
Wikipedia text is generally available under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), subject to
source-specific notices and exceptions. Follow applicable attribution and
share-alike requirements before redistributing source text or derived
artifacts. See the [full datasheet](data/DATASET_INFO.md).

## Responsible use

This is a research/educational prototype, not a general-purpose proofreader or
a validated product for consequential decisions. Its evaluation shows low
detection precision and very weak correction for words outside the vocabulary.
Review every suggestion, do not use its output to penalize writers, and do not
use the checker for high-stakes decisions. See [Responsible AI guidance](RESPONSIBLE_AI.md)
and the [model card](MODEL_CARD.md).
