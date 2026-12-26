# adk-knowledge-catalog

Two Conversational Analytics data agents on BigQuery that share one business glossary from Knowledge Catalog (formerly Dataplex Universal Catalog), measured on a golden dataset.

## Description

The data agents of [adk-conversational-analytics](https://github.com/tosun-si/adk-conversational-analytics) keep their glossary in their own context, so another agent on the same tables never sees it. Here the same ten business terms live in Knowledge Catalog, attached to the columns they define, and the data agents hold none of them:

- `catalog/`: the glossary, its terms and their column links, as code;
- `data_agents/`: `football_kc_tables` (tables only) and `football_kc_verified` (plus verified queries);
- `golden_dataset/`: 31 questions, 7 of which only pass if the agent knows a term.

Observed on 2026-12-24: both agents score 31/31, read the terms at question time (no republish), and follow a changed definition within 30 seconds. The glossary must be in the region of the tables: a `global` glossary is silently ignored. The full write-up: [One glossary for every data agent](https://github.com/tosun-si/tech-articles/tree/main/knowledge-catalog-shared-glossary) (draft).

## Getting started

### Prerequisites

- [uv](https://docs.astral.sh/uv/) and [direnv](https://direnv.net/)
- `gcloud` and `bq`, with Application Default Credentials (`gcloud auth application-default login`)
- On the GCP project: the Dataplex, BigQuery and Gemini Data Analytics APIs enabled, and the roles `roles/dataplex.catalogEditor`, `roles/bigquery.dataViewer`, `roles/bigquery.jobUser`, `roles/geminidataanalytics.dataAgentCreator` and `roles/geminidataanalytics.dataAgentStatelessUser`
- The `fifa_world_cup_2026` dataset in `europe-west1`, built by [adk-a2ui-copilotkit](https://github.com/tosun-si/adk-a2ui-copilotkit) (`data/`)

### Installation

```bash
git clone git@github.com:tosun-si/adk-knowledge-catalog.git
cd adk-knowledge-catalog
cp .envrc.example .envrc
direnv allow
uv sync
```

### Configuration

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GCP_PROJECT_ID` | yes | — | Project of the dataset, the glossary and the data agents |
| `BQ_DATASET_ID` | no | `fifa_world_cup_2026_kc` | Dataset copy the glossary is attached to |

### Usage

```bash
make dataset        # copy the 5 tables into fifa_world_cup_2026_kc
make data-agents    # create the two data agents, no glossary
make golden-all     # measure before the glossary
make glossary       # glossary, 10 terms, 22 column links in Knowledge Catalog
make golden-all     # measure again, agents untouched
```

`make repeat` replays the whole protocol three times (no glossary, a `global` glossary, a glossary in the region of the tables). `make` lists every command, including `make golden AGENT=football_kc_verified CASES=glossary`, `make data-agents-show` and the `*-delete` targets.

## Development

```bash
make lint
```
