"""
group command — map raw annotation values to readable grouped labels.

Run this once against annotation-raw.csv to produce issues-classified.csv,
which is the default input for all other analysis commands.

Usage:
  python analyze.py --data data/annotation-raw.csv group
  ./run_all.sh          # runs group automatically if issues-classified.csv is absent
  ./run_all.sh --force-all  # always reclassify even if issues-classified.csv exists
"""

import argparse
from pathlib import Path

import pandas as pd

from analysis.config import DEFAULT_DATA_DIR
from analysis.data import DEFAULT_RAW_DATA, load
from analysis.commands.taxonomy import (
    ROOT_CAUSE_GROUPS,
    MANIFEST_GROUPS,
    LIFECYCLE_STAGES,
    LIFECYCLE_SUBSTAGE_MAP,
)

# Reverse maps: raw value → readable group/label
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

_COLUMN_MAPS = {
    "Root Cause": _RC_GROUP,
    "Manifest": _MANIFEST_GROUP,
    "Lifecycle Stage": LIFECYCLE_STAGES,
    "Substage": _SUBSTAGE_LABEL,
}


def _apply_mappings(out: pd.DataFrame, col_names: dict[str, str]) -> None:
    """Apply taxonomy mappings in-place, warning about any unmapped values.

    col_names maps logical dimension names to actual DataFrame column names.
    """
    for dim, col in col_names.items():
        if col not in out.columns:
            continue
        mapped = out[col].map(_COLUMN_MAPS[dim])
        unmapped = out.loc[mapped.isna(), col].dropna()
        if not unmapped.empty:
            vals = unmapped.unique().tolist()
            print(f"  [warn] {col}: {unmapped.nunique()} unmapped value(s): {vals}")
        out[col] = mapped


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Map raw annotation values to readable grouped labels and write the output CSV."""
    out = load(args.source).copy()

    _apply_mappings(out, {dim: dim for dim in _COLUMN_MAPS})

    out_path: Path = args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    print(f"Wrote {out_path}  ({len(out)} rows, {len(out.columns)} columns)")


def register(subparsers) -> None:
    """Register the group subcommand."""
    sub = subparsers.add_parser(
        "group",
        help="Export issues-classified.csv with broader group names and readable labels",
    )
    sub.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_RAW_DATA,
        help="Input raw CSV path (default: data/annotation-raw.csv)",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_DATA_DIR / "issues-classified.csv",
        help="Output path (default: data/issues-classified.csv)",
    )
    sub.set_defaults(func=run)
