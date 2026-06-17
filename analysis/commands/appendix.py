"""
appendix command — generate publication-ready appendix tables (Markdown).

Produces three tables in --output (default: output/appendix/):

  A. kappa_stability     — 20-80% bootstrap stability of Cohen's kappa,
                            computed on the raw two-annotator data.
  B. agent_labels        — agent-related GitHub issue labels per repository.
  C. lifecycle_origin    — issue counts by Lifecycle Stage / Substage per
                            repository, with row totals.

Usage:
  python analyze.py appendix
  python analyze.py appendix --output output/appendix --seed 42 --samples 30
"""

import argparse
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd

from analysis.config import (
    DEFAULT_OUTPUT_DIR,
    LIFECYCLE_STAGES,
    LIFECYCLE_SUBSTAGE_MAP,
    MANIFEST_GROUPS,
    ROOT_CAUSE_GROUPS,
)
from analysis.data import load
from analysis.commands.validate import (
    DEFAULT_ANNOTATORS,
    DIMENSIONS,
    _kappa_row,
    _sweep_collect,
)

FRACS = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]

DIM_DISPLAY: dict[str, str] = {
    "Root Cause": "Root Cause",
    "Manifest": "Manifestation",
    "Lifecycle Stage": "Lifecycle (Stage)",
    "Substage": "Lifecycle (Substage)",
}

REPO_LABELS: dict[str, str] = {
    "google-gemini/gemini-cli": "Gemini CLI",
    "langgenius/dify": "Dify",
    "mastra-ai/mastra": "Mastra",
    "microsoft/agent-framework": "Agent Framework",
    "microsoft/autogen": "AutoGen",
    "microsoft/semantic-kernel": "Semantic Kernel",
}

AGENT_LABELS: dict[str, list[str]] = {
    "Gemini CLI": ["aiq/agent", "area/agent"],
    "Dify": ["feat:tools", "feat:agent"],
    "Mastra": ["Agent Network", "Agents", "Tools"],
    "Agent Framework": [
        "agent hosting",
        "agent memory",
        "agent middleware",
        "agent orchestration",
        "agent runtime",
        "agents",
    ],
    "AutoGen": ["tool-usage", "groups/team chat"],
    "Semantic Kernel": ["agents", "multi-agent"],
}


# ── Table builders ────────────────────────────────────────────────────────────


def _build_kappa_table(
    annotators: pd.DataFrame, samples: int, stratify_by: str, seed: int
) -> pd.DataFrame:
    """Build 20-80% bootstrap stability of Cohen's kappa."""
    dim_labels = [d[0] for d in DIMENSIONS]
    sweep_args = argparse.Namespace(samples=samples, stratify_by=stratify_by)
    rng = np.random.default_rng(seed)

    strat_rows = _sweep_collect(annotators, "stratified", FRACS, sweep_args, rng)
    rand_rows = _sweep_collect(annotators, "random", FRACS, sweep_args, rng)

    records = []
    for dim in dim_labels:
        for sampling_label, rows in (("Stratified", strat_rows), ("Random", rand_rows)):
            record = {"Dimension": DIM_DISPLAY[dim], "Sampling": sampling_label}
            for frac, row in zip(FRACS, rows):
                record[f"{frac:.0%}"] = (
                    f"{row[f'mean_{dim}']:.3f} ({row[f'std_{dim}']:.3f})"
                )
            records.append(record)

    return pd.DataFrame(records)


def _build_overall_kappa_table(annotators: pd.DataFrame) -> pd.DataFrame:
    """Build the overall (full-sample) Cohen's kappa table, one row per dimension."""
    overall_row = _kappa_row(annotators)
    records = []
    for label, _, _ in DIMENSIONS:
        records.append(
            {
                "Dimension": DIM_DISPLAY[label],
                "Kappa": f"{overall_row[label]:.3f}",
                "N": overall_row[f"_n_{label}"],
            }
        )
    return pd.DataFrame(records)


def _build_agent_labels_table() -> pd.DataFrame:
    """Build the agent-related issue labels table."""
    return pd.DataFrame(
        {"Repository": repo, "Issue Labels": ", ".join(labels)}
        for repo, labels in AGENT_LABELS.items()
    )


def _build_category_origin_table(
    df: pd.DataFrame, col: str, groups: dict[str, list[str]]
) -> pd.DataFrame:
    """Build an origin table: counts by category group per repository."""
    work = df.copy()
    work["Repo"] = work["repo"].map(REPO_LABELS)
    repo_cols = list(REPO_LABELS.values())

    pivot = work.pivot_table(
        index=col,
        columns="Repo",
        values="Issue #",
        aggfunc="count",
        fill_value=0,
    ).reindex(columns=repo_cols, fill_value=0)

    rows = []
    for group_label in groups:
        if group_label not in pivot.index:
            continue
        counts = cast(pd.Series, pivot.loc[group_label])
        record: dict[str, object] = {col: group_label}
        for repo_col in repo_cols:
            record[repo_col] = int(counts[repo_col])
        record["Total"] = int(counts.sum())
        rows.append(record)

    return pd.DataFrame(rows)


def _build_lifecycle_origin_table(df: pd.DataFrame) -> pd.DataFrame:
    """Build the Lifecycle Origin table: counts by Stage/Substage per repository."""
    work = df.copy()
    work["Repo"] = work["repo"].map(REPO_LABELS)
    repo_cols = list(REPO_LABELS.values())

    pivot = work.pivot_table(
        index=["Lifecycle Stage", "Substage"],
        columns="Repo",
        values="Issue #",
        aggfunc="count",
        fill_value=0,
    ).reindex(columns=repo_cols, fill_value=0)

    rows = []
    for stage_raw, stage_label in LIFECYCLE_STAGES.items():
        for substage_label in LIFECYCLE_SUBSTAGE_MAP.get(stage_raw, {}):
            key = (stage_label, substage_label)
            if key not in pivot.index:
                continue
            counts = cast(pd.Series, pivot.loc[key])
            record: dict[str, object] = {
                "Stage": stage_label,
                "Substage": substage_label,
            }
            for col in repo_cols:
                record[col] = int(counts[col])
            record["Total"] = int(counts.sum())
            rows.append(record)

    return pd.DataFrame(rows)


# ── Rendering ─────────────────────────────────────────────────────────────────

_ALIGN_MARKERS = {"l": ":---", "c": ":---:", "r": "---:"}


def _collapse_repeated(values: list) -> list:
    """Blank out consecutive repeats of a value, keeping only the first occurrence."""
    out = []
    prev = None
    for v in values:
        if v == prev:
            out.append("")
        else:
            out.append(v)
            prev = v
    return out


def _markdown_table(df: pd.DataFrame, aligns: list[str]) -> str:
    """Render a DataFrame as a GitHub-flavored markdown table."""
    cols = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(_ALIGN_MARKERS[a] for a in aligns) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def _render_section(
    df: pd.DataFrame,
    aligns: list[str],
    title: str,
    collapse_col: str | None = None,
) -> str:
    """Render a single titled table section as markdown."""
    display = df.copy()
    if collapse_col is not None:
        display[collapse_col] = _collapse_repeated(display[collapse_col].tolist())
    return f"## {title}\n\n{_markdown_table(display, aligns)}\n"


def _write_table(
    df: pd.DataFrame,
    aligns: list[str],
    title: str,
    path: Path,
    collapse_col: str | None = None,
    extra_sections: list[tuple[str, pd.DataFrame, list[str]]] | None = None,
) -> None:
    """Write a table to <path>.md, optionally followed by additional titled sections."""
    sections = [_render_section(df, aligns, title, collapse_col)]
    for extra_title, extra_df, extra_aligns in extra_sections or []:
        sections.append(_render_section(extra_df, extra_aligns, extra_title))

    md_path = path.with_suffix(".md")
    md_path.write_text("\n".join(sections))
    print(f"  Wrote: {md_path}")


# ── Command entry point ───────────────────────────────────────────────────────


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Generate all appendix tables as Markdown."""
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    annotators = load(args.annotators)
    if args.exclude_repos:
        annotators = annotators[~annotators["repo"].isin(args.exclude_repos)]
    kappa_table = _build_kappa_table(
        annotators, args.samples, args.stratify_by, args.seed
    )
    overall_kappa_table = _build_overall_kappa_table(annotators)
    _write_table(
        kappa_table,
        aligns=["l", "l"] + ["c"] * len(FRACS),
        title="20-80% Bootstrapping Stability (Cohen's Kappa)",
        path=output_dir / "kappa_stability",
        extra_sections=[
            (
                "Overall Cohen's Kappa (Full Sample)",
                overall_kappa_table,
                ["l", "c", "c"],
            )
        ],
    )

    labels_table = _build_agent_labels_table()
    _write_table(
        labels_table,
        aligns=["l", "l"],
        title="Agent-Related Issue Labels",
        path=output_dir / "agent_labels",
    )

    origin_table = _build_lifecycle_origin_table(df)
    n_repo_cols = len(REPO_LABELS)
    _write_table(
        origin_table,
        aligns=["l", "l"] + ["c"] * (n_repo_cols + 1),
        title="Lifecycle Origin",
        path=output_dir / "lifecycle_origin",
        collapse_col="Stage",
    )

    root_cause_table = _build_category_origin_table(df, "Root Cause", ROOT_CAUSE_GROUPS)
    _write_table(
        root_cause_table,
        aligns=["l"] + ["c"] * (n_repo_cols + 1),
        title="Root Cause Origin",
        path=output_dir / "root_cause_origin",
    )

    manifest_table = _build_category_origin_table(df, "Manifest", MANIFEST_GROUPS)
    _write_table(
        manifest_table,
        aligns=["l"] + ["c"] * (n_repo_cols + 1),
        title="Manifest Origin",
        path=output_dir / "manifest_origin",
    )

    print(f"\nDone. All tables written to: {output_dir}")


def register(subparsers) -> None:
    """Register the appendix subcommand."""
    sub = subparsers.add_parser(
        "appendix",
        help="Generate publication-ready appendix tables (Markdown)",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "appendix",
        help="Output directory (default: output/appendix)",
    )
    sub.add_argument(
        "--annotators",
        type=Path,
        default=DEFAULT_ANNOTATORS,
        help="Path to the raw two-annotator CSV used for the kappa stability sweep "
        "(default: data/annotation-two-annotators.csv)",
    )
    sub.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for the kappa bootstrap sweep (default: 42)",
    )
    sub.add_argument(
        "--samples",
        type=int,
        default=30,
        help="Number of bootstrap samples per fraction (default: 30)",
    )
    sub.add_argument(
        "--stratify-by",
        default="repo",
        metavar="COL",
        help="Column to stratify by for the stratified sampling mode (default: repo)",
    )
    sub.set_defaults(func=run)
