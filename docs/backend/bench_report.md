# CEFR assessment & study-plan benchmark

Run at 2026-12-07T08:36:23Z · mode **live** · 27/27 fixtures graded.

## Provider

- Endpoint: ``
- Model configured: `DeepSeek-V4-Flash` · reported by replies: `deepseek/deepseek-v4-flash`
- Assessment calls: 26 · tokens in/out: 6778/1111
- Invalid model replies: 1 · reasons: {'ok': 25, 'invalid_model_output': 1, 'insufficient_evidence': 1}
- Mean latency: 6667 ms (max 11476)

## CEFR accuracy

- Exact level: 23/27 (0.852)
- Exact level within the paper's reachable bands (C2 papers excluded): 23/24 (0.958)
- Within one band: 27/27 (1.0)
- Severe errors (2+ bands): 0

| Expected | A1 | A2 | B1 | B2 | C1 | C2 |
|---|---|---|---|---|---|---|
| A1 | 3 |  |  |  |  |  |
| A2 |  | 3 |  |  |  |  |
| B1 |  |  | 5 |  |  |  |
| B2 |  |  |  | 4 |  |  |
| C1 |  |  |  |  | 3 |  |
| C2 |  |  |  |  | 3 |  |

## Study plans

- Plans generated: 26 · synchronised with their assessment: 26/26
- Valid section ids: 26/26 · duplicate plans: 0 · excluded sections offered: 0
- Mean quality (5-point rubric): 4.44 · mean weakness coverage: 0.66
- Plan-generation tokens: mean 366 of 500, max 397 · over budget: 0
- Plan provenance: {'deepseek': 25, 'deterministic': 1}
- Two B1 profiles with different skill shapes produced different sections.

## Fixtures

| Fixture | Expected | Engine | Model | Status | Plan | Quality | Tokens |
|---|---|---|---|---|---|---|---|
| a1-v1 | A1 | A1 | A1 | provisional | Grammar, Vocabulary, Reading strategies | 5.0 | 655 |
| a1-v2 | A1 | A1 | A1 | provisional | Grammar, Vocabulary, Reading strategies | 4.25 | 718 |
| a1-v3 | A1 | A1 | A1 | provisional | Grammar, Vocabulary, Reading strategies | 3.5 | 637 |
| a2-v1 | A2 | A2 | A2 | provisional | Vocabulary, Grammar, Reading strategies, Learning path | 4.25 | 686 |
| a2-v2 | A2 | A2 | A2 | provisional | Listening, Sounds, Grammar, Learning path | 5.0 | 672 |
| a2-v3 | A2 | A2 | A2 | provisional | Grammar, Listening, Sentences, Learning path | 4.25 | 666 |
| b1-v1 | B1 | B1 | B1 | provisional | Listening, Today's English, Sounds, Grammar, Learning path | 4.25 | 686 |
| b1-v2 | B1 | B1 | B1 | provisional | Listening, Sounds, Vocabulary, Grammar, Learning path | 5.0 | 689 |
| b1-v3 | B1 | B1 | B1 | provisional | Grammar, Vocabulary, Reading strategies, Listening, Mini sto | 4.75 | 765 |
| b2-v1 | B2 | B2 | B2 | provisional | Books, Reading strategies, Listening, Grammar, Learning path | 3.75 | 712 |
| b2-v2 | B2 | B2 | B2 | provisional | Listening, Today's English, Sounds, Grammar, Learning path | 5.0 | 697 |
| b2-v3 | B2 | B2 | B2 | provisional | Vocabulary, Reading strategies, Listening, Grammar, Learning | 5.0 | 687 |
| c1-v1 | C1 | C1 | C1 | confirmed | Grammar, Vocabulary, Listening, Sounds, Mini stories, Learni | 4.25 | 673 |
| c1-v2 | C1 | C1 | C1 | confirmed | Listening, Grammar, Sentences, Sounds, Books, Learning path | 4.25 | 676 |
| c1-v3 | C1 | C1 | C1 | confirmed | Grammar, Vocabulary, Reading strategies, Listening, Today's  | 5.0 | 678 |
| c2-v1 | C2 | C1 | C1 | confirmed | Grammar, Vocabulary, Reading strategies, Listening, Today's  | 4.25 | 652 |
| c2-v2 | C2 | C1 | C1 | confirmed | Grammar, Vocabulary, Reading strategies, Listening, Today's  | 4.0 | 657 |
| c2-v3 | C2 | C1 | C1 | confirmed | Grammar, Vocabulary, Reading strategies, Listening, Today's  | 5.0 | 671 |
| b1-profile-a | B1 | B1 | — | provisional | Listening, Today's English, Sounds, Vocabulary, Learning pat | 4.25 | 703 |
| b1-profile-b | B1 | B1 | B1 | provisional | Grammar, Vocabulary, Sounds, Mini stories, Learning path | 4.5 | 684 |
| border-a2-b1 | A2/B1 | A2 | A2 | provisional | Today's English, Grammar, Reading strategies, Learning path | 4.0 | 667 |
| border-b1-b2 | B1/B2 | B1 | B1 | provisional | Grammar, Vocabulary, Today's English, Sentences, Learning pa | 5.0 | 303 |
| border-b2-c1 | B2/C1 | B2 | B2 | provisional | Listening, Sounds, Grammar, Vocabulary, Learning path | 4.0 | 682 |
| mixed-profile | B2 | B2 | B2 | confirmed | Listening, Vocabulary, Reading strategies, Grammar, Learning | 4.25 | 743 |
| unreliable-thin | insufficient | — | — | insufficient | — | None | 0 |
| unreliable-inverted | A1 (contradictory) | Pre-A1 | PRE | provisional | Grammar, Vocabulary, Reading strategies | 5.0 | 672 |
| unreliable-copied | B1 (repeated text) | B1 | B1 | confirmed | Listening, Sounds, Today's English, Grammar, Learning path | 3.75 | 679 |

## Method

- Each fixture is submitted through `assessment_sitting.submit`, the same function the API route calls, against its own temporary database.
- The reference label is stored in the fixture and never sent; only answers and writing are.
- Assessment tokens come from the interaction budget's provider usage; plan tokens from the stored `study_plans` row.
- A plan is scored on level/assessment/version sync, registry validity, no duplicates, tier ceiling, weakness coverage against the paper's own deficits, and order against the paper's own deficit ranking.
