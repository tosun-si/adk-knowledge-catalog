#!/usr/bin/env bash
# Run the glossary split N times on both agents, for each glossary setup:
#   none      no glossary in Knowledge Catalog
#   global    glossary in `global` (links accepted, terms never seen)
#   regional  glossary in the region of the tables
# Ends with the regional glossary in place. Outputs in runs/repeat/.
set -uo pipefail
N="${N:-3}"
OUT=runs/repeat
mkdir -p "$OUT"
AGENTS=(football_kc_tables football_kc_verified)

measure() {
  local setup=$1
  sleep 60  # let the catalog settle after the change
  for i in $(seq 1 "$N"); do
    for agent in "${AGENTS[@]}"; do
      CA_DATA_AGENT_ID=$agent uv run python -m golden_dataset.runner raw glossary \
        > "$OUT/$setup-$agent-$i.txt" 2>&1 &
    done
    wait
    grep -h "===" "$OUT/$setup"-*-"$i".txt
  done
}

uv run python -m catalog.provision --delete
measure none
GLOSSARY_LOCATION=global uv run python -m catalog.provision | tail -1
measure global
GLOSSARY_LOCATION=global uv run python -m catalog.provision --delete
uv run python -m catalog.provision | tail -1
measure regional
