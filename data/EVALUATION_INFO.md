# Held-Out Evaluation Set Notes

- **File:** `evaluation_samples.jsonl`
- **Size:** 200 sentence pairs from held-out Amharic Wikipedia pages, each with a controlled error and its original sentence as the answer.
- **Split:** The model uses an 80% article-page training partition. Evaluation comes from the remaining 20%, assigned by stable SHA-256 hash of page ID. The generator and evaluator also reject exact sentence overlap with training text.
- **Construction:** 40 ambiguous single-edit errors with multiple nearest dictionary candidates; 20 each for ሀ/ሐ/ኀ, ሰ/ሠ, and አ/ዐ confusions; 40 two-character errors; 30 errors whose correct word is absent from the word list; and 30 errors that become another valid dictionary word.
- **Vocabulary:** The test-set generator and evaluator use `amharic_vocabulary.txt`, derived only from the training partition with a minimum token frequency of two.
- **Metrics:** Detection is token-level. The designated corrupted token is positive; all other source tokens are treated as correct, including valid OOV tokens, which count as false positives when flagged. The word-list baseline detects OOV words; the combined system can also flag in-vocabulary words when a trigram candidate exceeds the original word's context score by the configured margin (2.0 by default). Correction uses top-1 and top-3 accuracy against the original token.
- **Results at margin 2.0:** Baseline detection accuracy/precision/recall/F1 is 88.2%/33.2%/72.0%/45.4%, with correction top-1/top-3 of 26.5%/37.0%. The trigram system scores 79.1%/23.5%/91.0%/37.3% for detection and 47.5%/66.5% for correction. The current context threshold increases recall and correction accuracy, but also produces more false positives and lower detection F1 than the baseline.
- **Per-error-type results:** Each cell gives detection precision/recall/F1 followed by correction top-1/top-3, in percent.

| Error type | Baseline: detect; correction | Trigram: detect; correction |
|---|---|---|
| አ/ዐ confusion | 40.5/75.0/52.6; 75.0/75.0 | 29.0/90.0/43.9; 90.0/90.0 |
| ሀ/ሐ/ኀ confusion | 20.5/45.0/28.1; 40.0/40.0 | 16.8/85.0/28.1; 80.0/80.0 |
| ሰ/ሠ confusion | 30.3/50.0/37.7; 50.0/50.0 | 23.8/75.0/36.1; 75.0/75.0 |
| In-vocabulary collision | 0.0/0.0/0.0; 0.0/0.0 | 25.3/73.3/37.6; 33.3/53.3 |
| Out-of-vocabulary | 48.4/100.0/65.2; 0.0/0.0 | 26.3/100.0/41.7; 0.0/0.0 |
| Ambiguous single edit | 42.6/100.0/59.7; 12.5/30.0 | 28.0/100.0/43.7; 40.0/82.5 |
| Two-character error | 29.6/100.0/45.7; 37.5/72.5 | 19.5/100.0/32.7; 50.0/87.5 |
- **Limitations:** These are controlled synthetic corruptions of held-out, lightly cleaned Wikipedia sentence fragments, not human-authored typos. Some source fragments may contain extraction noise. Results are domain-specific and should not be read as general Amharic performance.
- **Answer key:** `correct_sentence`, `correct`, and `token_index` identify the source sentence and intended correction. `valid_candidates` lists in-dictionary candidates within the checker’s edit-distance threshold.
