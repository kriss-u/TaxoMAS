#!/usr/bin/env bash
# Run the complete analysis pipeline end-to-end.
#
# Steps (in order):
#   1. group      — classify annotation-raw.csv → issues-classified.csv
#   2. taxonomy   — build collapsed taxonomy hierarchy JSON
#   3. validate   — inter-annotator agreement (Cohen's kappa) + classify two-annotator file
#   4. summary    — dataset overview (stdout)
#   5. pareto     — frequency distribution and 80/20 charts
#   6. profile    — per-framework vulnerability heatmaps
#   7. association — market basket / association rule mining
#   8. correlate  — chi-squared independence tests
#   9. network    — co-occurrence correlation network graph
#  10. visualize  — Sankey + heatmap PDFs
#  11. appendix   — appendix tables (Markdown)
#
# Usage:
#   ./run_all.sh
#   ./run_all.sh --force-all
#   ./run_all.sh --exclude repo1 repo2         # exclude repos; auto-names output dir
#   ./run_all.sh --exclude repo1 --output-dir output/my-run

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CLASSIFIED="data/issues-classified.csv"
FORCE_ALL=0
EXCLUDE_REPOS=()
OUTPUT_DIR=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --force-all)
            FORCE_ALL=1
            shift
            ;;
        --exclude)
            shift
            while [[ $# -gt 0 ]] && [[ "$1" != --* ]]; do
                EXCLUDE_REPOS+=("$1")
                shift
            done
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 1
            ;;
    esac
done

if [[ "${#EXCLUDE_REPOS[@]}" -gt 0 ]] && [[ -z "$OUTPUT_DIR" ]]; then
    joined=$(IFS=_; echo "${EXCLUDE_REPOS[*]+"${EXCLUDE_REPOS[*]}"}")
    OUTPUT_DIR="output/excl_${joined}"
fi

if [[ -z "$OUTPUT_DIR" ]]; then
    OUTPUT_DIR="output"
fi

EXCLUDE_ARGS=()
for repo in "${EXCLUDE_REPOS[@]+"${EXCLUDE_REPOS[@]}"}"; do
    EXCLUDE_ARGS+=(--exclude-repos "$repo")
done

banner() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "  $1"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

banner "STEP 1 / 11 — group: classify raw annotations"
if [[ "$FORCE_ALL" -eq 1 ]] || [[ ! -f "$CLASSIFIED" ]]; then
    python analyze.py --data data/annotation-raw.csv group
else
    echo "  skipped: $CLASSIFIED already exists (use --force-all to reclassify)"
fi

banner "STEP 2 / 11 — taxonomy: issue taxonomy tree"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" taxonomy --output "${OUTPUT_DIR}/taxonomy-hierarchy.json"

banner "STEP 3 / 11 — validate: inter-annotator agreement + classify two-annotator file"
python analyze.py validate --mode both --sweep --seed 42

banner "STEP 4 / 11 — summary: dataset overview"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" summary

banner "STEP 5 / 11 — pareto: frequency distribution and 80/20 charts"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" pareto --output "${OUTPUT_DIR}"

banner "STEP 6 / 11 — profile: per-framework vulnerability heatmaps"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" profile --output "${OUTPUT_DIR}"

banner "STEP 7 / 11 — association: market basket / rule mining"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" association --output "${OUTPUT_DIR}"

banner "STEP 8 / 11 — correlate: chi-squared independence tests"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" correlate --output "${OUTPUT_DIR}/classified"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" --data data/annotation-raw.csv correlate --output "${OUTPUT_DIR}/raw"

banner "STEP 9 / 11 — network: co-occurrence correlation network"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" network --output "${OUTPUT_DIR}"

banner "STEP 10 / 11 — visualize: Sankey + heatmap PDFs"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" visualize --output "${OUTPUT_DIR}" --highlight-mode top_n --highlight-top-n 10 --heatmap-topk-enable --heatmap-topk l5r10m6

banner "STEP 11 / 11 — appendix: appendix tables (Markdown)"
python analyze.py "${EXCLUDE_ARGS[@]+"${EXCLUDE_ARGS[@]}"}" appendix --output "${OUTPUT_DIR}/appendix" --seed 42

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Pipeline complete. Outputs in: ${OUTPUT_DIR}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
