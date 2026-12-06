#!/bin/sh
# V3-S1 reproducible run. <DATA> = data root, <SITE> = new empty dev-site folder (never the active installation).
# 1) dev site from the MKR-1 full dev bundle (read-only):  python -I make_dev_site.py --bundle <DATA>/c16mkr1/build1/build/B-20261205-real-full-f8a46dfa/S8/bundle --trust <same>/S8/dev-trust/trust_list.json --site <SITE>
# 2) query files from the roadmap commit, then measure:
set -e
REPO=$(git rev-parse --show-toplevel); OUT=${OUT:-S1_BASELINE.json}
git show e9c5777f:legal_knowledge/audit_work/V3-FABLE/A2_retrieval/dev_queries.json > /tmp/dev_queries.json
git show e9c5777f:legal_knowledge/audit_work/V3-FABLE/M_manual/retrieval/dev_questions.json > /tmp/dev_questions.json
dotnet build -c Release "$REPO/app/b1/bench/RetrievalEval"
dotnet "$REPO/app/b1/bench/RetrievalEval/bin/Release/net10.0/RetrievalEval.dll" --site "$SITE" \
  --judgment-queries /tmp/dev_queries.json --provision-questions /tmp/dev_questions.json \
  --out "$OUT" --label baseline --commit "$(git rev-parse HEAD)" --repeat 3
