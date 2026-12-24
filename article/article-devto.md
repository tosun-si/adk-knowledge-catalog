---
title: "One glossary for every data agent: Knowledge Catalog and BigQuery"
published: false
description: "Ten business terms moved from a Conversational Analytics agent to Knowledge Catalog: read by every BigQuery data agent at question time, if the region matches."
tags: ai, googlecloud, bigquery, dataengineering
cover_image: https://raw.githubusercontent.com/tosun-si/adk-knowledge-catalog/main/article/images/architecture.png
canonical_url: https://medium.com/@mazlum.tosun/<medium-slug>
---

> *This article was originally published on [Medium](https://medium.com/@mazlum.tosun/<medium-slug>).*

*Ten business terms moved out of a Conversational Analytics agent into Knowledge Catalog, read by every agent at question time, and the region rule that silently breaks it.*

In my [previous article](https://medium.com/@mazlum.tosun/<medium-slug-ca>), I moved the semantics of a World Cup 2026 agent out of its prompt and into a Conversational Analytics (CA) data agent: tables, synonyms, a glossary and verified queries, written as code. It worked, and it scored 24/24 on a golden dataset.

But that glossary belongs to one data agent. "Discipline points" means yellow cards plus three times the red cards, and only that agent knows it. A second agent on the same tables, for another team or another use case, starts from zero. Copy the terms and you have two definitions that will drift apart.

Google's answer is Knowledge Catalog (formerly Dataplex Universal Catalog): define the business terms once, attach them to the columns, and let every agent read them. The docs describe it from the BigQuery console. I wanted to know what really happens with data agents created through the API: is the glossary copied once, or read live? What does a change cost?

So I tested it with two data agents that have no glossary at all. Then I gave them one, without touching them.

![Architecture: the business glossary in Knowledge Catalog, two CA data agents, BigQuery](https://raw.githubusercontent.com/tosun-si/adk-knowledge-catalog/main/article/images/architecture.png)

*Authoring: the glossary, its terms and their column links are code, pushed with `make glossary`. Run time: each data agent reads the tables and, at question time, the terms attached to their columns; nothing is copied into the agents.*

## 1. The setup: two agents with nothing to lean on

The experiment runs on a copy of the dataset, `fifa_world_cup_2026_kc`, in `europe-west1`. If CA really reads the catalog, linking terms to the original tables would change the answers of the agents of my other articles, so they stay out of reach.

Two data agents, created with the CA API:

- `football_kc_tables`: the five tables, the system instruction (persona, joins, the rule about missing xG data) and a 1 GB cost cap;
- `football_kc_verified`: the same, plus the eight verified queries of the previous article.

What they don't have is the point: no `glossary_terms`, no column synonyms, no schema override. The column descriptions are the ones already in BigQuery.

```python
def build_context(*, verified_queries: bool) -> ca.Context:
    context = ca.Context(
        system_instruction=_system_instruction(),
        datasource_references=ca.DatasourceReferences(
            bq=ca.BigQueryTableReferences(
                table_references=[
                    ca.BigQueryTableReference(project_id=PROJECT_ID, dataset_id=DATASET_ID, table_id=t)
                    for t in TABLES
                ]
            )
        ),
        example_queries=example_queries() if verified_queries else [],
    )
    context.options.datasource.big_query_max_billed_bytes = MAX_BILLED_BYTES
    return context
```

To measure, I reused the 24 questions of the previous article (13 golden, 11 held-out). The first run taught me they barely test the glossary: both agents scored **23/24 without a single term**. Gemini already understands "phase finale" or "joueur décisif" on its own. So I added a `glossary` split of seven questions, each one depending on a term of the glossary, with expected values computed in BigQuery.

## 2. Before: what breaks without the terms

Each of the seven questions, three runs per agent, with no glossary anywhere:

| Question | Term it needs | `tables` | `verified` |
|---|---|---|---|
| Points de discipline de l'Argentine ? (17) | Discipline points | 0/3 | 0/3 |
| Style de jeu de l'Espagne ? (solid defence) | Team style | 0/3 | 1/3 |
| Joueur de Ligue 1 le plus efficace ? (Dembélé, 0.91) | Efficiency ranking | 0/3 | 3/3 |
| 4 other questions | Knockout stage, Ligue 1 player, ... | 3/3 | 3/3 |

The failures are honest ones. The agent doesn't invent a formula, it says what it can't find:

```text
Le jeu de données ne contient pas de colonne pour les **points de discipline** (...).
Cependant, l'Argentine a reçu **14 cartons jaunes** et **1 carton rouge** au cours du tournoi.
```

On efficiency, it ranks Kaan Ayhan first: one goal in two minutes, 45 goals per 90. Without the "at least 180 minutes" rule, a cameo tops the list. The held-out question on goals per 90 fails the same way, and once an agent even stopped to ask which criterion I meant.

On the full dataset, before the glossary: **28/31** for `tables`, **27/31** for `verified`.

## 3. The glossary as code

The ten terms are the ones the previous data agent had in its own context, now in a file of their own:

```python
Term(
    "discipline-points",
    "Discipline points",
    "yellow_cards * 1 + red_cards * 3. Lower is cleaner.",
    ("fair-play", "discipline", "équipe la plus propre"),
    (
        ("teams", "yellow_cards"),
        ("teams", "red_cards"),
        ("players", "yellow_cards"),
        ("players", "red_cards"),
    ),
),
```

`catalog/provision.py` pushes them with the Dataplex SDK (the product was renamed, the API and the IAM roles still say `dataplex`): a glossary, its terms, then one `definition` entry link per column. 10 terms, 22 links:

```python
catalog.create_entry_link(
    parent=f"projects/{PROJECT_ID}/locations/{DATASET_LOCATION}/entryGroups/@bigquery",
    entry_link_id=link_id,
    entry_link=dp.EntryLink(
        entry_link_type="projects/dataplex-types/locations/global/entryLinkTypes/definition",
        entry_references=[
            dp.EntryLink.EntryReference(
                name=table_entry, path=f"Schema.{column}", type_="SOURCE"
            ),
            dp.EntryLink.EntryReference(name=term_entry, type_="TARGET"),
        ],
    ),
)
```

Three things I learned writing it:

- **A Knowledge Catalog term has no synonyms field.** A CA glossary term has `labels`, the words users type. Here they go in the description ("Users also say: fair-play, discipline..."). It was enough for every question of the dataset.
- **The term's catalog entry shows up a few seconds after the term.** Link too early and you get a 404 on an entry that does exist. The script waits for it.
- **A data agent takes at most 10 terms per table**, per the docs. With ten terms spread over five tables, I stayed far from it. A real catalog won't.

## 4. The first try did nothing

My first glossary was in `global`. It felt natural: one glossary for the whole company, whatever the region of the data. Everything was created without an error, the links included.

And nothing changed. Same failures, on both agents. Updating the agents through the API didn't help, and neither did a third agent created after the glossary. None of them stored a term (`glossary_terms` stayed empty), which I expected, but none of them used one either.

The answer came from `lookupContext`, the Knowledge Catalog API that returns everything the catalog knows about a table, in one YAML block. On `teams`, the columns had their descriptions and no term at all. I then created a throwaway glossary in `europe-west1`, linked one term to `teams.yellow_cards`, and it showed up at once:

```yaml
    name: yellow_cards
    type: INTEGER
    description: Yellow cards received by the players.
    mode: REQUIRED
    terms: Probe discipline; regional probe
```

**The terms only reach a table from a glossary in the same region as the table.** A `global` glossary accepts the links and is ignored. No error, no warning. I moved the glossary to `europe-west1`, the region of the dataset, and pushed it again with the same script.

## 5. After: read at question time

I didn't touch the agents. No update, no republish, still no term in their context. Same seven questions, three runs for each setup:

| | No glossary | `global` glossary | Glossary in `europe-west1` |
|---|---|---|---|
| `football_kc_tables` | 4/7, 4/7, 4/7 | 4/7, 5/7, 5/7 | **7/7, 7/7, 7/7** |
| `football_kc_verified` | 5/7, 6/7, 5/7 | 4/7, 4/7, 4/7 | **7/7, 7/7, 7/7** |

The discipline question is the cleanest marker, because the weight of a red card is a business choice, not something the data says: it passed in 0 of 6 runs without a glossary, 1 of 6 with the `global` one (a lucky guess of the formula, most likely), and 6 of 6 once the glossary sat in the region of the tables. `scripts/repeat_runs.sh` replays the whole protocol.

The answers now use the definitions of the catalog:

```text
L'Argentine totalise **17 points de discipline** (14 cartons jaunes et 1 carton rouge).

L'Espagne a un style de jeu **SOLID DEFENCE** (défense solide) : elle n'a encaissé qu'un
seul but en 8 matchs (0,13 but encaissé par match, soit moins de 1,0) et a marqué 14 buts.
```

Then the full dataset, 31 questions:

```text
=== football_kc_tables: 31/31 passed (golden 13/13, holdout 11/11, glossary 7/7), 0 answered by a verified query ===
=== football_kc_verified: 31/31 passed (golden 13/13, holdout 11/11, glossary 7/7), 8 answered by a verified query ===
```

The agent with nothing but its tables scores like the data agent of my previous article, whose context I had written term by term. The efficiency question now returns Manzambi (1.36 goals per 90 over 180 minutes or more), because the 180-minute rule comes from the catalog.

## 6. Change one definition, every agent follows

This is the test that makes the case for a shared glossary. I changed one term in Knowledge Catalog only: a red card now weighs 5 points instead of 3. Then I waited 30 seconds and asked the three agents the same question:

```text
football_kc_tables     L'Argentine totalise **19 points de discipline** (14 cartons jaunes et 1 carton rouge).
football_kc_verified   L'Argentine totalise **19 points de discipline** (14 cartons jaunes et 1 carton rouge).
football_kc_fresh      L'Argentine totalise **19 points de discipline** (14 cartons jaunes et 1 carton rouge).
```

14 + 5 = 19. One definition changed, three agents followed, none redeployed. Then I put the original rule back with `make glossary`: the file is the source of truth.

## 7. What stays in the agent

Moving the glossary out doesn't empty the data agent. What I kept there is what only this agent should have:

| Knowledge Catalog (shared) | Data agent (its own) |
|---|---|
| Business terms and their definitions | Verified queries |
| The columns each term applies to | System instruction: persona, joins, refusals |
| Column descriptions (BigQuery) | Cost cap per query |

The line I'd draw: a definition that should mean the same for everyone in the company goes to the catalog. How one agent behaves, and the exact SQL it should reuse, stays in the agent.

## 8. What it doesn't do

- **It's observed behaviour, not a documented API.** The docs describe importing glossary terms from the BigQuery console. Nothing in the CA API references the catalog: the agents simply read it. I measured it on these agents, on 2026-12-24. Pin it with a test like this one before you rely on it.
- **There is no staging for the glossary.** In the previous article, a context change went to `staging_context`, got measured, then published. A term change in the catalog reaches every agent within seconds. That's the point, and it's also the risk: review a term change like a code change, and rerun the golden dataset after it.
- **No synonyms field, 10 terms per table.** The user vocabulary goes into descriptions, and a wide table will hit the limit.
- **The region rule is silent.** A glossary outside the region of the tables is accepted and ignored. Check it with `lookupContext` before blaming the agent.
- **I only tested CA agents.** `lookupContext` is also an MCP tool, so an agent that writes its own SQL could read the same terms. That's the next experiment, not a result.

## 9. Takeaways

- Put the business terms that should mean the same everywhere in **Knowledge Catalog, attached to the columns**, and out of each agent.
- Keep the glossary in **the region of the tables**. A `global` one is silently ignored.
- **Measure with questions that need a term.** A golden dataset that passes without the glossary can't prove it works.
- A shared definition has a shared blast radius: **review and test a term change** like any other change.

Try it on your own data: take the one business term your teams argue about, write it once in Knowledge Catalog, attach it to its columns, and ask two agents the question it answers.

## Resources

- Companion repository: [tosun-si/adk-knowledge-catalog](https://github.com/tosun-si/adk-knowledge-catalog)
- Previous article: [Talk to your BigQuery data: ADK and Conversational Analytics](https://medium.com/@mazlum.tosun/<medium-slug-ca>) and its repository [tosun-si/adk-conversational-analytics](https://github.com/tosun-si/adk-conversational-analytics)
- [Knowledge Catalog: about data context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)
- [Knowledge Catalog: retrieve context (lookupContext)](https://docs.cloud.google.com/dataplex/docs/retrieve-data-context)
- [Conversational analytics in BigQuery](https://docs.cloud.google.com/bigquery/docs/ca/conversational-analytics)

---

If you enjoyed this article, follow me for more content on AI agents, Google Cloud, BigQuery, Software and data engineering:

- [dev.to](https://dev.to/mazlum_tosun)
- [Medium](https://medium.com/@mazlum.tosun)
- [YouTube](https://bit.ly/gcp-learning-mazlum-gb)
- [X](https://x.com/MazlumTosun3)
- [LinkedIn](https://www.linkedin.com/in/mazlum-tosun-900b1812)
