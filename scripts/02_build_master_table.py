"""Phase 1, Step 2: link laundering transactions to their typology and build the master table.

What this script does (it never changes the raw files):
  1. Reads the transactions CSV and the patterns TXT.
  2. Gives every transaction a unique id (tx_id) = its row number in the CSV.
  3. Finds which laundering transactions belong to a pattern block (a "scheme"/attempt).
  4. Marks every transaction as: NONE (not laundering), <TYPE> (laundering with a pattern label),
     or UNLABELLED (laundering with no pattern label).
  5. Prints how many laundering transactions are unlabelled (tests the proposal's ~38% claim).
  6. Previews how laundering types fall across a time split (60% / 20% / 20%).
  7. Saves the master table to data/interim/transactions_master.parquet
     and a small summary table to results/tables/typology_counts.csv.
"""
import argparse
import io
import re
from pathlib import Path

import pandas as pd

COLS = ["timestamp", "from_bank", "from_account", "to_bank", "to_account",
        "amount_received", "receiving_currency", "amount_paid", "payment_currency",
        "payment_format", "is_laundering"]
# Columns used to recognise "the same transaction" in the two files (the label is excluded on purpose).
KEYS = COLS[:-1]
BEGIN = re.compile(r"BEGIN LAUNDERING ATTEMPT\s*-\s*(.+)", re.IGNORECASE)
END = re.compile(r"END LAUNDERING ATTEMPT", re.IGNORECASE)


def read_patterns(path: Path) -> pd.DataFrame:
    """Return one row per transaction listed inside a pattern block."""
    lines, attempt_ids, types = [], [], []
    attempt_id, current_type, bad_lines = 0, None, 0
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            m = BEGIN.search(line)
            if m:
                attempt_id += 1
                current_type = m.group(1).split(":")[0].strip().upper()
                continue
            if END.search(line):
                current_type = None
                continue
            if current_type is None:
                continue
            if len(line.split(",")) != len(COLS):
                bad_lines += 1
                continue
            lines.append(line)
            attempt_ids.append(attempt_id)
            types.append(current_type)
    if bad_lines:
        print(f"WARNING: {bad_lines} lines inside blocks did not have {len(COLS)} fields and were skipped.")
    # Parse with pandas (same parser as the transactions file) so numbers compare exactly.
    pat = pd.read_csv(io.StringIO("\n".join(lines)), header=None, names=COLS)
    pat["attempt_id"] = attempt_ids
    pat["typology"] = types
    return pat


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--variant", default="HI-Small")
    ap.add_argument("--out-dir", default="data/interim")
    ap.add_argument("--tables-dir", default="results/tables")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    trans_path = data_dir / f"{args.variant}_Trans.csv"
    pats_path = data_dir / f"{args.variant}_Patterns.txt"

    print("Reading transactions (this can take 1-2 minutes)...")
    trans = pd.read_csv(trans_path, header=0, names=COLS)
    trans["tx_id"] = trans.index  # unique id = original row number
    print("transactions:", len(trans))

    print("Reading patterns...")
    pat = read_patterns(pats_path)
    print(f"pattern rows: {len(pat)}   attempts (schemes): {pat['attempt_id'].nunique()}")

    # Sanity: every pattern row should be labelled as laundering in its own file.
    if (pat["is_laundering"] != 1).any():
        print("NOTE: some pattern rows have is_laundering != 1 :", int((pat['is_laundering'] != 1).sum()))

    # ---- Matching: only laundering rows of the transactions file can match a pattern row ----
    lau = trans.loc[trans["is_laundering"] == 1, KEYS + ["tx_id"]]
    pat_unique = pat.drop_duplicates(subset=KEYS, keep="first")
    n_dup_pattern_rows = len(pat) - len(pat_unique)

    merged = lau.merge(pat_unique[KEYS + ["attempt_id", "typology"]], on=KEYS, how="left")
    assert len(merged) == len(lau), "merge changed the number of laundering rows - investigate"

    # Pattern rows that found no partner in the transactions file (should be 0).
    check = pat_unique[KEYS].merge(lau[KEYS].drop_duplicates(), on=KEYS, how="left", indicator=True)
    n_pattern_unmatched = int((check["_merge"] == "left_only").sum())

    merged["typology"] = merged["typology"].fillna("UNLABELLED")
    merged["attempt_id"] = merged["attempt_id"].fillna(-1).astype(int)

    # ---- Write labels into the master table ----
    trans["typology"] = "NONE"
    trans["attempt_id"] = -1
    trans.loc[merged["tx_id"].values, "typology"] = merged["typology"].values
    trans.loc[merged["tx_id"].values, "attempt_id"] = merged["attempt_id"].values

    # ---- Report ----
    total_lau = len(lau)
    n_unl = int((merged["typology"] == "UNLABELLED").sum())
    print("\n================ MATCHING DIAGNOSTICS ================")
    print("laundering rows in transactions file :", total_lau)
    print("pattern rows (all blocks)            :", len(pat))
    print("pattern rows sharing an identical key:", n_dup_pattern_rows, "(extra copies, ignored)")
    print("pattern rows with NO match in trans  :", n_pattern_unmatched, "(ideally 0)")
    print(f"\nLaundering transactions WITH a pattern label   : {total_lau - n_unl}")
    print(f"Laundering transactions WITHOUT a pattern label: {n_unl}  "
          f"= {100 * n_unl / total_lau:.1f}% of all laundering")
    print("(The proposal says 'about 38%'. Compare with the number above.)")

    print("\n--- laundering transactions per typology ---")
    counts = merged["typology"].value_counts().rename("transactions").to_frame()
    counts["schemes"] = merged.groupby("typology")["attempt_id"].nunique()
    counts.loc["UNLABELLED", "schemes"] = 0  # unlabelled rows have no scheme id
    counts["share_%"] = (100 * counts["transactions"] / total_lau).round(1)
    print(counts)

    # ---- Preview of a 60/20/20 split by time (not saved; the real split comes in Phase 2) ----
    ts = pd.to_datetime(trans["timestamp"], format="%Y/%m/%d %H:%M")
    t60, t80 = ts.quantile(0.6), ts.quantile(0.8)
    split = pd.Series("test", index=trans.index, name="split")
    split[ts < t80] = "val"
    split[ts < t60] = "train"
    print("\n--- time range ---")
    print("first:", ts.min(), "  last:", ts.max())
    print("60% cut:", t60, "  80% cut:", t80)
    print("\n--- split sizes (all transactions) ---")
    print(split.value_counts()[["train", "val", "test"]])
    lau_mask = trans["is_laundering"] == 1
    prev = pd.crosstab(trans.loc[lau_mask, "typology"], split[lau_mask])
    prev = prev.reindex(columns=["train", "val", "test"], fill_value=0)
    print("\n--- laundering transactions per typology per split (PREVIEW) ---")
    print(prev)

    # ---- Save ----
    out_dir, tables_dir = Path(args.out_dir), Path(args.tables_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)
    trans["typology"] = trans["typology"].astype("category")
    master = trans.sort_values(["timestamp", "tx_id"]).reset_index(drop=True)
    master.to_parquet(out_dir / "transactions_master.parquet", index=False)
    counts.join(prev, how="left").to_csv(tables_dir / "typology_counts.csv")
    print(f"\nSaved: {out_dir / 'transactions_master.parquet'}  ({len(master)} rows)")
    print(f"Saved: {tables_dir / 'typology_counts.csv'}")


if __name__ == "__main__":
    main()