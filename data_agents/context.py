"""Context of the two data agents: what stays in each agent.

The glossary moved to Knowledge Catalog (catalog/glossary.py), and the column
descriptions already live in BigQuery. What is left here is the agent's own
behaviour, which no other agent should inherit:

- football_kc_tables:   the 5 tables (no schema override), the system
                        instruction and the cost cap;
- football_kc_verified: the same, plus the verified queries.

No `glossary_terms`, no field synonyms: if the agents still understand
"classement" or "joueur décisif", they got it from the catalog.
"""

from pathlib import Path

from google.cloud import geminidataanalytics_v1 as ca

from settings import DATASET_ID, PROJECT_ID, fq

MAX_BILLED_BYTES = 1_000_000_000
TABLES = ("players", "teams", "matches", "team_matches", "player_matches")


def _system_instruction() -> str:
    yaml_text = (Path(__file__).parent / "system_instruction.yaml").read_text()
    return yaml_text.replace("{{DATASET}}", f"{PROJECT_ID}.{DATASET_ID}")


def _player_param() -> ca.QueryParameter:
    return ca.QueryParameter(
        name="player",
        data_type="STRING",
        description="Player last name, lower-case without accents, e.g. 'mbappe'.",
    )


def example_queries() -> list[ca.ExampleQuery]:
    """The 8 verified queries of adk-conversational-analytics, on this dataset."""
    players, team_matches, player_matches = (
        fq("players"),
        fq("team_matches"),
        fq("player_matches"),
    )
    return [
        ca.ExampleQuery(
            natural_language_question="Qui a marqué le plus de buts ?",
            sql_query=f"SELECT player_name, team, goals FROM `{players}` ORDER BY goals DESC, minutes_played ASC LIMIT 5",
        ),
        ca.ExampleQuery(
            natural_language_question="Qui sont les 3 meilleurs buteurs de la France ?",
            sql_query=f"SELECT player_name, goals FROM `{players}` WHERE team = 'France' ORDER BY goals DESC, minutes_played ASC LIMIT 3",
        ),
        ca.ExampleQuery(
            natural_language_question="Quels clubs ont fourni le plus de buts ?",
            sql_query=f"SELECT club, SUM(goals) AS goals FROM `{players}` GROUP BY club ORDER BY goals DESC LIMIT 10",
        ),
        ca.ExampleQuery(
            natural_language_question="Quel joueur du PSG est champion du monde ?",
            sql_query=f"SELECT player_name, team FROM `{players}` WHERE club = 'Paris Saint-Germain' AND team_stage_reached = 'Champion'",
        ),
        ca.ExampleQuery(
            natural_language_question="Le joueur du PSG le plus décisif",
            sql_query=(
                "SELECT player_name, team, goals, assists, goals + assists AS contributions "
                f"FROM `{players}` WHERE club = 'Paris Saint-Germain' "
                "ORDER BY contributions DESC, minutes_played ASC LIMIT 5"
            ),
        ),
        ca.ExampleQuery(
            natural_language_question="Profil complet de {player}",
            sql_query=(
                "SELECT player_name, team, club, position_label, age_at_tournament, "
                "matches_played, matches_started, minutes_played, goals, assists, "
                "goals_per_90, yellow_cards, red_cards "
                f"FROM `{players}` WHERE player_search_name LIKE CONCAT('%', LOWER(@player), '%')"
            ),
            parameters=[_player_param()],
        ),
        ca.ExampleQuery(
            natural_language_question="Buts de {player} match après match",
            sql_query=(
                "SELECT match_date, opponent, stage, goals "
                f"FROM `{player_matches}` WHERE player_search_name LIKE CONCAT('%', LOWER(@player), '%') "
                "ORDER BY match_date"
            ),
            parameters=[_player_param()],
        ),
        ca.ExampleQuery(
            natural_language_question="Buts par phase pour la France et l'Espagne",
            sql_query=(
                "SELECT team, stage, SUM(goals_for) AS goals "
                f"FROM `{team_matches}` WHERE team IN ('France', 'Spain') "
                "GROUP BY team, stage, stage_order ORDER BY team, stage_order"
            ),
        ),
    ]


def build_context(*, verified_queries: bool) -> ca.Context:
    context = ca.Context(
        system_instruction=_system_instruction(),
        datasource_references=ca.DatasourceReferences(
            bq=ca.BigQueryTableReferences(
                table_references=[
                    ca.BigQueryTableReference(
                        project_id=PROJECT_ID, dataset_id=DATASET_ID, table_id=t
                    )
                    for t in TABLES
                ]
            )
        ),
        example_queries=example_queries() if verified_queries else [],
    )
    context.options.datasource.big_query_max_billed_bytes = MAX_BILLED_BYTES
    return context
