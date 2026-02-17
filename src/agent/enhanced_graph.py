"""Enhanced LangGraph implementation with collection download and full workflow."""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage
from datetime import datetime
from typing import Any

from ..state.schema import AgentState
from ..nodes.intent_parser import intent_parser_node
from ..nodes.flow_router import flow_router_node, route_to_next_node
from ..nodes.galaxy_nodes import galaxy_search_node, collection_scorer_node
from ..nodes.collection_analyzer_node import (
    download_and_analyze_collection_node,
    generate_from_examples_node,
    cleanup_collection_node
)
from ..nodes.doc_nodes import (
    doc_ingestor_node,
    rag_retriever_node,
    chain_of_thought_planner_node,
    step_executor_node,
)
from ..nodes.playbook_nodes import (
    playbook_generator_node,
    reflector_node,
    should_retry_generation,
    human_review_gate_node,
    should_end_or_retry,
)
from ..nodes.enhanced_nodes import (
    gcm_omni_parser_config_node,
    test_script_generator_node,
    ui_config_generator_node,
    wrapper_playbook_generator_node,
    archive_node,
    gcm_integration_node,
    test_run_node,
)


def create_enhanced_agent_graph() -> StateGraph:
    """
    Create enhanced LangGraph with collection download and full workflow.

    Flow matches the diagram:
    1. Intent Parser
    2. Check if customer has collection
    3. YES -> Analyze Collection (download & parse Python)
    4. NO -> Find Collection
    5. Found -> Review & Download
    6. Not Found -> Analyze Documentation/API
    7. Generate multiple outputs (GCM config, test script, playbook, UI config, wrapper)
    8. Archive
    9. GCM integration
    10. User review
    11. Test run
    """

    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("intent_parser", intent_parser_node)
    workflow.add_node("flow_router", flow_router_node)

    # Galaxy/Collection path
    workflow.add_node("galaxy_search", galaxy_search_node)
    workflow.add_node("collection_scorer", collection_scorer_node)
    workflow.add_node("download_and_analyze_collection", download_and_analyze_collection_node)
    workflow.add_node("generate_from_examples", generate_from_examples_node)

    # Docs path (fallback)
    workflow.add_node("doc_ingestor", doc_ingestor_node)
    workflow.add_node("rag_retriever", rag_retriever_node)
    workflow.add_node("chain_of_thought_planner", chain_of_thought_planner_node)
    workflow.add_node("step_executor", step_executor_node)

    # Generation nodes
    workflow.add_node("playbook_generator", playbook_generator_node)
    workflow.add_node("reflector", reflector_node)

    # Enhanced output nodes
    workflow.add_node("gcm_omni_parser_config", gcm_omni_parser_config_node)
    workflow.add_node("test_script_generator", test_script_generator_node)
    workflow.add_node("ui_config_generator", ui_config_generator_node)
    workflow.add_node("wrapper_playbook_generator", wrapper_playbook_generator_node)

    # Archive and GCM
    workflow.add_node("archive", archive_node)
    workflow.add_node("gcm_integration", gcm_integration_node)

    # Review and test
    workflow.add_node("human_review_gate", human_review_gate_node)
    workflow.add_node("test_run", test_run_node)

    # Cleanup
    workflow.add_node("cleanup_collection", cleanup_collection_node)

    # Define edges
    workflow.set_entry_point("intent_parser")
    workflow.add_edge("intent_parser", "flow_router")

    # Conditional routing
    workflow.add_conditional_edges(
        "flow_router",
        route_to_next_node,
        {
            "galaxy_search": "galaxy_search",
            "doc_ingestor": "doc_ingestor",
            "hybrid_fanout": "galaxy_search",
        }
    )

    # Galaxy path: search -> score -> download -> analyze -> generate from examples
    workflow.add_edge("galaxy_search", "collection_scorer")
    workflow.add_edge("collection_scorer", "download_and_analyze_collection")
    workflow.add_edge("download_and_analyze_collection", "generate_from_examples")
    workflow.add_edge("generate_from_examples", "playbook_generator")

    # Docs path: ingest -> retrieve -> plan -> execute -> generate
    workflow.add_edge("doc_ingestor", "rag_retriever")
    workflow.add_edge("rag_retriever", "chain_of_thought_planner")
    workflow.add_edge("chain_of_thought_planner", "step_executor")
    workflow.add_edge("step_executor", "playbook_generator")

    # After playbook generation: create all outputs
    workflow.add_edge("playbook_generator", "reflector")

    # Validation loop
    workflow.add_conditional_edges(
        "reflector",
        should_retry_generation,
        {
            "playbook_generator": "playbook_generator",
            "human_review_gate": "gcm_omni_parser_config",  # Go to enhanced outputs
        }
    )

    # Generate all enhanced outputs in sequence
    workflow.add_edge("gcm_omni_parser_config", "test_script_generator")
    workflow.add_edge("test_script_generator", "ui_config_generator")
    workflow.add_edge("ui_config_generator", "wrapper_playbook_generator")
    workflow.add_edge("wrapper_playbook_generator", "archive")
    workflow.add_edge("archive", "gcm_integration")
    workflow.add_edge("gcm_integration", "human_review_gate")

    # After human review -> test run or end
    workflow.add_conditional_edges(
        "human_review_gate",
        should_end_or_retry,
        {
            "END": "test_run",  # Run tests before ending
            "chain_of_thought_planner": "chain_of_thought_planner",
        }
    )

    # Test run -> cleanup -> end
    workflow.add_edge("test_run", "cleanup_collection")
    workflow.add_edge("cleanup_collection", END)

    return workflow


class EnhancedAnsiblePlaybookAgent:
    """
    Enhanced agent with collection download and full workflow.

    Features:
    - Downloads actual collections from Galaxy
    - Analyzes Python source code
    - Uses real examples from modules
    - Generates multiple outputs (GCM config, test script, UI config, wrapper)
    - Archives all artifacts
    - GCM integration
    - Test execution
    """

    def __init__(self, checkpoint: bool = True):
        """Initialize the enhanced agent."""
        self.workflow = create_enhanced_agent_graph()

        if checkpoint:
            memory = MemorySaver()
            self.app = self.workflow.compile(checkpointer=memory)
        else:
            self.app = self.workflow.compile()

    def generate(
        self,
        query: str,
        config: dict[str, Any] | None = None,
        stream: bool = False,
    ) -> dict | str:
        """
        Generate complete playbook package from natural language.

        Returns dictionary with:
        - final_playbook: Main playbook YAML
        - wrapper_playbook: Wrapper with collection setup
        - test_script: Test shell script
        - gcm_config: GCM configuration
        - ui_config: UI form configuration
        - archive: Complete archive structure
        - test_result: Test execution results
        """
        initial_state = {
            "messages": [HumanMessage(content=query)],
            "intent": None,
            "route": None,
            "collections": [],
            "selected_collection": None,
            "module_docs": {},
            "doc_chunks": [],
            "doc_source": None,
            "plan": [],
            "task_blocks": [],
            "playbook_draft": None,
            "lint_errors": [],
            "security_issues": [],
            "retry_count": 0,
            "final_playbook": None,
            "approved": False,
            # Collection analysis
            "collection_path": None,
            "collection_temp_dir": None,
            "collection_modules": [],
            "collection_examples": {},
            # Enhanced outputs
            "gcm_config": None,
            "test_script": None,
            "ui_config": None,
            "wrapper_playbook": None,
            "archive": None,
            "gcm_result": None,
            "test_result": None,
            # Metadata
            "workflow_start_time": datetime.now().isoformat(),
            "current_node": None,
        }

        if config is None:
            config = {"configurable": {"thread_id": "default"}}

        if stream:
            states = []
            for state in self.app.stream(initial_state, config):
                states.append(state)
            return states
        else:
            final_state = self.app.invoke(initial_state, config)

            # Return complete package
            return {
                "playbook": final_state.get("final_playbook"),
                "wrapper": final_state.get("wrapper_playbook"),
                "test_script": final_state.get("test_script"),
                "gcm_config": final_state.get("gcm_config"),
                "ui_config": final_state.get("ui_config"),
                "archive": final_state.get("archive"),
                "test_result": final_state.get("test_result"),
            }
