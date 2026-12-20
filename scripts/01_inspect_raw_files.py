"""Phase 1, Step 1: inspect the raw IBM AML files (read-only, changes nothing)."""
import argparse
import re
from collections import Counter
from pathlib import Path

import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--variant", default="HI-Small")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    trans_path = data_dir / f"{args.variant}_Trans.csv"
    pats_path = data_dir / f"{args.variant}_Patterns.txt"

    for f in (trans_path, pats_path):
        if not f.exists():
            raise SystemExit(f"Missing file: {f}\nPut the dataset files inside {data_dir}/")
        print(f"{f.name}: {f.stat().st_size / 1e6:.1f} MB")

    print("\n--- first 4 lines of the transactions file ---")
    with open(trans_path, encoding="utf-8") as fh:
        for _ in range(4):
            print(fh.readline().rstrip())

    print("\n--- first 8 lines of the patterns file ---")
    with open(pats_path, encoding="utf-8") as fh:
        for _ in range(8):
            print(fh.readline().rstrip())

    df = pd.read_csv(trans_path)
    print("\n--- transactions table ---")
    print("shape (rows, columns):", df.shape)
    print("columns:", list(df.columns))
    print(df.dtypes)
    print("missing values per column:")
    print(df.isna().sum())

    label_col = "Is Laundering"
    if label_col in df.columns:
        print(f"\nlaundering rows: {int(df[label_col].sum())} "
              f"({100 * df[label_col].mean():.4f}% of all rows)")
    else:
        print(f"\nColumn '{label_col}' not found - check the column list above.")

    print("\n--- laundering attempts per type in the patterns file ---")
    pattern = re.compile(r"BEGIN LAUNDERING ATTEMPT\s*-\s*(.+)", re.IGNORECASE)
    counts = Counter()
    with open(pats_path, encoding="utf-8") as fh:
        for line in fh:
            m = pattern.search(line)
            if m:
                counts[m.group(1).split(":")[0].strip()] += 1
    for name, n in counts.most_common():
        print(f"{name:20s} {n}")
    print("total attempts:", sum(counts.values()))


if __name__ == "__main__":
    main()
