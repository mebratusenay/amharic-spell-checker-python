# Model Card: Amharic Spell Checker

**Status:** Educational prototype  
**Last updated:** 2026-12-18  
**Artifacts:** `data/amharic_vocabulary.txt` and
`models/amharic_trigram.json.gz`

## Summary

This project is a dictionary-based Amharic spelling checker with edit-distance
candidate generation and an optional count-based trigram language model. It
supports a CLI and a localhost Flask interface. Its purpose is to identify
possible spelling issues and show candidate corrections; it does not
automatically edit a user's text.

## Intended use

Appropriate uses include:

- Educational demonstrations and experiments in Amharic spell checking.
- Local, user-reviewed suggestions for ordinary, non-consequential writing.
- Reproducing the included held-out evaluation.

It is not validated for legal, medical, financial, educational grading,
employment, identity, authorship, or other consequential decisions. It is not a
grammar checker, translator, fact checker, or measure of a writer's
competence. Do not use it to automatically reject or penalize text.

## System and method

- **Vocabulary:** NFC-normalized word forms from the Wikipedia training
  partition, retaining forms with frequency at least two. The current list has
  82,322 entries.
- **Candidates:** Edit-distance candidates are drawn from the vocabulary. The
  distance limit is one for words up to four characters and two for longer
  words. Homophone-letter substitutions within ሀ/ሐ/ኀ, ሰ/ሠ, and አ/ዐ are
  considered and prioritized within an edit-distance tier; those letters are
  never merged.
- **Language model:** A count-based, interpolated unigram/bigram/trigram model,
  trained on the training partition. Its additive smoothing parameter is
  0.1; the interpolation weights are 0.2, 0.3, and 0.5. Nearby corrections
  are ranked using left and right context.
- **Detection:** Out-of-vocabulary words are flagged by dictionary lookup.
  With the language model enabled, an in-vocabulary word is also flagged when
  the best nearby candidate's context score exceeds the original word's score
  by the default margin of 2.0. This is a heuristic score margin, not a
  calibrated probability.
- **User interaction:** The interface presents suggestions only. Users decide
  whether to make changes.

## Training and evaluation data

The model and vocabulary are built from Amharic Wikipedia article text. The
current prepared corpus has 155,639 training lines and 36,648 held-out lines.
Pages are deterministically split 80/20 by a SHA-256 hash of page ID. The
trigram model and vocabulary use only training pages. The 200-example
evaluation set uses held-out sentences with one controlled synthetic error
each; exact sentence overlap with training text is checked. Full collection
details are in the [dataset datasheet](data/DATASET_INFO.md).

## Evaluation

`evaluate.py` compares a word-list-only baseline with the word list plus
trigram model, using the same 200 examples and the default real-word margin of
2.0. Detection is token-level; the altered token is positive and all other
tokens in each sentence are treated as correct. Valid out-of-vocabulary
tokens can therefore count as false positives. Correction top-1/top-3 measure
whether the answer appears at rank one or among the first three suggestions.

### Overall results

| System | Detection accuracy | Precision | Recall | F1 | Correction top-1 | Correction top-3 |
|---|---:|---:|---:|---:|---:|---:|
| Word-list baseline | 88.2% | 33.2% | 72.0% | 45.4% | 26.5% | 37.0% |
| Word list + trigram | 79.1% | 23.5% | 91.0% | 37.3% | 47.5% | 66.5% |

### Results by error type

Detection entries are precision/recall/F1; correction entries are top-1/top-3.
All values are percentages.

| Error type | Baseline: detection; correction | Word list + trigram: detection; correction |
|---|---|---|
| አ/ዐ confusion (n=20) | 40.5/75.0/52.6; 75.0/75.0 | 29.0/90.0/43.9; 90.0/90.0 |
| ሀ/ሐ/ኀ confusion (n=20) | 20.5/45.0/28.1; 40.0/40.0 | 16.8/85.0/28.1; 80.0/80.0 |
| ሰ/ሠ confusion (n=20) | 30.3/50.0/37.7; 50.0/50.0 | 23.8/75.0/36.1; 75.0/75.0 |
| In-vocabulary collision (n=30) | 0.0/0.0/0.0; 0.0/0.0 | 25.3/73.3/37.6; 33.3/53.3 |
| Out-of-vocabulary (n=30) | 48.4/100.0/65.2; 0.0/0.0 | 26.3/100.0/41.7; 0.0/0.0 |
| Ambiguous single edit (n=40) | 42.6/100.0/59.7; 12.5/30.0 | 28.0/100.0/43.7; 40.0/82.5 |
| Two-character error (n=40) | 29.6/100.0/45.7; 37.5/72.5 | 19.5/100.0/32.7; 50.0/87.5 |

The trigram system improves recall and correction accuracy on this test but
increases false positives: overall detection precision drops from 33.2% to
23.5%, and F1 drops from 45.4% to 37.3%. For the out-of-vocabulary category,
top-1 and top-3 correction are both 0.0% because the intended answer is absent
from the candidate vocabulary by design. These measurements are from
controlled synthetic errors, not a human-authored or representative benchmark.

## Limitations and risks

- **Low precision:** Many flagged tokens are not the deliberate error, notably
  when legitimate words are absent from this Wikipedia-derived vocabulary.
- **Weak OOV correction:** The checker cannot suggest an intended correction
  that is not in its vocabulary; the evaluation's OOV correction accuracy is
  0.0% at top-1 and top-3.
- **Coverage and fairness:** Formal encyclopedic text does not represent all
  dialects, registers, names, loanwords, or emerging vocabulary. A valid
  dialectal or nonstandard form may be underlined. Similar-sounding spellings
  are not interchangeable, but the model has not been validated across
  communities or dialects.
- **Evaluation limits:** The sample is small, synthetic, and drawn from
  lightly cleaned Wikipedia sentence fragments. No human evaluation or
  independent real-world typo benchmark is included.
- **Context errors:** A trigram model may prefer a locally common but
  semantically incorrect candidate. It does not understand meaning or facts.
- **Privacy:** The local app has no user-text storage or external service
  integration. A remotely hosted deployment would receive submitted text and
  would need its own privacy and security controls.

## Ethical and operational guidance

Treat every underline and suggestion as uncertain. Keep a person in control:
suggest only, never auto-correct; allow users to ignore suggestions; and do not
use checker output as evidence of a person's ability, dialect, identity, or
trustworthiness. See [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md) for privacy,
fairness, and oversight guidance.

## Licensing

The corpus is derived from Amharic Wikipedia, generally licensed under CC
BY-SA 4.0 subject to source-specific notices and exceptions. Review attribution
and share-alike obligations before redistributing the corpus or derived
artifacts. See the [dataset datasheet](data/DATASET_INFO.md).
