#!/bin/sh
# V3-S1/S2/S3 reproducible measurement. Development query files only (queries/, see queries/SOURCE.md).
#   SITE = a NEW, private dev site (never the active installation), made once with:
#     python -I make_dev_site.py --bundle <DATA>/c16mkr1/build1/build/B-20261205-real-full-f8a46dfa/S8/bundle \
#            --trust <DATA>/c16mkr1/build1/build/B-20261205-real-full-f8a46dfa/S8/dev-trust/trust_list.json --site <SITE>
#   OUT  = output folder for the run JSON files (default: runs/)
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(git -C "$HERE" rev-parse --show-toplevel)
OUT=${OUT:-$HERE/runs}; mkdir -p "$OUT"
: "${SITE:?set SITE to the dev site folder}"
dotnet build -c Release "$REPO/app/b1/bench/RetrievalEval"
EXE="$REPO/app/b1/bench/RetrievalEval/bin/Release/net10.0/RetrievalEval.dll"
C=$(git -C "$REPO" rev-parse HEAD)
for cfg in "baseline:" "s2:s2" "s3:s2,s3" "s3notes:s2,s3,notes"; do
  l=${cfg%%:*}; f=${cfg#*:}
  dotnet "$EXE" --site "$SITE" --judgment-queries "$HERE/queries/dev_queries.json" \
    --provision-questions "$HERE/queries/dev_questions.json" --out "$OUT/$l.json" --label "$l" --flags "$f" --commit "$C" --repeat 3
done
python -I "$HERE/compare_runs.py" "$OUT"
