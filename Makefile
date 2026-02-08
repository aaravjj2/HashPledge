.PHONY: up down demo demo-success demo-failure test lint clean logs \
        test-backend test-e2e test-all test-determinism \
        enforce proof submission bootstrap install-e2e

up:
	docker compose up --build -d
	@echo ""
	@echo "=========================================="
	@echo "  HashPledge is starting up..."
	@echo "  Backend API:  http://localhost:8000"
	@echo "  Frontend UI:  http://localhost:5173"
	@echo "  Bitcoin RPC:  localhost:18443"
	@echo "=========================================="
	@echo ""
	@echo "Waiting for services to be ready..."
	@sleep 8
	@echo "Services should be ready. Run 'make demo' to execute the demo."

down:
	docker compose down -v

demo: demo-success demo-failure

demo-success:
	@bash scripts/demo_success.sh

demo-failure:
	@bash scripts/demo_failure.sh

demo-all:
	@bash scripts/demo_all.sh

# Master test target - runs ALL tests via constitutional gate
test: test-all

test-backend:
	@bash scripts/ci/with_test_bitcoind.sh python -m pytest backend/tests/ -v

test-e2e: install-e2e
	@bash scripts/e2e/run_playwright_mcp.sh

test-all:
	@bash scripts/ci/run_all_tests.sh

test-determinism:
	@bash scripts/ci/assert_determinism.sh

install-e2e:
	@echo "Installing Playwright dependencies..."
	cd e2e && npm install
	cd e2e && npx playwright install --with-deps chromium

enforce:
	@bash scripts/ci/enforce_constitution.sh

proof:
	@if [ -z "$(MILESTONE)" ]; then \
		echo "Error: MILESTONE required"; \
		echo "Usage: make proof MILESTONE=integration-zero-skip"; \
		exit 1; \
	fi
	@bash scripts/proofpack/make_proofpack.sh $(MILESTONE)

submission:
	@bash scripts/release/make_submission_bundle.sh

bootstrap:
	@bash scripts/bootstrap_repo.sh

lint:
	cd backend && python -m ruff check app/ tests/ && python -m black --check app/ tests/ && python -m mypy app/ --ignore-missing-imports

clean:
	docker compose down -v --rmi local
	rm -rf backend/__pycache__ backend/.pytest_cache
	rm -rf frontend/node_modules frontend/dist
	rm -rf e2e/node_modules e2e/test-results e2e/playwright-report
	rm -rf artifacts/test_reports artifacts/test_logs artifacts/playwright artifacts/bitcoind-test-data

logs:
	docker compose logs -f

logs-backend:
	docker compose logs -f backend

logs-bitcoin:
	docker compose logs -f bitcoind

help:
	@echo "HashPledge Makefile Targets"
	@echo "============================"
	@echo ""
	@echo "Development:"
	@echo "  make up              - Start all services (docker compose)"
	@echo "  make down            - Stop all services"
	@echo "  make logs            - Follow all service logs"
	@echo "  make clean           - Clean all containers and build artifacts"
	@echo ""
	@echo "Demo:"
	@echo "  make demo            - Run success and failure scenarios"
	@echo "  make demo-success    - Run success scenario only"
	@echo "  make demo-failure    - Run failure scenario only"
	@echo "  make demo-all        - Run complete demo suite"
	@echo ""
	@echo "Testing:"
	@echo "  make test            - Run ALL tests (typescript + backend + e2e)"
	@echo "  make test-backend    - Run backend tests with Dockerized bitcoind"
	@echo "  make test-e2e        - Run E2E tests with Playwright MCP wrapper"
	@echo "  make test-all        - Run all tests via constitutional gate"
	@echo "  make test-determinism - Prove determinism with repeat runs"
	@echo ""
	@echo "Constitutional Enforcement:"
	@echo "  make enforce         - Run all enforcement checks (CI gate)"
	@echo "  make proof MILESTONE=<name> - Generate proof pack for milestone"
	@echo "                         Example: make proof MILESTONE=devpost-final"
	@echo "  make submission      - Create submission bundle (ZIP)"
	@echo ""
	@echo "Repository:"
	@echo "  make bootstrap       - Initialize git repo with initial commit"
	@echo "  make lint            - Run linters and formatters"
	@echo ""
	@echo "Installation:"
	@echo "  make install-e2e     - Install Playwright and dependencies"
	@echo ""
