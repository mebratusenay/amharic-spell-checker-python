# Responsible AI Guidance

## Scope and status

The Amharic spell checker is an educational prototype. It produces uncertain
spelling flags and candidate suggestions from a Wikipedia-derived vocabulary
and trigram model. It does not understand a writer's meaning, dialect, or
intent. This guidance is operational advice, not legal advice or a finding of
compliance with any law.

## Who could be harmed

- Writers whose correct names, dialect forms, loanwords, rare words, or
  informal spellings are absent from the vocabulary may be incorrectly marked.
- Students, employees, applicants, or public-service users could be unfairly
  judged if an institution treats spell-check output as a measure of literacy
  or uses it to reject, grade, or penalize writing.
- Speakers of underrepresented varieties may face repeated false positives
  because the training source is formal, encyclopedic Wikipedia.
- Users may accept a plausible-looking but contextually or semantically wrong
  suggestion, changing a name or the meaning of a sentence.
- People mentioned in submitted text could be affected if that text contains
  personal or sensitive information and is handled carelessly by a deployment
  operator.

## Privacy and Proclamation No. 1321/2024

The project is designed for local use. The Flask app binds to
`127.0.0.1:5000`; submitted text is processed by that local server. The
prototype has no database, analytics, external API call, or intentional
request-body logging. This does not guarantee privacy on a shared or managed
computer.

If the app is hosted or incorporated into another service, text leaves the
user's device and is received by the operator. Before deployment, conduct a
privacy and security review under applicable requirements, including Ethiopia's
Personal Data Protection Proclamation No. 1321/2024. Determine and document the
purpose and lawful basis for processing, give appropriate notice, collect and
retain only what is needed, secure access and transmission, set a retention
and deletion policy, and assess applicable data-subject rights and any
cross-border processing. Do not log pasted text or use it for model training
without an appropriate legal basis and clear user-facing notice. Seek qualified
Ethiopian legal advice for deployment-specific obligations; this document is
not a compliance assessment.

Users should avoid pasting personal, confidential, or sensitive text into any
hosted instance unless they understand who operates it and how the text is
handled.

## Fairness, dialects, and spelling variation

The vocabulary and trigram model come from formal Amharic Wikipedia content.
Coverage and error rates may differ for conversational writing, regional
dialects, code-switching, names, loanwords, and newer terms. Those differences
have not been measured. Absence from the vocabulary is not proof that a word is
wrong.

The checker preserves distinctions among ሀ/ሐ/ኀ, ሰ/ሠ, and አ/ዐ rather than
collapsing them. Candidate ranking may prioritize a homophone-letter
substitution, but it does not establish that the spelling is incorrect. Do
not treat such suggestions as a judgment of a writer's dialect or identity.
Collect representative, consented evaluation data before making claims about
fairness across groups or varieties.

## Human oversight and acceptable use

- The interface displays suggestions only and never auto-corrects. Keep this
  behavior in downstream integrations.
- A person should decide whether a suggestion fits the intended meaning and
  context; verify proper names and specialized vocabulary carefully.
- Do not use flags or correction scores to grade, rank, discipline, screen, or
  make other consequential decisions about people.
- Do not describe the tool as a comprehensive proofreader, grammar checker, or
  authority on standard Amharic.
- Make it easy for users to ignore a suggestion. Any feedback collection must
  be optional, privacy-reviewed, and clearly disclosed.

## Monitoring and improvement

Evaluate with human-reviewed examples from multiple registers and dialects,
including proper names and OOV words. Report precision and false-positive
rates, not only recall or correction accuracy. Keep train, development, and
test material separated; do not tune thresholds against the reported test
set. Review every proposed vocabulary or model update for data provenance,
license obligations, privacy, and performance regressions.

The current evaluation illustrates why oversight matters: at the default
margin, the trigram system has 23.5% detection precision and 37.3% F1, below
the word-list baseline's 33.2% precision and 45.4% F1. Its correction accuracy
improves, but out-of-vocabulary correction remains 0.0% top-1/top-3. See
[MODEL_CARD.md](MODEL_CARD.md) for full results.
