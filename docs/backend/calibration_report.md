# Assessment calibration report

Generated 2026-12-07 by `tools/calibrate_assessment.py`. Every number below is
reproducible from the files it names.

## Status

| Stage | Status | Basis |
|---|---|---|
| Editorial CEFR alignment | done | 67 items, reviewed, `level_test.json` |
| Expert-reviewed reference labels | partial | C1/C2 suite labels are editorial, not external examiner ratings |
| Empirical item performance | pilot only | synthetic pilot, 20 simulated learners |
| Statistical calibration | pending | no real sittings; kappa not computed |
| Ongoing monitoring | not started | needs production volume |

**No claim of statistical calibration, CEFR certification or validated
reliability is made here.** The pilot data is synthetic and is labelled as
such in every table.

## Data

- Pilot: `docs/backend/calibration_pilot.json`, synthetic=True, seed 20261206, checksum `4e5e92bc6341e9af`
- Pilot sample: 20 learners, 60 items, 1200 responses, stratified {'A1': 4, 'A2': 4, 'B1': 4, 'B2': 4, 'C1': 4}
- Live database: 0 stored evaluations (no database at /tmp/visual-var-8770/app.sqlite3)

Stratification is by reference level; no learner contributes to more than one
row, so no learner's responses appear in both a calibration and a validation
split. With 20 learners a held-out split would leave 10 for validation, which
is too few to compare systems: **no held-out comparison is reported.**

## Level agreement (pilot)

Engine cutoffs applied to each simulated learner's share of correct answers:
7/20 exact, 16/20 within one band.

| Reference | A1 | A2 | B1 | B2 | C1 | C2 |
|---|---|---|---|---|---|---|
| A1 | 1 | 0 | 0 | 0 | 0 | 0 |
| A2 | 3 | 1 | 0 | 0 | 0 | 0 |
| B1 | 0 | 1 | 3 | 0 | 0 | 0 |
| B2 | 0 | 1 | 2 | 1 | 0 | 0 |
| C1 | 0 | 0 | 0 | 3 | 1 | 0 |
| C2 | 0 | 0 | 0 | 0 | 0 | 0 |

Not computed: 20 paired ratings cannot support a quadratic weighted kappa (needs >= 40).

## Item difficulty by band (pilot)

| Band | items | mean p | range |
|---|---|---|---|
| A1 | 12 | 0.83 | 0.75–0.95 |
| A2 | 12 | 0.70 | 0.60–0.80 |
| B1 | 12 | 0.49 | 0.40–0.60 |
| B2 | 12 | 0.29 | 0.20–0.45 |
| C1 | 12 | 0.15 | 0.05–0.20 |

A monotone fall in p across bands is what a working band scheme should
produce; the pilot is built that way, so this table checks the pipeline, not
the bank.

## Flagged items (pilot)

| Item | Band | Skill | Recommendation | Why |
|---|---|---|---|---|
| g-a1-3 | A1 | grammar | retest | too easy in this sample (p=0.95) |
| g-c1-2 | C1 | grammar | retest | too hard in this sample (p=0.05) |
| v-c1-1 | C1 | vocabulary | retest | too hard in this sample (p=0.1) |
| i-c1-1 | C1 | interaction | retest | too hard in this sample (p=0.1) |

4 of 60 items were flagged. These are recommendations from synthetic data; nothing is deleted or edited on their strength.

## Calibration decisions and audit trail

| Date | Decision | Evidence |
|---|---|---|
| 2026-12-07 | No bank change | pilot only; flags are advisory |

Every future decision must name the dataset, the sample size and the
statistic it rests on, and is appended here rather than edited in place.

## What would make this real

1. At least 40 paired ratings for a weighted kappa, and 200+ sittings per
   band before any item statistic is treated as stable.
2. Independent examiner ratings on a subsample, so reference labels stop
   being editorial.
3. A held-out split large enough to compare the current and a revised
   system; with fewer than 40 learners per arm the comparison is noise.
4. Rasch or 2PL only after the sample can separate item difficulty from
   learner ability; the pilot cannot, so CTT is all that is reported.

## Limits of this report

- The pilot is synthetic: it describes a simulator, not Fluentify's items.
- Live evidence is counted, not calibrated: the stored evaluations are few
  and come from one device.
- Reading, listening, interaction and mediation items carry one mark each in
  the paper; item-level statistics on 20 simulated learners say nothing about
  their behaviour with real learners.
