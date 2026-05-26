"""
validate command — inter-annotator agreement via Cohen's kappa with sampling.

Loads annotation-two-annotators.csv, pairs _D and _K columns for each
dimension, and computes Cohen's kappa. Sampling shows how consistent
agreement is across subsets. Two modes:

  stratified  — samples preserve per-repo proportions
  random      — pure random sampling without stratification
  both        — runs both modes, shows each table, then a combined summary

Also converts annotation-two-annotators.csv to issues-two-annotators-classified.csv
(readable display labels) and runs the same analysis on that file.

Usage:
  python analyze.py validate
  python analyze.py validate --mode random --samples 50 --sample-frac 0.4
  python analyze.py validate --mode stratified --stratify-by "Lifecycle Stage"
  python analyze.py validate --mode both --samples 30 --sample-frac 0.5
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

from analysis.config import (
    DEFAULT_DATA_DIR,
    LIFECYCLE_STAGES,
    LIFECYCLE_SUBSTAGE_MAP,
    MANIFEST_GROUPS,
    ROOT_CAUSE_GROUPS,
)
from analysis.data import load

DEFAULT_ANNOTATORS = DEFAULT_DATA_DIR / "annotation-two-annotators.csv"
DEFAULT_CLASSIFIED = DEFAULT_DATA_DIR / "issues-two-annotators-classified.csv"

_RC_GROUP: dict[str, str] = {
    v: group for group, values in ROOT_CAUSE_GROUPS.items() for v in values
}
_MANIFEST_GROUP: dict[str, str] = {
    v: group for group, values in MANIFEST_GROUPS.items() for v in values
}
_SUBSTAGE_LABEL: dict[str, str] = {
    raw: label
    for substages in LIFECYCLE_SUBSTAGE_MAP.values()
    for label, raw in substages.items()
}

_CLASSIFIED_COL_MAPS: dict[str, dict[str, str]] = {
    "Root Cause_D": _RC_GROUP,
    "Root Cause_K": _RC_GROUP,
    "Manifest_D": _MANIFEST_GROUP,
    "Manifest_K": _MANIFEST_GROUP,
    "Lifecycle Stage_D": LIFECYCLE_STAGES,
    "Lifecycle Stage_K": LIFECYCLE_STAGES,
    "Substage_D": _SUBSTAGE_LABEL,
    "Substage_K": _SUBSTAGE_LABEL,
}

DIMENSIONS: list[tuple[str, str, str]] = [
    ("Root Cause", "Root Cause_D", "Root Cause_K"),
    ("Manifest", "Manifest_D", "Manifest_K"),
    ("Lifecycle Stage", "Lifecycle Stage_D", "Lifecycle Stage_K"),
    ("Substage", "Substage_D", "Substage_K"),
]


def _kappa(df: pd.DataFrame, col_d: str, col_k: str) -> tuple[float, int]:
    """Return (kappa, n_valid) for a column pair over the given rows."""
    a = df[col_d].astype(str).str.strip()
    b = df[col_k].astype(str).str.strip()
    mask = (
        df[col_d].notna()
        & df[col_k].notna()
        & (a != "")
        & (b != "")
        & (a != "nan")
        & (b != "nan")
    )
    n = mask.sum()
    if n < 2:
        return float("nan"), n
    return cohen_kappa_score(a[mask], b[mask]), n


def _kappa_row(df: pd.DataFrame) -> dict:
    """Compute kappa for all dimensions over a DataFrame slice."""
    row: dict = {}
    for label, col_d, col_k in DIMENSIONS:
        kappa, n = _kappa(df, col_d, col_k)
        row[label] = kappa
        row[f"_n_{label}"] = n
    return row


def _stratified_sample(
    df: pd.DataFrame,
    stratify_col: str,
    frac: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Return a stratified sample preserving per-stratum proportions.

    Uses largest-remainder allocation so the total N matches round(len(df) * frac)
    exactly, avoiding off-by-one differences versus random sampling.
    """
    groups = [grp for _, grp in df.groupby(stratify_col, sort=False)]
    total_n = max(1, round(len(df) * frac))

    exact = [len(g) * frac for g in groups]
    floors = [int(e) for e in exact]
    remainder = total_n - sum(floors)
    remainders = sorted(range(len(groups)), key=lambda i: -(exact[i] - floors[i]))
    alloc = floors[:]
    for i in remainders[:remainder]:
        alloc[i] += 1

    parts: list[pd.DataFrame] = []
    for grp, n in zip(groups, alloc):
        n = max(1, min(n, len(grp)))
        parts.append(grp.sample(n=n, random_state=int(rng.integers(2**31))))
    return pd.concat(parts)


def _random_sample(
    df: pd.DataFrame,
    frac: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Return a pure random sample of the given fraction."""
    n = max(1, round(len(df) * frac))
    return df.sample(n=min(n, len(df)), random_state=int(rng.integers(2**31)))


def _collect_samples(
    df: pd.DataFrame,
    mode: str,
    args: argparse.Namespace,
    rng: np.random.Generator,
    frac: float | None = None,
) -> tuple[pd.DataFrame, list[set]]:
    """Draw args.samples samples using the given mode and return a kappa DataFrame and index sets."""
    sample_frac = frac if frac is not None else args.sample_frac

    if mode == "stratified" and args.stratify_by not in df.columns:
        available = list(df.columns)
        raise ValueError(
            f"--stratify-by '{args.stratify_by}' not in columns: {available}"
        )

    rows: list[dict] = []
    index_sets: list[set] = []
    for i in range(1, args.samples + 1):
        if mode == "stratified":
            subset = _stratified_sample(df, args.stratify_by, sample_frac, rng)
        else:
            subset = _random_sample(df, sample_frac, rng)
        row = {"sample": f"Sample {i:>2}"}
        row.update(_kappa_row(subset))
        rows.append(row)
        index_sets.append(set(subset.index))

    return pd.DataFrame(rows).set_index("sample"), index_sets


def _diversity_stats(index_sets: list[set], total_n: int) -> dict:
    """Compute mean pairwise Jaccard similarity and unique row coverage across samples."""
    all_covered: set = set()
    jaccards: list[float] = []
    for i, s in enumerate(index_sets):
        all_covered |= s
        for j in range(i + 1, len(index_sets)):
            inter = len(s & index_sets[j])
            union = len(s | index_sets[j])
            jaccards.append(inter / union if union else 0.0)
    return {
        "mean_jaccard": float(np.mean(jaccards)) if jaccards else float("nan"),
        "coverage": len(all_covered) / total_n if total_n else 0.0,
    }


def _run_for_file(path: Path, args: argparse.Namespace, label: str) -> None:
    """Run the full kappa analysis for a single annotator file."""
    df = load(path)
    overall_row = _kappa_row(df)

    width = 60
    print("=" * width)
    print(f"  {label}")
    print(f"  File: {path}")
    print("=" * width)
    print()

    if getattr(args, "sweep", False):
        _run_sweep(df, overall_row, args)
        return

    if args.mode == "both":
        rng = np.random.default_rng(args.seed)
        try:
            strat_df, strat_sets = _collect_samples(df, "stratified", args, rng)
            rand_df, rand_sets = _collect_samples(df, "random", args, rng)
        except ValueError as e:
            print(f"[error] {e}")
            return
        _print_table(
            overall_row,
            strat_df,
            _diversity_stats(strat_sets, len(df)),
            args,
            mode_label="stratified",
        )
        print()
        _print_table(
            overall_row,
            rand_df,
            _diversity_stats(rand_sets, len(df)),
            args,
            mode_label="random",
        )
        print()
        _print_combined_summary(overall_row, strat_df, rand_df, args)
    else:
        rng = np.random.default_rng(args.seed)
        try:
            sample_df, index_sets = _collect_samples(df, args.mode, args, rng)
        except ValueError as e:
            print(f"[error] {e}")
            return
        _print_table(
            overall_row, sample_df, _diversity_stats(index_sets, len(df)), args
        )


def _build_classified(src: Path, dst: Path) -> None:
    """Convert raw annotation-two-annotators.csv to classified display labels and write dst."""
    df = load(src)
    out = df.copy()
    for col, mapping in _CLASSIFIED_COL_MAPS.items():
        if col not in out.columns:
            continue
        mapped = out[col].map(mapping)
        unmapped = out.loc[mapped.isna(), col].dropna()
        if not unmapped.empty:
            vals = unmapped.unique().tolist()
            print(f"  [warn] {col}: {unmapped.nunique()} unmapped value(s): {vals}")
        out[col] = mapped
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dst, index=False)
    print(f"Wrote {dst}  ({len(out)} rows, {len(out.columns)} columns)")


def run(_df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Compute overall and per-sample Cohen's kappa for both raw and classified annotator files."""
    _run_for_file(args.annotators, args, "Annotation Agreement")

    print()
    _build_classified(args.annotators, args.classified)
    print()
    _run_for_file(args.classified, args, "Classified Annotation Agreement")


def _fmt(v: float) -> str:
    return f"{v:>7.4f}" if not np.isnan(v) else "    nan"


def _seed_label(args: argparse.Namespace) -> str:
    return f"Seed: {args.seed}" if args.seed is not None else "Seed: random"


def _build_table_helpers(sample_df: pd.DataFrame) -> tuple:
    """Return shared layout helpers for table printing."""
    dim_labels = [d[0] for d in DIMENSIONS]
    col_w = {d: max(len(d), 7) for d in dim_labels}
    sample_w = max(len("Sample"), sample_df.index.str.len().max())
    n_w = 5

    def header_parts() -> str:
        parts = [f"{'Sample':<{sample_w}}", f"{'N':>{n_w}}"]
        for d in dim_labels:
            parts.append(f"{d:>{col_w[d]}}")
        return "  ".join(parts)

    def data_row(label: str, n: int | str, scores: dict) -> str:
        n_str = str(n) if not isinstance(n, float) else f"{n:.0f}"
        parts = [f"{label:<{sample_w}}", f"{n_str:>{n_w}}"]
        for d in dim_labels:
            parts.append(f"{_fmt(scores[d]):>{col_w[d]}}")
        return "  ".join(parts)

    return col_w, sample_w, n_w, header_parts, data_row


def _print_table(
    overall_row: dict,
    sample_df: pd.DataFrame,
    diversity: dict,
    args: argparse.Namespace,
    mode_label: str | None = None,
) -> None:
    dim_labels = [d[0] for d in DIMENSIONS]
    _, _, _, header_parts, data_row = _build_table_helpers(sample_df)

    header = header_parts()
    sep = "─" * len(header)

    effective_mode = mode_label or args.mode
    mode_info = f"Mode: {effective_mode}"
    if effective_mode == "stratified":
        mode_info += f"  |  Stratify-by: {args.stratify_by}"
    mode_info += f"  |  Sample frac: {args.sample_frac:.0%}  |  N samples: {args.samples}  |  {_seed_label(args)}"

    print("=== Cohen's Kappa: Inter-Annotator Agreement ===\n")
    print(mode_info)
    print()

    print(header)
    print(sep)
    print(data_row("Overall", overall_row[f"_n_{dim_labels[0]}"], overall_row))
    print(sep)

    for sample_label, row in sample_df.iterrows():
        n_valid = int(row[f"_n_{dim_labels[0]}"])
        scores = {d: row[d] for d in dim_labels}
        print(data_row(str(sample_label), n_valid, scores))

    print(sep)

    means = {d: sample_df[d].mean() for d in dim_labels}
    stds = {d: sample_df[d].std() for d in dim_labels}
    avg_n = int(sample_df[f"_n_{dim_labels[0]}"].mean())

    print(data_row("Mean", avg_n, means))
    print(data_row("Std ", "—", stds))
    print(sep)

    jaccard_val = diversity["mean_jaccard"]
    jaccard_str = f"{jaccard_val:.4f}" if not np.isnan(jaccard_val) else "nan"
    print(
        f"  Sample diversity  |  Mean pairwise overlap: {jaccard_str}  |  Row coverage: {diversity['coverage']:.1%}"
    )


def _print_combined_summary(
    overall_row: dict,
    stratified_df: pd.DataFrame,
    random_df: pd.DataFrame,
    args: argparse.Namespace,
) -> None:
    """Print a side-by-side mean/std comparison of stratified vs random sampling."""
    dim_labels = [d[0] for d in DIMENSIONS]
    col_w = {d: max(len(d), 7) for d in dim_labels}
    stat_w = max(col_w[d] for d in dim_labels)
    mode_w = max(len("stratified"), len("random"), len("Sampling Mode"))
    n_w = 5

    def stat_row(label: str, n: int | str, scores: dict) -> str:
        n_str = str(n) if not isinstance(n, float) else f"{n:.0f}"
        parts = [f"{label:<{mode_w}}", f"{n_str:>{n_w}}"]
        for d in dim_labels:
            parts.append(f"{_fmt(scores[d]):>{stat_w}}")
        return "  ".join(parts)

    header_parts = [f"{'Sampling Mode':<{mode_w}}", f"{'N':>{n_w}}"]
    for d in dim_labels:
        header_parts.append(f"{d:>{stat_w}}")
    header = "  ".join(header_parts)
    sep = "─" * len(header)

    print("=== Combined Summary: Stratified vs Random ===\n")
    print(
        f"Sample frac: {args.sample_frac:.0%}  |  N samples: {args.samples}  |  {_seed_label(args)}\n"
    )

    print(header)
    print(sep)
    print(stat_row("Overall", overall_row[f"_n_{dim_labels[0]}"], overall_row))
    print(sep)

    for label, sdf in [("stratified", stratified_df), ("random", random_df)]:
        means = {d: sdf[d].mean() for d in dim_labels}
        stds = {d: sdf[d].std() for d in dim_labels}
        avg_n = int(sdf[f"_n_{dim_labels[0]}"].mean())
        print(stat_row(f"{label} mean", avg_n, means))
        print(stat_row(f"{label} std ", "—", stds))
        if label == "stratified":
            print(sep)

    print(sep)


def _sweep_collect(
    df: pd.DataFrame,
    mode: str,
    fracs: list[float],
    args: argparse.Namespace,
    rng: np.random.Generator,
) -> list[dict]:
    """Collect sweep stats for a single mode across all fracs."""
    dim_labels = [d[0] for d in DIMENSIONS]
    rows: list[dict] = []
    for frac in fracs:
        sample_df, index_sets = _collect_samples(df, mode, args, rng, frac=frac)
        div = _diversity_stats(index_sets, len(df))
        row: dict = {
            "frac": frac,
            "mode": mode,
            "avg_n": int(sample_df[f"_n_{dim_labels[0]}"].mean()),
            "overlap": div["mean_jaccard"],
            "coverage": div["coverage"],
        }
        for d in dim_labels:
            row[f"mean_{d}"] = sample_df[d].mean()
            row[f"std_{d}"] = sample_df[d].std()
        rows.append(row)
    return rows


def _print_single_sweep(
    overall_row: dict,
    rows: list[dict],
    mode: str,
    args: argparse.Namespace,
) -> None:
    """Print the sweep table for a single sampling mode."""
    dim_labels = [d[0] for d in DIMENSIONS]
    frac_w, n_w, stat_w = 6, 6, 9
    overlap_w, cov_w = 9, 9

    dim_cols = [(d, f"{d[:6]}_mean", f"{d[:6]}_std") for d in dim_labels]

    parts: list[str] = [
        f"{'frac':>{frac_w}}",
        f"{'avg_n':>{n_w}}",
        f"{'overlap':>{overlap_w}}",
        f"{'coverage':>{cov_w}}",
    ]
    for _, mh, sh in dim_cols:
        parts += [f"{mh:>{stat_w}}", f"{sh:>{stat_w}}"]
    header = "  ".join(parts)
    sep = "─" * len(header)

    mode_info = f"Mode: {mode}"
    if mode == "stratified":
        mode_info += f"  |  Stratify-by: {args.stratify_by}"
    mode_info += f"  |  N samples: {args.samples}  |  {_seed_label(args)}"

    print("=== Sweep: sample_frac vs Kappa Stability ===\n")
    print(mode_info)
    print()
    print(header)
    print(sep)

    overall_n = overall_row[f"_n_{dim_labels[0]}"]
    op: list[str] = [
        f"{'overall':>{frac_w}}",
        f"{overall_n:>{n_w}}",
        f"{'—':>{overlap_w}}",
        f"{'—':>{cov_w}}",
    ]
    for d, _, _ in dim_cols:
        op += [f"{_fmt(overall_row[d]):>{stat_w}}", f"{'—':>{stat_w}}"]
    print("  ".join(op))
    print(sep)

    for r in rows:
        rp: list[str] = [
            f"{r['frac']:.0%}".rjust(frac_w),
            f"{r['avg_n']:>{n_w}}",
            f"{r['overlap']:.4f}".rjust(overlap_w),
            f"{r['coverage']:.1%}".rjust(cov_w),
        ]
        for d, _, _ in dim_cols:
            rp += [
                f"{_fmt(r[f'mean_{d}']):>{stat_w}}",
                f"{_fmt(r[f'std_{d}']):>{stat_w}}",
            ]
        print("  ".join(rp))

    print(sep)


def _print_sweep_pivot(
    overall_row: dict,
    strat_rows: list[dict],
    rand_rows: list[dict],
    args: argparse.Namespace,
) -> None:
    """Print combined pivot: dimensions × {mean, std} as rows, (mode × frac) as columns."""
    dim_labels = [d[0] for d in DIMENSIONS]
    fracs = [r["frac"] for r in strat_rows]

    val_w = 7
    col_sep = "  "
    div = "  │  "

    label_w = max(len(d) for d in dim_labels)
    sub_w = len("mean")
    label_col_w = label_w + len(col_sep) + sub_w

    n_fracs = len(fracs)
    mode_span = n_fracs * val_w + (n_fracs - 1) * len(col_sep)

    def frac_vals(rows: list[dict], dim: str, stat: str) -> str:
        return col_sep.join(f"{_fmt(r[f'{stat}_{dim}']):>{val_w}}" for r in rows)

    frac_header = col_sep.join(f"{f:.0%}".rjust(val_w) for f in fracs)
    indent = " " * (label_col_w + len(col_sep))
    overall_col = "overall".center(val_w)
    mode_line = (
        indent
        + overall_col
        + div
        + "stratified".center(mode_span)
        + div
        + "random".center(mode_span)
    )
    frac_line = indent + " " * val_w + div + frac_header + div + frac_header
    sep = "─" * (
        label_col_w + len(col_sep) + val_w + len(div) + mode_span + len(div) + mode_span
    )

    print("=== Sweep: Stratified vs Random Pivot ===\n")
    print(f"N samples: {args.samples}  |  {_seed_label(args)}\n")
    print(mode_line)
    print(frac_line)
    print(sep)

    dash = "      —"
    for i, dim in enumerate(dim_labels):
        if i > 0:
            print()
        mean_label = f"{dim:<{label_w}}{col_sep}{'mean':<{sub_w}}"
        std_label = f"{'':<{label_w}}{col_sep}{'std':<{sub_w}}"
        overall_mean = f"{_fmt(overall_row[dim]):>{val_w}}"
        print(
            f"{mean_label}{col_sep}{overall_mean}{div}{frac_vals(strat_rows, dim, 'mean')}{div}{frac_vals(rand_rows, dim, 'mean')}"
        )
        print(
            f"{std_label}{col_sep}{dash:>{val_w}}{div}{frac_vals(strat_rows, dim, 'std')}{div}{frac_vals(rand_rows, dim, 'std')}"
        )

    print(sep)


def _run_sweep(df: pd.DataFrame, overall_row: dict, args: argparse.Namespace) -> None:
    """Sweep sample_frac across [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8] and print summary tables."""
    fracs = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
    rng = np.random.default_rng(args.seed)

    if args.mode == "both":
        strat_rows = _sweep_collect(df, "stratified", fracs, args, rng)
        rand_rows = _sweep_collect(df, "random", fracs, args, rng)
        _print_single_sweep(overall_row, strat_rows, "stratified", args)
        print()
        _print_single_sweep(overall_row, rand_rows, "random", args)
        print()
        _print_sweep_pivot(overall_row, strat_rows, rand_rows, args)
    else:
        rows = _sweep_collect(df, args.mode, fracs, args, rng)
        _print_single_sweep(overall_row, rows, args.mode, args)


def register(subparsers) -> None:
    """Register the validate subcommand."""
    sub = subparsers.add_parser(
        "validate",
        help="Inter-annotator agreement via Cohen's kappa with stratified or random sampling",
    )
    sub.add_argument(
        "--annotators",
        type=Path,
        default=DEFAULT_ANNOTATORS,
        help="Path to annotation-two-annotators.csv",
    )
    sub.add_argument(
        "--classified",
        type=Path,
        default=DEFAULT_CLASSIFIED,
        help="Output path for the classified version (default: data/issues-two-annotators-classified.csv)",
    )
    sub.add_argument(
        "--mode",
        choices=["stratified", "random", "both"],
        default="stratified",
        help="Sampling mode: 'stratified' preserves repo proportions, 'random' is pure random, 'both' runs both and adds a combined summary (default: stratified)",
    )
    sub.add_argument(
        "--stratify-by",
        default="repo",
        metavar="COL",
        help="Column to stratify by when mode=stratified (default: repo)",
    )
    sub.add_argument(
        "--samples",
        type=int,
        default=30,
        help="Number of samples to draw (default: 30)",
    )
    sub.add_argument(
        "--sample-frac",
        type=float,
        default=0.5,
        help="Fraction of rows per stratum (or overall) per sample (default: 0.5)",
    )
    sub.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility (omit for non-deterministic runs)",
    )
    sub.add_argument(
        "--sweep",
        action="store_true",
        default=False,
        help="Sweep sample_frac across [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8] and show kappa stability (incompatible with --mode both)",
    )
    sub.set_defaults(func=run)
