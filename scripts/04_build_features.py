"""Phase 3: build leakage-safe features for every transaction.

Golden rule: a feature of transaction t may only use transactions that happened STRICTLY EARLIER
(earlier minute) than t. Nothing from the future, and never the label.

Feature groups (matching the proposal, slide 6):
  raw      : fields of the transaction itself
  history  : how much the sender/receiver accounts have done in the past
  pattern  : generic structure/burst statistics (counts in the last hour / day, new sender-receiver pair)
  relay    : OUR feature - does the sender look like a pass-through account (money in, then quickly out)?

Output: data/processed/features.parquet  (tx_id + features, float32), configs/feature_list.json
The script ends with an automatic LEAKAGE TEST: features are recomputed with all later data removed;
they must be identical for the earlier transactions.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BIG = 1_000_000          # bigger than the number of minutes in the data
H1, H24 = 60, 1440       # window sizes in minutes


class EventIndex:
    """All events (account, minute, amount) sorted once, so 'what did account X do before minute m?'
    can be answered for every row at once with binary search (fast, no Python loops)."""

    def __init__(self, acct, minute, amount):
        key = acct.astype(np.int64) * BIG + minute
        order = np.argsort(key, kind="stable")
        self.key = key[order]
        self.amt = amount[order].astype(np.float64)
        acct_sorted = acct[order]
        # running sum of amounts, restarting at 0 for every account (keeps numbers small and exact)
        self.cum = pd.Series(self.amt).groupby(acct_sorted, sort=False).cumsum().to_numpy()

    def window(self, q_acct, q_min, window):
        """count and amount-sum of the account's events with minute in [m-window, m-1]
        (window=None means 'all earlier events')."""
        base = q_acct.astype(np.int64) * BIG
        seg = np.searchsorted(self.key, base, side="left")
        hi = np.searchsorted(self.key, base + q_min, side="left")          # events with minute < m
        lo_min = 0 if window is None else np.maximum(q_min - window, 0)
        lo = np.searchsorted(self.key, base + lo_min, side="left")
        pre_hi = np.where(hi > seg, self.cum[hi - 1], 0.0)
        pre_lo = np.where(lo > seg, self.cum[lo - 1], 0.0)
        return (hi - lo).astype(np.float32), (pre_hi - pre_lo)

    def last(self, q_acct, q_min):
        """minutes since, and amount of, the account's most recent earlier event (NaN if none)."""
        base = q_acct.astype(np.int64) * BIG
        hi = np.searchsorted(self.key, base + q_min, side="left")
        idx = hi - 1
        safe = np.maximum(idx, 0)
        valid = (idx >= 0) & (self.key[safe] >= base)
        since = np.where(valid, q_min - (self.key[safe] - base), np.nan)
        amt = np.where(valid, self.amt[safe], np.nan)
        return since, amt


def safe_div(a, b):
    out = np.full(a.shape, np.nan, dtype=np.float64)
    ok = b > 0
    out[ok] = a[ok] / b[ok]
    return out


def history_features(d):
    """Features that look at the PAST of the sender and receiver accounts.
    d: dict of numpy arrays: fa, ta (account codes), minute, amt_paid, amt_recv, pair."""
    fa, ta, m, a = d["fa"], d["ta"], d["minute"], d["amt_paid"].astype(np.float64)
    OUT = EventIndex(fa, m, d["amt_paid"])
    IN = EventIndex(ta, m, d["amt_recv"])
    f = {}
    # ---- history (all earlier events) ----
    f["snd_out_cnt_all"], snd_out_amt_all = OUT.window(fa, m, None)
    f["snd_in_cnt_all"], _ = IN.window(fa, m, None)
    f["rcv_out_cnt_all"], _ = OUT.window(ta, m, None)
    f["rcv_in_cnt_all"], _ = IN.window(ta, m, None)
    mean_prev_out = safe_div(snd_out_amt_all, f["snd_out_cnt_all"].astype(np.float64))
    f["amt_vs_snd_out_mean"] = safe_div(a, mean_prev_out)
    # ---- pattern / burst features ----
    f["snd_out_cnt_1h"], _ = OUT.window(fa, m, H1)
    f["snd_in_cnt_1h"], _ = IN.window(fa, m, H1)
    f["snd_out_cnt_24h"], snd_out_amt_24h = OUT.window(fa, m, H24)
    f["snd_in_cnt_24h"], snd_in_amt_24h = IN.window(fa, m, H24)
    f["rcv_in_cnt_24h"], _ = IN.window(ta, m, H24)
    f["rcv_out_cnt_24h"], _ = OUT.window(ta, m, H24)
    first_min = pd.Series(m).groupby(d["pair"]).transform("min").to_numpy()
    f["is_new_pair"] = (m == first_min).astype(np.float32)   # no earlier transfer on this sender->receiver pair
    # ---- relay behaviour (ours): money comes IN to the sender, then goes OUT soon after ----
    f["snd_in_amt_24h"] = snd_in_amt_24h
    f["relay_ratio_24h"] = safe_div(a, snd_in_amt_24h)                       # this transfer vs recent inflow
    f["relay_fwd_ratio_24h"] = safe_div(snd_out_amt_24h + a, snd_in_amt_24h)  # share of recent inflow already passed on
    since, last_amt = IN.last(fa, m)
    f["min_since_last_in"] = since
    f["relay_last_in_ratio"] = safe_div(a, np.nan_to_num(last_amt, nan=0.0))
    return {k: np.asarray(v, dtype=np.float32) for k, v in f.items()}


GROUPS = {
    "raw": ["log_amount_paid", "log_amount_received", "same_bank", "same_account", "cross_currency",
            "hour", "payment_format", "payment_currency", "receiving_currency"],
    "history": ["snd_out_cnt_all", "snd_in_cnt_all", "rcv_out_cnt_all", "rcv_in_cnt_all", "amt_vs_snd_out_mean"],
    "pattern": ["snd_out_cnt_1h", "snd_in_cnt_1h", "snd_out_cnt_24h", "snd_in_cnt_24h",
                "rcv_in_cnt_24h", "rcv_out_cnt_24h", "is_new_pair"],
    "relay": ["snd_in_amt_24h", "relay_ratio_24h", "relay_fwd_ratio_24h", "min_since_last_in",
              "relay_last_in_ratio"],
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", default="data/interim/transactions_master.parquet")
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument("--config-dir", default="configs")
    args = ap.parse_args()

    cols = ["tx_id", "timestamp", "from_bank", "from_account", "to_bank", "to_account",
            "amount_received", "receiving_currency", "amount_paid", "payment_currency", "payment_format"]
    df = pd.read_parquet(args.master, columns=cols)   # NOTE: the label is NOT loaded here on purpose
    print("rows:", len(df))

    ts = pd.to_datetime(df["timestamp"], format="%Y/%m/%d %H:%M")
    minute = ((ts - ts.min()).dt.total_seconds() // 60).astype(np.int64).to_numpy()
    assert minute.max() < BIG
    hour = ts.dt.hour.to_numpy()

    # account codes: the same account gets the same number whether it sends or receives
    codes, _ = pd.factorize(pd.concat([df["from_account"], df["to_account"]], ignore_index=True))
    n = len(df)
    fa, ta = codes[:n].astype(np.int64), codes[n:].astype(np.int64)
    n_acc = int(codes.max()) + 1
    del codes

    raw = {
        "log_amount_paid": np.log1p(df["amount_paid"].to_numpy()),
        "log_amount_received": np.log1p(df["amount_received"].to_numpy()),
        "same_bank": (df["from_bank"].to_numpy() == df["to_bank"].to_numpy()),
        "same_account": (fa == ta),
        "cross_currency": (df["receiving_currency"].to_numpy() != df["payment_currency"].to_numpy()),
        "hour": hour,
        "payment_format": pd.factorize(df["payment_format"])[0],
        "payment_currency": pd.factorize(df["payment_currency"])[0],
        "receiving_currency": pd.factorize(df["receiving_currency"])[0],
    }
    raw = {k: np.asarray(v, dtype=np.float32) for k, v in raw.items()}

    d = {"fa": fa, "ta": ta, "minute": minute,
         "amt_paid": df["amount_paid"].to_numpy(), "amt_recv": df["amount_received"].to_numpy(),
         "pair": fa * n_acc + ta}
    tx_id = df["tx_id"].to_numpy()
    del df, ts

    print("computing history / pattern / relay features ...")
    feats = history_features(d)

    # ------------------------- AUTOMATIC LEAKAGE TEST -------------------------
    print("\n================ LEAKAGE TEST ================")
    cut = int(np.quantile(minute, 0.5))
    keep = minute <= cut
    d_trunc = {k: v[keep] for k, v in d.items()}
    feats_trunc = history_features(d_trunc)   # computed as if the future did not exist
    all_ok = True
    for name, v in feats_trunc.items():
        same = np.allclose(v, feats[name][keep], rtol=1e-5, atol=1e-5, equal_nan=True)
        all_ok &= bool(same)
        if not same:
            print("FAIL  feature changes when future data is removed:", name)
    print(("PASS" if all_ok else "FAIL") +
          f"  all {len(feats_trunc)} history/pattern/relay features are identical when every transaction "
          f"after minute {cut} is deleted ({int(keep.sum())} rows compared)")
    if not all_ok:
        raise SystemExit("LEAKAGE DETECTED - do not train. Paste this output to your mentor.")

    # ------------------------- SAVE -------------------------
    out = pd.DataFrame({"tx_id": tx_id})
    for group, names in GROUPS.items():
        for nme in names:
            out[nme] = raw[nme] if nme in raw else feats[nme]
    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    Path(args.config_dir).mkdir(parents=True, exist_ok=True)
    out.to_parquet(Path(args.out_dir) / "features.parquet", index=False)
    with open(Path(args.config_dir) / "feature_list.json", "w") as fh:
        json.dump(GROUPS, fh, indent=2)

    print("\n--- feature summary (share of missing values, mean) ---")
    summ = pd.DataFrame({"missing_%": (100 * out.drop(columns="tx_id").isna().mean()).round(1),
                         "mean": out.drop(columns="tx_id").mean().round(3)})
    print(summ)
    print(f"\nSaved: {Path(args.out_dir) / 'features.parquet'}  shape={out.shape}")
    print("Saved: configs/feature_list.json")


if __name__ == "__main__":
    main()