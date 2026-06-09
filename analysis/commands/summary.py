"""summary command — print a high-level dataset overview to stdout."""

import argparse

import pandas as pd


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Print a high-level summary of the dataset to stdout."""
    print(f"Dataset: {len(df)} issues across {df['repo'].nunique()} repos\n")

    print("--- Issues per repo ---")
    print(df["repo"].value_counts().to_string())

    print("\n--- Lifecycle Stage distribution ---")
    print(df["Lifecycle Stage"].value_counts().to_string())

    print("\n--- Top 10 Root Causes ---")
    print(df["Root Cause"].value_counts().head(10).to_string())

    print("\n--- Top 10 Manifestations ---")
    print(df["Manifest"].value_counts().head(10).to_string())

    print("\n--- Substage distribution ---")
    print(df["Substage"].value_counts().to_string())


def register(subparsers) -> None:
    """Register the summary subcommand."""
    sub = subparsers.add_parser("summary", help="Print a high-level summary of the dataset")
    sub.set_defaults(func=run)
