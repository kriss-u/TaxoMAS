"""
profile command — framework vulnerability profiling (comparative analysis per repo).

Groups the dataset by repo and builds a unique "signature" showing the top
Root Causes, Manifestations, and Lifecycle Stages for each framework.

Outputs:
  stdout:  per-repo ranked tables
  <output>/profile_<col>.pdf   heatmap showing top-N items × repo (% of repo total)
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from analysis.config import DEFAULT_OUTPUT_DIR, DPI, FONT, PROFILE


# ── Helpers ───────────────────────────────────────────────────────────────────


def _slug(col: str) -> str:
    return col.lower().replace(" ", "_")


def _short_repo(repo: str) -> str:
    """Strip the org prefix for display (microsoft/autogen → autogen)."""
    return repo.split("/")[-1] if "/" in repo else repo


def _repo_profile(df: pd.DataFrame, col: str, top_n: int) -> pd.DataFrame:
    """Return a (repo × category) pivot of row-normalised percentages."""
    counts = df.groupby(["repo", col]).size().reset_index(name="n")
    totals = counts.groupby("repo")["n"].transform("sum")
    counts["pct"] = counts["n"] / totals * 100

    pivot = counts.pivot(index="repo", columns=col, values="pct").fillna(0)

    global_order = df[col].value_counts().head(top_n).index.tolist()
    cols_present = [c for c in global_order if c in pivot.columns]
    pivot = pivot[cols_present]
    pivot.index = [_short_repo(r) for r in pivot.index]
    return pivot


# ── Plot ──────────────────────────────────────────────────────────────────────


def _plot_profile(pivot: pd.DataFrame, col: str, output_dir: Path) -> None:
    cfg = PROFILE
    fig, ax = plt.subplots(figsize=cfg["figsize"])

    sns.heatmap(
        pivot, ax=ax,
        cmap=cfg["cmap"],
        linewidths=0.5, linecolor="#dddddd",
        annot=True, fmt=".1f",
        annot_kws={"size": FONT["annot"] + 3},
        cbar_kws={"label": "% of repo issues", "shrink": 0.6},
        vmin=0,
        square=True,
    )
    ax.set_title(
        f"Framework Vulnerability Profile — {col}  (% of each repo's issues)",
        fontsize=FONT["title"], fontfamily=FONT["family"], pad=14,
    )
    ax.set_xlabel(col, fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.set_ylabel("Repository", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
    ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0)
    plt.xticks(ha="right")
    plt.tight_layout()

    path = output_dir / f"profile_{_slug(col)}.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ── stdout table ──────────────────────────────────────────────────────────────


def _print_profile(df: pd.DataFrame, col: str, top_n: int, min_issues: int) -> None:
    print(f"\n{'=' * 70}")
    print(f"  FRAMEWORK PROFILE — {col}  (top {top_n} per repo)")
    print(f"{'=' * 70}")

    for repo, grp in df.groupby("repo"):
        if len(grp) < min_issues:
            continue
        top = grp[col].value_counts().head(top_n)
        print(f"\n  {repo}  ({len(grp)} issues)")
        for item, count in top.items():
            pct = count / len(grp) * 100
            print(f"    {str(item):<42}  {count:>4}  ({pct:4.1f}%)")
    print()


# ── Command entry point ───────────────────────────────────────────────────────


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    cols = PROFILE["cols"]
    top_n = args.top_n
    min_issues = args.min_issues

    repo_sizes = df["repo"].value_counts()
    kept_repos = repo_sizes[repo_sizes >= min_issues].index
    df_filtered = df[df["repo"].isin(kept_repos)].copy()

    excluded = set(df["repo"].unique()) - set(kept_repos)
    if excluded:
        print(f"  Excluded repos with < {min_issues} issues: {', '.join(sorted(excluded))}")

    for col in cols:
        if col not in df_filtered.columns:
            print(f"  Skipping '{col}' — column not found.")
            continue
        _print_profile(df_filtered, col, top_n, min_issues)
        pivot = _repo_profile(df_filtered, col, top_n)
        _plot_profile(pivot, col, output_dir)

    print(f"\nDone. All files written to: {output_dir}")


def register(subparsers) -> None:
    """Register the profile subcommand."""
    sub = subparsers.add_parser(
        "profile",
        help="Framework vulnerability profiling — compare repos by Root Cause / Manifest / Stage",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    sub.add_argument(
        "--top-n",
        type=int,
        default=PROFILE["top_n"],
        metavar="N",
        help=f"Top-N items per column per repo (default: {PROFILE['top_n']})",
    )
    sub.add_argument(
        "--min-issues",
        type=int,
        default=PROFILE["min_issues"],
        metavar="N",
        help=f"Exclude repos with fewer than N issues (default: {PROFILE['min_issues']})",
    )
    sub.set_defaults(func=run)
