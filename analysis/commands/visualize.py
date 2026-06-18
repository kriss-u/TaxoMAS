"""
visualize command — causal-relationship PDFs at 300 DPI.

Outputs:
  <output>/sankey_causal_flow.pdf        Sankey in configurable layer order
  <output>/heatmap_rc_manifest.pdf       Root Cause × Manifest co-occurrence
  <output>/heatmap_stage_rc_manifest.pdf Lifecycle Stage × (Root Cause | Manifest) combined
  <output>/heatmap_combined.pdf          heatmap_stage_rc_manifest and heatmap_rc_manifest
                                         side by side at equal height
"""

import argparse
import re
import textwrap
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors
from matplotlib.gridspec import GridSpec
import pandas as pd
import plotly.graph_objects as go
import seaborn as sns

from analysis.config import DPI, FONT, HEATMAP, SANKEY, DEFAULT_OUTPUT_DIR

matplotlib.rcParams["font.family"] = "serif"
matplotlib.rcParams["font.serif"] = [FONT["family"]]

# ─── Top-k helpers ───────────────────────────────────────────────────────────

_TOPK_RE = re.compile(r"l(\d+)|m(\d+)|r(\d+)", re.IGNORECASE)


def _parse_topk(spec: str) -> dict[str, int]:
    """
    Parse a top-k shorthand string (e.g. ``l5m6r8``) into a dict.

    Keys: ``lifecycle``, ``manifest``, ``root_cause``.
    Any key absent from the spec retains the config default.
    """
    cfg = {k: v for k, v in HEATMAP["top_k"].items() if k != "enabled"}
    for match in _TOPK_RE.finditer(spec):
        l, m, r = match.groups()
        if l:
            cfg["lifecycle"] = int(l)
        elif m:
            cfg["manifest"] = int(m)
        elif r:
            cfg["root_cause"] = int(r)
    return cfg


def _top_categories(series: pd.Series, k: int) -> list:
    """Return the k most-frequent values of *series*, ordered by frequency desc."""
    return series.value_counts().nlargest(k).index.tolist()


# ─── Sankey ──────────────────────────────────────────────────────────────────


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


_DF_COL = {
    "stage": "Lifecycle Stage",
    "root_cause": "Root Cause",
    "manifest": "Manifest",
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

            def score(
                node: str, _counts=counts, _tgt=tgt_col, _src=src_col, _pos=pos
            ) -> float:
                nbrs = _counts[_counts[_tgt] == node]
                if nbrs.empty:
                    return float("inf")
                total = nbrs["n"].sum()
                return (
                    sum(_pos.get(r[_src], 0) * r["n"] for _, r in nbrs.iterrows())
                    / total
                )

            result.append(sorted(layers[i], key=score))
        return result

    def _sweep_backward(layers: list[list]) -> list[list]:
        result: list[list] = [[] for _ in layers]
        result[-1] = layers[-1]
        for i in range(len(layer_cols) - 2, -1, -1):
            src_col, tgt_col = layer_cols[i], layer_cols[i + 1]
            pos = {v: idx for idx, v in enumerate(result[i + 1])}
            counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")

            def score(
                node: str, _counts=counts, _src=src_col, _tgt=tgt_col, _pos=pos
            ) -> float:
                nbrs = _counts[_counts[_src] == node]
                if nbrs.empty:
                    return float("inf")
                total = nbrs["n"].sum()
                return (
                    sum(_pos.get(r[_tgt], 0) * r["n"] for _, r in nbrs.iterrows())
                    / total
                )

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

    raise ValueError(
        f"Unknown highlight mode: {mode!r}. Choose: none, top_n, pareto, surprise"
    )


def _build_nodes_and_links(
    df2: pd.DataFrame,
    layer_cols: list[str],
    layer_colors: list[str],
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
        vivid = _hex_to_rgba(
            layer_colors[pair_i],
            SANKEY["highlight_opacity"] if highlighting else SANKEY["link_opacity"],
        )
        ghost = SANKEY["ghost_link_color"]
        counts = df2.groupby([src_col, tgt_col]).size().reset_index(name="n")
        for _, row in counts.iterrows():
            is_important = (
                not highlighting
                or (src_col, row[src_col], tgt_col, row[tgt_col]) in important_links
            )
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
        df2,
        layer_cols,
        highlight_mode,
        highlight_top_n,
        highlight_pareto_pct,
        highlight_min_lift,
    )
    node_labels, node_colors, sources, targets, values, link_colors = (
        _build_nodes_and_links(df2, layer_cols, layer_colors, important_links)
    )

    fig = go.Figure(
        go.Sankey(
            arrangement="perpendicular",
            node=dict(
                pad=SANKEY["node_pad"],
                thickness=SANKEY["node_thickness"],
                label=node_labels,
                color=node_colors,
                line=dict(color="white", width=0.5),
            ),
            link=dict(source=sources, target=targets, value=values, color=link_colors),
        )
    )

    _logical_dpi = 96
    width_px = round(SANKEY["width_in"] * _logical_dpi)
    height_px = round(SANKEY["height_in"] * _logical_dpi)
    margin_l, margin_r, margin_t, margin_b = 30, 30, 32, 10

    n = len(layer_labels)
    plot_w = width_px - margin_l - margin_r
    for i, label in enumerate(layer_labels):
        hx = (margin_l + (i / max(n - 1, 1)) * plot_w) / width_px
        fig.add_annotation(
            x=hx,
            y=1.0,
            xref="paper",
            yref="paper",
            text=f"<b>{label}</b>",
            showarrow=False,
            font=dict(size=SANKEY["font_size"], family=FONT["family"]),
            xanchor="center",
            yanchor="bottom",
        )

    fig.update_layout(
        font=dict(size=SANKEY["font_size"], family=FONT["family"]),
        paper_bgcolor="white",
        width=width_px,
        height=height_px,
        margin=dict(l=margin_l, r=margin_r, t=margin_t, b=margin_b),
    )

    path = output_dir / "sankey_causal_flow.pdf"
    fig.write_image(str(path), format="pdf", scale=DPI / _logical_dpi)
    print(f"  Saved: {path}")


# ─── Heatmaps ────────────────────────────────────────────────────────────────


def _heatmap_single(
    pivot: pd.DataFrame,
    col_title: str,
    y_label: str,
    cmap: str,
    path: Path,
    wrap_y: bool = False,
) -> None:
    """Render a single co-occurrence heatmap with compact square cells and a colorbar."""
    n_cols = len(pivot.columns)
    n_rows = len(pivot.index)
    cell = 0.35
    fig_w = n_cols * cell + 3.5
    fig_h = n_rows * cell + 1.5

    vmax = max(int(pivot.values.max()), 1)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    sns.heatmap(
        pivot,
        ax=ax,
        cmap=cmap,
        vmin=0,
        vmax=vmax,
        linewidths=0.3,
        linecolor="#dddddd",
        annot=True,
        fmt="d",
        annot_kws={"size": FONT["annot"] + 3},
        square=True,
        cbar=True,
        cbar_kws={"shrink": 0.6},
    )
    ax.set_title(
        col_title,
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )
    ax.set_ylabel(
        y_label,
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
    )
    ax.set_xlabel("")

    if wrap_y:
        wrapped = [
            "\n".join(
                textwrap.wrap(
                    lbl.get_text(), width=12, break_long_words=False, break_on_hyphens=False
                )
            )
            for lbl in ax.get_yticklabels()
        ]
        ax.set_yticklabels(wrapped, fontsize=FONT["tick"], rotation=0)
    else:
        ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0)

    ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
    plt.setp(ax.get_xticklabels(), ha="right")

    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _heatmap_rc_manifest(
    df: pd.DataFrame, output_dir: Path, top_k: dict | None = None
) -> None:
    cfg = HEATMAP["rc_manifest"]
    data = df
    if top_k:
        top_rc = _top_categories(data["Root Cause"], top_k["root_cause"])
        top_m = _top_categories(data["Manifest"], top_k["manifest"])
        data = data[data["Root Cause"].isin(top_rc) & data["Manifest"].isin(top_m)]
    pivot = data.groupby(["Manifest", "Root Cause"]).size().unstack(fill_value=0)
    pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]

    if pivot.empty:
        print("  Skipped heatmap_rc_manifest: no data after grouping.")
        return

    _heatmap_single(
        pivot,
        col_title="Root Cause",
        y_label="Manifestation",
        cmap=cfg["cmap"],
        path=output_dir / "heatmap_rc_manifest.pdf",
    )


def _heatmap_stage_rc(
    df: pd.DataFrame, output_dir: Path, top_k: dict | None = None
) -> None:
    cfg = HEATMAP["stage_rc"]
    stage_order = cfg["stage_order"]
    data = df
    if top_k:
        top_rc = _top_categories(data["Root Cause"], top_k["root_cause"])
        top_s = _top_categories(data["Lifecycle Stage"], top_k["lifecycle"])
        data = data[data["Root Cause"].isin(top_rc) & data["Lifecycle Stage"].isin(top_s)]
    pivot = data.groupby(["Lifecycle Stage", "Root Cause"]).size().unstack(fill_value=0)
    existing = [s for s in stage_order if s in data["Lifecycle Stage"].unique()]
    pivot = pivot.reindex(existing).fillna(0).astype(int)

    if pivot.empty:
        print("  Skipped heatmap_stage_rc: no data after grouping.")
        return

    _heatmap_single(
        pivot,
        col_title="Root Cause",
        y_label="Lifecycle Stage",
        cmap=cfg["cmap"],
        path=output_dir / "heatmap_stage_rc.pdf",
        wrap_y=True,
    )


def _heatmap_stage_manifest(
    df: pd.DataFrame, output_dir: Path, top_k: dict | None = None
) -> None:
    cfg = HEATMAP["stage_manifest"]
    stage_order = cfg["stage_order"]
    data = df
    if top_k:
        top_m = _top_categories(data["Manifest"], top_k["manifest"])
        top_s = _top_categories(data["Lifecycle Stage"], top_k["lifecycle"])
        data = data[data["Manifest"].isin(top_m) & data["Lifecycle Stage"].isin(top_s)]
    pivot = data.groupby(["Lifecycle Stage", "Manifest"]).size().unstack(fill_value=0)
    existing = [s for s in stage_order if s in data["Lifecycle Stage"].unique()]
    pivot = pivot.reindex(existing).fillna(0).astype(int)

    if pivot.empty:
        print("  Skipped heatmap_stage_manifest: no data after grouping.")
        return

    _heatmap_single(
        pivot,
        col_title="Manifestation",
        y_label="Lifecycle Stage",
        cmap=cfg["cmap"],
        path=output_dir / "heatmap_stage_manifest.pdf",
        wrap_y=True,
    )


def _heatmap_stage_rc_manifest(
    df: pd.DataFrame, output_dir: Path, top_k: dict | None = None
) -> None:
    """
    Two side-by-side panels sharing the Lifecycle Stage Y-axis.

    Left panel: Lifecycle Stage × Root Cause.
    Right panel: Lifecycle Stage × Manifest.
    Both share the same colour scale; a single colorbar is placed to the right.
    """
    stage_order = HEATMAP["stage_rc"]["stage_order"]
    data = df

    if top_k:
        top_rc_vals = _top_categories(data["Root Cause"], top_k["root_cause"])
        top_m_vals = _top_categories(data["Manifest"], top_k["manifest"])
        top_s_vals = _top_categories(data["Lifecycle Stage"], top_k["lifecycle"])
        data_rc = data[
            data["Root Cause"].isin(top_rc_vals)
            & data["Lifecycle Stage"].isin(top_s_vals)
        ]
        data_m = data[
            data["Manifest"].isin(top_m_vals) & data["Lifecycle Stage"].isin(top_s_vals)
        ]
    else:
        data_rc = data
        data_m = data

    pivot_rc = (
        data_rc.groupby(["Lifecycle Stage", "Root Cause"]).size().unstack(fill_value=0)
    )
    pivot_m = (
        data_m.groupby(["Lifecycle Stage", "Manifest"]).size().unstack(fill_value=0)
    )

    all_stages = set(data_rc["Lifecycle Stage"].unique()) | set(
        data_m["Lifecycle Stage"].unique()
    )
    existing = [s for s in stage_order if s in all_stages]
    pivot_rc = pivot_rc.reindex(existing).fillna(0).astype(int)
    pivot_m = pivot_m.reindex(existing).fillna(0).astype(int)

    n_rc = len(pivot_rc.columns)
    n_m = len(pivot_m.columns)
    n_rows = len(existing)

    if n_rc + n_m == 0:
        print("  Skipped heatmap_stage_rc_manifest: no data after grouping.")
        return

    vmax_rc = max(int(pivot_rc.values.max()) if n_rc else 0, 1)
    vmax_m = max(int(pivot_m.values.max()) if n_m else 0, 1)

    full_width = 7.0
    cbar_cols = 0.3
    gap_cols = 0.6
    cell = (full_width - 3.4) / (n_rc + n_m + 2 * cbar_cols + gap_cols)
    fig_w = full_width
    fig_h = n_rows * cell + 1.8

    fig = plt.figure(figsize=(fig_w, fig_h))
    gs = GridSpec(
        1,
        5,
        figure=fig,
        width_ratios=[n_rc, cbar_cols, gap_cols, n_m, cbar_cols],
        wspace=0.08,
    )
    ax_rc = fig.add_subplot(gs[0, 0])
    cax_rc = fig.add_subplot(gs[0, 1])
    ax_m = fig.add_subplot(gs[0, 3], sharey=ax_rc)
    cax_m = fig.add_subplot(gs[0, 4])

    _base_kw: dict[str, Any] = dict(
        cmap="YlOrRd",
        vmin=0,
        linewidths=0.3,
        linecolor="#dddddd",
        annot=True,
        fmt="d",
        annot_kws={"size": FONT["annot"] + 3},
        cbar=False,
        square=True,
    )
    sns.heatmap(pivot_rc, ax=ax_rc, vmax=vmax_rc, **_base_kw)
    sns.heatmap(pivot_m, ax=ax_m, vmax=vmax_m, **_base_kw)

    ax_rc.set_title(
        "Root Cause",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )
    ax_m.set_title(
        "Manifestation",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )

    ax_rc.set_ylabel(
        "Lifecycle Stage",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
    )
    ax_m.set_ylabel("")

    # Remove the column-name labels seaborn inherits from the pivot index/columns
    ax_rc.set_xlabel("")
    ax_m.set_xlabel("")

    # Wrap multi-word stage labels at natural word boundaries only (no mid-word breaks)
    wrapped = [
        "\n".join(
            textwrap.wrap(
                lbl.get_text(), width=12, break_long_words=False, break_on_hyphens=False
            )
        )
        for lbl in ax_rc.get_yticklabels()
    ]
    ax_rc.set_yticklabels(wrapped, fontsize=FONT["tick"], rotation=0)

    for ax in (ax_rc, ax_m):
        ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
        ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0, length=0)
        plt.setp(ax.get_xticklabels(), ha="right")
    ax_m.tick_params(labelleft=False)

    for cax, vmax in ((cax_rc, vmax_rc), (cax_m, vmax_m)):
        sm = plt.cm.ScalarMappable(
            cmap="YlOrRd", norm=matplotlib.colors.Normalize(vmin=0, vmax=vmax)
        )
        sm.set_array([])
        cb = fig.colorbar(sm, cax=cax)
        cb.ax.tick_params(labelsize=FONT["tick"])

    # Shrink colorbar axes to match the heatmap cell area height (excludes tick labels)
    fig.draw_without_rendering()
    shrink = 0.95
    for hax, cax in ((ax_rc, cax_rc), (ax_m, cax_m)):
        hp = hax.get_position()
        cp = cax.get_position()
        new_h = hp.height * shrink
        new_y = hp.y0 + (hp.height - new_h) / 2
        cax.set_position((cp.x0, new_y, cp.width, new_h))

    path = output_dir / "heatmap_stage_rc_manifest.pdf"
    fig.savefig(str(path), dpi=DPI, format="pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _heatmap_combined(
    df: pd.DataFrame, output_dir: Path, top_k: dict | None = None
) -> None:
    """
    Side-by-side: Lifecycle Stage × (Root Cause | Manifest) on the left,
    Manifest × Root Cause on the right, both rendered at the same height.

    Cells are not forced square so that the two sections share a common figure
    height regardless of their differing row counts.
    """
    stage_order = HEATMAP["stage_rc"]["stage_order"]
    data = df

    if top_k:
        top_rc_vals = _top_categories(data["Root Cause"], top_k["root_cause"])
        top_m_vals = _top_categories(data["Manifest"], top_k["manifest"])
        top_s_vals = _top_categories(data["Lifecycle Stage"], top_k["lifecycle"])
        data_src = data[
            data["Root Cause"].isin(top_rc_vals)
            & data["Lifecycle Stage"].isin(top_s_vals)
        ]
        data_sm = data[
            data["Manifest"].isin(top_m_vals)
            & data["Lifecycle Stage"].isin(top_s_vals)
        ]
        data_rcm = data[
            data["Root Cause"].isin(top_rc_vals) & data["Manifest"].isin(top_m_vals)
        ]
    else:
        data_src = data_sm = data_rcm = data

    pivot_src = (
        data_src.groupby(["Lifecycle Stage", "Root Cause"]).size().unstack(fill_value=0)
    )
    pivot_sm = (
        data_sm.groupby(["Lifecycle Stage", "Manifest"]).size().unstack(fill_value=0)
    )
    pivot_rcm = (
        data_rcm.groupby(["Manifest", "Root Cause"]).size().unstack(fill_value=0)
    )
    pivot_rcm = pivot_rcm.loc[pivot_rcm.sum(axis=1).sort_values(ascending=False).index]

    all_stages = set(data_src["Lifecycle Stage"].unique()) | set(
        data_sm["Lifecycle Stage"].unique()
    )
    existing_stages = [s for s in stage_order if s in all_stages]
    pivot_src = pivot_src.reindex(existing_stages).fillna(0).astype(int)
    pivot_sm = pivot_sm.reindex(existing_stages).fillna(0).astype(int)

    n_src = len(pivot_src.columns)
    n_sm = len(pivot_sm.columns)
    n_rcm_c = len(pivot_rcm.columns)
    n_stage_rows = len(existing_stages)
    n_rcm_rows = len(pivot_rcm.index)

    if n_src + n_sm + n_rcm_c == 0:
        print("  Skipped heatmap_combined: no data after grouping.")
        return

    cell        = 0.28   # smaller cell → shorter figure
    cbar_gap    = 0.12   # gap between a heatmap and its colorbar
    cbar_w      = 0.07   # thin colorbar
    inner_gap   = 0.55   # gap between the two stage panels
    section_sep = 2.2    # wide whitespace between stage section and RC×Manifest

    # Height driven by the taller section so both axes share the same figure height.
    n_rows_max = max(n_stage_rows, n_rcm_rows)
    fig_h = n_rows_max * cell + 1.4

    # 11 columns: each heatmap gets an explicit gap column before its colorbar so
    # the bar is visually detached from the cells.
    width_ratios = [
        n_src * cell,    # 0: Stage × RC heatmap
        cbar_gap,        # 1: gap before colorbar
        cbar_w,          # 2: colorbar
        inner_gap,       # 3: spacer between the two stage panels
        n_sm * cell,     # 4: Stage × Manifest heatmap
        cbar_gap,        # 5: gap before colorbar
        cbar_w,          # 6: colorbar
        section_sep,     # 7: whitespace separator between sections
        n_rcm_c * cell,  # 8: RC × Manifest heatmap
        cbar_gap,        # 9: gap before colorbar
        cbar_w,          # 10: colorbar
    ]
    fig_w = sum(width_ratios)

    fig = plt.figure(figsize=(fig_w, fig_h))
    gs = GridSpec(1, 11, figure=fig, width_ratios=width_ratios, wspace=0.0)

    ax_src  = fig.add_subplot(gs[0, 0])
    cax_src = fig.add_subplot(gs[0, 2])
    ax_sm   = fig.add_subplot(gs[0, 4], sharey=ax_src)
    cax_sm  = fig.add_subplot(gs[0, 6])
    ax_rcm  = fig.add_subplot(gs[0, 8])
    cax_rcm = fig.add_subplot(gs[0, 10])

    vmax_src = max(int(pivot_src.values.max()) if n_src else 0, 1)
    vmax_sm = max(int(pivot_sm.values.max()) if n_sm else 0, 1)
    vmax_rcm = max(int(pivot_rcm.values.max()) if n_rcm_c else 0, 1)

    _base_kw: dict[str, Any] = dict(
        vmin=0,
        linewidths=0.3,
        linecolor="#dddddd",
        annot=True,
        fmt="d",
        annot_kws={"size": FONT["annot"] + 3},
        cbar=False,
    )
    sns.heatmap(pivot_src, ax=ax_src, cmap="YlOrRd", vmax=vmax_src, **_base_kw)
    sns.heatmap(pivot_sm, ax=ax_sm, cmap="YlOrRd", vmax=vmax_sm, **_base_kw)
    sns.heatmap(
        pivot_rcm,
        ax=ax_rcm,
        cmap=HEATMAP["rc_manifest"]["cmap"],
        vmax=vmax_rcm,
        **_base_kw,
    )

    ax_src.set_title(
        "Root Cause",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )
    ax_sm.set_title(
        "Manifestation",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )
    ax_rcm.set_title(
        "Root Cause",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        pad=5,
    )

    ax_src.set_ylabel(
        "Lifecycle Stage",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
    )
    ax_sm.set_ylabel("")
    ax_rcm.set_ylabel(
        "Manifestation",
        fontsize=FONT["axis_label"],
        fontfamily=FONT["family"],
        fontweight="bold",
        labelpad=2,
    )
    for ax in (ax_src, ax_sm, ax_rcm):
        ax.set_xlabel("")

    wrapped_stages = [
        "\n".join(
            textwrap.wrap(
                lbl.get_text(), width=12, break_long_words=False, break_on_hyphens=False
            )
        )
        for lbl in ax_src.get_yticklabels()
    ]
    ax_src.set_yticklabels(wrapped_stages, fontsize=FONT["tick"], rotation=0)

    wrapped_rcm = [
        "\n".join(
            textwrap.wrap(
                lbl.get_text(), width=12, break_long_words=False, break_on_hyphens=False
            )
        )
        for lbl in ax_rcm.get_yticklabels()
    ]
    ax_rcm.set_yticklabels(wrapped_rcm, fontsize=FONT["tick"], rotation=0)

    for ax in (ax_src, ax_sm, ax_rcm):
        ax.tick_params(axis="x", labelsize=FONT["tick"], rotation=45)
        ax.tick_params(axis="y", labelsize=FONT["tick"], rotation=0, length=0)
        plt.setp(ax.get_xticklabels(), ha="right")
    ax_sm.tick_params(labelleft=False)

    for cax, vmax, cmap in (
        (cax_src, vmax_src, "YlOrRd"),
        (cax_sm,  vmax_sm,  "YlOrRd"),
        (cax_rcm, vmax_rcm, HEATMAP["rc_manifest"]["cmap"]),
    ):
        sm = plt.cm.ScalarMappable(
            cmap=cmap, norm=matplotlib.colors.Normalize(vmin=0, vmax=vmax)
        )
        sm.set_array([])
        cb = fig.colorbar(sm, cax=cax)
        cb.ax.tick_params(labelsize=FONT["tick"])

    path = output_dir / "heatmap_combined.pdf"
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
        df,
        output_dir,
        order,
        highlight_mode=args.highlight_mode,
        highlight_top_n=args.highlight_top_n,
        highlight_pareto_pct=args.highlight_pareto_pct,
        highlight_min_lift=args.highlight_min_lift,
    )

    top_k = _parse_topk(args.heatmap_topk) if args.heatmap_topk_enable else None

    print("Building Root Cause × Manifest heatmap…")
    _heatmap_rc_manifest(df, output_dir, top_k)

    print("Building Lifecycle Stage × Root Cause heatmap…")
    _heatmap_stage_rc(df, output_dir, top_k)

    print("Building Lifecycle Stage × Manifest heatmap…")
    _heatmap_stage_manifest(df, output_dir, top_k)

    print("Building Lifecycle Stage × Root Cause | Manifest heatmap…")
    _heatmap_stage_rc_manifest(df, output_dir, top_k)

    print("Building combined heatmap (stage panels + RC×Manifest side by side)…")
    _heatmap_combined(df, output_dir, top_k)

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

    _tk = HEATMAP["top_k"]
    _default_spec = f"l{_tk['lifecycle']}m{_tk['manifest']}r{_tk['root_cause']}"
    sub.add_argument(
        "--heatmap-topk-enable",
        action="store_true",
        default=False,
        help="Restrict each heatmap axis to the top-k most-frequent categories (see --heatmap-topk).",
    )
    sub.add_argument(
        "--heatmap-topk",
        default=_default_spec,
        metavar="SPEC",
        help=(
            "Top-k spec for heatmap axes. Format: l<n>m<n>r<n> where l=lifecycle, "
            f"m=manifest, r=root_cause. Only used when --heatmap-topk-enable is set. "
            f"Default: {_default_spec}"
        ),
    )
    sub.set_defaults(func=run)
