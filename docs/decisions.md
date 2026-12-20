# Design decisions

Status key: ACCEPTED = agreed by the team; OPEN = to be decided before the phase that needs it.

| ID | Decision | Why | Status |
|----|----------|-----|--------|
| D1 | Start with the IBM AML **HI-Small** variant. Larger variants only as an extension. | Small enough to run on a laptop; lets us finish the full pipeline first. | ACCEPTED (2026-12-02) |
| D2 | **LOTO rule:** when typology T is hidden, its laundering transactions are REMOVED from the training data (not relabelled as "not laundering"). | Relabelling would teach the model that T is normal, which contaminates the test. | ACCEPTED (2026-12-02) |
| D3 | Unlabelled laundering (Is Laundering = 1 but in no pattern block) stays in training with label 1 as given, and is reported as its own group. | Matches the dataset labels; proposal slide 4 tests on it. | ACCEPTED (2026-12-02) |
| D4 | **Propagation** (proposal slide 5): seeds are confident alerts; suspicion passes to later transfers within a time window, fades with each hop, with time, and follows the amount moved; transfers above a threshold are re-ranked into the alert list. Implemented at transaction level. Labels are never used. | Direct from the proposal; exact formula in methodology.md. | ACCEPTED (2026-12-02) |
| D5 | Seed alerts COUNT toward the budget K. | Otherwise propagation would get free extra alerts and the comparison would be unfair. | ACCEPTED (2026-12-02) |
| D6 | A scheme is "recovered" if at least one of its transactions is in the top K. We also report the stricter fraction of its transactions found. | Simple main number plus a stricter check. | ACCEPTED (2026-12-02) |
| D7 | All tuning (model hyperparameters, seed threshold, propagation parameters) uses validation data only. The test set is used for final reporting. | Prevents hidden-test-label tuning. | ACCEPTED (2026-12-02) |
| D8 | "Pattern features" in the proposal = generic structural statistics (e.g. in/out degree, counts). Whether to include explicit shape detectors (e.g. cycle finders) is OPEN. | Explicit detectors could make a "hidden" typology easy to find and weaken the LOTO test. | OPEN (decide in Phase 3) |
| D9 | The proposal claim "about 38% of laundering has no pattern label" and the identity of "the leading model" must be verified by us. | Never repeat an unverified number as fact. | OPEN (Phase 1 step 2) |
| D10 | Values of K (alert budgets) are chosen after we know the test-set size. | Depends on data. | OPEN (Phase 7) |
