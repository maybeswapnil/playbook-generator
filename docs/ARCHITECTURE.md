# Ansible Playbook Agent - Architecture

## Overview

The Ansible Playbook Agent is an AI-powered system that converts natural language descriptions into production-ready Ansible playbooks. It uses Claude AI (Anthropic) for intelligent reasoning and LangGraph for state management and workflow orchestration.

## Core Components

### 1. State Management (`src/state/`)

**AgentState** - The central state object that flows through the entire graph:

```python
{
    "messages": [],              # Conversation history
    "intent": Intent,            # Parsed user intent
    "route": "galaxy|docs|hybrid",
    "collections": [],           # Galaxy search results
    "selected_collection": Collection,
    "module_docs": {},          # Module documentation
    "doc_chunks": [],           # RAG retrieved chunks
    "plan": [PlanStep],         # Execution plan
    "task_blocks": [],          # YAML task strings
    "playbook_draft": str,      # Generated playbook
    "lint_errors": [],          # Validation errors
    "security_issues": [],      # Security findings
    "retry_count": int,         # Reflection loop counter
    "final_playbook": str,      # Approved output
    "approved": bool,           # Human approval status
}
```

### 2. Tools (`src/tools/`)

#### Galaxy Tools
- `galaxy_search_tool`: Search Ansible Galaxy for collections
- `galaxy_module_docs_tool`: Fetch module documentation
- `galaxy_collection_install_tool`: Generate install commands

#### Documentation Tools
- `openapi_load_tool`: Parse OpenAPI specs and embed for RAG
- `html_scrape_tool`: Scrape vendor HTML docs
- `doc_rag_query_tool`: Semantic search over embedded docs
- `clear_vector_store_tool`: Clear vector DB

#### Validation Tools
- `ansible_lint_tool`: Run ansible-lint checks
- `yaml_validate_tool`: Validate YAML syntax
- `security_audit_tool`: Check for security issues
- `playbook_dry_run_tool`: Test playbook syntax

### 3. Graph Nodes (`src/nodes/`)

#### Intent Parser
- **Input**: User's natural language query
- **Output**: Structured Intent object
- **Function**: Extracts action, targets, platform, domain using Claude

#### Flow Router
- **Input**: Intent
- **Output**: Route decision (galaxy/docs/hybrid)
- **Logic**:
  - Galaxy: Platform has well-maintained collections
  - Docs: Custom integration needed
  - Hybrid: Complex scenarios benefit from both

#### Galaxy Path (Flow A)

1. **galaxy_search**: Query Galaxy API for relevant collections
2. **collection_scorer**: Rank by downloads, recency, relevance
3. **module_inspector**: Fetch module docs for selected collection
4. **task_planner_a**: Plan task sequence using Claude

#### Docs/RAG Path (Flow B)

1. **doc_ingestor**: Load and embed OpenAPI/HTML docs
2. **rag_retriever**: Query vector store for relevant chunks
3. **chain_of_thought_planner**: ReAct-style reasoning to create plan
4. **step_executor**: Convert plan to Ansible task blocks

#### Shared Path

1. **playbook_generator**: Assemble YAML playbook
2. **reflector**: Validate and critique (self-healing loop)
3. **human_review_gate**: Final approval checkpoint

## Workflow Patterns

### Pattern 1: Galaxy-First (Simple)

```
User Query
    ↓
Intent Parser → "deploy on AWS"
    ↓
Flow Router → "galaxy" (aws collection exists)
    ↓
Galaxy Search → amazon.aws, community.aws
    ↓
Collection Scorer → amazon.aws (official, high downloads)
    ↓
Module Inspector → ec2_instance, ec2_security_group docs
    ↓
Task Planner → 4-step plan using amazon.aws modules
    ↓
Playbook Generator → YAML with amazon.aws tasks
    ↓
Reflector → Validate (pass)
    ↓
Human Review → Approve
    ↓
Final Playbook
```

### Pattern 2: Docs-First (Custom)

```
User Query
    ↓
Intent Parser → "integrate with custom API"
    ↓
Flow Router → "docs" (no Galaxy collection)
    ↓
Doc Ingestor → Load OpenAPI spec, embed 200 chunks
    ↓
RAG Retriever → Query for "auth", "list", "create" endpoints
    ↓
Chain-of-Thought Planner →
    THOUGHT: Need auth token first
    ACTION: Query RAG for auth endpoint
    OBSERVE: POST /api/v1/auth/token
    THOUGHT: Then list resources
    ACTION: Query RAG for list endpoint
    OBSERVE: GET /api/v1/resources
    PLAN: 3-step API call sequence
    ↓
Step Executor → Convert to ansible.builtin.uri tasks
    ↓
Playbook Generator → YAML with uri module
    ↓
Reflector → Validate (1 lint warning)
    ↓
Reflector → Retry (pass)
    ↓
Human Review → Approve
    ↓
Final Playbook
```

### Pattern 3: Hybrid (Complex)

```
User Query: "Discover PKI certs on Vault and validate with OpenSSL"
    ↓
Intent Parser → complex, multi-tool scenario
    ↓
Flow Router → "hybrid"
    ↓
[Parallel Execution]
    Galaxy Path → community.hashi_vault modules
    Docs Path → Vault API docs + OpenSSL docs
    ↓
Merge Plans → 7-step hybrid plan
    ↓
Playbook Generator → Mixed Galaxy + custom tasks
    ↓
Reflector → Security audit fails (hardcoded token)
    ↓
Reflector → Retry with vault lookup (pass)
    ↓
Human Review → Approve
    ↓
Final Playbook
```

## Key Design Principles

### 1. Multi-Source Intelligence
- Don't rely solely on Galaxy or custom docs
- Combine structured (Galaxy) and unstructured (RAG) knowledge
- Hybrid approach for complex scenarios

### 2. Self-Healing
- Reflector node runs validation checks
- Up to 3 automatic retry attempts
- Each retry includes structured critique
- Prevents bad playbooks from reaching users

### 3. Human-in-the-Loop
- Critical approval gate before final output
- Display validation results
- Allow rejection with feedback
- Loop back to planner with user input

### 4. Semantic Understanding
- Intent parser extracts meaning, not just keywords
- Chain-of-Thought for complex reasoning
- ReAct pattern for API discovery
- Context-aware module selection

### 5. Production-Ready Output
- ansible-lint compliance
- Security hardening (no_log, no hardcoded secrets)
- Proper variable usage
- Idempotent tasks
- Error handling

## Extensibility Points

### Adding New Platforms

1. Update `GALAXY_SUPPORTED_PLATFORMS` in `flow_router.py`
2. Add doc sources to `doc_sources` dict in `doc_ingestor_node`
3. Add platform-specific scoring logic in `collection_scorer_node`

### Adding New Tools

1. Create tool in `src/tools/`
2. Decorate with `@tool`
3. Register in `__init__.py`
4. Bind to nodes that need it

### Custom Validation Rules

1. Add rule to `security_audit_tool` patterns
2. Or create new validation tool
3. Call from `reflector_node`

### Alternative LLMs

Replace `ChatAnthropic` with:
- `ChatOpenAI` for GPT-4
- `ChatOllama` for local models
- Any LangChain-compatible LLM

## Performance Considerations

### Vector Store
- Uses ChromaDB with persistent storage
- In-memory option for speed: `Chroma(persist_directory=None)`
- Consider Pinecone/Weaviate for production scale

### LLM Calls
- Intent parsing: 1 call
- Planning: 1-3 calls (with retries)
- Validation: No LLM calls (rule-based)
- Total: ~2-5 Claude API calls per playbook

### Caching
- Vector embeddings: Persisted to disk
- Galaxy API: Could add Redis cache
- Module docs: Could cache in local DB

## Security Considerations

1. **API Keys**: Never log or embed in playbooks
2. **User Input**: Sanitize before passing to shell
3. **Generated Code**: Always validate before execution
4. **Vector Store**: Isolate per tenant in multi-tenant setup
5. **Human Review**: Required for production deployments

## Testing Strategy

- **Unit Tests**: Individual nodes and tools
- **Integration Tests**: Full graph execution
- **Validation Tests**: Against known-good playbooks
- **Security Tests**: Attempt to inject malicious content
- **Performance Tests**: Measure token usage and latency
