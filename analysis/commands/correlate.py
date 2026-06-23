"""
correlate command — chi-squared independence tests across all categorical column pairs.

Outputs:
  stdout: pair-level chi² / p-value / Cramér's V table
          top cell-level associations (standardised residuals)
          per-pair top positive associations
"""

import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from analysis.config import DEFAULT_OUTPUT_DIR

# ── Helpers ───────────────────────────────────────────────────────────────────


def _cramers_v(chi2: float, n: int, r: int, c: int) -> float:
    """Cramér's V effect size — 0 (no association) to 1 (perfect)."""
    return np.sqrt(chi2 / (n * (min(r, c) - 1)))


def _permutation_chi2_test(
    df: pd.DataFrame, col_a: str, col_b: str, observed_chi2: float, n_resamples: int = 10_000, seed: int = 0
) -> float:
    """Permutation test on the chi² statistic.

    Many of these contingency tables have low expected cell counts, so the
    asymptotic chi² p-value is unreliable. Shuffling col_b relative to col_a
    builds a null distribution of the chi² statistic instead.
    """
    rng = np.random.default_rng(seed)
    a = df[col_a].to_numpy()
    shuffled_b = df[col_b].to_numpy().copy()

    at_least_as_extreme = 0
    for _ in range(n_resamples):
        rng.shuffle(shuffled_b)
        resample_chi2 = chi2_contingency(pd.crosstab(a, shuffled_b).to_numpy(dtype=float)).statistic
        if resample_chi2 >= observed_chi2:
            at_least_as_extreme += 1

    return (at_least_as_extreme + 1) / (n_resamples + 1)


def _run_chi2(df: pd.DataFrame, col_a: str, col_b: str, resample: bool = False, n_resamples: int = 10_000) -> dict:
    ct = pd.crosstab(df[col_a], df[col_b])
    _result = chi2_contingency(ct.to_numpy(dtype=float))
    chi2: float = _result.statistic
    p: float = _result.pvalue
    dof: int = _result.dof
    expected = _result.expected_freq
    n = int(ct.values.sum())
    r, c = ct.shape
    v = _cramers_v(chi2, n, r, c)
    sig = "***" if p < 0.001 else ("**" if p < 0.01 else ("*" if p < 0.05 else "ns"))

    p_perm = None
    sig_perm = None
    if resample:
        p_perm = _permutation_chi2_test(df, col_a, col_b, chi2, n_resamples=n_resamples)
        sig_perm = "***" if p_perm < 0.001 else ("**" if p_perm < 0.01 else ("*" if p_perm < 0.05 else "ns"))

    return {
        "col_a": col_a,
        "col_b": col_b,
        "chi2": chi2,
        "p": p,
        "dof": dof,
        "v": v,
        "sig": sig,
        "ct": ct,
        "expected": expected,
        "p_perm": p_perm,
        "n_resamples": n_resamples if resample else None,
        "sig_perm": sig_perm,
    }


def _std_residuals(result: dict) -> pd.DataFrame:
    ct = result["ct"]
    expected = pd.DataFrame(result["expected"], index=ct.index, columns=ct.columns)
    return (ct - expected) / np.sqrt(expected)


# ── Sub-sections ──────────────────────────────────────────────────────────────


def _print_pair_table(results: list[dict]) -> None:
    print("=" * 78)
    print("CHI-SQUARED TESTS — all column pairs (sorted by Cramér's V)")
    print("=" * 78)
    hdr = f"{'Column A':<22} {'Column B':<22} {'chi2':>9} {'p':>12} {'dof':>5} {'V':>7} {'sig':>5}"
    print(hdr)
    print("-" * 78)
    for r in sorted(results, key=lambda x: x["v"], reverse=True):
        print(
            f"{r['col_a']:<22} {r['col_b']:<22}"
            f" {r['chi2']:>9.2f} {r['p']:>12.4e}"
            f" {r['dof']:>5} {r['v']:>7.3f} {r['sig']:>5}"
        )
    print()


def _print_top_cells(results: list[dict], top_n: int = 25) -> None:
    print("=" * 78)
    print(f"TOP {top_n} CELL-LEVEL ASSOCIATIONS  (|standardised residual| > 2)")
    print("  + means the pair co-occurs MORE than chance; − means LESS")
    print("=" * 78)

    rows = []
    for r in results:
        std_res = _std_residuals(r)
        ct = r["ct"]
        std_vals = std_res.to_numpy()
        ct_vals = ct.to_numpy()
        for i, a_val in enumerate(ct.index):
            for j, b_val in enumerate(ct.columns):
                z: float = std_vals[i, j]
                obs = int(ct_vals[i, j])
                exp = r["expected"][i][j]
                if abs(z) > 2:
                    rows.append(
                        dict(
                            col_a=r["col_a"],
                            a_val=a_val,
                            col_b=r["col_b"],
                            b_val=b_val,
                            z=z,
                            obs=obs,
                            exp=round(exp, 1),
                        )
                    )

    rows.sort(key=lambda x: abs(x["z"]), reverse=True)
    for row in rows[:top_n]:
        sign = "+" if row["z"] > 0 else "−"
        print(
            f"  {sign}  {row['col_a']}={row['a_val']!r:<34}"
            f"  ↔  {row['col_b']}={row['b_val']!r:<28}"
            f"  z={row['z']:+.2f}  obs={row['obs']}  exp={row['exp']}"
        )
    print()


def _print_per_pair(results: list[dict], top_n: int = 5) -> None:
    print("=" * 78)
    print(
        f"TOP {top_n} POSITIVE ASSOCIATIONS PER PAIR  (highest standardised residuals)"
    )
    print("=" * 78)

    for r in sorted(results, key=lambda x: x["v"], reverse=True):
        std_res = _std_residuals(r)
        ct = r["ct"]

        flat = []
        std_vals = std_res.to_numpy()
        ct_vals = ct.to_numpy()
        for i, a_val in enumerate(ct.index):
            for j, b_val in enumerate(ct.columns):
                z: float = std_vals[i, j]
                obs = int(ct_vals[i, j])
                if z > 0:
                    flat.append((a_val, b_val, z, obs))
        flat.sort(key=lambda x: x[2], reverse=True)

        print(
            f"\n  {r['col_a']}  ×  {r['col_b']}  (V={r['v']:.3f}, p={r['p']:.3e}, {r['sig']})"
        )
        for a_val, b_val, z, obs in flat[:top_n]:
            print(f"    {a_val!r:<35}  ↔  {b_val!r:<28}  z={z:+.2f}  n={obs}")


# ── Command entry point ───────────────────────────────────────────────────────

CAT_COLS = ["repo", "Root Cause", "Manifest", "Lifecycle Stage", "Substage"]

# Structurally nested pairs — each substage belongs to exactly one stage, so their
# association is guaranteed by construction and adds no analytical signal.
_SKIP_PAIRS: set[frozenset] = {
    frozenset({"Lifecycle Stage", "Substage"}),
}


def _export_cramers_v(results: list[dict], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "cramers_v.csv"
    rows = [
        {
            "col_a": r["col_a"],
            "col_b": r["col_b"],
            "chi2": r["chi2"],
            "p": r["p"],
            "dof": r["dof"],
            "cramers_v": r["v"],
            "sig": r["sig"],
        }
        for r in results
    ]
    pd.DataFrame(rows).sort_values("cramers_v", ascending=False).to_csv(out_path, index=False)
    return out_path


def _export_permutation_test(results: list[dict], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "cramers_v_permutation.csv"
    rows = [
        {
            "col_a": r["col_a"],
            "col_b": r["col_b"],
            "chi2": r["chi2"],
            "p_asymptotic": r["p"],
            "p_permutation": r["p_perm"],
            "n_resamples": r["n_resamples"],
            "dof": r["dof"],
            "cramers_v": r["v"],
            "sig_permutation": r["sig_perm"],
        }
        for r in results
    ]
    pd.DataFrame(rows).sort_values("cramers_v", ascending=False).to_csv(out_path, index=False)
    return out_path


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    missing = [c for c in CAT_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Data is missing columns: {missing}")

    print(f"Loaded {len(df)} rows\n")

    results = [
        _run_chi2(df, a, b, resample=args.resample, n_resamples=args.resample_n)
        for a, b in combinations(CAT_COLS, 2)
        if frozenset({a, b}) not in _SKIP_PAIRS
    ]

    _print_pair_table(results)
    _print_top_cells(results, top_n=args.top_cells)
    _print_per_pair(results, top_n=args.top_per_pair)

    out_path = _export_cramers_v(results, args.output)
    print(f"  Saved: {out_path}")

    if args.resample:
        perm_out_path = _export_permutation_test(results, args.output)
        print(f"  Saved: {perm_out_path}")

    print("\nDone.")


def register(subparsers) -> None:
    sub = subparsers.add_parser(
        "correlate",
        help="Chi-squared independence tests across all categorical column pairs",
    )
    sub.add_argument(
        "--top-cells",
        type=int,
        default=25,
        metavar="N",
        help="Number of top cell-level associations to print (default: 25)",
    )
    sub.add_argument(
        "--top-per-pair",
        type=int,
        default=5,
        metavar="N",
        help="Top associations shown per column pair (default: 5)",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for cramers_v.csv (default: {DEFAULT_OUTPUT_DIR})",
    )
    sub.add_argument(
        "--resample",
        action="store_true",
        help="Also run a permutation test on the chi² statistic for each pair "
        "and export cramers_v_permutation.csv",
    )
    sub.add_argument(
        "--resample-N",
        dest="resample_n",
        type=int,
        default=10_000,
        metavar="N",
        help="Number of resamples for the permutation test (default: 10000)",
    )
    sub.set_defaults(func=run)
