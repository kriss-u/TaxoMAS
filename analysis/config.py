"""
Central configuration for analysis and visualization constants.

All tuneable values live here so figures stay consistent across commands.
"""

from pathlib import Path
import matplotlib.font_manager as _fm

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
DEFAULT_DATA_DIR = ROOT / "data"
DEFAULT_OUTPUT_DIR = ROOT / "output"

# ── Colorblind-friendly palette (Okabe-Ito) ───────────────────────────────────
# Layer meanings when used in multi-layer charts:
#   index 0  orange       → Root Cause layer
#   index 1  sky-blue     → Lifecycle Stage layer
#   index 2  bluish-green → Manifest layer
#   index 3  yellow       → accent / highlight
#   index 4  blue         → alternate sequential
#   index 5  vermillion   → warning / high-frequency
#   index 6  reddish-purple → secondary accent
#   index 7  black        → neutral / labels

OKABE_ITO = [
    "#E69F00",  # 0 orange
    "#56B4E9",  # 1 sky-blue
    "#009E73",  # 2 bluish-green
    "#F0E442",  # 3 yellow
    "#0072B2",  # 4 blue
    "#D55E00",  # 5 vermillion
    "#CC79A7",  # 6 reddish-purple
    "#000000",  # 7 black
]

# ── Typography ────────────────────────────────────────────────────────────────

FONT = {
    "family": "STIX Two Text",
    "title": 14,
    "axis_label": 11,
    "tick": 9,
    "annot": 8,
}

# ── Output quality ────────────────────────────────────────────────────────────

DPI = 300  # matplotlib PDF DPI

# ── Visualization: Sankey causal-flow diagram ─────────────────────────────────

SANKEY_FONT_SIZE = 12  # node label font size

SANKEY = {
    "width_in": 5.5,
    "height_in": 3.5,
    "font_size": SANKEY_FONT_SIZE,
    "node_pad": 0,
    "node_thickness": 10,
    # Colors per layer (Stage → Root Cause → Manifest)
    "layer_colors": [
        OKABE_ITO[1],  # sky-blue  — Lifecycle Stage
        OKABE_ITO[0],  # orange    — Root Cause
        OKABE_ITO[2],  # bluish-green — Manifest
    ],
    "link_opacity": 0.45,
    # Per-column colors used when order is customised via --sankey-order
    "col_colors": {
        "stage": OKABE_ITO[1],  # sky-blue
        "root_cause": OKABE_ITO[0],  # orange
        "manifest": OKABE_ITO[2],  # bluish-green
    },
    # Valid keys and their default display labels
    "col_labels": {
        "stage": "Lifecycle Stage",
        "root_cause": "Root Cause",
        "manifest": "Manifest",
    },
    # Default layer order (comma-separated keys)
    "default_order": "stage,root_cause,manifest",
    # Highlight mode visuals
    "highlight_opacity": 0.75,  # opacity for important links when a highlight mode is active
    "ghost_link_color": "rgba(200,200,200,0.10)",  # color for non-important links
}

# ── Pareto analysis ──────────────────────────────────────────────────────────

PARETO = {
    "cols": ["Root Cause", "Manifest", "Lifecycle Stage"],
    "figsize": (14, 5),  # per-column subplot size (w, h)
    "bar_color": OKABE_ITO[4],  # blue bars
    "line_color": OKABE_ITO[5],  # vermillion cumulative line
    "threshold_pct": 80,  # Pareto threshold to highlight (%)
    "top_n": 20,  # max categories shown per plot
}

# ── Association rules (market basket) ────────────────────────────────────────

ASSOCIATION = {
    "basket_cols": ["repo", "Root Cause", "Lifecycle Stage", "Substage", "Manifest"],
    "min_support": 0.02,  # minimum item-set support (fraction of rows)
    "min_confidence": 0.30,  # minimum rule confidence
    "min_lift": 1.0,  # minimum lift to include a rule
    "top_n_rules": 30,  # rules printed / saved to stdout
    "metric": "lift",  # ranking metric: "lift" | "confidence" | "support"
}

# ── Framework profiling ───────────────────────────────────────────────────────

PROFILE = {
    "cols": ["Root Cause", "Manifest", "Lifecycle Stage"],
    "top_n": 5,  # top-N items per column per repo
    "figsize": (20, 6),  # per-column heatmap (w, h)
    "cmap": "RdPu",
    "min_issues": 5,  # repos with fewer issues are excluded
}

# ── Correlation network (networkx) ────────────────────────────────────────────

NETWORK = {
    "pairs": [  # column pairs to build edges between
        ("Root Cause", "Manifest"),
        ("Root Cause", "Lifecycle Stage"),
        ("Manifest", "Lifecycle Stage"),
    ],
    "min_cooccurrence": 3,  # minimum co-occurrence count to draw an edge
    "top_n_nodes": 20,  # keep only the N highest-degree nodes per layer
    "figsize": (22, 16),
    "node_size_scale": 80,  # node area = count × scale
    "edge_width_scale": 0.15,  # edge width = co-occurrence × scale
    "edge_alpha": 0.55,
    "label_fontsize": 8,
    # Node colors by column (same semantic mapping as OKABE_ITO layer meanings)
    "node_colors": {
        "Root Cause": OKABE_ITO[0],  # orange
        "Lifecycle Stage": OKABE_ITO[1],  # sky-blue
        "Manifest": OKABE_ITO[2],  # bluish-green
    },
    "layout": "spring",  # "spring" | "kamada_kawai"
    "spring_k": 2.5,  # spring repulsion factor (higher → more spread)
    "spring_seed": 42,
}

# ── Taxonomy mappings ─────────────────────────────────────────────────────────

ROOT_CAUSE_GROUPS: dict[str, list[str]] = {
    "Prompt Instruction": [
        "prompt-ambiguous-instruction",
        "wrong-model-for-task",
    ],
    "Output Constraints": [
        "prompt-missing-output-constraint",
        "model-output-not-normalized",
        "model-output-not-validated",
    ],
    "Tool Schema": [
        "tool-schema-wrong-type",
        "tool-schema-missing-parameter",
        "tool-schema-rejected-by-validator",
        "schema-field-mismatch",
        "serialization-format-mismatch",
        "tool-not-registered",
    ],
    "Agent Termination": [
        "no-stop-condition-defined",
        "missing-termination-handler",
    ],
    "Output Pipeline": [
        "agent-output-not-emitted",
    ],
    "Agent Handoff": [
        "missing-propagation-to-internal-agent",
        "handoff-missing-required-context",
        "handoff-context-over-inclusion",
        "wrong-agent-routed-for-step",
    ],
    "State Management": [
        "stale-state-read",
        "state-append-without-dedup",
        "state-written-to-wrong-scope",
    ],
    "Branch Logic": [
        "wrong-branch-condition",
        "unreachable-or-skipped-step",
        "unimplemented-path",
    ],
    "Execution Order": [
        "wrong-execution-order",
        "async-ordering-error",
    ],
    "Concurrency": [
        "race-condition",
        "deadlock",
    ],
    "Data Access": [
        "null-or-uninitialized-access",
        "wrong-index-or-key",
        "type-mismatch",
    ],
    "Data Transformation": [
        "incorrect-data-transformation",
        "missing-required-field",
    ],
    "API Call": [
        "wrong-api-call",
    ],
    "Validation": [
        "missing-input-validation",
        "overly-strict-validation",
    ],
    "Error Handling": [
        "missing-error-handler",
    ],
    "Configuration": [
        "wrong-config-value",
        "missing-config-value",
        "dependency-breaking-change",
        "platform-or-version-incompatibility",
    ],
}

MANIFEST_GROUPS: dict[str, list[str]] = {
    "Unhandled Errors": [
        "unhandled-exception",
        "unrecovered-error",
        "process-exit",
    ],
    "Tool Call Errors": [
        "tool-call-error",
    ],
    "Incorrect Output": [
        "wrong-output",
        "hallucinated-content",
        "inconsistent-output",
    ],
    "Output Completeness": [
        "partial-task-completion",
        "bloated-output",
    ],
    "Silent Failures": [
        "silent-failure",
    ],
    "Context Loss": [
        "context-loss-across-handoff",
    ],
    "Wrong Agent": [
        "wrong-agent-responded",
    ],
    "Premature Termination": [
        "premature-termination",
    ],
    "State Corruption": [
        "corrupted-agent-state",
        "data-corruption",
    ],
    "Execution Loops": [
        "infinite-agent-loop",
        "repeated-same-action",
        "ineffective-corrective-action",
    ],
    "System Unresponsiveness": [
        "hang",
        "performance-degradation",
    ],
}

# Ordered raw→classified mapping; insertion order defines the temporal stage order.
LIFECYCLE_STAGES: dict[str, str] = {
    "initialization": "Initialization",
    "planning": "Planning",
    "tool-invocation": "Tool Invocation",
    "execution": "Execution",
    "multi-agent-coordination": "Multi-Agent Coordination",
    "output-validation": "Output Validation",
    "feedback-and-recovery": "Feedback & Recovery",
    "termination": "Termination",
}

LIFECYCLE_SUBSTAGE_MAP: dict[str, dict[str, str]] = {
    "initialization": {
        "Config or Params": "config-or-params",
        "Resource Loading": "resource-loading",
        "State Restoration": "state-restoration",
    },
    "planning": {
        "Goal Interpretation": "goal-interpretation",
        "Input Validation": "input-validation",
        "Model Selection": "model-selection",
        "Agent Routing": "agent-routing",
    },
    "tool-invocation": {
        "Tool Discovery": "tool-discovery",
        "Argument Construction": "argument-construction",
        "Authorization": "authorization",
        "Result Parsing": "result-parsing",
    },
    "execution": {
        "Orchestration Error": "orchestration-error",
        "Streaming Failure": "streaming-failure",
        "Async Timing Error": "async-timing-error",
        "Concurrency Error": "concurrency-error",
        "Output Integrity": "output-integrity",
        "Response Postprocessing": "response-postprocessing",
    },
    "multi-agent-coordination": {
        "Agent Graph Assembly": "agent-graph-assembly",
        "Message Routing": "message-routing",
        "Shared Context": "shared-context",
        "Handoff Policy": "handoff-policy",
    },
    "output-validation": {
        "Answer Correctness Check": "answer-correctness-check",
        "Data Fidelity": "data-fidelity",
        "Observability Gaps": "observability-gaps",
    },
    "feedback-and-recovery": {
        "Retry Failure": "retry-failure",
        "Self Correction Failure": "self-correction-failure",
        "Iterative Memory": "iterative-memory",
        "Failure Recovery": "failure-recovery",
    },
    "termination": {
        "Stop Condition": "stop-condition",
        "Handoff on Exit": "handoff-on-exit",
    },
}
# ── Font registration ─────────────────────────────────────────────────────────

_FONTS_DIR = ROOT / "assets" / "fonts"


def register_fonts() -> None:
    """Register bundled STIX Two Text fonts into matplotlib's runtime cache.

    Called automatically on import. Safe to call multiple times.
    """
    if any(f.name == "STIX Two Text" for f in _fm.fontManager.ttflist):
        return
    for _f in sorted(_FONTS_DIR.glob("STIXTwoText*.ttf")):
        _fm.fontManager.addfont(str(_f))


register_fonts()

# ── Visualization: Heatmaps ───────────────────────────────────────────────────

HEATMAP = {
    # Root Cause × Manifest
    "rc_manifest": {
        "figsize": (6.5, 5.0),
        "cmap": "YlOrRd",
    },
    # Lifecycle Stage × Manifest
    "stage_manifest": {
        "figsize": (6.5, 3.5),
        "cmap": "YlOrRd",
        "stage_order": list(LIFECYCLE_STAGES.values()),
    },
    # Lifecycle Stage × Root Cause
    "stage_rc": {
        "figsize": (8.0, 3.5),
        "cmap": "YlOrRd",
        "stage_order": list(LIFECYCLE_STAGES.values()),
    },
    # Top-k filtering: restrict each axis to the k most-frequent categories.
    # Shorthand format for --heatmap-topk: l<n>m<n>r<n>  (e.g. l5m6r8)
    #   l = lifecycle stages, m = manifest, r = root cause
    # Set enabled=True to activate by default without a CLI flag.
    "top_k": {
        "enabled": False,
        "lifecycle": 5,
        "manifest": 6,
        "root_cause": 8,
    },
}
