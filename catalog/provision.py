"""Create or update the business glossary in Knowledge Catalog (idempotent).

1. the glossary (in the region of the tables) and its terms (create, or update the description);
2. a `definition` entry link from each column to its term, in the region of
   the table. A term's catalog entry appears a few seconds after the term, so
   the links wait for it.

Usage:
    uv run python -m catalog.provision [--delete]
"""

import argparse
import time

from google.api_core import exceptions
from google.cloud import dataplex_v1 as dp
from google.protobuf import field_mask_pb2

from catalog.glossary import TERMS, Term
from settings import (
    DATASET_ID,
    DATASET_LOCATION,
    GLOSSARY_ID,
    GLOSSARY_LOCATION,
    PROJECT_ID,
)

GLOSSARY = (
    f"projects/{PROJECT_ID}/locations/{GLOSSARY_LOCATION}/glossaries/{GLOSSARY_ID}"
)
LINK_PARENT = (
    f"projects/{PROJECT_ID}/locations/{DATASET_LOCATION}/entryGroups/@bigquery"
)
DEFINITION = "projects/dataplex-types/locations/global/entryLinkTypes/definition"


def _link_id(term: Term, table: str, column: str) -> str:
    return f"{term.term_id}--{table}--{column}".replace("_", "-")


def _table_entry(project_number: str, table: str) -> str:
    return (
        f"projects/{project_number}/locations/{DATASET_LOCATION}/entryGroups/@bigquery/"
        f"entries/bigquery.googleapis.com/projects/{PROJECT_ID}/datasets/{DATASET_ID}/tables/{table}"
    )


def upsert_glossary(glossaries: dp.BusinessGlossaryServiceClient) -> None:
    try:
        glossaries.get_glossary(name=GLOSSARY)
    except exceptions.NotFound:
        print(f"Creating {GLOSSARY}")
        glossaries.create_glossary(
            parent=GLOSSARY.rsplit("/glossaries/", 1)[0],
            glossary_id=GLOSSARY_ID,
            glossary=dp.Glossary(
                display_name="Football World Cup 2026",
                description="Business vocabulary of the 2026 FIFA World Cup tables.",
            ),
        ).result(timeout=300)


def upsert_term(glossaries: dp.BusinessGlossaryServiceClient, term: Term) -> None:
    name = f"{GLOSSARY}/terms/{term.term_id}"
    body = dp.GlossaryTerm(
        name=name,
        display_name=term.display_name,
        description=term.full_description,
        parent=GLOSSARY,
    )
    try:
        current = glossaries.get_glossary_term(name=name)
    except exceptions.NotFound:
        print(f"  + term {term.term_id}")
        glossaries.create_glossary_term(
            parent=GLOSSARY, term_id=term.term_id, term=body
        )
        return
    if (current.display_name, current.description) != (
        body.display_name,
        body.description,
    ):
        print(f"  ~ term {term.term_id}")
        glossaries.update_glossary_term(
            term=body,
            update_mask=field_mask_pb2.FieldMask(paths=["display_name", "description"]),
        )


def _term_entries(
    catalog: dp.CatalogServiceClient, wait_s: int = 180
) -> dict[str, str]:
    """term_id → catalog entry name, once every term has its entry."""
    parent = (
        f"projects/{PROJECT_ID}/locations/{GLOSSARY_LOCATION}/entryGroups/@dataplex"
    )
    suffix = f"/glossaries/{GLOSSARY_ID}/terms/"
    deadline = time.monotonic() + wait_s
    while True:
        found = {
            e.name.rsplit("/", 1)[1]: e.name
            for e in catalog.list_entries(parent=parent)
            if suffix in e.name
        }
        if all(t.term_id in found for t in TERMS) or time.monotonic() > deadline:
            return found
        time.sleep(10)


def link_columns(catalog: dp.CatalogServiceClient) -> None:
    entries = _term_entries(catalog)
    # The term entry name carries the project NUMBER, which the table entry needs too.
    project_number = (
        next(iter(entries.values())).split("/entries/projects/", 1)[1].split("/")[0]
    )
    for term in TERMS:
        for table, column in term.columns:
            link_id = _link_id(term, table, column)
            try:
                catalog.create_entry_link(
                    parent=LINK_PARENT,
                    entry_link_id=link_id,
                    entry_link=dp.EntryLink(
                        entry_link_type=DEFINITION,
                        entry_references=[
                            dp.EntryLink.EntryReference(
                                name=_table_entry(project_number, table),
                                path=f"Schema.{column}",
                                type_="SOURCE",
                            ),
                            dp.EntryLink.EntryReference(
                                name=entries[term.term_id], type_="TARGET"
                            ),
                        ],
                    ),
                )
                print(f"  + link {table}.{column} -> {term.term_id}")
            except exceptions.AlreadyExists:
                pass


def delete_all(
    catalog: dp.CatalogServiceClient, glossaries: dp.BusinessGlossaryServiceClient
) -> None:
    for term in TERMS:
        for table, column in term.columns:
            try:
                catalog.delete_entry_link(
                    name=f"{LINK_PARENT}/entryLinks/{_link_id(term, table, column)}"
                )
            except exceptions.NotFound:
                pass
        try:
            glossaries.delete_glossary_term(name=f"{GLOSSARY}/terms/{term.term_id}")
        except exceptions.NotFound:
            pass
    try:
        glossaries.delete_glossary(name=GLOSSARY).result(timeout=300)
    except exceptions.NotFound:
        pass
    print(f"Deleted {GLOSSARY}, its terms and their column links")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--delete", action="store_true", help="delete links, terms, glossary"
    )
    args = parser.parse_args()

    catalog = dp.CatalogServiceClient()
    glossaries = dp.BusinessGlossaryServiceClient()
    if args.delete:
        delete_all(catalog, glossaries)
        return
    upsert_glossary(glossaries)
    print(f"Terms of {GLOSSARY}")
    for term in TERMS:
        upsert_term(glossaries, term)
    print(f"Column links in {LINK_PARENT}")
    link_columns(catalog)
    print("OK")


if __name__ == "__main__":
    main()
