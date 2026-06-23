# Agentic Framework Issue Analysis

A structured analysis pipeline for categorising and studying bugs reported in
open-source agentic AI frameworks. The dataset covers **303 issues** across **6
repositories** and classifies each issue along three dimensions: Root Cause,
Manifestation, and Lifecycle Stage.

## Repositories covered

| Repository                  | Org        |
| --------------------------- | ---------- |
| `microsoft/autogen`         | Microsoft  |
| `microsoft/semantic-kernel` | Microsoft  |
| `microsoft/agent-framework` | Microsoft  |
| `google-gemini/gemini-cli`  | Google     |
| `langgenius/dify`           | LangGenius |
| `mastra-ai/mastra`          | Mastra     |

---

## Directory structure

```plain
agentic-analysis/
├── analyze.py                      # CLI entry point
├── run_all.sh                      # End-to-end pipeline script
├── classified-taxonomy.md          # Human-readable taxonomy reference
├── taxonomy-guide.md               # Detailed annotation guidelines
│
├── analysis/                       # Python package
│   ├── config.py                   # All tuneable constants and taxonomy maps
│   ├── data.py                     # CSV loading utility
│   └── commands/                   # One module per subcommand
│       ├── group.py                # Step 1 — raw → classified CSV
│       ├── taxonomy.py             # Step 2 — hierarchy JSON
│       ├── validate.py             # Step 3 — inter-annotator kappa
│       ├── summary.py              # Step 4 — dataset overview
│       ├── pareto.py               # Step 5 — frequency / Pareto charts
│       ├── profile.py              # Step 6 — per-framework heatmaps
│       ├── association.py          # Step 7 — association rule mining
│       ├── correlate.py            # Step 8 — chi-squared tests
│       ├── network.py              # Step 9 — co-occurrence network
│       └── visualize.py            # Step 10 — Sankey + heatmap PDFs
│
├── data/
│   ├── annotation-raw.csv                    # Primary annotation (single annotator)
│   ├── annotation-two-annotators.csv         # Reliability subset (two annotators)
│   ├── issues-classified.csv                 # Generated — grouped/readable labels
│   └── issues-two-annotators-classified.csv  # Generated — classified two-annotator file
│
├── output/                         # Generated — all figures and data exports
│   ├── taxonomy-hierarchy.json
│   ├── association_rules.csv
│   ├── pareto_root_cause.pdf
│   ├── pareto_manifest.pdf
│   ├── pareto_lifecycle_stage.pdf
│   ├── profile_root_cause.pdf
│   ├── profile_manifest.pdf
│   ├── profile_lifecycle_stage.pdf
│   ├── classified/                 # correlate, run against issues-classified.csv
│   │   ├── cramers_v.csv
│   │   └── cramers_v_permutation.csv     # only with --resample
│   ├── raw/                         # correlate, run against annotation-raw.csv
│   │   ├── cramers_v.csv
│   │   └── cramers_v_permutation.csv     # only with --resample
│   ├── network_correlation.pdf
│   ├── sankey_causal_flow.pdf
│   ├── heatmap_rc_manifest.pdf
│   └── heatmap_stage_rc_manifest.pdf
│
└── assets/
    └── fonts/                      # Bundled STIX Two Text fonts
```

---

## Taxonomy

Each issue is annotated along three dimensions:

| Dimension           | Description                 | Groups                                                               |
| ------------------- | --------------------------- | -------------------------------------------------------------------- |
| **Root Cause**      | Why the bug occurs          | 16 groups (e.g. Tool Schema, Agent Handoff, State Management)        |
| **Manifestation**   | How the bug presents        | 11 groups (e.g. Unhandled Errors, Incorrect Output, Silent Failures) |
| **Lifecycle Stage** | When in execution it occurs | 8 stages (Initialization → Termination)                              |

Each Lifecycle Stage is further subdivided into **Substages**. See
[`classified-taxonomy.md`](classified-taxonomy.md) for the full taxonomy and
[`taxonomy-guide.md`](taxonomy-guide.md) for annotation guidelines.

---

## Setup

### Requirements

- Python 3.11+
- The following packages (install with pip):

```bash
pip install pandas matplotlib seaborn numpy scipy networkx mlxtend plotly scikit-learn kaleido
```

> **Note:** `kaleido` is required by Plotly for PDF export of the Sankey
> diagram.

### Tested versions

| Package      | Version |
| ------------ | ------- |
| Python       | 3.13    |
| pandas       | 2.3     |
| matplotlib   | 3.10    |
| seaborn      | 0.13    |
| numpy        | 2.4     |
| scipy        | 1.17    |
| networkx     | 3.6     |
| mlxtend      | 0.24    |
| plotly       | 6.7     |
| scikit-learn | 1.8     |
| kaleido      | 1.3     |

---

## Reproducing results

### Full pipeline

```bash
./run_all.sh
```

This runs all 11 steps in order. If `data/issues-classified.csv` already exists,
Step 1 (classification) is skipped automatically. To force reclassification:

```bash
./run_all.sh --force-all
```

All outputs are written to `output/`.

To exclude one or more repositories from every step, pass `--exclude`. The
output directory is then auto-named `output/excl_<repo>_<repo>...` unless you
override it with `--output-dir`:

```bash
./run_all.sh --exclude mastra-ai/mastra
./run_all.sh --exclude mastra-ai/mastra langgenius/dify --output-dir output/my-run
```

### Pipeline steps

| Step | Command       | Output                                                                 |
| ---- | ------------- | ----------------------------------------------------------------------- |
| 1    | `group`       | `data/issues-classified.csv`                                          |
| 2    | `taxonomy`    | `output/taxonomy-hierarchy.json`                                       |
| 3    | `validate`    | stdout — kappa tables                                                  |
| 4    | `summary`     | stdout — dataset overview                                              |
| 5    | `pareto`      | `output/pareto_*.pdf`                                                  |
| 6    | `profile`     | `output/profile_*.pdf`                                                 |
| 7    | `association` | `output/association_rules.csv` + stdout                                |
| 8    | `correlate`   | `output/classified/cramers_v.csv`, `output/raw/cramers_v.csv` + stdout |
| 9    | `network`     | `output/network_correlation.pdf`                                       |
| 10   | `visualize`   | `output/sankey_causal_flow.pdf`, `output/heatmap_*.pdf`                |
| 11   | `appendix`    | `output/appendix/*.md`                                                 |

---

## Individual commands

All commands share the `analyze.py` entry point. Run any command with `-h` for
full options.

```bash
python analyze.py [--data PATH] COMMAND [options]
```

The `--data` flag specifies the input CSV (default:
`data/issues-classified.csv`). The `group` command uses its own `--source` flag
instead.

### Excluding repositories

Any command (except `group`) accepts a global `--exclude-repos` flag to drop
one or more repositories from the loaded dataset before analysis runs. Repeat
the flag to exclude multiple repos.

```bash
python analyze.py --exclude-repos mastra-ai/mastra summary
python analyze.py --exclude-repos mastra-ai/mastra --exclude-repos langgenius/dify correlate
```

Unknown repo names are warned about on stderr and ignored.

### group

Converts `annotation-raw.csv` (raw taxonomy values) into `issues-classified.csv`
(readable grouped labels). Must be run before any other command if the
classified file is absent.

```bash
python analyze.py --data data/annotation-raw.csv group
# or with explicit paths:
python analyze.py --data data/annotation-raw.csv group \
  --source data/annotation-raw.csv \
  --output data/issues-classified.csv
```

### taxonomy

Builds a nested JSON hierarchy of all taxonomy categories with per-group issue
counts and references.

```bash
python analyze.py taxonomy
python analyze.py taxonomy --output output/taxonomy-hierarchy.json
```

### validate

Computes inter-annotator agreement (Cohen's kappa) on the two-annotator
reliability subset. Runs both raw and classified versions, and sweeps
`sample_frac` to show kappa stability.

```bash
python analyze.py validate --mode both --sweep --seed 42
# sampling mode options: stratified | random | both
```

### summary

Prints dataset statistics (issues per repo, top root causes, manifestations,
stage distribution) to stdout.

```bash
python analyze.py summary
```

### pareto

Produces Pareto (80/20) bar + cumulative-% charts for Root Cause, Manifest, and
Lifecycle Stage columns.

```bash
python analyze.py pareto
python analyze.py pareto --top-n 15 --threshold 80
```

### profile

Builds per-framework (repo) heatmaps showing the distribution of the top-N
categories as a percentage of each repo's total issues.

```bash
python analyze.py profile
python analyze.py profile --top-n 5 --min-issues 5
```

### association

Market basket analysis using FP-growth. Each issue row is a "basket" of its
taxonomy labels. Outputs ranked association rules to stdout and saves the full
rule set to CSV.

```bash
python analyze.py association
python analyze.py association --min-support 0.02 --min-confidence 0.30 --min-lift 1.0
```

### correlate

Chi-squared independence tests across all categorical column pairs. Reports
Cramér's V effect size, p-values, and the top standardised residuals.

```bash
python analyze.py correlate
python analyze.py correlate --top-cells 25 --top-per-pair 5
```

Pass `--resample` to additionally run a permutation test on the chi² statistic
for each pair — useful when expected cell counts are too low to trust the
asymptotic p-value. `--resample-N` controls the number of resamples (default:
10000). This also exports `output/cramers_v_permutation.csv` alongside the
usual `output/cramers_v.csv`.

```bash
python analyze.py correlate --resample
python analyze.py correlate --resample --resample-N 5000
```

### network

Builds a co-occurrence graph (Root Cause ↔ Manifest ↔ Lifecycle Stage) and
renders it with a spring layout. Node size scales with frequency; edge width
scales with co-occurrence count.

```bash
python analyze.py network
```

### visualize

Generates all publication-ready PDFs in one call:

- **Sankey diagram** (`sankey_causal_flow.pdf`) — causal flow across
  configurable layers
- **Root Cause × Manifest heatmap** (`heatmap_rc_manifest.pdf`)
- **Lifecycle Stage × Root Cause | Manifest combined heatmap**
  (`heatmap_stage_rc_manifest.pdf`)

```bash
# Default (as used in run_all.sh):
python analyze.py visualize \
  --highlight-mode top_n \
  --highlight-top-n 10 \
  --heatmap-topk-enable \
  --heatmap-topk l5r10m6

# Sankey with a different layer order:
python analyze.py visualize --sankey-order root_cause,stage,manifest

# Highlight paths covering the top 80% of issues:
python analyze.py visualize --highlight-mode pareto --highlight-pareto-pct 80
```

`--heatmap-topk` accepts a compact spec: `l<n>m<n>r<n>` where `l` = lifecycle
stages, `m` = manifest, `r` = root cause (e.g. `l5r10m6` keeps the top 5 stages,
10 root causes, 6 manifestations).

### appendix

Generates publication-ready appendix tables as Markdown:

- **Kappa stability** (`kappa_stability.md`) — 20-80% bootstrap
  stability of Cohen's kappa per dimension (Root Cause, Manifestation,
  Lifecycle Stage, Lifecycle Substage), computed on the raw two-annotator
  data, for both stratified and random sampling. Values are reported as
  mean (standard deviation) to 3 decimal places.
- **Agent-related issue labels** (`agent_labels.md`) — agent-related
  GitHub issue labels per repository.
- **Lifecycle Origin** (`lifecycle_origin.md`) — issue counts by
  Lifecycle Stage / Substage per repository, with row totals.

```bash
python analyze.py appendix
python analyze.py appendix --output output/appendix --seed 42 --samples 30
```

---

## Output files reference

| File                                          | Produced by   | Description                                                     |
| --------------------------------------------- | ------------- | --------------------------------------------------------------- |
| `data/issues-classified.csv`                  | `group`       | Classified annotation — primary input for all analysis          |
| `data/issues-two-annotators-classified.csv`   | `validate`    | Classified two-annotator reliability subset                     |
| `output/taxonomy-hierarchy.json`              | `taxonomy`    | Nested hierarchy with issue counts and refs                     |
| `output/association_rules.csv`                | `association` | Full association rule table (support, confidence, lift)         |
| `output/classified/cramers_v.csv`             | `correlate`   | Chi-squared / Cramér's V table — classified data                |
| `output/classified/cramers_v_permutation.csv` | `correlate`   | Permutation-test p-values — classified data (`--resample` only) |
| `output/raw/cramers_v.csv`                    | `correlate`   | Chi-squared / Cramér's V table — raw data                       |
| `output/raw/cramers_v_permutation.csv`        | `correlate`   | Permutation-test p-values — raw data (`--resample` only)        |
| `output/pareto_root_cause.pdf`                | `pareto`      | Pareto chart — Root Cause                                       |
| `output/pareto_manifest.pdf`                  | `pareto`      | Pareto chart — Manifest                                         |
| `output/pareto_lifecycle_stage.pdf`           | `pareto`      | Pareto chart — Lifecycle Stage                                  |
| `output/profile_root_cause.pdf`               | `profile`     | Framework heatmap — Root Cause                                  |
| `output/profile_manifest.pdf`                 | `profile`     | Framework heatmap — Manifest                                    |
| `output/profile_lifecycle_stage.pdf`          | `profile`     | Framework heatmap — Lifecycle Stage                             |
| `output/network_correlation.pdf`              | `network`     | Co-occurrence correlation network                               |
| `output/sankey_causal_flow.pdf`               | `visualize`   | Sankey causal-flow diagram                                      |
| `output/heatmap_rc_manifest.pdf`              | `visualize`   | Root Cause × Manifest co-occurrence heatmap                     |
| `output/heatmap_stage_rc_manifest.pdf`        | `visualize`   | Lifecycle Stage × Root Cause and Manifest (combined)            |
| `output/appendix/kappa_stability.md`          | `appendix`    | Appendix table — kappa bootstrap stability                      |
| `output/appendix/agent_labels.md`             | `appendix`    | Appendix table — agent-related issue labels                     |
| `output/appendix/lifecycle_origin.md`         | `appendix`    | Appendix table — Lifecycle Origin counts                        |

---

## Configuration

All tuneable constants live in [`analysis/config.py`](analysis/config.py):
colour palette, figure sizes, DPI, Pareto threshold, association rule
thresholds, network layout parameters, and the full taxonomy maps. Changing
values there propagates to all commands without touching individual command
files.

---

## Data format

Both raw and classified CSVs share the same columns:

| Column            | Description                                      |
| ----------------- | ------------------------------------------------ |
| `repo`            | GitHub repository (`org/name`)                   |
| `Issue #`         | GitHub issue number                              |
| `URL`             | Direct link to the issue                         |
| `Root Cause`      | Raw: fine-grained slug. Classified: group label. |
| `Manifest`        | Raw: fine-grained slug. Classified: group label. |
| `Lifecycle Stage` | Raw: kebab-case slug. Classified: display label. |
| `Substage`        | Raw: kebab-case slug. Classified: display label. |

The two-annotator file adds `_D` and `_K` suffixes to each taxonomy column (one
per annotator).
