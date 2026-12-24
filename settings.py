"""Shared identifiers: GCP project, dataset, Knowledge Catalog and CA locations."""

import os
import sys

PROJECT_ID = os.environ.get("GCP_PROJECT_ID") or sys.exit(
    "Set GCP_PROJECT_ID (see .envrc.example)."
)
# Copy of fifa_world_cup_2026 (europe-west1) made for this experiment, so the
# glossary links never touch the dataset the other demo agents read.
DATASET_ID = os.environ.get("BQ_DATASET_ID", "fifa_world_cup_2026_kc")
DATASET_LOCATION = "europe-west1"

# Same region as the tables: lookupContext (and the agents) only see the terms
# of a glossary in the region of the table, and an entry link lives there too.
# Override with GLOSSARY_LOCATION=global to reproduce the silent failure.
GLOSSARY_LOCATION = os.environ.get("GLOSSARY_LOCATION", DATASET_LOCATION)
GLOSSARY_ID = "football-world-cup-2026"

CA_LOCATION = "global"
CA_PARENT = f"projects/{PROJECT_ID}/locations/{CA_LOCATION}"


def fq(table: str) -> str:
    """Fully qualified BigQuery table name."""
    return f"{PROJECT_ID}.{DATASET_ID}.{table}"
