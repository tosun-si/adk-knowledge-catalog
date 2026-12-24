"""Create or update the two data agents (staging + published), idempotent.

Usage:
    uv run python -m data_agents.provision [--delete] [--show]
"""

import argparse

from google.api_core import exceptions
from google.cloud import geminidataanalytics_v1 as ca
from google.protobuf import field_mask_pb2

from data_agents.context import build_context
from settings import CA_PARENT

AGENTS = {
    "football_kc_tables": ("World Cup 2026 (KC, tables only)", False),
    "football_kc_verified": ("World Cup 2026 (KC, verified queries)", True),
}
DESCRIPTION = "Players, national teams and matches of the 2026 FIFA World Cup. Glossary from Knowledge Catalog."


def upsert(
    client: ca.DataAgentServiceClient, agent_id: str, display: str, verified: bool
) -> None:
    name = f"{CA_PARENT}/dataAgents/{agent_id}"
    context = build_context(verified_queries=verified)
    agent = ca.DataAgent(
        display_name=display,
        description=DESCRIPTION,
        data_analytics_agent=ca.DataAnalyticsAgent(
            staging_context=context, published_context=context
        ),
        labels={"use-case": "football", "managed-by": "provision-py"},
    )
    try:
        client.get_data_agent(name=name)
    except exceptions.NotFound:
        print(f"Creating {name}")
        client.create_data_agent_sync(
            request=ca.CreateDataAgentRequest(
                parent=CA_PARENT, data_agent_id=agent_id, data_agent=agent
            )
        )
        return
    agent.name = name
    print(f"Updating {name}")
    client.update_data_agent_sync(
        request=ca.UpdateDataAgentRequest(
            data_agent=agent,
            update_mask=field_mask_pb2.FieldMask(
                paths=[
                    "display_name",
                    "description",
                    "labels",
                    "data_analytics_agent.staging_context",
                    "data_analytics_agent.published_context",
                ]
            ),
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--delete", action="store_true")
    parser.add_argument(
        "--show", action="store_true", help="print the stored published context"
    )
    args = parser.parse_args()
    client = ca.DataAgentServiceClient()
    for agent_id, (display, verified) in AGENTS.items():
        name = f"{CA_PARENT}/dataAgents/{agent_id}"
        if args.delete:
            client.delete_data_agent_sync(name=name)
            print(f"Deleted {name}")
        elif args.show:
            ctx = client.get_data_agent(
                name=name
            ).data_analytics_agent.published_context
            print(
                f"== {agent_id}: {len(ctx.glossary_terms)} glossary terms, {len(ctx.example_queries)} verified queries"
            )
            for t in ctx.glossary_terms:
                print(f"   {t.display_name}: {t.labels}")
        else:
            upsert(client, agent_id, display, verified)
    print("OK")


if __name__ == "__main__":
    main()
