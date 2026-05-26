import argparse
import json
from collections import defaultdict
from pathlib import Path

import pandas as pd

from analysis.config import (
    DEFAULT_OUTPUT_DIR,
    LIFECYCLE_STAGES,
    LIFECYCLE_SUBSTAGE_MAP,
    MANIFEST_GROUPS,
    ROOT_CAUSE_GROUPS,
)

DIMENSIONS = [
    ("Root Causes", "Root Cause", ROOT_CAUSE_GROUPS),
    ("Manifestations", "Manifest", MANIFEST_GROUPS),
]


def _issue_ref(row: pd.Series) -> str:
    return f"{row['repo']}#{row['Issue #']}"


def _build_hierarchy(df: pd.DataFrame, field: str, groups: dict) -> dict:
    all_issues = df.apply(_issue_ref, axis=1).tolist()

    by_value: dict[str, list] = defaultdict(list)
    for _, row in df.iterrows():
        by_value[row[field]].append(_issue_ref(row))

    children = {}
    for group_name, values in groups.items():
        group_issues = []
        group_children = {}
        for v in values:
            issues = by_value.get(v, [])
            if issues:
                group_children[v] = {"count": len(issues), "issues": issues}
                group_issues.extend(issues)
        children[group_name] = {
            "count": len(group_issues),
            "issues": group_issues,
            "children": group_children,
        }

    return {"count": len(all_issues), "issues": all_issues, "children": children}


def _build_lifecycle_hierarchy(
    df: pd.DataFrame,
    stage_field: str,
    substage_field: str,
    stages: dict,
    substage_map: dict,
) -> dict:
    all_issues = df.apply(_issue_ref, axis=1).tolist()

    by_stage: dict[str, list] = defaultdict(list)
    for _, row in df.iterrows():
        by_stage[row[stage_field]].append(row)

    children = {}
    for stage_raw, stage_label in stages.items():
        stage_rows = by_stage.get(stage_raw, [])
        if not stage_rows:
            continue

        by_substage: dict[str, list] = defaultdict(list)
        for row in stage_rows:
            by_substage[row[substage_field]].append(_issue_ref(row))

        substage_children = {}
        for label, sv in substage_map.get(stage_raw, {}).items():
            issues = by_substage.get(sv, [])
            if issues:
                substage_children[label] = {"count": len(issues), "issues": issues}

        stage_issues = [_issue_ref(r) for r in stage_rows]
        children[stage_label] = {
            "count": len(stage_issues),
            "issues": stage_issues,
            "children": substage_children,
        }

    return {"count": len(all_issues), "issues": all_issues, "children": children}


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    output = {
        dim_name: _build_hierarchy(df, field, groups)
        for dim_name, field, groups in DIMENSIONS
    }
    output["Lifecycle Stages"] = _build_lifecycle_hierarchy(
        df, "Lifecycle Stage", "Substage", LIFECYCLE_STAGES, LIFECYCLE_SUBSTAGE_MAP
    )

    out_path: Path = args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote {out_path}")
    for dim_name, node in output.items():
        print(f"\n{dim_name}  (total: {node['count']})")
        for stage_or_group, child in node["children"].items():
            print(f"  [{child['count']:3d}]  {stage_or_group}")
            if dim_name == "Lifecycle Stages":
                for substage, subchild in child["children"].items():
                    print(f"         [{subchild['count']:3d}]  {substage}")


def register(subparsers) -> None:
    sub = subparsers.add_parser(
        "taxonomy",
        help="Build collapsed taxonomy hierarchy JSON",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "taxonomy-hierarchy.json",
        help="Output path (default: output/taxonomy-hierarchy.json)",
    )
    sub.set_defaults(func=run)
