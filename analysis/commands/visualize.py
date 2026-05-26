"""
visualize command — causal-relationship PDFs at 300 DPI.

Outputs:
  <output>/sankey_causal_flow.pdf    Sankey in configurable layer order
  <output>/heatmap_rc_manifest.pdf   Root Cause × Manifest co-occurrence
  <output>/heatmap_stage_manifest.pdf Lifecycle Stage × Manifest co-occurrence
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
import seaborn as sns

from analysis.config import DPI, FONT, HEATMAP, SANKEY, DEFAULT_OUTPUT_DIR


# ─── Sankey ──────────────────────────────────────────────────────────────────

def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


_DF_COL = {
    "stage":      "Lifecycle Stage",
    "root_cause": "Root Cause",
    "manifest":   "Manifest",
}

VALID_ORDER_KEYS = set(_DF_COL)


def _resolve_layers(
    order: list[str],
) -> tuple[list[str], list[str], list[str]]:
    """Return (df_columns, display_labels, hex_colors) for each key in order."""
    col_colors = SANKEY["col_colors"]
    col_labels = SANKEY["col_labels"]
    cols, labels, colors = [], [], []
    for key in order:
        cols.append(_DF_COL[key])
        labels.append(col_labels[key])
        colors.append(col_colors[key])
    return cols, labels, colors


def _barycenter_order(
    layer_cols: list[str],
    layer_values: list[list],
    df2: pd.DataFrame,
    rc_idx: int | None,
) -> list[list]:
    """
    Reorder nodes within each layer using the barycenter heuristic.

    For each layer after the first, every node is assigned a score equal to
    the weighted average position of its neighbours in the previous layer.
    Sorting by that score minimises edge crossings.  A forward pass followed
    by a backward pass gives a better result than a single sweep.
    """
    ordered = [list(v) for v in layer_values]

    # Layer 0: high-frequency nodes at the top so the heaviest flows are central
    freq0 = df2[layer_cols[0]].value_counts()
    ordered[0] = sorted(ordered[0], key=lambda v: -freq0.get(v, 0))

    def _sweep_forward(layers: list[list]) -> list[list]:
        result = [layers[0]]
        for i in range(1, len(layer_cols)):
            src_col, tgt_col = layer_cols[i - 1], layer_cols[i]
            pos = {v: idx for idx, v in enumerate(result[i - 1])}
            counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")

            def score(node: str, _counts=counts, _tgt=tgt_col, _src=src_col, _pos=pos) -> float:
                nbrs = _counts[_counts[_tgt] == node]
                if nbrs.empty:
                    return float("inf")
                total = nbrs["n"].sum()
                return sum(_pos.get(r[_src], 0) * r["n"] for _, r in nbrs.iterrows()) / total

            result.append(sorted(layers[i], key=score))
        return result

    def _sweep_backward(layers: list[list]) -> list[list]:
        result: list[list] = [[] for _ in layers]
        result[-1] = layers[-1]
        for i in range(len(layer_cols) - 2, -1, -1):
            src_col, tgt_col = layer_cols[i], layer_cols[i + 1]
            pos = {v: idx for idx, v in enumerate(result[i + 1])}
            counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")

            def score(node: str, _counts=counts, _src=src_col, _tgt=tgt_col, _pos=pos) -> float:
                nbrs = _counts[_counts[_src] == node]
                if nbrs.empty:
                    return float("inf")
                total = nbrs["n"].sum()
                return sum(_pos.get(r[_tgt], 0) * r["n"] for _, r in nbrs.iterrows()) / total

            result[i] = sorted(layers[i], key=score)
        return result

    ordered = _sweep_forward(ordered)
    ordered = _sweep_backward(ordered)
    ordered = _sweep_forward(ordered)

    # "other" always sinks to the bottom of the root-cause layer
    if rc_idx is not None and "other" in ordered[rc_idx]:
        ordered[rc_idx].remove("other")
        ordered[rc_idx].append("other")

    return ordered


def _compute_important_links(
    df2: pd.DataFrame,
    layer_cols: list[str],
    mode: str,
    top_n_paths: int,
    pareto_pct: float,
    min_lift: float,
) -> set[tuple] | None:
    """
    Return a set of (src_col, src_val, tgt_col, tgt_val) tuples identifying links
    that belong to "important" paths, or None when no highlighting is requested.

    top_n  — top N full paths by issue count; all links in those paths are highlighted.
    pareto — same as top_n but the cutoff is when cumulative count reaches pareto_pct%
             of total issues.
    surprise — pairwise: any link whose observed/expected ratio (lift) >= min_lift.
    """
    if mode == "none":
        return None

    if mode in ("top_n", "pareto"):
        paths = df2.groupby(layer_cols).size().reset_index(name="n")
        paths = paths.sort_values("n", ascending=False).reset_index(drop=True)

        if mode == "top_n":
            selected = paths.head(top_n_paths)
        else:
            threshold = paths["n"].sum() * (pareto_pct / 100)
            cumsum = paths["n"].cumsum()
            cutoff = int((cumsum < threshold).sum()) + 1
            selected = paths.head(max(cutoff, 1))

        important: set[tuple] = set()
        for _, row in selected.iterrows():
            for src_col, tgt_col in zip(layer_cols, layer_cols[1:]):
                important.add((src_col, row[src_col], tgt_col, row[tgt_col]))
        return important

    if mode == "surprise":
        total = len(df2)
        important = set()
        for src_col, tgt_col in zip(layer_cols, layer_cols[1:]):
            src_freq = df2[src_col].value_counts() / total
            tgt_freq = df2[tgt_col].value_counts() / total
            counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")
            for _, row in counts.iterrows():
                p_src = src_freq.get(row[src_col], 1e-9)
                p_tgt = tgt_freq.get(row[tgt_col], 1e-9)
                lift = (row["n"] / total) / (p_src * p_tgt)
                if lift >= min_lift:
                    important.add((src_col, row[src_col], tgt_col, row[tgt_col]))
        return important

    raise ValueError(f"Unknown highlight mode: {mode!r}. Choose: none, top_n, pareto, surprise")


def _build_nodes_and_links(
    df2: pd.DataFrame,
    layer_cols: list[str],
    layer_colors: list[str],
    rc_idx: int | None,
    important_links: set[tuple] | None,
) -> tuple[list, list, list, list, list, list]:
    """Return (node_labels, node_colors, sources, targets, values, link_colors)."""
    layer_values = [sorted(df2[col].unique().tolist()) for col in layer_cols]

    node_index: dict[tuple[int, str], int] = {}
    nodes: list[dict] = []
    for layer_i, vals in enumerate(layer_values):
        for v in vals:
            node_index[(layer_i, v)] = len(nodes)
            nodes.append({"label": v, "layer": layer_i})

    sources, targets, values, link_colors = [], [], [], []
    highlighted_node_indices: set[int] = set()
    highlighting = important_links is not None
    for pair_i, (src_col, tgt_col) in enumerate(zip(layer_cols, layer_cols[1:])):
        vivid = _hex_to_rgba(layer_colors[pair_i], SANKEY["highlight_opacity"] if highlighting else SANKEY["link_opacity"])
        ghost = SANKEY["ghost_link_color"]
        counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")
        for _, row in counts.iterrows():
            is_important = not highlighting or (src_col, row[src_col], tgt_col, row[tgt_col]) in important_links
            src_idx = node_index[(pair_i, row[src_col])]
            tgt_idx = node_index[(pair_i + 1, row[tgt_col])]
            sources.append(src_idx)
            targets.append(tgt_idx)
            values.append(row["n"])
            link_colors.append(vivid if is_important else ghost)
            if is_important:
                highlighted_node_indices.add(src_idx)
                highlighted_node_indices.add(tgt_idx)

    node_labels = [
        n["label"] if (not highlighting or i in highlighted_node_indices) else ""
        for i, n in enumerate(nodes)
    ]
    node_colors = [layer_colors[n["layer"]] for n in nodes]
    return node_labels, node_colors, sources, targets, values, link_colors


def _build_sankey(
    df: pd.DataFrame,
    output_dir: Path,
    order: list[str],
    highlight_mode: str,
    highlight_top_n: int,
    highlight_pareto_pct: float,
    highlight_min_lift: float,
) -> None:
    """Render a Sankey diagram for the given layer order and save to output_dir."""
    layer_cols, layer_labels, layer_colors = _resolve_layers(order)

    df2 = df.copy()
    important_links = _compute_important_links(
        df2, layer_cols, highlight_mode, highlight_top_n, highlight_pareto_pct, highlight_min_lift,
    )
    node_labels, node_colors, sources, targets, values, link_colors = (
        _build_nodes_and_links(df2, layer_cols, layer_colors, None, important_links)
    )

    fig = go.Figure(go.Sankey(
        arrangement="perpendicular",
        node=dict(
            pad=SANKEY["node_pad"],
            thickness=SANKEY["node_thickness"],
            label=node_labels,
            color=node_colors,
            line=dict(color="white", width=0.5),
        ),
        link=dict(source=sources, target=targets, value=values, color=link_colors),
    ))

    _logical_dpi = 96
    width_px  = round(SANKEY["width_in"]  * _logical_dpi)
    height_px = round(SANKEY["height_in"] * _logical_dpi)
    margin_l, margin_r, margin_t, margin_b = 30, 30, 32, 10

    n = len(layer_labels)
    plot_w = width_px - margin_l - margin_r
    for i, label in enumerate(layer_labels):
        hx = (margin_l + (i / max(n - 1, 1)) * plot_w) / width_px
        fig.add_annotation(
            x=hx, y=1.0,
            xref="paper", yref="paper",
            text=f"<b>{label}</b>",
            showarrow=False,
            font=dict(size=SANKEY["font_size"]),
            xanchor="center",
            yanchor="bottom",
        )

    fig.update_layout(
        font=dict(size=SANKEY["font_size"]),
        paper_bgcolor="white",
        width=width_px,
        height=height_px,
        margin=dict(l=margin_l, r=margin_r, t=margin_t, b=margin_b),
    )

    path = output_dir / "sankey_causal_flow.pdf"
    fig.write_image(str(path), format="pdf", scale=DPI / _logical_dpi)
    print(f"  Saved: {path}")


# ─── Heatmaps ────────────────────────────────────────────────────────────────

def _heatmap_rc_manifest(df: pd.DataFrame, output_dir: Path) -> None:
    cfg = HEATMAP["rc_manifest"]
    pivot = df.groupby(["Root Cause", "Manifest"]).size().unstack(fill_value=0)
    pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]

    if pivot.empty:
        print("  Skipped heatmap_rc_manifest: no data after grouping.")
        return

    fig, ax = plt.subplots(figsize=cfg["figsize"])
    sns.heatmap(
        pivot, ax=ax,
        cmap=cfg["cmap"],
        linewidths=0.4, linecolor="#dddddd",
        annot=True, fmt="d",
        annot_kws={"size": FONT["annot"]},
        cbar_kws={"label": "Issue Count", "shrink": 0.6},
    )
    ax.set_title("Root Cause × Manifest Co-occurrence",
                 fontsize=FONT["title"], fontfamily=FONT["family"], pad=14)
    ax.set_xlabel("Manifest", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.set_ylabel("Root Cause", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
    ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0)
    plt.xticks(ha="right")
    plt.tight_layout()

    path = output_dir / "heatmap_rc_manifest.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _heatmap_stage_manifest(df: pd.DataFrame, output_dir: Path) -> None:
    cfg = HEATMAP["stage_manifest"]
    existing = [s for s in cfg["stage_order"] if s in df["Lifecycle Stage"].unique()]

    pivot = df.groupby(["Lifecycle Stage", "Manifest"]).size().unstack(fill_value=0)
    pivot = pivot.reindex(existing).fillna(0).astype(int)

    if pivot.empty:
        print("  Skipped heatmap_stage_manifest: no matching lifecycle stages in data.")
        return

    fig, ax = plt.subplots(figsize=cfg["figsize"])
    sns.heatmap(
        pivot, ax=ax,
        cmap=cfg["cmap"],
        linewidths=0.5, linecolor="#dddddd",
        annot=True, fmt="d",
        annot_kws={"size": FONT["annot"] + 1},
        cbar_kws={"label": "Issue Count", "shrink": 0.5},
    )
    ax.set_title("Lifecycle Stage × Manifest Co-occurrence",
                 fontsize=FONT["title"], fontfamily=FONT["family"], pad=14)
    ax.set_xlabel("Manifest", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.set_ylabel("Lifecycle Stage", fontsize=FONT["axis_label"], fontfamily=FONT["family"])
    ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
    ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0)
    plt.xticks(ha="right")
    plt.tight_layout()

    path = output_dir / "heatmap_stage_manifest.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ─── Command entry point ──────────────────────────────────────────────────────

def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Generate all visualisation PDFs: Sankey causal flow and co-occurrence heatmaps."""
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    order = [k.strip() for k in args.sankey_order.split(",")]
    invalid = set(order) - VALID_ORDER_KEYS
    if invalid:
        raise ValueError(
            f"Unknown --sankey-order keys: {invalid}. "
            f"Valid keys: {sorted(VALID_ORDER_KEYS)}"
        )

    print("Building Sankey causal flow…")
    _build_sankey(
        df, output_dir, order,
        highlight_mode=args.highlight_mode,
        highlight_top_n=args.highlight_top_n,
        highlight_pareto_pct=args.highlight_pareto_pct,
        highlight_min_lift=args.highlight_min_lift,
    )

    print("Building Root Cause × Manifest heatmap…")
    _heatmap_rc_manifest(df, output_dir)

    print("Building Lifecycle Stage × Manifest heatmap…")
    _heatmap_stage_manifest(df, output_dir)

    print(f"\nDone. All files written to: {output_dir}")


def register(subparsers) -> None:
    """Register the visualize sub-command and its arguments."""
    sub = subparsers.add_parser(
        "visualize",
        help="Generate causal-relationship PDFs (Sankey + heatmaps)",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    sub.add_argument(
        "--sankey-order",
        default=SANKEY["default_order"],
        metavar="KEYS",
        help=(
            "Comma-separated layer order for the Sankey diagram. "
            f"Valid keys: {sorted(VALID_ORDER_KEYS)}. "
            f"Default: {SANKEY['default_order']}"
        ),
    )
    sub.add_argument(
        "--highlight-mode",
        default="none",
        choices=["none", "top_n", "pareto", "surprise"],
        help=(
            "Highlight important paths; others become ghost gray. "
            "top_n: top N full paths by volume. "
            "pareto: paths covering the top pareto-pct%% of issues. "
            "surprise: links with pairwise lift >= min-lift. "
            "Default: none"
        ),
    )
    sub.add_argument(
        "--highlight-top-n",
        type=int,
        default=10,
        metavar="N",
        help="Number of top paths to highlight (used with --highlight-mode top_n). Default: 10",
    )
    sub.add_argument(
        "--highlight-pareto-pct",
        type=float,
        default=80.0,
        metavar="PCT",
        help="Cumulative %% of issues covered by highlighted paths (used with --highlight-mode pareto). Default: 80",
    )
    sub.add_argument(
        "--highlight-min-lift",
        type=float,
        default=1.5,
        metavar="LIFT",
        help="Minimum pairwise lift to highlight a link (used with --highlight-mode surprise). Default: 1.5",
    )
    sub.set_defaults(func=run)
