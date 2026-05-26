"""
association command — Market Basket Analysis (association rule mining).

Each row is treated as a "basket" of categorical traits.
Frequent item-sets are mined with the FP-growth algorithm, then association
rules are extracted and ranked by lift.

Outputs:
  stdout:  top-N rules table
  <output>/association_rules.csv   full rule set (filtered by min thresholds)
"""

import argparse
from pathlib import Path

import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

from analysis.config import ASSOCIATION, DEFAULT_OUTPUT_DIR


# ── Helpers ───────────────────────────────────────────────────────────────────


def _build_transactions(df: pd.DataFrame, cols: list[str]) -> list[list[str]]:
    """Convert each row into a list of 'col=value' tokens."""
    present = [c for c in cols if c in df.columns]
    transactions = []
    for _, row in df[present].iterrows():
        basket = [f"{col}={row[col]}" for col in present if pd.notna(row[col])]
        transactions.append(basket)
    return transactions


def _encode(transactions: list[list[str]]) -> pd.DataFrame:
    te = TransactionEncoder()
    te_array = te.fit_transform(transactions)
    return pd.DataFrame(te_array, columns=te.columns_)


# ── Print helpers ─────────────────────────────────────────────────────────────


def _print_rules(rules: pd.DataFrame, top_n: int, metric: str) -> None:
    rules_sorted = rules.sort_values(metric, ascending=False).head(top_n)
    print(f"\n{'=' * 80}")
    print(f"  TOP {top_n} ASSOCIATION RULES  (ranked by {metric})")
    print(f"  support ≥ {ASSOCIATION['min_support']}  |  confidence ≥ {ASSOCIATION['min_confidence']}  |  lift ≥ {ASSOCIATION['min_lift']}")
    print(f"{'=' * 80}")
    hdr = f"  {'Antecedent':<40} → {'Consequent':<30}  {'sup':>5}  {'conf':>5}  {'lift':>5}"
    print(hdr)
    print(f"  {'-' * 86}")
    for _, row in rules_sorted.iterrows():
        ant = ", ".join(sorted(row["antecedents"]))
        con = ", ".join(sorted(row["consequents"]))
        print(
            f"  {ant:<40}   {con:<30}"
            f"  {row['support']:>5.3f}  {row['confidence']:>5.3f}  {row['lift']:>5.2f}"
        )
    print()


# ── Command entry point ───────────────────────────────────────────────────────


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    cols = ASSOCIATION["basket_cols"]
    min_support = args.min_support
    min_confidence = args.min_confidence
    min_lift = args.min_lift
    top_n = args.top_n
    metric = args.metric

    print(f"Building transactions from columns: {cols}")
    transactions = _build_transactions(df, cols)
    print(f"  {len(transactions)} baskets ready.")

    print("Mining frequent item-sets (FP-growth)…")
    encoded = _encode(transactions)
    freq_sets = fpgrowth(encoded, min_support=min_support, use_colnames=True)
    print(f"  {len(freq_sets)} frequent item-sets found.")

    if freq_sets.empty:
        print("  No item-sets found at the current support threshold. Try lowering --min-support.")
        return

    print("Extracting association rules…")
    rules = association_rules(freq_sets, metric="confidence", min_threshold=min_confidence)
    rules = rules[rules["lift"] >= min_lift].copy()
    print(f"  {len(rules)} rules after filtering.")

    if rules.empty:
        print("  No rules passed the confidence/lift filters. Adjust thresholds and retry.")
        return

    _print_rules(rules, top_n, metric)

    out_path = output_dir / "association_rules.csv"
    export_cols = ["antecedents", "consequents", "support", "confidence", "lift",
                   "leverage", "conviction"]
    export_cols = [c for c in export_cols if c in rules.columns]
    rules_export = rules[export_cols].copy()
    rules_export["antecedents"] = rules_export["antecedents"].apply(lambda s: ", ".join(sorted(s)))
    rules_export["consequents"] = rules_export["consequents"].apply(lambda s: ", ".join(sorted(s)))
    rules_export = rules_export.sort_values(
        [metric, "antecedents", "consequents"], ascending=[False, True, True]
    )
    rules_export.to_csv(out_path, index=False)
    print(f"  Saved: {out_path}  ({len(rules_export)} rules)")

    print(f"\nDone. All files written to: {output_dir}")


def register(subparsers) -> None:
    """Register the association subcommand."""
    sub = subparsers.add_parser(
        "association",
        help="Market basket analysis — mine association rules from issue traits",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    sub.add_argument(
        "--min-support",
        type=float,
        default=ASSOCIATION["min_support"],
        metavar="F",
        help=f"Minimum item-set support as a fraction (default: {ASSOCIATION['min_support']})",
    )
    sub.add_argument(
        "--min-confidence",
        type=float,
        default=ASSOCIATION["min_confidence"],
        metavar="F",
        help=f"Minimum rule confidence (default: {ASSOCIATION['min_confidence']})",
    )
    sub.add_argument(
        "--min-lift",
        type=float,
        default=ASSOCIATION["min_lift"],
        metavar="F",
        help=f"Minimum lift (default: {ASSOCIATION['min_lift']})",
    )
    sub.add_argument(
        "--top-n",
        type=int,
        default=ASSOCIATION["top_n_rules"],
        metavar="N",
        help=f"Rules to print to stdout (default: {ASSOCIATION['top_n_rules']})",
    )
    sub.add_argument(
        "--metric",
        choices=["lift", "confidence", "support"],
        default=ASSOCIATION["metric"],
        help=f"Metric for ranking rules (default: {ASSOCIATION['metric']})",
    )
    sub.set_defaults(func=run)
