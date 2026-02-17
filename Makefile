.PHONY: install test lint clean run example docs

# Default Python interpreter
PYTHON := python3

# Installation
install:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -e .

install-dev:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -e ".[dev]"
	$(PYTHON) -m pip install pytest pytest-cov pytest-mock black ruff mypy

# Testing
test:
	pytest tests/ -v

test-coverage:
	pytest tests/ --cov=src --cov-report=html --cov-report=term

test-watch:
	pytest-watch tests/ -v

# Code Quality
lint:
	ruff check src/ tests/
	black --check src/ tests/

format:
	black src/ tests/
	ruff check --fix src/ tests/

type-check:
	mypy src/

# Cleaning
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf build/ dist/ .pytest_cache/ .coverage htmlcov/

clean-vector-store:
	rm -rf data/vector_store/

# Running
run:
	$(PYTHON) -m src.cli generate "$(QUERY)"

example:
	$(PYTHON) examples/example_usage.py

# Generate playbook
generate:
	playbook-agent generate "$(QUERY)" -o output.yml

# Validate playbook
validate:
	playbook-agent validate $(FILE)

# Documentation
docs:
	@echo "Documentation available at:"
	@echo "  - README.md"
	@echo "  - docs/ARCHITECTURE.md"
	@echo "  - docs/USER_GUIDE.md"

# Development setup
setup-dev: install-dev
	cp .env.example .env
	@echo "Please edit .env and add your ANTHROPIC_API_KEY"

# Docker (optional)
docker-build:
	docker build -t playbook-agent:latest .

docker-run:
	docker run -it --rm \
		-e ANTHROPIC_API_KEY=$(ANTHROPIC_API_KEY) \
		-v $(PWD)/data:/app/data \
		playbook-agent:latest generate "$(QUERY)"

# Help
help:
	@echo "Available commands:"
	@echo "  make install          - Install dependencies"
	@echo "  make install-dev      - Install dev dependencies"
	@echo "  make test             - Run tests"
	@echo "  make test-coverage    - Run tests with coverage"
	@echo "  make lint             - Check code style"
	@echo "  make format           - Format code"
	@echo "  make clean            - Remove build artifacts"
	@echo "  make example          - Run example"
	@echo "  make generate QUERY='...' - Generate playbook"
	@echo "  make validate FILE=playbook.yml - Validate playbook"
	@echo "  make docs             - Show documentation"
	@echo "  make help             - Show this help"
