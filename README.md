# Ansible Playbook Generation Agent

An AI-powered agent using Claude AI and LangGraph to automatically generate Ansible playbooks from natural language descriptions.

## Architecture Overview

The agent follows a multi-path routing architecture:

1. **Intent Parser** - Extracts action, target, platform, and domain from user input
2. **Flow Router** - Routes to Galaxy, Docs, or Hybrid path based on collection availability
3. **Galaxy Path (Flow A)** - Uses Ansible Galaxy collections and module documentation
4. **Docs/Spec Path (Flow B)** - Uses RAG over OpenAPI specs and vendor documentation
5. **Playbook Generator** - Assembles validated YAML playbooks
6. **Reflector** - Self-critique loop with ansible-lint and security auditing
7. **Human Review Gate** - Final approval step before output

## Features

- Natural language to Ansible playbook conversion
- Multi-source intelligence (Galaxy + Custom Docs)
- ReAct-style chain-of-thought planning
- Self-validation and error correction
- Security auditing (hardcoded secrets, no_log checks)
- Human-in-the-loop approval

## Project Structure

```
playbook-agent/
├── src/
│   ├── agent/              # LangGraph agent implementation
│   ├── nodes/              # Individual graph nodes
│   ├── tools/              # Tool implementations
│   ├── state/              # State schema definitions
│   └── utils/              # Helper utilities
├── tests/                  # Unit and integration tests
├── examples/               # Example runs and outputs
├── config/                 # Configuration files
└── requirements.txt        # Python dependencies
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```python
from src.agent import AnsiblePlaybookAgent

agent = AnsiblePlaybookAgent()
playbook = agent.generate("Discover certificates and keys on HashiCorp Vault")
print(playbook)
```

## Requirements

- Python 3.11+
- Anthropic API key (Claude)
- ansible-lint
- yamllint
