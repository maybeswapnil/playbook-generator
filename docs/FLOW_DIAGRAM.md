# Ansible Playbook Agent - Detailed Flow Diagram

## Complete System Flow

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                         USER INPUT (Natural Language)                        ║
║     "Discover certificates and keys on HashiCorp Vault"                      ║
╚════════════════════════════════════╤═════════════════════════════════════════╝
                                     │
                                     ▼
          ┌──────────────────────────────────────────────────┐
          │         NODE: intent_parser                      │
          │  ─────────────────────────────────────────────   │
          │  Uses Claude to extract:                         │
          │    • action: "discover"                          │
          │    • targets: ["certificates", "keys"]           │
          │    • platform: "hashicorp_vault"                 │
          │    • domain: "pki"                               │
          └─────────────────────┬────────────────────────────┘
                                │
                                ▼
          ┌──────────────────────────────────────────────────┐
          │         NODE: flow_router                        │
          │  ─────────────────────────────────────────────   │
          │  Decision logic:                                 │
          │    • Check if platform has Galaxy collection     │
          │    • Check complexity of request                 │
          │    • Route to: galaxy | docs | hybrid            │
          └─────────┬──────────────┬────────────┬────────────┘
                    │              │            │
        ┌───────────┘              │            └───────────┐
        │ "galaxy"                 │ "docs"                 │ "hybrid"
        ▼                          ▼                        ▼
┏━━━━━━━━━━━━━━━━━━┓      ┏━━━━━━━━━━━━━━━━━━┓    ┏━━━━━━━━━━━━━━━━━┓
┃   FLOW A         ┃      ┃   FLOW B         ┃    ┃   FLOW C        ┃
┃   Galaxy Path    ┃      ┃   Docs Path      ┃    ┃   Hybrid (A+B)  ┃
┗━━━━━━━━┯━━━━━━━━━┛      ┗━━━━━━━━┯━━━━━━━━━┛    ┗━━━━━━━┯━━━━━━━━━┛
         │                         │                       │
         ▼                         ▼                       │
                                                           │
┌────────────────────────────────────────────────────────────────────┐
│ FLOW A: Galaxy Path - Use Existing Ansible Collections            │
└────────────────────────────────────────────────────────────────────┘

    ┌──────────────────────────────────────────────────┐
    │  NODE: galaxy_search                             │
    │  ──────────────────────────────────────────────  │
    │  Tool: galaxy_search_tool("vault pki")           │
    │  → GET galaxy.ansible.com/api/v3/search          │
    │  Returns: [                                      │
    │    community.hashi_vault (500k downloads),       │
    │    other.vault (1k downloads),                   │
    │    ...                                           │
    │  ]                                               │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: collection_scorer                         │
    │  ──────────────────────────────────────────────  │
    │  Score each collection:                          │
    │    • Download count (max 30 pts)                 │
    │    • Recency (max 20 pts)                        │
    │    • Platform match (max 30 pts)                 │
    │    • Description relevance (max 20 pts)          │
    │                                                  │
    │  Top: community.hashi_vault (score: 85.5)        │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: module_inspector                          │
    │  ──────────────────────────────────────────────  │
    │  Tool: galaxy_module_docs_tool(                  │
    │    "community.hashi_vault"                       │
    │  )                                               │
    │  Fetches docs for:                               │
    │    • vault_read (read path)                      │
    │    • vault_list (list path)                      │
    │    • vault_kv_get (KV get)                       │
    │    • vault_pki_generate_certificate              │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: task_planner_a                            │
    │  ──────────────────────────────────────────────  │
    │  Uses Claude with module docs context            │
    │  Creates plan:                                   │
    │    Step 1: vault_list pki/certs                  │
    │    Step 2: vault_read per serial (loop)          │
    │    Step 3: vault_kv_get for keys                 │
    │  Returns: [PlanStep, PlanStep, PlanStep]         │
    └─────────────────────┬────────────────────────────┘
                          │
                          └────────────┐
                                       │


┌────────────────────────────────────────────────────────────────────┐
│ FLOW B: Docs Path - Use RAG over Custom Documentation             │
└────────────────────────────────────────────────────────────────────┘

    ┌──────────────────────────────────────────────────┐
    │  NODE: doc_ingestor                              │
    │  ──────────────────────────────────────────────  │
    │  Loads docs from configured sources:             │
    │                                                  │
    │  For Vault:                                      │
    │    • OpenAPI: github.com/.../vault/openapi.json  │
    │    • HTML: developer.hashicorp.com/vault/api     │
    │                                                  │
    │  Tools:                                          │
    │    openapi_load_tool(url) → parse + embed        │
    │    html_scrape_tool(url)  → scrape + embed       │
    │                                                  │
    │  Chunks indexed: 200                             │
    │  Vector store: ChromaDB                          │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: rag_retriever                             │
    │  ──────────────────────────────────────────────  │
    │  Generates queries:                              │
    │    Q1: "How to list PKI certificates in Vault"   │
    │    Q2: "Vault KV secrets list endpoint"          │
    │    Q3: "Vault authentication token header"       │
    │                                                  │
    │  Tool: doc_rag_query_tool(q, top_k=5)            │
    │                                                  │
    │  Returns: [chunk1, chunk2, ..., chunk15]         │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: chain_of_thought_planner (ReAct)          │
    │  ──────────────────────────────────────────────  │
    │  Claude runs reasoning loop:                     │
    │                                                  │
    │  THOUGHT-1: "Need to list PKI certs first"       │
    │  ACTION-1:  rag_query("PKI list endpoint")       │
    │  OBSERVE-1: "LIST /v1/pki/certs → {keys: []}"    │
    │                                                  │
    │  THOUGHT-2: "Need cert details per serial"       │
    │  ACTION-2:  rag_query("fetch cert by serial")    │
    │  OBSERVE-2: "GET /v1/pki/cert/{serial}"          │
    │                                                  │
    │  THOUGHT-3: "Also check KV for private keys"     │
    │  ACTION-3:  rag_query("KV list metadata")        │
    │  OBSERVE-3: "LIST /v1/secret/metadata/{path}"    │
    │                                                  │
    │  THOUGHT-4: "Plan complete"                      │
    │  → EMIT: [PlanStep, PlanStep, PlanStep]          │
    └─────────────────────┬────────────────────────────┘
                          │
                          ▼
    ┌──────────────────────────────────────────────────┐
    │  NODE: step_executor                             │
    │  ──────────────────────────────────────────────  │
    │  Convert each PlanStep to Ansible task:          │
    │                                                  │
    │  For custom API steps:                           │
    │    - name: List PKI certs                        │
    │      ansible.builtin.uri:                        │
    │        url: "{{ base_url }}/v1/pki/certs"        │
    │        method: LIST                              │
    │        headers:                                  │
    │          X-Vault-Token: "{{ vault_token }}"      │
    │      register: result                            │
    │                                                  │
    │  Returns: [task_yaml_1, task_yaml_2, ...]        │
    └─────────────────────┬────────────────────────────┘
                          │
                          └────────────┐
                                       │
                                       │
┌──────────────────────────────────────┼────────────────────────────┐
│              CONVERGENCE: Both paths merge here                   │
└──────────────────────────────────────┼────────────────────────────┘
                                       │
                                       ▼
          ┌──────────────────────────────────────────────────┐
          │  NODE: playbook_generator                        │
          │  ──────────────────────────────────────────────  │
          │  Assembles final YAML:                           │
          │    • Header (name, hosts, gather_facts)          │
          │    • Collections (if Galaxy route)               │
          │    • Vars (environment lookups)                  │
          │    • Tasks (from task_blocks)                    │
          │    • Summary debug task                          │
          │                                                  │
          │  Output: playbook_draft (YAML string)            │
          └─────────────────────┬────────────────────────────┘
                                │
                                ▼
          ┌──────────────────────────────────────────────────┐
          │  NODE: reflector (Self-Healing Loop)             │
          │  ──────────────────────────────────────────────  │
          │  Run validation tools:                           │
          │    1. yaml_validate_tool → parse errors          │
          │    2. ansible_lint_tool → best practices         │
          │    3. security_audit_tool → secrets, no_log      │
          │                                                  │
          │  If FAIL and retry_count < 3:                    │
          │    → Inject structured critique                  │
          │    → Loop back to playbook_generator             │
          │                                                  │
          │  If PASS or retry_count >= 3:                    │
          │    → Continue to human_review_gate               │
          └─────────────────────┬────────────────────────────┘
                                │
                   ┌────────────┴────────────┐
                   │ PASS                    │ FAIL (retry < 3)
                   ▼                         ▼
         [Continue]                    [Back to generator]
                   │
                   ▼
          ┌──────────────────────────────────────────────────┐
          │  NODE: human_review_gate                         │
          │  ──────────────────────────────────────────────  │
          │  Present playbook with validation results:       │
          │    ✓ YAML valid                                  │
          │    ✓ Ansible lint passed                         │
          │    ⚠ 1 security warning (medium severity)        │
          │                                                  │
          │  Wait for approval:                              │
          │    APPROVED  → final_playbook = playbook_draft   │
          │    REJECTED  → loop back to planner              │
          │                                                  │
          │  (Auto-approve if no issues and config allows)   │
          └─────────────────────┬────────────────────────────┘
                                │
                                ▼
╔═══════════════════════════════════════════════════════════════════╗
║                  FINAL OUTPUT: Playbook YAML                      ║
║                                                                   ║
║  ---                                                              ║
║  # Generated by Ansible Playbook Agent                            ║
║  - name: Discover Certificates And Keys                           ║
║    hosts: localhost                                               ║
║    tasks:                                                         ║
║      - name: List PKI certificates                                ║
║        community.hashi_vault.vault_list: ...                      ║
║      - name: Fetch certificate details                            ║
║        community.hashi_vault.vault_read: ...                      ║
║      - name: List KV secrets                                      ║
║        community.hashi_vault.vault_kv_get: ...                    ║
╚═══════════════════════════════════════════════════════════════════╝


┌────────────────────────────────────────────────────────────────────┐
│                      STATE FLOW THROUGH GRAPH                      │
└────────────────────────────────────────────────────────────────────┘

AgentState evolves as it flows through nodes:

START:
  messages: [HumanMessage("Discover certs...")]
  intent: None
  route: None
  ...

After intent_parser:
  messages: [HumanMessage, SystemMessage("Intent parsed")]
  intent: Intent(action="discover", targets=["certificates"], ...)
  ...

After flow_router:
  route: "galaxy"  # or "docs" or "hybrid"
  ...

After galaxy_search:
  collections: [{fqcn: "community.hashi_vault", ...}, ...]
  ...

After collection_scorer:
  selected_collection: Collection(fqcn="community.hashi_vault", score=85.5)
  ...

After module_inspector:
  module_docs: {
    "community.hashi_vault.vault_list": ModuleDoc(...),
    "community.hashi_vault.vault_read": ModuleDoc(...),
  }
  ...

After task_planner_a:
  plan: [
    PlanStep(step_id=1, description="List PKI", ...),
    PlanStep(step_id=2, description="Read cert", ...),
  ]
  ...

After playbook_generator:
  playbook_draft: "---\n- name: ...\n  tasks:\n    ..."
  ...

After reflector:
  lint_errors: []  # or list of errors
  security_issues: []
  retry_count: 1
  ...

After human_review_gate:
  final_playbook: "---\n- name: ..."
  approved: True
  ...

END


┌────────────────────────────────────────────────────────────────────┐
│                    CONDITIONAL EDGES (Routing)                     │
└────────────────────────────────────────────────────────────────────┘

route_to_next_node(state):
  if state["route"] == "galaxy":
    return "galaxy_search"
  elif state["route"] == "docs":
    return "doc_ingestor"
  elif state["route"] == "hybrid":
    return "hybrid_fanout"  # Parallel execution

should_retry_generation(state):
  if state["lint_errors"] == []:
    return "human_review_gate"
  elif state["retry_count"] < MAX_RETRIES:
    return "playbook_generator"  # Retry
  else:
    return "human_review_gate"  # Give up, send to human

should_end_or_retry(state):
  if state["approved"]:
    return "END"
  else:
    return "chain_of_thought_planner"  # User rejected, replan
```
