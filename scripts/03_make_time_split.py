"""Phase 2: fix the train / validation / test split by TIME and run leakage checks.

Rule (decided once, used by every later script):
  train = earliest 60% of transactions, validation = next 20%, test = latest 20%.
  Cut-off times are computed once from the data and saved to configs/split_cutoffs.json.
No shuffling is ever used. Past -> future only.

Outputs:
  data/interim/split.parquet               (tx_id, ts, split)  - used by all later scripts
  configs/split_cutoffs.json               (the two cut-off times)
  results/tables/split_summary.csv         (size and laundering rate per split)
  results/tables/scheme_split_crossing.csv (how many schemes span more than one split)
"""
import argparse
import json
from pathlib import Path

import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", default="data/interim/transactions_master.parquet")
    ap.add_argument("--out-dir", default="data/interim")
    ap.add_argument("--tables-dir", default="results/tables")
    ap.add_argument("--config-dir", default="configs")
    ap.add_argument("--train-frac", type=float, default=0.6)
    ap.add_argument("--val-frac", type=float, default=0.2)
    args = ap.parse_args()

    # Read only the columns we need (saves memory).
    df = pd.read_parquet(args.master, columns=["tx_id", "timestamp", "is_laundering",
                                               "typology", "attempt_id"])
    df["ts"] = pd.to_datetime(df["timestamp"], format="%Y/%m/%d %H:%M")
    df = df.drop(columns=["timestamp"])

    t_train_end = df["ts"].quantile(args.train_frac)
    t_val_end = df["ts"].quantile(args.train_frac + args.val_frac)

    split = pd.Series("test", index=df.index)
    split[df["ts"] < t_val_end] = "val"
    split[df["ts"] < t_train_end] = "train"
    df["split"] = pd.Categorical(split, categories=["train", "val", "test"])

    # ------------------------- LEAKAGE CHECKS -------------------------
    print("================ LEAKAGE CHECKS ================")
    tr, va, te = (df[df["split"] == s] for s in ("train", "val", "test"))
    ok = True

    def check(name: str, passed: bool) -> None:
        nonlocal ok
        print(("PASS  " if passed else "FAIL  ") + name)
        ok = ok and passed

    check("every transaction is in exactly one split",
          len(tr) + len(va) + len(te) == len(df) and df["tx_id"].is_unique)
    check("latest train time < earliest validation time", tr["ts"].max() < va["ts"].min())
    check("latest validation time < earliest test time", va["ts"].max() < te["ts"].min())
    check("no empty split", min(len(tr), len(va), len(te)) > 0)
    check("each split contains laundering examples",
          min(tr["is_laundering"].sum(), va["is_laundering"].sum(), te["is_laundering"].sum()) > 0)
    if not ok:
        raise SystemExit("A leakage check FAILED - do not continue. Paste this output to your mentor.")

    # ------------------------- SUMMARY TABLE -------------------------
    rows = []
    for name, part in (("train", tr), ("val", va), ("test", te)):
        rows.append({"split": name, "transactions": len(part),
                     "laundering": int(part["is_laundering"].sum()),
                     "laundering_%": round(100 * part["is_laundering"].mean(), 4),
                     "first": part["ts"].min(), "last": part["ts"].max()})
    summary = pd.DataFrame(rows)
    print("\n--- split summary ---")
    print(summary.to_string(index=False))

    # ------------- SCHEMES THAT SPAN MORE THAN ONE SPLIT -------------
    sch = df[df["attempt_id"] >= 0]
    per_scheme = sch.groupby("attempt_id").agg(
        typology=("typology", "first"),
        n_splits=("split", lambda s: s.astype(str).nunique()),
        n_tx=("tx_id", "size"))
    per_scheme["typology"] = per_scheme["typology"].astype(str)
    crossing = per_scheme.groupby("typology").agg(
        schemes=("n_tx", "size"),
        spanning_more_than_one_split=("n_splits", lambda s: int((s > 1).sum())))
    crossing["spanning_%"] = (100 * crossing["spanning_more_than_one_split"] / crossing["schemes"]).round(1)
    print("\n--- schemes that cross a split boundary (important for the report) ---")
    print(crossing)

    # ------------------------- SAVE -------------------------
    out_dir, tables_dir, cfg_dir = Path(args.out_dir), Path(args.tables_dir), Path(args.config_dir)
    for d in (out_dir, tables_dir, cfg_dir):
        d.mkdir(parents=True, exist_ok=True)
    df[["tx_id", "ts", "split"]].to_parquet(out_dir / "split.parquet", index=False)
    with open(cfg_dir / "split_cutoffs.json", "w") as fh:
        json.dump({"train_end_exclusive": str(t_train_end), "val_end_exclusive": str(t_val_end),
                   "train_frac": args.train_frac, "val_frac": args.val_frac}, fh, indent=2)
    summary.to_csv(tables_dir / "split_summary.csv", index=False)
    crossing.to_csv(tables_dir / "scheme_split_crossing.csv")
    print(f"\ntrain < {t_train_end} <= val < {t_val_end} <= test")
    print("Saved: data/interim/split.parquet, configs/split_cutoffs.json, results/tables/split_summary.csv,"
          " results/tables/scheme_split_crossing.csv")


if __name__ == "__main__":
    main()