# Contributing to Ansible Playbook Agent

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing.

## Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/playbook-agent.git
   cd playbook-agent
   ```

3. Set up development environment:
   ```bash
   make setup-dev
   ```

4. Create a branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Code Style

- Follow PEP 8
- Use Black for formatting: `make format`
- Use Ruff for linting: `make lint`
- Type hints are encouraged

## Testing

- Write tests for new features
- Maintain >80% code coverage
- Run tests before submitting: `make test`

```python
# Example test
def test_new_feature():
    agent = AnsiblePlaybookAgent()
    result = agent.generate("test query")
    assert result is not None
```

## Pull Request Process

1. Update tests and documentation
2. Run full test suite: `make test`
3. Lint your code: `make lint`
4. Update CHANGELOG.md
5. Submit PR with clear description

## Adding New Platforms

1. Add platform to `config/platforms.yaml`
2. Add to `GALAXY_SUPPORTED_PLATFORMS` in `flow_router.py`
3. Add doc sources to `doc_ingestor_node`
4. Add tests
5. Update documentation

## Adding New Tools

1. Create tool in `src/tools/`
2. Use `@tool` decorator
3. Add docstring with clear description
4. Register in `__init__.py`
5. Add unit tests
6. Update documentation

## Commit Messages

Follow conventional commits:

- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation
- `test:` Tests
- `refactor:` Code refactoring
- `chore:` Maintenance

Example:
```
feat: add support for Azure Key Vault

- Add Azure platform to flow router
- Implement Azure-specific doc ingestion
- Add tests for Azure integration
```

## Questions?

Open an issue for discussion before major changes.
