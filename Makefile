# `make` with no target prints this list.

AGENT ?= football_kc_tables

.DEFAULT_GOAL := help
.PHONY: help sync dataset glossary glossary-delete repeat data-agents data-agents-show data-agents-delete golden golden-all lint

help:  ## Show this help
	@grep -E '^[a-z][a-z0-9-]*:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

sync:  ## Install the Python deps (uv)
	uv sync

dataset:  ## Copy the 5 tables of fifa_world_cup_2026 into fifa_world_cup_2026_kc
	./scripts/copy_dataset.sh

glossary:  ## Create/update the Knowledge Catalog glossary, its terms and column links
	uv run python -m catalog.provision

glossary-delete:  ## Delete the column links, the terms and the glossary
	uv run python -m catalog.provision --delete

data-agents:  ## Create/update the two CA data agents (staging + published)
	uv run python -m data_agents.provision

data-agents-show:  ## Print what each data agent stores (glossary terms, verified queries)
	uv run python -m data_agents.provision --show

data-agents-delete:  ## Delete the two data agents
	uv run python -m data_agents.provision --delete

golden:  ## Golden dataset on one agent: make golden AGENT=football_kc_verified CASES=holdout
	CA_DATA_AGENT_ID=$(AGENT) uv run python -m golden_dataset.runner raw $(CASES)

golden-all:  ## Golden dataset on both agents, one after the other
	$(MAKE) golden AGENT=football_kc_tables
	$(MAKE) golden AGENT=football_kc_verified

repeat:  ## Glossary split N times per agent: no glossary, global, regional (~20 min)
	./scripts/repeat_runs.sh

lint:  ## Ruff
	uv run ruff check . && uv run ruff format --check .
