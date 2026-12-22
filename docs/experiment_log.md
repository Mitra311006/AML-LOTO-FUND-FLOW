# Experiment log

Record EVERY experiment, including failures. Copy the template below for each new entry.

## Template
- **ID:** E001
- **Date:**
- **Who ran it:**
- **Git commit:**
- **Goal:**
- **Config / seed:**
- **Command:**
- **Result (numbers):**
- **Interpretation (honest):**
- **Problems / next step:**

## E001 - Link laundering transactions to typologies (Phase 1)
- **Date:** 2026-12-20
- **Command:** python scripts/02_build_master_table.py (HI-Small)
- **Result:** 5,078,345 transactions; 5,177 laundering (0.102%); 370 schemes; 3,209 pattern rows, all matched.
  Unlabelled laundering = 1,968 transactions = 38.0% (confirms proposal's "about 38%" at transaction level).
- **Interpretation:** every typology has 74-401 laundering transactions in a 60/20/20 time-split test period, so LOTO is feasible.
- **Open:** "leading model finds almost none of the unlabelled laundering" is still unverified.
