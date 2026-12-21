#!/usr/bin/env bash
# Runs the whole project and all five experiments. Needs TRIBUNAL_BASE_URL / _API_KEY / _MODEL set
# (or pass --provider mock in EXTRA to do a free dry run).
#
#   OUT=runs/exp1 N_RUNS=5 REPS=10 ./scripts/run_all.sh
#   GRADER_MODEL=<stronger-model-id> ./scripts/run_all.sh      # recommended: separate grader
#   EXTRA="--provider mock" ./scripts/run_all.sh                # dry run
set -euo pipefail

OUT=${OUT:-runs/exp1}
N_RUNS=${N_RUNS:-5}       # independent full runs (feeds persona + fact experiments)
REPS=${REPS:-10}          # repeats for stability and order experiments
ABL=${ABL:-5}             # repeats per variant for the ablation
EXTRA=${EXTRA:-}
GRADER=()
if [ -n "${GRADER_MODEL:-}" ]; then GRADER=(--grader-model "$GRADER_MODEL"); fi

echo "== 1/6 Full runs (advocates -> judges), $N_RUNS independent runs, shuffled order =="
python -m tribunal run --repeat "$N_RUNS" --shuffle --out "$OUT" $EXTRA

RUNS=$(ls -d "$OUT"/2* | sort)
FIRST=$(echo "$RUNS" | head -n 1)
echo "Using $FIRST for the judge experiments"

echo "== 2/6 Judge disagreement + stability, $REPS repeats =="
python -m tribunal stability --run "$FIRST" -n "$REPS" $EXTRA

echo "== 3/6 Advocate order effect, $REPS shuffles =="
python -m tribunal order --run "$FIRST" -n "$REPS" $EXTRA

echo "== 4/6 Ablation (full vs no questions vs bare judge), $ABL repeats each =="
python -m tribunal ablation --run "$FIRST" -n "$ABL" $EXTRA

echo "== 5/6 Persona fidelity (graded) =="
python -m tribunal persona --runs $RUNS --out "$OUT/evals" ${GRADER[@]+"${GRADER[@]}"} $EXTRA

echo "== 6/6 Fact discipline (graded) =="
python -m tribunal facts --runs $RUNS --out "$OUT/evals" ${GRADER[@]+"${GRADER[@]}"} $EXTRA

echo "Done. Reports:"
echo "  $FIRST/report.md"
echo "  $FIRST/experiments/{stability,order_effect,ablation}.md"
echo "  $OUT/evals/{persona_fidelity,fact_discipline}.md"
