#!/usr/bin/env bash
# Copy the World Cup tables into a dataset of their own, so the glossary links
# of this experiment never reach the dataset other agents read.
set -euo pipefail
PROJECT="${GCP_PROJECT_ID:?set GCP_PROJECT_ID}"
SRC="${PROJECT}:fifa_world_cup_2026"
DST="${PROJECT}:${BQ_DATASET_ID:-fifa_world_cup_2026_kc}"
bq --location=europe-west1 show "$DST" >/dev/null 2>&1 \
  || bq --location=europe-west1 mk --dataset --description "Copy of fifa_world_cup_2026 for the Knowledge Catalog experiment" "$DST"
for table in players teams matches team_matches player_matches; do
  bq cp -q -f "${SRC}.${table}" "${DST}.${table}"
done
bq ls "$DST"
