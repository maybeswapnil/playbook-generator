# Ansible Playbook Agent - Project Summary

## Overview

A production-ready AI agent that generates Ansible playbooks from natural language using Claude AI and LangGraph. The system implements a sophisticated multi-path routing architecture with self-healing validation.

## Key Features

✅ **Natural Language to Ansible** - Convert plain English to production-ready playbooks
✅ **Multi-Source Intelligence** - Combines Ansible Galaxy + Custom Docs via RAG
✅ **Self-Healing** - Automatic validation and correction loop (ansible-lint + security audit)
✅ **ReAct Planning** - Chain-of-thought reasoning for complex scenarios
✅ **Human-in-the-Loop** - Approval gate before final output
✅ **Extensible** - Easy to add new platforms, tools, and validation rules

## Architecture

### Graph Flow

```
START
  ↓
┌─────────────────┐
│ Intent Parser   │ ← Extract action, target, platform using Claude
└────────┬────────┘
         ↓
┌─────────────────┐
│ Flow Router     │ ← Route to Galaxy/Docs/Hybrid based on platform
└────────┬────────┘
         ↓
    ┌────┴────┐
    ↓         ↓
[Galaxy]   [Docs]
    ↓         ↓
    └────┬────┘
         ↓
┌─────────────────┐
│ Playbook Gen    │ ← Assemble YAML from tasks
└────────┬────────┘
         ↓
┌─────────────────┐
│ Reflector       │ ← Validate + Security Audit (retry up to 3x)
└────────┬────────┘
         ↓
┌─────────────────┐
│ Human Review    │ ← Approval gate
└────────┬────────┘
         ↓
       END
```

### Node Details

**Galaxy Path (Flow A)**
1. `galaxy_search` - Query Galaxy API
2. `collection_scorer` - Rank by downloads/relevance/recency
3. `module_inspector` - Fetch module docs
4. `task_planner_a` - Plan using Galaxy modules

**Docs Path (Flow B)**
1. `doc_ingestor` - Load OpenAPI/HTML docs → Vector DB
2. `rag_retriever` - Semantic search for relevant chunks
3. `chain_of_thought_planner` - ReAct-style reasoning
4. `step_executor` - Convert plan to Ansible tasks

**Shared Path**
1. `playbook_generator` - Assemble YAML
2. `reflector` - Validate (lint + security + syntax)
3. `human_review_gate` - Final approval

## Project Structure

```
playbook-agent/
├── src/
│   ├── agent/              # LangGraph implementation
│   │   ├── __init__.py
│   │   └── graph.py       # Main agent + graph definition
│   ├── nodes/              # Graph nodes
│   │   ├── intent_parser.py
│   │   ├── flow_router.py
│   │   ├── galaxy_nodes.py
│   │   ├── doc_nodes.py
│   │   └── playbook_nodes.py
│   ├── tools/              # LangChain tools
│   │   ├── galaxy_tools.py
│   │   ├── doc_tools.py
│   │   └── validation_tools.py
│   ├── state/              # State schema
│   │   └── schema.py
│   ├── utils/              # Utilities
│   │   └── logging_config.py
│   └── cli.py              # CLI interface
├── tests/
│   └── test_agent.py
├── examples/
│   └── example_usage.py
├── docs/
│   ├── ARCHITECTURE.md
│   └── USER_GUIDE.md
├── config/
│   └── platforms.yaml
├── requirements.txt
├── setup.py
├── Makefile
├── README.md
├── QUICKSTART.md
└── CONTRIBUTING.md
```

## Technical Stack

- **LLM**: Claude Sonnet 4.5 (Anthropic)
- **Framework**: LangGraph + LangChain
- **Vector Store**: ChromaDB (embeddings via Sentence-Transformers)
- **Validation**: ansible-lint, yamllint, custom security rules
- **CLI**: Typer + Rich
- **Testing**: pytest

## Key Components

### 1. State Schema (`src/state/schema.py`)

```python
class AgentState(TypedDict):
    messages: list[BaseMessage]
    intent: Intent | None
    route: str | None  # "galaxy" | "docs" | "hybrid"
    collections: list[dict]
    selected_collection: Collection | None
    module_docs: dict[str, ModuleDoc]
    doc_chunks: list[str]
    plan: list[PlanStep]
    task_blocks: list[str]
    playbook_draft: str | None
    lint_errors: list[str]
    security_issues: list[str]
    retry_count: int
    final_playbook: str | None
    approved: bool
```

### 2. Tools (`src/tools/`)

**Galaxy Tools**
- `galaxy_search_tool(query)` → Search collections
- `galaxy_module_docs_tool(fqcn)` → Fetch module docs

**Doc Tools**
- `openapi_load_tool(source)` → Parse + embed OpenAPI spec
- `html_scrape_tool(url)` → Scrape + embed HTML docs
- `doc_rag_query_tool(question)` → Semantic search

**Validation Tools**
- `ansible_lint_tool(content)` → Run ansible-lint
- `yaml_validate_tool(content)` → YAML syntax check
- `security_audit_tool(content)` → Security scan

### 3. Nodes (`src/nodes/`)

Each node takes `AgentState` and returns partial state update:

```python
def intent_parser_node(state: AgentState) -> dict:
    """Parse user intent using Claude."""
    # Extract action, targets, platform, domain
    return {"intent": parsed_intent}
```

### 4. Agent (`src/agent/graph.py`)

```python
class AnsiblePlaybookAgent:
    def generate(self, query: str) -> str:
        """Generate playbook from natural language."""
        # Run LangGraph, return final_playbook
```

## Usage Examples

### CLI

```bash
# Basic
playbook-agent generate "Discover certificates on Vault"

# Save to file
playbook-agent generate "Deploy nginx on AWS" -o nginx.yml

# Stream intermediate steps
playbook-agent generate "Setup K8s RBAC" --stream

# Validate
playbook-agent validate playbook.yml
```

### Python API

```python
from src.agent import AnsiblePlaybookAgent

agent = AnsiblePlaybookAgent()

# Generate
playbook = agent.generate("Configure PostgreSQL replication")

# Save
with open("postgres.yml", "w") as f:
    f.write(playbook)

# Stream
states = agent.generate("Complex task", stream=True)
for state in states:
    print(state)
```

## Supported Platforms

✅ HashiCorp Vault
✅ AWS (EC2, S3, RDS, etc.)
✅ Azure
✅ Google Cloud Platform
✅ Kubernetes
✅ VMware vSphere
✅ Docker
✅ PostgreSQL, MySQL, MongoDB
✅ Nginx, Redis, HAProxy

*Easy to extend - see `config/platforms.yaml`*

## Validation

Three-layer validation:

1. **YAML Syntax** - Parse errors, indentation
2. **Ansible Lint** - Best practices, deprecated syntax
3. **Security Audit** - Hardcoded secrets, missing no_log, injection risks

## Performance

- **Average Generation Time**: 10-30 seconds
- **LLM Calls**: 2-5 per playbook (intent + planning + retries)
- **Token Usage**: ~5k-15k tokens per playbook
- **Cost**: $0.05-$0.20 per playbook (Claude Sonnet 4.5)

## Extensibility

### Add New Platform

1. Update `config/platforms.yaml`
2. Add to `GALAXY_SUPPORTED_PLATFORMS` in `flow_router.py`
3. Add doc source to `doc_ingestor_node`

### Add New Tool

1. Create in `src/tools/your_tool.py`
2. Decorate with `@tool`
3. Register in `__init__.py`

### Add Validation Rule

Update patterns in `security_audit_tool`:

```python
patterns = {
    "your_rule": (
        r'pattern',
        "severity",
        "Description"
    )
}
```

## Testing

```bash
# Run all tests
make test

# With coverage
make test-coverage

# Watch mode
pytest-watch tests/
```

## Development Workflow

```bash
# Setup
make setup-dev

# Format
make format

# Lint
make lint

# Test
make test

# Run example
make example
```

## Deployment Options

### Local CLI
```bash
pip install -e .
playbook-agent generate "query"
```

### Docker
```bash
docker build -t playbook-agent .
docker run -e ANTHROPIC_API_KEY=key playbook-agent generate "query"
```

### API Server
```python
from fastapi import FastAPI
from src.agent import AnsiblePlaybookAgent

app = FastAPI()
agent = AnsiblePlaybookAgent()

@app.post("/generate")
async def generate(query: str):
    return {"playbook": agent.generate(query)}
```

## Security Considerations

🔒 **API Keys** - Never logged or embedded
🔒 **User Input** - Sanitized before shell execution
🔒 **Generated Code** - Always validated before output
🔒 **Secrets** - Detected and flagged by security audit
🔒 **Human Review** - Required for production deployments

## Roadmap

- [ ] Support for more platforms (Terraform, Pulumi, etc.)
- [ ] Multi-playbook generation (roles, collections)
- [ ] Interactive refinement mode
- [ ] Web UI dashboard
- [ ] Playbook version control integration
- [ ] Cost optimization (caching, smaller models)
- [ ] Multi-language support
- [ ] Integration with CI/CD pipelines

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT License - see [LICENSE](LICENSE)

## Support

- 📧 Email: support@example.com
- 💬 Discord: https://discord.gg/example
- 🐛 Issues: https://github.com/yourusername/playbook-agent/issues
- 📖 Docs: [docs/](docs/)

---

**Built with ❤️ using Claude AI and LangGraph**
