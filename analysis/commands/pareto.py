"""
pareto command — frequency distribution and Pareto (80/20) analysis.

Outputs:
  <output>/pareto_<col>.pdf   one chart per analysed column
  stdout: ranked frequency tables with cumulative % and Pareto cut-off
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from analysis.config import DEFAULT_OUTPUT_DIR, DPI, FONT, PARETO


# ── Helpers ───────────────────────────────────────────────────────────────────


def _slug(col: str) -> str:
    return col.lower().replace(" ", "_")


def _pareto_table(series: pd.Series, top_n: int) -> pd.DataFrame:
    counts = series.value_counts().head(top_n)
    total = series.value_counts().sum()
    pct = counts / total * 100
    cum_pct = pct.cumsum()
    return pd.DataFrame({"count": counts, "pct": pct.round(1), "cum_pct": cum_pct.round(1)})


def _pareto_cutoff_idx(cum_pct: pd.Series, threshold: float) -> int:
    """Return the 0-based index of the first category that hits *threshold* %."""
    crossed = cum_pct[cum_pct >= threshold]
    return int(crossed.index.get_loc(crossed.index[0])) if len(crossed) else len(cum_pct) - 1


# ── Plot ──────────────────────────────────────────────────────────────────────


def _annotate_bars(ax: plt.Axes, rects) -> None:
    """Write count labels above each bar."""
    for rect in rects:
        h = rect.get_height()
        ax.text(
            rect.get_x() + rect.get_width() / 2, h + 0.3,
            str(int(h)),
            ha="center", va="bottom",
            fontsize=max(FONT["annot"] - 1, 6),
            fontfamily=FONT["family"],
        )


def _plot_pareto(table: pd.DataFrame, col: str, threshold: int, output_dir: Path) -> None:
    """Render a dual-axis bar + cumulative-% chart and save to PDF."""
    fig, ax1 = plt.subplots(figsize=PARETO["figsize"])

    labels = [str(lbl) for lbl in table.index]
    positions = range(len(labels))
    rects = ax1.bar(positions, table["count"], color=PARETO["bar_color"], zorder=2, label="Count")
    _annotate_bars(ax1, rects)

    ax1.set_ylabel("Issue Count", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax1.set_xticks(list(positions))
    ax1.set_xticklabels(labels, rotation=45, ha="right", fontsize=FONT["tick"])
    ax1.tick_params(axis="y", labelsize=FONT["tick"])
    ax1.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    ax1.grid(axis="y", linestyle="--", linewidth=0.4, alpha=0.6, zorder=1)

    ax2 = ax1.twinx()
    ax2.plot(list(positions), table["cum_pct"].values, color=PARETO["line_color"],
             marker="o", markersize=4, linewidth=1.8, label="Cumulative %", zorder=3)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Cumulative %", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax2.tick_params(axis="y", labelsize=FONT["tick"])
    ax2.yaxis.set_major_formatter(mticker.PercentFormatter())

    cut = _pareto_cutoff_idx(table["cum_pct"], threshold)
    ax2.axhline(threshold, linestyle="--", linewidth=1.0,
                color=PARETO["line_color"], alpha=0.5, zorder=2)
    ax1.axvline(cut + 0.5, linestyle="--", linewidth=1.0,
                color=PARETO["line_color"], alpha=0.5, zorder=2)

    handles = ax1.get_legend_handles_labels()[0] + ax2.get_legend_handles_labels()[0]
    leg_labels = ax1.get_legend_handles_labels()[1] + ax2.get_legend_handles_labels()[1]
    ax1.legend(handles, leg_labels, fontsize=FONT["tick"], loc="upper right")

    ax1.set_title(
        f"Pareto Analysis — {col}  ({threshold}% threshold at rank {cut + 1})",
        fontsize=FONT["title"], fontfamily=FONT["family"], pad=12,
    )
    fig.tight_layout()

    path = output_dir / f"pareto_{_slug(col)}.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ── stdout table ──────────────────────────────────────────────────────────────


def _print_table(table: pd.DataFrame, col: str, threshold: int) -> None:
    cut = _pareto_cutoff_idx(table["cum_pct"], threshold)
    print(f"\n{'=' * 66}")
    print(f"  {col}  —  top {len(table)} categories")
    print(f"  {threshold}% of issues explained by the top {cut + 1} categories")
    print(f"{'=' * 66}")
    print(f"  {'Category':<38} {'Count':>6}  {'%':>6}  {'Cum%':>6}")
    print(f"  {'-' * 60}")
    for rank, (label, row) in enumerate(table.iterrows()):
        marker = " ◀" if rank == cut else ""
        print(
            f"  {str(label):<38} {int(row['count']):>6}"
            f"  {row['pct']:>5.1f}%  {row['cum_pct']:>5.1f}%{marker}"
        )
    print()


# ── Command entry point ───────────────────────────────────────────────────────


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Entry point for the pareto subcommand."""
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    cols = PARETO["cols"]
    top_n = args.top_n
    threshold = args.threshold

    for col in cols:
        if col not in df.columns:
            print(f"  Skipping '{col}' — column not found.")
            continue
        table = _pareto_table(df[col], top_n)
        _print_table(table, col, threshold)
        _plot_pareto(table, col, threshold, output_dir)

    print(f"\nDone. All files written to: {output_dir}")


def register(subparsers) -> None:
    """Register the pareto subcommand."""
    sub = subparsers.add_parser(
        "pareto",
        help="Frequency distribution and Pareto (80/20) analysis per category column",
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
        default=PARETO["top_n"],
        metavar="N",
        help=f"Max categories shown per plot (default: {PARETO['top_n']})",
    )
    sub.add_argument(
        "--threshold",
        type=int,
        default=PARETO["threshold_pct"],
        metavar="PCT",
        help=f"Pareto cumulative %% threshold to highlight (default: {PARETO['threshold_pct']})",
    )
    sub.set_defaults(func=run)
