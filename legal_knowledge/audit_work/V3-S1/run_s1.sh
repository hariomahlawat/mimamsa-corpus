#!/bin/sh
# V3-S1/S2/S3 reproducible measurement. Development query files only (queries/, see queries/SOURCE.md).
#   SITE = a NEW, private dev site (never the active installation), made once with:
#     python -I make_dev_site.py --bundle <DATA>/c16mkr1/build1/build/B-20261205-real-full-f8a46dfa/S8/bundle \
#            --trust <DATA>/c16mkr1/build1/build/B-20261205-real-full-f8a46dfa/S8/dev-trust/trust_list.json --site <SITE>
#   OUT  = output folder for the run JSON files (default: runs/)
#   ART  = build output folder (default: a scratch folder outside the repository; keeps E: untouched)
# Provision experiment (S7 glossary, Q14 related provisions, H1 embedding fusion, S6 local-model terms), optional inputs:
#   LOCAL_TERMS = terms file from extract_local_terms.py (Gemma 3 4B, private scratch)   -> adds the *_LOCAL methods
#   EMB_MODEL   = locally held bge-m3 folder (onnx/model_int8.onnx), EMB_CACHE = vector cache folder -> adds SEM/HYB
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(git -C "$HERE" rev-parse --show-toplevel)
OUT=${OUT:-$HERE/runs}; mkdir -p "$OUT"
: "${SITE:?set SITE to the dev site folder}"
ART=${ART:-${TMPDIR:-/tmp}/mimamsa-v3s1-build}
dotnet build -c Release "$REPO/app/b1/bench/RetrievalEval" --artifacts-path "$ART"
EXE="$ART/bin/RetrievalEval/release/RetrievalEval.dll"
C=$(git -C "$REPO" rev-parse HEAD)
for cfg in "baseline:" "s2:s2" "s3:s2,s3" "s3notes:s2,s3,notes"; do
  l=${cfg%%:*}; f=${cfg#*:}
  dotnet "$EXE" --site "$SITE" --judgment-queries "$HERE/queries/dev_queries.json" \
    --provision-questions "$HERE/queries/dev_questions.json" --out "$OUT/$l.json" --label "$l" --flags "$f" --commit "$C" --repeat 3
done
python -I "$HERE/compare_runs.py" "$OUT"
EXTRA=""
[ -n "$LOCAL_TERMS" ] && EXTRA="$EXTRA --local-terms $LOCAL_TERMS"
[ -n "$EMB_MODEL" ] && EXTRA="$EXTRA --model-dir $EMB_MODEL --onnx onnx/model_int8.onnx --pooling cls --threads 4 --model-label bge-m3@4de13258-int8 --emb-cache ${EMB_CACHE:-$ART/embcache}"
dotnet "$EXE" --provision-experiment --site "$SITE" --set1 "$HERE/queries/dev_questions.json" --set2 "$HERE/queries/dev_questions_set2.json"   --out "$OUT/provisions.json" --commit "$C" $EXTRA
python -I "$HERE/score_provisions.py" "$OUT/provisions.json" --out "$OUT/provisions_scores.json" --md "$OUT/provisions_scores.md"
