"""Documentation/RAG path nodes - ingest docs, RAG retrieval, chain-of-thought planning."""

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from ..state.schema import AgentState, PlanStep
from ..tools.doc_tools import openapi_load_tool, html_scrape_tool, doc_rag_query_tool
import os
import json


def doc_ingestor_node(state: AgentState) -> dict:
    """
    Ingest documentation from OpenAPI specs or HTML sources.

    In a real implementation, you would have a registry of known doc sources
    per platform. For this example, we'll use HashiCorp Vault API docs.
    """
    intent = state["intent"]
    platform = intent.platform.lower()

    # Registry of documentation sources
    doc_sources = {
        "hashicorp_vault": {
            "type": "html",
            "url": "https://developer.hashicorp.com/vault/api-docs",
        },
        "aws": {
            "type": "openapi",
            "url": "https://api.apis.guru/v2/specs/amazonaws.com/ec2/2016-11-15/openapi.yaml",
        },
    }

    doc_source = doc_sources.get(platform)

    if not doc_source:
        return {
            "doc_chunks": [],
            "doc_source": None,
            "current_node": "doc_ingestor",
            "messages": [
                SystemMessage(content=f"No documentation source configured for platform: {platform}")
            ],
        }

    # Ingest documentation
    if doc_source["type"] == "openapi":
        result = openapi_load_tool.invoke({"source": doc_source["url"]})
    elif doc_source["type"] == "html":
        result = html_scrape_tool.invoke({"url": doc_source["url"]})
    else:
        result = {"error": "Unknown doc type"}

    if "error" in result:
        return {
            "doc_chunks": [],
            "doc_source": doc_source["type"],
            "current_node": "doc_ingestor",
            "messages": [
                SystemMessage(content=f"Failed to ingest docs: {result['error']}")
            ],
        }

    return {
        "doc_chunks": [],  # Chunks are stored in vector DB, not state
        "doc_source": doc_source["type"],
        "current_node": "doc_ingestor",
        "messages": [
            SystemMessage(
                content=f"Ingested {result.get('chunks_indexed', 0)} chunks from {doc_source['type']} source"
            )
        ],
    }


def rag_retriever_node(state: AgentState) -> dict:
    """
    Retrieve relevant documentation chunks based on intent.
    """
    intent = state["intent"]

    # Generate queries based on intent
    queries = [
        f"How to {intent.action} {' and '.join(intent.targets)} on {intent.platform}",
        f"{intent.platform} API endpoints for {intent.domain}",
        f"Authentication and authorization for {intent.platform}",
    ]

    all_chunks = []
    for query in queries:
        chunks = doc_rag_query_tool.invoke({"question": query, "top_k": 3})
        all_chunks.extend(chunks)

    # Deduplicate
    unique_chunks = list(set(all_chunks))

    return {
        "doc_chunks": unique_chunks,
        "current_node": "rag_retriever",
        "messages": [
            SystemMessage(content=f"Retrieved {len(unique_chunks)} relevant documentation chunks")
        ],
    }


def chain_of_thought_planner_node(state: AgentState) -> dict:
    """
    ReAct-style chain-of-thought planning using retrieved documentation.

    This is the core agentic node that reasons about the task and formulates a plan.
    """
    intent = state["intent"]
    doc_chunks = state["doc_chunks"]

    # Initialize Claude with tool access
    model = ChatAnthropic(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        temperature=0.3,
    )

    # Build context from retrieved docs
    doc_context = "\n\n---\n\n".join(doc_chunks[:10])  # Limit to top 10

    system_content = f"""You are an expert Ansible automation architect with deep knowledge of REST APIs.

Your task is to create a detailed execution plan to accomplish the user's goal.

User Intent:
- Action: {intent.action}
- Targets: {intent.targets}
- Platform: {intent.platform}
- Domain: {intent.domain}
- Original Query: {intent.raw_query}

Retrieved Documentation:
{doc_context}

Think step-by-step (ReAct style):
1. THOUGHT: Analyze what needs to be done
2. ACTION: Identify required API calls or operations
3. OBSERVATION: Consider the API response and what it provides
4. THOUGHT: Plan the next step based on observations
5. Repeat until you have a complete plan

Then output ONLY a JSON array of steps:
[
  {{
    "step_id": 1,
    "description": "Authenticate with Vault",
    "endpoint": "/v1/auth/token/lookup-self",
    "method": "GET",
    "parameters": {{"headers": {{"X-Vault-Token": "{{{{ vault_token }}}}"}}}},
    "depends_on": [],
    "task_type": "custom_api"
  }},
  {{
    "step_id": 2,
    "description": "List PKI certificates",
    "endpoint": "/v1/pki/certs",
    "method": "LIST",
    "parameters": {{"headers": {{"X-Vault-Token": "{{{{ vault_token }}}}"}}}},
    "depends_on": [1],
    "task_type": "custom_api"
  }}
]"""

    # Run chain-of-thought reasoning
    user_message = HumanMessage(content=f"Create a plan to: {intent.raw_query}")

    response = model.invoke([user_message], system=system_content)

    try:
        # Extract JSON from response (might be wrapped in markdown or text)
        content = response.content
        json_start = content.find("[")
        json_end = content.rfind("]") + 1

        if json_start >= 0 and json_end > json_start:
            json_str = content[json_start:json_end]
            plan_data = json.loads(json_str)
            plan = [PlanStep(**step) for step in plan_data]

            return {
                "plan": plan,
                "current_node": "chain_of_thought_planner",
                "messages": [
                    AIMessage(content=response.content),
                    SystemMessage(content=f"Created CoT plan with {len(plan)} steps")
                ],
            }

    except (json.JSONDecodeError, Exception) as e:
        # Fallback plan
        fallback_plan = [
            PlanStep(
                step_id=1,
                description=f"{intent.action} {' '.join(intent.targets)} on {intent.platform}",
                endpoint="/api/endpoint",
                method="GET",
                parameters={},
                depends_on=[],
                task_type="custom_api"
            )
        ]

        return {
            "plan": fallback_plan,
            "current_node": "chain_of_thought_planner",
            "messages": [
                AIMessage(content=response.content),
                SystemMessage(content=f"Created fallback plan (parse error: {str(e)})")
            ],
        }


def step_executor_node(state: AgentState) -> dict:
    """
    Convert plan steps into Ansible task blocks (YAML strings).
    """
    plan = state["plan"]
    intent = state["intent"]

    task_blocks = []

    for step in plan:
        task = None

        if step.task_type in ["module", "ansible_module"]:
            # Generate task using Ansible module
            # Infer module from parameters or description
            module_name = step.module_fqcn

            if not module_name:
                # Infer from parameters or description
                params = step.parameters
                desc_lower = step.description.lower()

                if "name" in params and "state" in params:
                    if "service" in desc_lower:
                        module_name = "ansible.builtin.service"
                    elif "package" in desc_lower or "install" in desc_lower:
                        module_name = "ansible.builtin.apt"
                    else:
                        module_name = "ansible.builtin.package"
                elif "path" in params and ("line" in params or "regexp" in params):
                    module_name = "ansible.builtin.lineinfile"
                elif "cmd" in params or "command" in params:
                    module_name = "ansible.builtin.command"
                elif "user" in desc_lower or "db_user" in params:
                    module_name = "community.postgresql.postgresql_user"
                elif "database" in desc_lower or "db_name" in params:
                    module_name = "community.postgresql.postgresql_db"
                else:
                    module_name = "ansible.builtin.debug"

            task = f"""- name: {step.description}
  {module_name}:
"""
            for key, value in step.parameters.items():
                if isinstance(value, str):
                    task += f"    {key}: '{value}'\n"
                else:
                    task += f"    {key}: {value}\n"

        elif step.task_type == "custom_api":
            # Generate task using ansible.builtin.uri module for API calls
            task = f"""- name: {step.description}
  ansible.builtin.uri:
    url: "{{{{ base_url }}}}{step.endpoint}"
    method: {step.method}
"""
            if step.parameters:
                for key, value in step.parameters.items():
                    if key == "headers":
                        task += "    headers:\n"
                        for h_key, h_val in value.items():
                            task += f"      {h_key}: '{h_val}'\n"
                    else:
                        task += f"    {key}: {value}\n"

            task += "    return_content: true\n"
            task += "    status_code: [200, 204]\n"
            task += f"  register: step_{step.step_id}_result\n"

        else:
            # Unknown task type, create a generic task
            task = f"""- name: {step.description}
  ansible.builtin.debug:
    msg: "Task type {step.task_type} not implemented"
"""

        if task:
            task_blocks.append(task)

    return {
        "task_blocks": task_blocks,
        "current_node": "step_executor",
        "messages": [
            SystemMessage(content=f"Generated {len(task_blocks)} task blocks")
        ],
    }
