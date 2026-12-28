########################################################################################################################
# Docker
########################################################################################################################
COMPOSE := docker compose --env-file .env --env-file .env.docker

# The commit goes into the image: a model from an image without one is not registered (winterload.repository.champion).
# `up` and `setup` build the image too, if there is none yet.
up build setup: export GIT_SHA = $(shell git rev-parse HEAD)

up:
	@$(COMPOSE) up -d

# Kestra runs the pipelines in the local `winterload` image. Rebuild it after code changes.
build:
	@$(COMPOSE) build winterload

down:
	@$(COMPOSE) down

stop:
	@$(COMPOSE) down -v --rmi all --remove-orphans


########################################################################################################################
# Secrets
########################################################################################################################
# Fills the SMTP settings of the alert mail into .env from 1Password, where the maintainer keeps them. Nothing else
# needs 1Password: write SMTP_* into .env by hand instead, or leave SMTP_HOST empty and Kestra sends no mail.
# Field IDs, not labels: the item's labels contain spaces and appear twice (IMAP and SMTP).
OP_SMTP := op://srv67/smtp
SECRETS := SMTP_HOST=$(OP_SMTP)/smtp_server SMTP_PORT=$(OP_SMTP)/smtp_port \
	SMTP_USERNAME=$(OP_SMTP)/smtp_username SMTP_PASSWORD=$(OP_SMTP)/pop_password

.PHONY: secrets
secrets:
	@touch .env
	@umask 077; for pair in $(SECRETS); do \
		key=$${pair%%=*}; value=$$(op read "$${pair#*=}") || exit 1; \
		grep -v "^$$key=" .env > .env.tmp || true; \
		printf "%s='%s'\n" "$$key" "$$value" >> .env.tmp; \
		mv .env.tmp .env; \
	done
	@echo "SMTP settings written to .env. Run make up so Kestra picks them up."

########################################################################################################################
# Web UI
########################################################################################################################
# Node 24: npm 10 (Node 22) has an install bug. The same image runs in CI (.github/workflows/ci.yml).
NODE := docker run --rm -v "$(CURDIR)/web":/app -w /app node:24-alpine

.PHONY: ui-key ui-dev ui-down ui-build ui-lint
# Writes the key of the read-only service account winterload-ui (Terraform output) to secrets/winterload-ui.json and
# stores that file as the 1Password Document winterload-ui-gcp (vault srv67), where the srv67 stack reads it.
# The key goes through a file, never through argv.
ui-key:
	@mkdir -p secrets
	@umask 077; terraform -chdir=infra output -raw ui_service_account_key | base64 -d > secrets/winterload-ui.json
	@if op document get winterload-ui-gcp --vault srv67 >/dev/null 2>&1; then \
		op document edit winterload-ui-gcp secrets/winterload-ui.json --vault srv67 >/dev/null; \
	else \
		op document create secrets/winterload-ui.json --vault srv67 --title winterload-ui-gcp --file-name winterload-ui.json >/dev/null; \
	fi
	@echo "Key written to secrets/winterload-ui.json and stored as winterload-ui-gcp in the 1Password vault srv67."

# API and site on http://localhost:3000, with production BigQuery and the public MLflow.
ui-dev:
	@docker compose -f docker-compose.ui.yaml up --build

ui-down:
	@docker compose -f docker-compose.ui.yaml down

ui-build:
	@docker build --target api -t winterload-api .
	@docker build --target production -t winterload-web web

ui-lint:
	@$(NODE) npm run lint
	@$(NODE) npm run test

########################################################################################################################
# Tests
########################################################################################################################
.PHONY: test lint
test:
	@uv run pytest

# The same checks as CI (.github/workflows/ci.yml)
lint:
	@uv run ruff check .

.PHONY: evidence evidence-local charts diagrams
# Exports the run evidence to docs/runs. FROM= picks the folder with the atc browser downloads. The MLflow runs come
# from ml.darker.dev, whatever MLFLOW_TRACKING_URI says, with MLFLOW_TRACKING_USERNAME/PASSWORD from .env.
evidence:
	@MLFLOW_TRACKING_URI=https://ml.darker.dev uv run winterload -p evidence --evidence-from $(or $(FROM),evidence/inbox)
	@$(MAKE) charts

# The same, fetching from the local Kestra (KESTRA_PORT, KESTRA_UI_USER, KESTRA_UI_PASSWORD).
evidence-local:
	@uv run winterload -p evidence

# Renders the diagrams (docs/diagrams/*.mmd -> docs/media/diagrams/*.svg) and redraws the charts
# (docs/runs/*.csv -> docs/media/runs/*.png) of docs/architecture.md. Needs Docker, no server.
charts: diagrams
	@uv run python -m winterload.pipeline.evidence_charts

# mermaid-cli from its official image, so the project needs no Node. Pinned: a new Mermaid can change the layout.
MERMAID := docker run --rm -u $(shell id -u):$(shell id -g) -v $(CURDIR)/docs:/data \
	ghcr.io/mermaid-js/mermaid-cli/mermaid-cli:11.4.2
diagrams:
	@mkdir -p docs/media/diagrams
	@for source in docs/diagrams/*.mmd; do \
		name=$$(basename $$source .mmd); \
		$(MERMAID) --quiet -b white -i /data/diagrams/$$name.mmd -o /data/media/diagrams/$$name.svg || exit 1; \
	done
	@echo "Rendered $$(ls docs/diagrams/*.mmd | wc -l | tr -d ' ') diagram(s) to docs/media/diagrams"

########################################################################################################################
# Feast feature store
########################################################################################################################
# --env-file: Feast picks its config from FEAST_FS_YAML_FILE_PATH (default: feature_store.yaml) and
# expands ${GCP_PROJECT_ID} etc. in it, all from .env.
FEAST := uv run --env-file .env feast --chdir src/winterload/feature_repo/

apply:
	@$(FEAST) apply

########################################################################################################################
# Terraform
########################################################################################################################
# Reads a value from .env, so Terraform targets the same project and dataset as the pipelines.
env = $(shell sed -n 's/^$(1)=//p' .env 2>/dev/null)

OFFLINE_STORAGE := $(or $(call env,OFFLINE_STORAGE),s3)
export TF_VAR_project_id := $(call env,GCP_PROJECT_ID)
export TF_VAR_region := $(call env,BIGQUERY_LOCATION)
export TF_VAR_dataset_id := $(call env,BIGQUERY_DATASET)
TF_STATE_BUCKET := $(TF_VAR_project_id)-tfstate
DEV_DATASET := $(TF_VAR_dataset_id)_dev
DEV_TABLES := energy_load weather_forecast weather_forecast_backup_00utc weather_measurements _markers

.PHONY: dev-data
# Copies the production feature tables into the dev dataset (Terraform creates it), then creates the forecast
# tables and the view there. Rerun to refresh the copy. Forecasts and models of local runs stay out of production.
dev-data:
	@for table in $(DEV_TABLES); do \
		bq cp -f $(TF_VAR_project_id):$(TF_VAR_dataset_id).$$table $(TF_VAR_project_id):$(DEV_DATASET).$$table || exit 1; \
	done
	@BIGQUERY_DATASET=$(DEV_DATASET) uv run python -c "from winterload.storage import setup; setup()"
TERRAFORM := terraform -chdir=infra

.PHONY: tf-init tf-plan tf-apply
# Terraform can't create the bucket it keeps its state in, so this does it once (infra/state.tf then
# imports and tracks it). Idempotent.
tf-init:
	@gcloud storage buckets describe gs://$(TF_STATE_BUCKET) --project=$(TF_VAR_project_id) >/dev/null 2>&1 || ( \
		gcloud storage buckets create gs://$(TF_STATE_BUCKET) --project=$(TF_VAR_project_id) \
			--location=$(TF_VAR_region) --uniform-bucket-level-access --public-access-prevention && \
		gcloud storage buckets update gs://$(TF_STATE_BUCKET) --versioning )
	@$(TERRAFORM) init -backend-config="bucket=$(TF_STATE_BUCKET)"

tf-plan:
	@$(TERRAFORM) plan

# Shows the plan once more and asks for confirmation before changing anything.
tf-apply:
	@$(TERRAFORM) apply

########################################################################################################################
# Jupyter Lab
########################################################################################################################
JUPYTER_PORT := 8888
# The hash of the local development password (the password itself is not in the repository), fixed so the PyCharm IDE
# can always connect. For your own: run
#  $ uv run python -c "from jupyter_server.auth import passwd; print(passwd('<your password>'))"
# copy the hash and replace $ with $$
JUPYTER_HASH := argon2:$$argon2id$$v=19$$m=10240,t=10,p=8$$2lqexcURFVaXL+cylP8Ruw$$1ks8giO4WUDQD0BbfObkX44hsWd0g/ZZgGCK3TCYzoo

lab:
	@uv run jupyter lab --ServerApp.port=$(JUPYTER_PORT) --ServerApp.port_retries=0 --PasswordIdentityProvider.hashed_password='$(JUPYTER_HASH)'


########################################################################################################################
# Setup winterload
########################################################################################################################
.PHONY: setup lab
setup:
	# @make stop
	@$(COMPOSE) up -d --wait
# BigQuery: provision the project first -- storage.setup() creates the tables inside Terraform's dataset.
ifeq ($(OFFLINE_STORAGE),bigquery)
	@make tf-init
	@make tf-apply
endif
	@uv run python -c "from winterload.storage import setup; setup()"
	@make apply