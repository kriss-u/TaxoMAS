"""
network command — co-occurrence correlation network (networkx).

Builds a bipartite-style graph where nodes are category values and edges
represent co-occurrence frequency between column pairs. Edge weight = count.
Node size scales with marginal frequency.

Outputs:
  <output>/network_correlation.pdf   spring or Kamada-Kawai layout
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from analysis.config import DEFAULT_OUTPUT_DIR, DPI, FONT, NETWORK


# ── Graph construction ────────────────────────────────────────────────────────


def _build_graph(df: pd.DataFrame) -> nx.Graph:
    G = nx.Graph()
    node_counts: dict[str, int] = {}

    for col_a, col_b in NETWORK["pairs"]:
        if col_a not in df.columns or col_b not in df.columns:
            continue

        pairs = df.groupby([col_a, col_b]).size().reset_index(name="n")
        pairs = pairs[pairs["n"] >= NETWORK["min_cooccurrence"]]

        for _, row in pairs.iterrows():
            a, b, n = str(row[col_a]), str(row[col_b]), int(row["n"])

            for node, col in [(a, col_a), (b, col_b)]:
                if node not in G:
                    G.add_node(node, layer=col)
                    node_counts[node] = 0

            G.add_edge(a, b, weight=n)

    for col in {col for pair in NETWORK["pairs"] for col in pair}:
        if col not in df.columns:
            continue
        for val, cnt in df[col].value_counts().items():
            if str(val) in G:
                node_counts[str(val)] = int(cnt)

    nx.set_node_attributes(G, node_counts, "count")
    return G


def _prune_graph(G: nx.Graph) -> nx.Graph:
    """Keep only the top-N highest-degree nodes per layer."""
    top_n = NETWORK["top_n_nodes"]
    keep: set[str] = set()

    layers = {data["layer"] for _, data in G.nodes(data=True)}
    for layer in layers:
        layer_nodes = [(n, G.degree(n)) for n, d in G.nodes(data=True) if d.get("layer") == layer]
        layer_nodes.sort(key=lambda x: x[1], reverse=True)
        keep.update(n for n, _ in layer_nodes[:top_n])

    return G.subgraph(keep).copy()


# ── Layout ────────────────────────────────────────────────────────────────────


def _layout(G: nx.Graph) -> dict:
    mode = NETWORK["layout"]
    if mode == "kamada_kawai":
        return nx.kamada_kawai_layout(G)
    return nx.spring_layout(
        G,
        k=NETWORK["spring_k"],
        seed=NETWORK["spring_seed"],
        weight="weight",
    )


# ── Draw ──────────────────────────────────────────────────────────────────────


def _draw(G: nx.Graph, output_dir: Path) -> None:
    if G.number_of_nodes() == 0:
        print("  Graph is empty after pruning — lower min_cooccurrence or top_n_nodes.")
        return

    pos = _layout(G)

    node_colors = [
        NETWORK["node_colors"].get(data.get("layer", ""), "#aaaaaa")
        for _, data in G.nodes(data=True)
    ]
    node_sizes = [
        max(data.get("count", 1), 1) * NETWORK["node_size_scale"]
        for _, data in G.nodes(data=True)
    ]
    edge_weights = [G[u][v].get("weight", 1) for u, v in G.edges()]
    edge_widths = [max(w * NETWORK["edge_width_scale"], 0.3) for w in edge_weights]

    fig, ax = plt.subplots(figsize=NETWORK["figsize"])
    ax.set_facecolor("#f8f8f8")
    fig.patch.set_facecolor("white")

    nx.draw_networkx_edges(
        G, pos, ax=ax,
        width=edge_widths,
        edge_color="#888888",
        alpha=NETWORK["edge_alpha"],
    )
    nx.draw_networkx_nodes(
        G, pos, ax=ax,
        node_color=node_colors,
        node_size=node_sizes,
        linewidths=0.5,
        edgecolors="white",
    )
    nx.draw_networkx_labels(
        G, pos, ax=ax,
        font_size=NETWORK["label_fontsize"],
        font_family=FONT["family"],
        font_color="#111111",
    )

    legend_handles = [
        mpatches.Patch(color=color, label=layer)
        for layer, color in NETWORK["node_colors"].items()
        if any(d.get("layer") == layer for _, d in G.nodes(data=True))
    ]
    legend_handles.append(
        mlines.Line2D([], [], color="#888888", linewidth=1.5, alpha=0.7, label="Co-occurrence")
    )
    ax.legend(
        handles=legend_handles,
        fontsize=FONT["tick"],
        loc="upper left",
        framealpha=0.9,
    )

    ax.set_title(
        "Co-occurrence Correlation Network",
        fontsize=FONT["title"], fontfamily=FONT["family"], pad=14,
    )
    ax.axis("off")
    plt.tight_layout()

    path = output_dir / "network_correlation.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ── Stats ─────────────────────────────────────────────────────────────────────


def _print_stats(G: nx.Graph) -> None:
    print(f"\n{'=' * 60}")
    print("  NETWORK STATISTICS")
    print(f"{'=' * 60}")
    print(f"  Nodes : {G.number_of_nodes()}")
    print(f"  Edges : {G.number_of_edges()}")

    if G.number_of_nodes() == 0:
        return

    degrees = sorted(G.degree(), key=lambda x: x[1], reverse=True)
    print(f"\n  Top-10 nodes by degree (most connected):")
    for node, deg in degrees[:10]:
        layer = G.nodes[node].get("layer", "?")
        count = G.nodes[node].get("count", 0)
        print(f"    {node:<40}  degree={deg}  layer={layer}  n={count}")

    edges_sorted = sorted(G.edges(data=True), key=lambda e: e[2].get("weight", 0), reverse=True)
    print(f"\n  Top-10 edges by co-occurrence weight:")
    for u, v, data in edges_sorted[:10]:
        print(f"    {u:<35}  ↔  {v:<35}  weight={data.get('weight', 0)}")
    print()


# ── Command entry point ───────────────────────────────────────────────────────


def run(df: pd.DataFrame, args: argparse.Namespace) -> None:
    output_dir: Path = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Building co-occurrence graph…")
    G = _build_graph(df)
    print(f"  Full graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    G = _prune_graph(G)
    print(f"  Pruned graph (top-{NETWORK['top_n_nodes']} per layer): "
          f"{G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    _print_stats(G)
    _draw(G, output_dir)

    print(f"\nDone. All files written to: {output_dir}")


def register(subparsers) -> None:
    """Register the network subcommand."""
    sub = subparsers.add_parser(
        "network",
        help="Co-occurrence correlation network graph (networkx)",
    )
    sub.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    sub.set_defaults(func=run)
