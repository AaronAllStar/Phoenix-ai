# =============================================================================
# Phoenix AaaS — Makefile
# =============================================================================
.PHONY: help dev test prod stop clean logs shell db-shell redis-shell \
        test-unit test-integration lint typecheck provision-models \
        generate-token create-tenant run-flow

COMPOSE := docker compose
COMPOSE_DEV := $(COMPOSE) --profile dev
COMPOSE_TEST := $(COMPOSE) --profile test
COMPOSE_PROD := $(COMPOSE) --profile prod

# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------

ui-install: ## Install frontend dependencies
	cd frontend && npm install

ui-dev: ## Start frontend dev server (local, no Docker)
	cd frontend && npm run dev

ui-build: ## Build frontend for production
	cd frontend && npm run build

ui-typecheck: ## Typecheck frontend
	cd frontend && npm run typecheck

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Development
# ---------------------------------------------------------------------------

dev: ## Start dev environment (CPU, small model + UI)
	$(COMPOSE_DEV) up -d
	@echo ""
	@echo "Phoenix API: http://localhost:8000"
	@echo "API Docs:    http://localhost:8000/docs"
	@echo "Phoenix UI:  http://localhost:3000"
	@echo "Health:      http://localhost:8000/v1/health"

dev-build: ## Build and start dev environment
	$(COMPOSE_DEV) up -d --build

dev-logs: ## Follow dev logs
	$(COMPOSE_DEV) logs -f phoenix-api

dev-down: ## Stop dev environment
	$(COMPOSE_DEV) down

# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------

test: ## Run tests (mocked LLM)
	$(COMPOSE_TEST) up -d --wait
	$(COMPOSE_TEST) exec phoenix-api-test python -m pytest tests/ -v --tb=short
	$(COMPOSE_TEST) down

test-up: ## Start test environment
	$(COMPOSE_TEST) up -d

test-down: ## Stop test environment
	$(COMPOSE_TEST) down

test-unit: ## Run unit tests locally
	python -m pytest tests/test_core.py -v --tb=short

test-integration: ## Run integration tests (logistics flow)
	@echo "Running integration test: Logistics → Data Analysis flow..."
	@python scripts/test_logistics_flow.py

# ---------------------------------------------------------------------------
# Production
# ---------------------------------------------------------------------------

prod: ## Start production environment (requires GPU)
	$(COMPOSE_PROD) up -d
	@echo ""
	@echo "Phoenix API (PROD): http://localhost:8000"
	@echo "GPU acceleration enabled"

prod-build: ## Build and start production
	$(COMPOSE_PROD) up -d --build

prod-down: ## Stop production
	$(COMPOSE_PROD) down

# ---------------------------------------------------------------------------
# Infrastructure
# ---------------------------------------------------------------------------

stop: ## Stop all services
	$(COMPOSE) --profile dev --profile test --profile prod --profile worker down

clean: ## Remove all containers, volumes, and models
	$(COMPOSE) --profile dev --profile test --profile prod --profile worker \
		down -v --remove-orphans
	rm -rf models/*

clean-data: ## Remove data volumes only
	docker volume rm -f phoenix-ai_pgdata phoenix-ai_redisdata 2>/dev/null || true

logs: ## Follow all logs
	$(COMPOSE) --profile dev logs -f

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

db-shell: ## Connect to PostgreSQL
	docker exec -it phoenix-postgres psql -U phoenix -d phoenix_aas

db-reset: ## Reset database
	docker exec -it phoenix-postgres psql -U phoenix -d phoenix_aas -c "DROP SCHEMA IF EXISTS tenant_demo_acme CASCADE; DROP SCHEMA IF EXISTS tenant_demo_healthco CASCADE; DROP SCHEMA IF EXISTS tenant_demo_logistics CASCADE;"
	$(COMPOSE) down postgres
	docker volume rm -f phoenix-ai_pgdata 2>/dev/null || true
	$(COMPOSE_DEV) up -d postgres
	@echo "Database reset complete"

# ---------------------------------------------------------------------------
# Redis
# ---------------------------------------------------------------------------

redis-shell: ## Connect to Redis
	docker exec -it phoenix-redis redis-cli

redis-flush: ## Flush Redis cache
	docker exec -it phoenix-redis redis-cli FLUSHDB

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

provision-models: ## Download models
	$(COMPOSE) --profile provision up model-provisioner
	$(COMPOSE) --profile provision down

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

generate-token: ## Generate JWT token for demo tenant
	@python -c "
import jwt, time
token = jwt.encode({'tenant_id': 'demo-acme', 'roles': ['user'], 'iat': int(time.time())}, 'dev-secret-change-me', algorithm='HS256')
print(f'Token for demo-acme:')
print(token)
print()
print('Usage:')
print(f'  curl -H \"Authorization: Bearer {token}\" http://localhost:8000/v1/agents')
"

create-tenant: ## Create a new tenant (usage: make create-tenant TENANT=my-tenant)
	@python -c "
import requests, json
token = '$(shell python -c "import jwt, time; print(jwt.encode({'tenant_id': 'admin', 'roles': ['admin'], 'iat': int(time.time())}, 'dev-secret-change-me', algorithm='HS256'))")'
print('Creating tenant: $(TENANT)')
" 2>/dev/null || echo "Run: docker exec phoenix-postgres psql -U phoenix -d phoenix_aas -c \"SELECT create_tenant_schema('$(TENANT));\""

run-flow: ## Test logistics flow end-to-end
	@echo "Testing logistics signal → router → experts → aggregator..."
	@python scripts/test_logistics_flow.py

shell: ## Shell into API container
	$(COMPOSE_DEV) exec phoenix-api /bin/bash

admin: ## Start admin & monitoring tools (Grafana, Prometheus, Tempo)
	$(COMPOSE) --profile admin up -d
	@echo "pgAdmin:         http://localhost:5050"
	@echo "Redis Commander: http://localhost:8081"
	@echo "Grafana:         http://localhost:3001 (user/pass: admin/admin)"
	@echo "Prometheus:      http://localhost:9090"
	@echo "Tempo (Traces):  http://localhost:3200"

# ---------------------------------------------------------------------------
# Monitoring & Performance
# ---------------------------------------------------------------------------

benchmark: ## Run inference benchmark (tokens/sec)
	python scripts/benchmark_inference.py

load-test: ## Run concurrent load simulation (usage: make load-test COUNT=100)
	python scripts/load_simulator.py $(COUNT)

backup: ## Run automated database and model backup
	./scripts/backup/run-backup.sh

terraform-init: ## Initialize Terraform
	cd scripts/infra/terraform && terraform init

terraform-plan: ## Plan infrastructure changes
	cd scripts/infra/terraform && terraform plan

terraform-apply: ## Apply infrastructure changes (deploy GPU nodes)
	cd scripts/infra/terraform && terraform apply
