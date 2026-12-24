# CLAUDE.md — adk-knowledge-catalog

Experiment + article: CA data agents that read one business glossary from
Knowledge Catalog (formerly Dataplex Universal Catalog). Sibling repos:
`adk-conversational-analytics` (glossary inside the data agent),
`adk-a2ui-copilotkit` (builds the dataset).

## Key rules

- **The glossary lives in Knowledge Catalog, never in the data agents.**
  `catalog/glossary.py` is the source of truth; `make glossary` after any
  change. The agents keep only verified queries, system instruction, cost cap.
- **Glossary in the region of the tables** (`europe-west1`): a `global`
  glossary accepts the links but no agent or `lookupContext` sees its terms.
- **Entry links live in the table's region** (`.../locations/europe-west1/entryGroups/@bigquery`).
  A term's catalog entry appears seconds after the term: link after it exists.
- **No synonyms field on a KC term**: user words go in the description.
  A data agent takes at most 10 terms per table.
- **Dataset copy `fifa_world_cup_2026_kc`**: never link terms to
  `fifa_world_cup_2026`, other demo agents read it.
- A term change reaches every agent within seconds, with no staging:
  rerun `make golden-all` after it.

## Stack

- google-cloud-geminidataanalytics >= 0.13.7 (no Knowledge Catalog field in v1 or v1beta)
- google-cloud-dataplex >= 2.22 (`BusinessGlossaryServiceClient`, `CatalogServiceClient.lookup_context`)
- Personal open-source repo → descriptive commit titles, no Co-Authored-By.
