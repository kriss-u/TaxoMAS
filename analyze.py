"""
Analyze agentic framework issue annotations
"""

import argparse
import sys
from pathlib import Path

from analysis import commands
from analysis.data import DEFAULT_DATA, load


def build_parser() -> argparse.ArgumentParser:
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

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True
    commands.register(subparsers)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.data.exists():
        print(f"Error: data file not found: {args.data}", file=sys.stderr)
        sys.exit(1)

    df = load(args.data)
    args.func(df, args)


if __name__ == "__main__":
    main()
