"""Replay the golden dataset against one CA data agent of this repo.

Same 24 cases and same checks as adk-conversational-analytics (copied from
adk-a2ui-copilotkit), so a score here compares with the data agent whose
glossary lives in its own context.

    CA_DATA_AGENT_ID=football_kc_tables uv run python -m golden_dataset.runner raw
    CA_DATA_AGENT_ID=football_kc_verified uv run python -m golden_dataset.runner raw holdout

`requires_sql` (default true): the case fails if no BigQuery job ran in the
turn. Each result says which path answered: `verified` (a verified query of
the data agent was reused) or `generated` (CA wrote the SQL).

Exit code 0 if every case passes, 1 otherwise.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DATA_AGENT_ID = os.environ.get("CA_DATA_AGENT_ID", "football_kc_tables")
DATASET_PATH = Path(__file__).parent / "dataset.yaml"
# raw target only: STAGING tests `make data-agent-stage` before publishing.
CONTEXT_VERSION = os.environ.get("CA_CONTEXT_VERSION", "PUBLISHED")
_NUMBER = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?(?![\d])")


@dataclass(frozen=True)
class Answer:
    text: str  # full answer, as returned
    norm: str  # lower-case, accents stripped
    numbers: list[float]
    sql_ran: bool  # did a BigQuery job run in this turn?
    verified: bool  # was a verified query reused (CA fast path)?
    seconds: float


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return no_accents.lower().replace("’", "'")


def _answer(text: str, stream: Any, seconds: float) -> Answer:
    """`stream`: the CA messages, snake_case (raw API) or camelCase (ADK tool)."""
    dumped = json.dumps(stream)
    numbers = [float(n.replace(",", ".")) for n in _NUMBER.findall(text)]
    return Answer(
        text=text,
        norm=normalize(text),
        numbers=numbers,
        sql_ran='"big_query_job"' in dumped or '"bigQueryJob"' in dumped,
        verified='"matched_query"' in dumped or '"matchedQuery"' in dumped,
        seconds=seconds,
    )


def ask_raw(question: str) -> Answer:
    """Stateless call to the published data agent, the way ADK and MCP call it."""
    from google.cloud import geminidataanalytics_v1 as ca

    from settings import CA_PARENT

    start = time.monotonic()
    client = ca.DataChatServiceClient()
    request = ca.ChatRequest(
        parent=CA_PARENT,
        messages=[ca.Message(user_message=ca.UserMessage(text=question))],
        data_agent_context=ca.DataAgentContext(
            data_agent=f"{CA_PARENT}/dataAgents/{DATA_AGENT_ID}",
            context_version=CONTEXT_VERSION,
        ),
    )
    final, stream = [], []
    for response in client.chat(request=request, timeout=300):
        sm = ca.Message.to_dict(response, use_integers_for_enums=False).get(
            "system_message", {}
        )
        stream.append(sm)
        text = sm.get("text") or {}
        if text.get("text_type") == "FINAL_RESPONSE":
            final.extend(text.get("parts", []))
    return _answer("\n".join(final), stream, time.monotonic() - start)


TARGETS: dict[str, Callable[[str], Answer]] = {"raw": ask_raw}


# --- checks (identical to the sibling repo) ----------------------------------


def _alternatives(item: str | list[str]) -> list[str]:
    return [normalize(a) for a in (item if isinstance(item, list) else [item])]


def check(answer: Answer, expect: dict[str, Any]) -> list[str]:
    """Return the list of broken expectations (empty = pass)."""
    errors = []
    # Every number must come from BigQuery: a right answer from memory is a fail.
    if expect.get("requires_sql", True) and not answer.sql_ran:
        errors.append("answered WITHOUT querying BigQuery")
    for needle in expect.get("contains_all", []):
        if normalize(needle) not in answer.norm:
            errors.append(f"missing {needle!r}")
    if "contains_any" in expect and not any(
        normalize(n) in answer.norm for n in expect["contains_any"]
    ):
        errors.append(f"none of {expect['contains_any'][:4]}… found")
    if "matching_any" in expect and not any(
        re.search(rx, answer.norm) for rx in expect["matching_any"]
    ):
        errors.append("no refusal / negation found")
    cursor = -1
    for item in expect.get("ordered", []):
        positions = [
            p
            for p in (answer.norm.find(a, cursor + 1) for a in _alternatives(item))
            if p != -1
        ]
        if not positions:
            errors.append(f"order broken at {item!r}")
            break
        cursor = min(positions)
    for n in expect.get("numbers", []):
        if float(n) not in answer.numbers:
            errors.append(f"number {n} missing")
    for pattern in expect.get("not_matching", []):
        if re.search(pattern, answer.norm):
            errors.append(f"matches forbidden /{pattern}/")
    return errors


def load_cases(ids: list[str] | None = None) -> list[dict[str, Any]]:
    cases = yaml.safe_load(DATASET_PATH.read_text())
    # an id selects one case, a split name (golden, holdout) selects its cases
    return [
        c for c in cases if not ids or c["id"] in ids or c.get("split", "golden") in ids
    ]


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in TARGETS:
        print(f"usage: python -m golden_dataset.runner {{{'|'.join(TARGETS)}}} [ids…]")
        return 2
    ask, cases = TARGETS[argv[0]], load_cases(argv[1:])
    failed, verified = 0, 0
    scores: dict[str, list[int]] = {}  # split → [passed, total]
    for case in cases:
        score = scores.setdefault(case.get("split", "golden"), [0, 0])
        score[1] += 1
        print(f"→ {case['id']:<28}", end=" ", flush=True)
        try:
            answer = ask(case["question"])
        except Exception as exc:  # noqa: BLE001 — network, 5xx, timeout, CA API error: the case fails
            failed += 1
            print(f"ERROR  {exc}")
            continue
        errors = check(answer, case["expect"])
        path = (
            "verified"
            if answer.verified
            else "generated"
            if answer.sql_ran
            else "NO SQL"
        )
        verified += answer.verified
        tag = f"[{path:<9} {answer.seconds:5.1f}s]"
        if errors:
            failed += 1
            print(f"FAIL   {tag} {'; '.join(errors)}")
            print(f"       answer: {answer.text[:300]!r}")
        else:
            score[0] += 1
            print(f"ok     {tag}")
    per_split = ", ".join(f"{k} {p}/{t}" for k, (p, t) in scores.items())
    print(
        f"\n=== {DATA_AGENT_ID}: {len(cases) - failed}/{len(cases)} passed ({per_split}), "
        f"{verified} answered by a verified query ==="
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
