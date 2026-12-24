"""The business glossary of the World Cup data, as code.

Same ten terms as the `glossary_terms` of the CA data agent in the sibling repo
adk-conversational-analytics, moved to Knowledge Catalog so that every agent
reading these tables gets them.

Two differences with a CA glossary term:
- a Knowledge Catalog term has no synonyms field (CA has `labels`): the words
  users type go in the description;
- a term is attached to columns (a `definition` entry link). A data agent
  imports at most 10 terms per table.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    term_id: str
    display_name: str
    description: str
    also_called: tuple[str, ...]
    columns: tuple[tuple[str, str], ...]  # (table, column)

    @property
    def full_description(self) -> str:
        return f"{self.description} Users also say: {', '.join(self.also_called)}."


TERMS = (
    Term(
        "goal-contributions",
        "Goal contributions",
        "goals + assists, from the players table.",
        ("joueur décisif", "contributions", "buts + passes", "le plus décisif"),
        (("players", "goals"), ("players", "assists")),
    ),
    Term(
        "efficiency-ranking",
        "Efficiency ranking",
        "Rankings on goals_per_90 or minutes_per_goal only include players with "
        "minutes_played >= 180; otherwise a one-goal cameo tops the list. Say so.",
        ("efficacité", "le plus efficace", "buts par 90", "ratio"),
        (("players", "goals_per_90"), ("players", "minutes_per_goal")),
    ),
    Term(
        "final-ranking",
        "Final ranking",
        "The final ranking of the TEAMS in the tournament: teams.final_rank_bucket "
        "ascending (1 = champion), stage_reached as the label; teams eliminated in "
        "the same round are tied. Not a player ranking: 'classement des buteurs / "
        "passeurs' is a ranking of players on players.goals / players.assists.",
        ("classement", "classement final", "classement des équipes", "rang final"),
        (("teams", "final_rank_bucket"),),
    ),
    Term(
        "knockout-stage",
        "Knockout stage",
        "Matches with stage_order >= 2 (Round of 32 onwards).",
        ("phase finale", "phase à élimination directe", "matchs à élimination"),
        (
            ("matches", "stage_order"),
            ("team_matches", "stage_order"),
            ("player_matches", "stage_order"),
        ),
    ),
    Term(
        "world-champion",
        "World champion",
        "The champion team: teams.stage_reached = 'Champion' (players: "
        "team_stage_reached = 'Champion').",
        ("champion du monde", "vainqueur", "a gagné la Coupe du monde"),
        (("teams", "stage_reached"), ("players", "team_stage_reached")),
    ),
    Term(
        "ligue-1-player",
        "Ligue 1 player",
        "Player whose club plays in France: players.club_country = 'FRA'.",
        ("joueur de Ligue 1", "championnat de France"),
        (("players", "club_country"),),
    ),
    Term(
        "psg",
        "PSG",
        "Paris Saint-Germain: players.club = 'Paris Saint-Germain'.",
        ("PSG", "Paris", "le club de la capitale"),
        (("players", "club"),),
    ),
    Term(
        "team-style",
        "Team style",
        "OFFENSIVE if goals_for / matches_played >= 2.0, SOLID DEFENCE if "
        "goals_against / matches_played < 1.0, else BALANCED (teams table).",
        ("style de jeu", "équipe offensive", "meilleure défense"),
        (("teams", "goals_for"), ("teams", "goals_against")),
    ),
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
    Term(
        "penalty-shoot-out",
        "Penalty shoot-out",
        "Shoot-out kicks are never goals. A match won on penalties counts as a win.",
        ("tirs au but", "séance de penalties"),
        (
            ("matches", "home_penalties"),
            ("matches", "away_penalties"),
            ("team_matches", "penalties_for"),
            ("team_matches", "penalties_against"),
        ),
    ),
)
