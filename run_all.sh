#!/usr/bin/env bash
# Run the complete analysis pipeline end-to-end.
#
# Steps (in order):
#   1. group      — classify annotation-raw.csv → issues-classified.csv
#   2. validate   — inter-annotator agreement (Cohen's kappa) + classify two-annotator file
#   3. summary    — dataset overview (stdout)
#   4. pareto     — frequency distribution and 80/20 charts
#   5. profile    — per-framework vulnerability heatmaps
#   6. association — market basket / association rule mining
#   7. correlate  — chi-squared independence tests
#   8. network    — co-occurrence correlation network graph
#   9. visualize  — Sankey + heatmap PDFs
#
# Usage:
#   ./run_all.sh
#   ./run_all.sh --skip-group    # skip step 1 if classified data already exists

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CLASSIFIED="data/issues-classified.csv"
FORCE_ALL=0
for arg in "$@"; do
    [[ "$arg" == "--force-all" ]] && FORCE_ALL=1
done

banner() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "  $1"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

banner "STEP 1 / 9 — group: classify raw annotations"
if [[ "$FORCE_ALL" -eq 1 ]] || [[ ! -f "$CLASSIFIED" ]]; then
    python analyze.py --data data/annotation-raw.csv group
else
    echo "  skipped: $CLASSIFIED already exists (use --force-all to reclassify)"
fi

banner "STEP 2 / 9 — validate: inter-annotator agreement + classify two-annotator file"
python analyze.py validate --mode both --sweep --seed 42

banner "STEP 3 / 9 — summary: dataset overview"
python analyze.py summary

banner "STEP 4 / 9 — pareto: frequency distribution and 80/20 charts"
python analyze.py pareto

banner "STEP 5 / 9 — profile: per-framework vulnerability heatmaps"
python analyze.py profile

banner "STEP 6 / 9 — association: market basket / rule mining"
python analyze.py association

banner "STEP 7 / 9 — correlate: chi-squared independence tests"
python analyze.py correlate

banner "STEP 8 / 9 — network: co-occurrence correlation network"
python analyze.py network

banner "STEP 9 / 9 — visualize: Sankey + heatmap PDFs"
python analyze.py visualize

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Pipeline complete. Outputs in: output/"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
