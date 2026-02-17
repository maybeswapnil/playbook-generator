"""Node for downloading and analyzing collections from actual Python source."""

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from ..state.schema import AgentState, PlanStep
from ..tools.collection_tools import (
    download_collection_tool,
    analyze_module_code_tool,
    extract_collection_examples_tool,
    cleanup_collection_tool
)
import os
import json


def download_and_analyze_collection_node(state: AgentState) -> dict:
    """
    Download collection from Galaxy and analyze Python module files.

    This replaces the module_inspector_node with actual code analysis.
    """
    selected_collection = state["selected_collection"]

    if not selected_collection:
        return {
            "module_docs": {},
            "collection_examples": {},
            "current_node": "download_and_analyze_collection",
            "messages": [SystemMessage(content="No collection selected")],
        }

    # Download collection
    download_result = download_collection_tool.invoke({
        "collection_fqcn": selected_collection.fqcn,
        "version": selected_collection.version
    })

    if "error" in download_result:
        return {
            "module_docs": {},
            "collection_examples": {},
            "current_node": "download_and_analyze_collection",
            "messages": [
                SystemMessage(content=f"Failed to download collection: {download_result['error']}")
            ],
        }

    collection_path = download_result["collection_path"]
    modules = download_result["modules"]

    # Extract examples from all modules
    examples_result = extract_collection_examples_tool.invoke({
        "collection_path": collection_path,
        "module_names": modules
    })

    collection_examples = examples_result.get("examples", {})

    # Store temp_dir for cleanup later
    temp_dir = download_result.get("temp_dir")

    return {
        "collection_path": collection_path,
        "collection_temp_dir": temp_dir,
        "collection_modules": modules,
        "collection_examples": collection_examples,
        "current_node": "download_and_analyze_collection",
        "messages": [
            SystemMessage(
                content=f"Downloaded and analyzed {selected_collection.fqcn}: "
                f"{len(modules)} modules, {len(collection_examples)} with examples"
            )
        ],
    }


def generate_from_examples_node(state: AgentState) -> dict:
    """
    Generate playbook tasks using actual Python code examples from collection.

    This uses the real module examples instead of just documentation.
    """
    intent = state["intent"]
    collection_examples = state.get("collection_examples", {})
    selected_collection = state.get("selected_collection")

    if not collection_examples:
        # Fallback to regular planning
        return {
            "plan": [],
            "current_node": "generate_from_examples",
            "messages": [
                SystemMessage(content="No examples found, falling back to documentation-based planning")
            ],
        }

    # Initialize Claude
    model = ChatAnthropic(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    # Build context from actual examples
    examples_context = "Available modules with examples:\n\n"
    for module_name, module_data in collection_examples.items():
        examples_context += f"Module: {selected_collection.fqcn}.{module_name}\n"
        examples_context += "Examples:\n"
        examples_context += module_data.get("raw_examples", "")
        examples_context += "\n\n"

    system_content = f"""You are an Ansible expert. Generate a playbook using ACTUAL examples from the collection's Python source code.

User Intent:
- Action: {intent.action}
- Targets: {intent.targets}
- Platform: {intent.platform}
- Domain: {intent.domain}
- Query: {intent.raw_query}

Collection: {selected_collection.fqcn if selected_collection else 'unknown'}

{examples_context}

IMPORTANT:
1. Use the EXACT module names and parameters from the examples above
2. Copy the task structure from the examples
3. Adapt parameters to match the user's intent
4. Return ONLY a JSON array of steps

Output format:
[
  {{
    "step_id": 1,
    "description": "What this step does",
    "module_fqcn": "{selected_collection.fqcn if selected_collection else ''}.module_name",
    "parameters": {{"param": "value"}},
    "depends_on": [],
    "task_type": "module"
  }}
]"""

    user_message = HumanMessage(
        content=f"Generate tasks for: {intent.raw_query}\n\nUse the examples provided above."
    )

    response = model.invoke([user_message], system=system_content)

    try:
        # Extract JSON from response
        content = response.content
        json_start = content.find("[")
        json_end = content.rfind("]") + 1

        if json_start >= 0 and json_end > json_start:
            json_str = content[json_start:json_end]
            plan_data = json.loads(json_str)
            plan = [PlanStep(**step) for step in plan_data]

            return {
                "plan": plan,
                "current_node": "generate_from_examples",
                "messages": [
                    SystemMessage(
                        content=f"Created plan with {len(plan)} steps using collection examples"
                    )
                ],
            }

    except (json.JSONDecodeError, Exception) as e:
        # Fallback plan
        fallback_plan = [
            PlanStep(
                step_id=1,
                description=f"Execute {intent.action} on {intent.platform}",
                module_fqcn=f"{selected_collection.fqcn}.module" if selected_collection else None,
                parameters={},
                depends_on=[],
                task_type="module"
            )
        ]

        return {
            "plan": fallback_plan,
            "current_node": "generate_from_examples",
            "messages": [
                SystemMessage(content=f"Created fallback plan (error: {str(e)})")
            ],
        }


def cleanup_collection_node(state: AgentState) -> dict:
    """
    Clean up downloaded collection temporary files.
    """
    temp_dir = state.get("collection_temp_dir")

    if temp_dir:
        cleanup_collection_tool.invoke({"temp_dir": temp_dir})

    return {
        "collection_temp_dir": None,
        "current_node": "cleanup_collection",
        "messages": [SystemMessage(content="Cleaned up temporary collection files")],
    }
