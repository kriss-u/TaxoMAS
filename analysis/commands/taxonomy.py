"""Build collapsed taxonomy hierarchy JSON from classified issue data."""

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
    """Return a canonical repo#number reference for an issue row."""
    return f"{row['repo']}#{row['Issue #']}"


def _build_hierarchy(df: pd.DataFrame, field: str, groups: dict) -> dict:
    """Build a two-level hierarchy node grouping issues by a categorical field."""
    all_issues = df.apply(_issue_ref, axis=1).tolist()

    by_value: dict[str, list] = defaultdict(list)
    for _, row in df.iterrows():
        by_value[row[field]].append(_issue_ref(row))

    children = {}
    for group_name in groups:
        group_issues = by_value.get(group_name, [])
        if group_issues:
            children[group_name] = {
                "count": len(group_issues),
                "issues": group_issues,
                "children": {},
            }

    return {"count": len(all_issues), "issues": all_issues, "children": children}


def _build_substage_children(
    stage_rows: list,
    substage_field: str,
    labels: list,
) -> tuple[list, dict]:
    """Return (stage_issue_refs, substage_children_dict) for a set of stage rows."""
    by_substage: dict[str, list] = defaultdict(list)
    for row in stage_rows:
        by_substage[row[substage_field]].append(_issue_ref(row))

    substage_children = {
        label: {"count": len(issues), "issues": issues}
        for label in labels
        if (issues := by_substage.get(label, []))
    }
    return [_issue_ref(r) for r in stage_rows], substage_children


def _build_repo_hierarchy(df: pd.DataFrame) -> dict:
    """Build a hierarchy node with per-repo taxonomy breakdowns."""
    all_issues = df.apply(_issue_ref, axis=1).tolist()

    children = {}
    for repo, repo_df in sorted(df.groupby("repo")):
        repo_issues = repo_df.apply(_issue_ref, axis=1).tolist()
        children[repo] = {
            "count": len(repo_issues),
            "issues": repo_issues,
            "Root Causes": _build_hierarchy(repo_df, "Root Cause", ROOT_CAUSE_GROUPS),
            "Manifestations": _build_hierarchy(repo_df, "Manifest", MANIFEST_GROUPS),
            "Lifecycle Stages": _build_lifecycle_hierarchy(
                repo_df,
                "Lifecycle Stage",
                "Substage",
                LIFECYCLE_STAGES,
                LIFECYCLE_SUBSTAGE_MAP,
            ),
        }
    return {"count": len(all_issues), "issues": all_issues, "children": children}


def _build_lifecycle_hierarchy(
    df: pd.DataFrame,
    stage_field: str,
    substage_field: str,
    stages: dict,
    substage_map: dict,
) -> dict:
    """Build a three-level hierarchy node for lifecycle stages and their substages."""
    all_issues = df.apply(_issue_ref, axis=1).tolist()

    by_stage: dict[str, list] = defaultdict(list)
    for _, row in df.iterrows():
        by_stage[row[stage_field]].append(row)

    children = {}
    for stage_raw, stage_label in stages.items():
        stage_rows = by_stage.get(stage_label, [])
        if not stage_rows:
            continue
        stage_issues, substage_children = _build_substage_children(
            stage_rows, substage_field, list(substage_map.get(stage_raw, {}))
        )
        children[stage_label] = {
            "count": len(stage_issues),
            "issues": stage_issues,
            "children": substage_children,
        }

    return {"count": len(all_issues), "issues": all_issues, "children": children}


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Build and write taxonomy hierarchy JSON for all dimensions."""
    output = {
        dim_name: _build_hierarchy(df, field, groups)
        for dim_name, field, groups in DIMENSIONS
    }
    output["Lifecycle Stages"] = _build_lifecycle_hierarchy(
        df, "Lifecycle Stage", "Substage", LIFECYCLE_STAGES, LIFECYCLE_SUBSTAGE_MAP
    )
    output["Repositories"] = _build_repo_hierarchy(df)

    out_path: Path = args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote {out_path}")
    global_dims = [(k, v) for k, v in output.items() if k != "Repositories"]
    for dim_name, node in global_dims:
        print(f"\n{dim_name}  (total: {node['count']})")
        for group, child in node["children"].items():
            print(f"  [{child['count']:3d}]  {group}")
            if dim_name == "Lifecycle Stages":
                for substage, subchild in child["children"].items():
                    print(f"         [{subchild['count']:3d}]  {substage}")

    repo_node = output["Repositories"]
    print(f"\nRepositories  (total: {repo_node['count']})")
    for repo, repo_child in repo_node["children"].items():
        print(f"\n  {repo}  [{repo_child['count']}]")
        for dim_name in ("Root Causes", "Manifestations", "Lifecycle Stages"):
            dim_node = repo_child[dim_name]
            print(f"    {dim_name}:")
            for group, child in dim_node["children"].items():
                print(f"      [{child['count']:3d}]  {group}")
                if dim_name == "Lifecycle Stages":
                    for substage, subchild in child["children"].items():
                        print(f"             [{subchild['count']:3d}]  {substage}")


def register(subparsers) -> None:
    """Register the taxonomy subcommand."""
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
