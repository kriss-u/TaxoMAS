"""
Analyze agentic framework issue annotations
"""

import argparse
import sys
from pathlib import Path

from analysis import commands
from analysis.data import DEFAULT_DATA, load


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser with all subcommands registered."""
    parser = argparse.ArgumentParser(
        description="Analyze agentic framework issue annotations.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="Path to the CSV file (default: data/issues-classified.csv)",
    )
    parser.add_argument(
        "--exclude-repos",
        action="append",
        metavar="REPO",
        default=[],
        help="Repo name to exclude from analysis (repeat for multiple)",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True
    commands.register(subparsers)

    return parser


def main() -> None:
    """Parse args, optionally filter repos, and dispatch to the selected command."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.data.exists():
        print(f"Error: data file not found: {args.data}", file=sys.stderr)
        sys.exit(1)

    df = load(args.data)

    if args.exclude_repos:
        unknown = set(args.exclude_repos) - set(df["repo"].unique())
        if unknown:
            print(f"Warning: unknown repos (will be ignored): {sorted(unknown)}", file=sys.stderr)
        df = df[~df["repo"].isin(args.exclude_repos)]
        print(f"Excluding repos: {args.exclude_repos}  ({len(df)} rows remaining)", file=sys.stderr)

    args.func(df, args)


if __name__ == "__main__":
    main()
