"""Galaxy path nodes - search collections, score, inspect modules, plan tasks."""

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from ..state.schema import AgentState, Collection, ModuleDoc, PlanStep
from ..tools.galaxy_tools import galaxy_search_tool, galaxy_module_docs_tool
import os
import json


def galaxy_search_node(state: AgentState) -> dict:
    """Search Ansible Galaxy for relevant collections."""
    intent = state["intent"]

    # Build search query from intent
    search_terms = [intent.platform, intent.domain] + intent.targets
    query = " ".join(search_terms)

    # Use the tool to search Galaxy
    results = galaxy_search_tool.invoke({"query": query, "max_results": 10})

    return {
        "collections": results,
        "current_node": "galaxy_search",
        "messages": [
            SystemMessage(content=f"Found {len(results)} collections on Galaxy for query: {query}")
        ],
    }


def collection_scorer_node(state: AgentState) -> dict:
    """Score and rank collections by relevance and quality."""
    collections = state["collections"]
    intent = state["intent"]

    scored_collections = []

    for coll in collections:
        if "error" in coll:
            continue

        # Validate collection has required fields
        if not all(key in coll for key in ["namespace", "name", "fqcn"]):
            continue

        score = 0.0

        # Download count score (normalized, max 30 points)
        download_count = coll.get("download_count", 0)
        score += min(30, download_count / 100000)

        # Recency score (max 20 points)
        score += 15  # Placeholder

        # Platform match score (max 30 points)
        fqcn = coll.get("fqcn", "").lower()
        platform_name = intent.platform.lower().replace("_", "")

        # Strong match for exact platform name in collection
        if platform_name in fqcn:
            score += 40
        # Check for vault/hashi patterns
        elif "vault" in platform_name and "vault" in fqcn:
            score += 35
        elif "hashi" in platform_name and "hashi" in fqcn:
            score += 35
        elif any(target in fqcn for target in intent.targets):
            score += 15

        # Description relevance (max 20 points)
        description = coll.get("description", "").lower()
        if platform_name in description:
            score += 20
        keyword_matches = sum(1 for target in intent.targets if target.lower() in description)
        score += min(20, keyword_matches * 10)

        coll["score"] = score
        scored_collections.append(coll)

    # Sort by score descending
    scored_collections.sort(key=lambda x: x.get("score", 0), reverse=True)

    # Select top collection
    top_collection = None
    if scored_collections:
        top = scored_collections[0]
        top_collection = Collection(
            namespace=top["namespace"],
            name=top["name"],
            fqcn=top["fqcn"],
            version=top["version"],
            download_count=top["download_count"],
            last_updated=top["last_updated"],
            ansible_version_min=top["ansible_version_min"],
            description=top["description"],
            score=top["score"],
        )

    return {
        "collections": scored_collections,
        "selected_collection": top_collection,
        "current_node": "collection_scorer",
        "messages": [
            SystemMessage(
                content=f"Selected collection: {top_collection.fqcn if top_collection else 'None'} "
                f"(score: {top_collection.score if top_collection else 0:.1f})"
            )
        ],
    }


def module_inspector_node(state: AgentState) -> dict:
    """Fetch module documentation for the selected collection."""
    selected_collection = state["selected_collection"]

    if not selected_collection:
        return {
            "module_docs": {},
            "current_node": "module_inspector",
            "messages": [SystemMessage(content="No collection selected, skipping module inspection")],
        }

    # Fetch module docs
    docs_result = galaxy_module_docs_tool.invoke({"collection_fqcn": selected_collection.fqcn})

    module_docs = {}
    if "error" not in docs_result and "docs" in docs_result:
        for module_name, doc_data in docs_result["docs"].items():
            fqcn = f"{selected_collection.fqcn}.{module_name}"
            module_docs[fqcn] = ModuleDoc(
                fqcn=fqcn,
                short_description=doc_data.get("short_description", ""),
                description=[doc_data.get("short_description", "")],
                options=doc_data.get("options", {}),
                return_values={},
                examples=doc_data.get("examples", []),
            )

    return {
        "module_docs": module_docs,
        "current_node": "module_inspector",
        "messages": [
            SystemMessage(
                content=f"Inspected {len(module_docs)} modules from {selected_collection.fqcn}"
            )
        ],
    }


def task_planner_a_node(state: AgentState) -> dict:
    """Plan task sequence using Galaxy modules."""
    intent = state["intent"]
    module_docs = state["module_docs"]
    selected_collection = state.get("selected_collection")

    # If no module docs, create simple fallback immediately
    if not module_docs:
        simple_plan = [
            PlanStep(
                step_id=1,
                description=f"{intent.action.title()} on {intent.platform}",
                module_fqcn=f"{selected_collection.fqcn}.vault_read" if selected_collection else None,
                parameters={"url": "{{ vault_addr }}", "token": "{{ vault_token }}", "path": "secret/data/myapp"},
                depends_on=[],
                task_type="module"
            )
        ]
        return {
            "plan": simple_plan,
            "current_node": "task_planner_a",
            "messages": [SystemMessage(content="Created simple plan (no module docs available)")],
        }

    # Initialize Claude for planning
    model = ChatAnthropic(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    # Build context about available modules
    module_list = "\n".join([
        f"- {fqcn}: {doc.short_description}\n  Options: {list(doc.options.keys())}"
        for fqcn, doc in module_docs.items()
    ])

    system_content = f"""You are planning Ansible tasks to accomplish the user's goal.

User Intent:
- Action: {intent.action}
- Targets: {intent.targets}
- Platform: {intent.platform}
- Domain: {intent.domain}

Available Modules:
{module_list}

Create a step-by-step plan. Return ONLY a JSON array of steps, where each step has:
- step_id: integer (starting from 1)
- description: what this step does
- module_fqcn: which module to use
- parameters: dict of module parameters (use variables like "{{{{ vault_token }}}}" for sensitive data)
- depends_on: list of step_ids this depends on (empty if no dependencies)
- task_type: "module"

Example:
[
  {{
    "step_id": 1,
    "description": "List PKI certificates",
    "module_fqcn": "community.hashi_vault.vault_list",
    "parameters": {{"url": "{{{{ vault_addr }}}}", "token": "{{{{ vault_token }}}}", "path": "pki/certs"}},
    "depends_on": [],
    "task_type": "module"
  }}
]"""

    user_message = HumanMessage(content=f"Plan tasks to: {intent.raw_query}")

    response = model.invoke([user_message], system=system_content)

    try:
        # Extract JSON from response (might be wrapped in markdown)
        content = response.content

        # Try to find JSON array in the response
        json_start = content.find("[")
        json_end = content.rfind("]") + 1

        if json_start >= 0 and json_end > json_start:
            json_str = content[json_start:json_end]
            plan_data = json.loads(json_str)
        else:
            # Try parsing the whole content
            plan_data = json.loads(content)

        plan = [PlanStep(**step) for step in plan_data]

        return {
            "plan": plan,
            "current_node": "task_planner_a",
            "messages": [
                SystemMessage(content=f"Created plan with {len(plan)} steps using Galaxy modules")
            ],
        }

    except (json.JSONDecodeError, Exception) as e:
        # Fallback: create a basic plan using available modules
        fallback_plan = []

        if module_docs:
            # Create tasks for available modules
            for i, (fqcn, doc) in enumerate(list(module_docs.items())[:3], 1):
                fallback_plan.append(
                    PlanStep(
                        step_id=i,
                        description=doc.short_description or f"Use {fqcn}",
                        module_fqcn=fqcn,
                        parameters={
                            "url": "{{ vault_addr }}",
                            "token": "{{ vault_token }}",
                        },
                        depends_on=[],
                        task_type="module"
                    )
                )
        else:
            # Generic fallback
            fallback_plan = [
                PlanStep(
                    step_id=1,
                    description=f"{intent.action.title()} {' '.join(intent.targets)} on {intent.platform}",
                    module_fqcn=f"{selected_collection.fqcn}.module" if selected_collection else None,
                    parameters={"url": "{{ vault_addr }}", "token": "{{ vault_token }}"},
                    depends_on=[],
                    task_type="module"
                )
            ]

        return {
            "plan": fallback_plan,
            "current_node": "task_planner_a",
            "messages": [
                SystemMessage(content=f"Created fallback plan with {len(fallback_plan)} steps (error: {str(e)[:100]})")
            ],
        }
