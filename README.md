# AML-LOTO-FUND-FLOW

**Detecting Money Laundering Beyond Labelled Typologies – LOTO Evaluation and Fund-Flow Recovery Under Alert Budgets**

Minor project (B.Tech CSE). Authors: Mitra Saravanan, Nandha Kishore.

## Motivation
Graph-based detectors perform well on the IBM AML benchmark, but they are trained and tested
on the same laundering types. We study (1) how detectors behave on laundering types they have
not seen, and (2) whether following the money from confident alerts recovers missed laundering
within a fixed number of investigator alerts.

## Research questions
- **RQ1:** How much does detection drop when one typology is hidden from training (LOTO)?
- **RQ2:** Does fund-flow propagation recover laundering that the base model misses?
- **RQ3:** Under a fixed alert budget K, does propagation recover more schemes per 100 alerts?

## Method (summary)
Data split by time -> features (raw fields, account history, pattern features, relay behaviour)
-> Stage 1: LightGBM risk score -> Stage 2: follow the money (propagate suspicion from confident
alerts to later transfers) -> alert list (top K) -> evaluation (LOTO, Recall@K, schemes found per
100 alerts). Full details: `docs/methodology.md`. Design decisions: `docs/decisions.md`.

## Data
IBM synthetic AML dataset (Altman et al., arXiv:2306.16424). **Data is not stored in this repository.**
Download it from the dataset's Kaggle page and place the files in `data/raw/`.
**Limitation:** the data is synthetic; results do not establish real-world banking effectiveness.

## Setup
    python -m venv venv
    venv\Scripts\activate           # Windows   (Mac/Linux: source venv/bin/activate)
    pip install -r requirements.txt
    python scripts/00_check_environment.py

## Project structure
    configs/    experiment settings          src/        reusable source code
    data/       local data (git-ignored)     scripts/    runnable phase scripts
    docs/       methodology, log, refs       results/    tables and figures
    tests/      unit and leakage tests       notebooks/  exploration

## Status
- [x] Phase 0: repository and environment
- [ ] Phase 1: dataset analysis
- [ ] Phase 2: temporal split and leakage tests
- [ ] Phase 3: features
- [ ] Phase 4: LightGBM baseline
- [ ] Phase 5: LOTO experiments
- [ ] Phase 6: fund-flow propagation
- [ ] Phase 7: budgeted ranking and metrics
- [ ] Phase 8: ablations, literature review, final report

## Reproducibility
Fixed random seeds are recorded in `configs/` and in `docs/experiment_log.md`.

## Results
To be added after experiments are completed and verified. Failed experiments are reported too.
