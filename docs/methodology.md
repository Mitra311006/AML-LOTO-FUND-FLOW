# Methodology (aligned with MINOR_PROJECT.pdf)

Slide numbers refer to the proposal PDF. "PROPOSAL" = stated in the slides. "OURS-TO-DEFINE" = details we must choose.

## 1. Problem (slide 2) - PROPOSAL
- Graph-based detectors score well on the IBM AML benchmark but train and test on the same laundering types.
- About 38% of laundering has no pattern label, and the leading model finds almost none of it (TO VERIFY, decision D9).
- We test (a) behaviour on unseen laundering types and (b) whether following the money recovers missed laundering within a fixed number of alerts.

## 2. Typical existing pipeline (slide 3) - PROPOSAL
IBM AML transactions -> graph features or GNN -> score each transaction -> report minority-class F1,
with the same 8 laundering types in train and test.

## 3. Proposed system (slide 6) - PROPOSAL
1. Data: IBM AML transactions split by time (past to future).
2. Features: raw fields, account history, pattern features, relay behaviour (ours).
3. Stage 1: LightGBM gives each transaction a risk score.
4. Stage 2: follow the money - pass suspicion from confident alerts to later transfers.
5. Alert list: rank by risk, keep the top K alerts (investigator budget).
6. Evaluation, three checks: hide one laundering type in training then test on it; Recall at top K; laundering schemes found per 100 alerts.

## 4. The eight typologies (slide 4) - PROPOSAL
fan-in, fan-out, cycle, scatter-gather, gather-scatter, bipartite, stack, random.

## 5. LOTO protocol (slide 4)
For each typology T (8 runs):
1. Train with T hidden. Hidden = T's laundering transactions are removed from training (decision D2).
2. Test on T's laundering plus the unlabelled laundering (D3), together with all other test transactions.
3. Report Recall at top K alerts.
Comparison: the standard model (trained with all types) evaluated on the SAME test rows.

## 6. Follow the money (slide 5)
Slide idea: Account A is a confident alert (suspicion 1.0). Money moves on to B (0.7), then C (0.4), then D (0.2).
Suspicion fades with each hop and with time and follows the amount moved. Transfers above a threshold are
re-ranked into the alert list; D falls below the threshold and is not added.

OURS-TO-DEFINE (starting proposal, to be tuned on validation only):
- Seed: transaction s with Stage-1 score >= seed_threshold.
- Downstream transfer t of s: sender(t) = receiver(s), 0 < time(t) - time(s) <= window W.
- Propagated suspicion: p_s * gamma^hop * exp(-dt / tau) * min(1, amount_t / amount_s), up to max_hops.
- New score of t = max(Stage-1 score, propagated suspicion). Transactions above add_threshold are re-ranked.
- Labels are NEVER used. Only transactions the bank could already see at that time are used.

## 7. Leakage rules (essential)
1. Time split: train < validation < test by timestamp. No shuffling.
2. A feature for a transaction may only use transactions strictly EARLIER than it.
3. Propagation moves forward in time only.
4. No tuning on test labels (D7).
5. LOTO: hidden-type transactions are removed from training (D2).
6. Fixed random seeds; every run recorded in docs/experiment_log.md.

## 8. Metrics
- Recall@K: fraction of laundering transactions in the top K alerts.
- Schemes recovered per 100 alerts (D6).
- Drop in detection: standard model vs LOTO model, same test rows.
- Secondary: PR-AUC. (Minority-class F1 is what the existing pipeline reports; we may include it for comparison.)
- Report mean and standard deviation over several seeds.

## 9. Limitations
Synthetic data only. Results do not show real-world banking effectiveness.
