"""LangGraph implementation of the Ansible Playbook Agent."""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage
from datetime import datetime
from typing import Any

from ..state.schema import AgentState
from ..nodes.intent_parser import intent_parser_node
from ..nodes.flow_router import flow_router_node, route_to_next_node
from ..nodes.galaxy_nodes import (
    galaxy_search_node,
    collection_scorer_node,
    module_inspector_node,
    task_planner_a_node,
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


def create_agent_graph() -> StateGraph:
    """
    Create the LangGraph state graph for the Ansible Playbook Agent.

    Graph structure:
    START → intent_parser → flow_router → [galaxy_path | docs_path | hybrid_path]
    → playbook_generator → reflector → human_review_gate → END
    """

    # Initialize the graph
    workflow = StateGraph(AgentState)

    # Add all nodes
    workflow.add_node("intent_parser", intent_parser_node)
    workflow.add_node("flow_router", flow_router_node)

    # Galaxy path nodes
    workflow.add_node("galaxy_search", galaxy_search_node)
    workflow.add_node("collection_scorer", collection_scorer_node)
    workflow.add_node("module_inspector", module_inspector_node)
    workflow.add_node("task_planner_a", task_planner_a_node)

    # Docs path nodes
    workflow.add_node("doc_ingestor", doc_ingestor_node)
    workflow.add_node("rag_retriever", rag_retriever_node)
    workflow.add_node("chain_of_thought_planner", chain_of_thought_planner_node)
    workflow.add_node("step_executor", step_executor_node)

    # Shared nodes
    workflow.add_node("playbook_generator", playbook_generator_node)
    workflow.add_node("reflector", reflector_node)
    workflow.add_node("human_review_gate", human_review_gate_node)

    # Define edges

    # Start → intent_parser → flow_router
    workflow.set_entry_point("intent_parser")
    workflow.add_edge("intent_parser", "flow_router")

    # Conditional routing from flow_router
    workflow.add_conditional_edges(
        "flow_router",
        route_to_next_node,
        {
            "galaxy_search": "galaxy_search",
            "doc_ingestor": "doc_ingestor",
            "hybrid_fanout": "galaxy_search",  # For hybrid, start with galaxy
        }
    )

    # Galaxy path edges
    workflow.add_edge("galaxy_search", "collection_scorer")
    workflow.add_edge("collection_scorer", "module_inspector")
    workflow.add_edge("module_inspector", "task_planner_a")
    workflow.add_edge("task_planner_a", "playbook_generator")

    # Docs path edges
    workflow.add_edge("doc_ingestor", "rag_retriever")
    workflow.add_edge("rag_retriever", "chain_of_thought_planner")
    workflow.add_edge("chain_of_thought_planner", "step_executor")
    workflow.add_edge("step_executor", "playbook_generator")

    # Playbook generation → reflection loop
    workflow.add_edge("playbook_generator", "reflector")

    # Conditional: retry generation or go to human review
    workflow.add_conditional_edges(
        "reflector",
        should_retry_generation,
        {
            "playbook_generator": "playbook_generator",
            "human_review_gate": "human_review_gate",
        }
    )

    # Human review gate → END or retry
    workflow.add_conditional_edges(
        "human_review_gate",
        should_end_or_retry,
        {
            "END": END,
            "chain_of_thought_planner": "chain_of_thought_planner",
        }
    )

    return workflow


class AnsiblePlaybookAgent:
    """
    Main agent class for generating Ansible playbooks.

    Usage:
        agent = AnsiblePlaybookAgent()
        playbook = agent.generate("Discover certificates and keys on HashiCorp Vault")
        print(playbook)
    """

    def __init__(self, checkpoint: bool = True):
        """
        Initialize the agent.

        Args:
            checkpoint: Enable state checkpointing for resumability
        """
        self.workflow = create_agent_graph()

        # Compile the graph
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
    ) -> str | dict:
        """
        Generate an Ansible playbook from a natural language query.

        Args:
            query: Natural language description of what to automate
            config: Optional LangGraph configuration
            stream: If True, return intermediate states (for debugging)

        Returns:
            Generated playbook as a string, or full state dict if stream=True
        """
        # Initialize state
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
            "user_feedback": None,
            "workflow_start_time": datetime.now().isoformat(),
            "current_node": None,
        }

        # Run the graph
        if config is None:
            config = {"configurable": {"thread_id": "default"}}

        if stream:
            # Return all intermediate states
            states = []
            for state in self.app.stream(initial_state, config):
                states.append(state)
            return states
        else:
            # Return only final playbook
            final_state = self.app.invoke(initial_state, config)
            return final_state.get("final_playbook", "# Error: No playbook generated")

    def visualize(self, output_path: str = "agent_graph.png"):
        """
        Visualize the agent graph.

        Requires: pip install pygraphviz

        Args:
            output_path: Path to save the visualization
        """
        try:
            from langchain_core.runnables.graph import MermaidDrawMethod

            # Generate Mermaid diagram
            mermaid_png = self.app.get_graph().draw_mermaid_png(
                draw_method=MermaidDrawMethod.API
            )

            with open(output_path, "wb") as f:
                f.write(mermaid_png)

            print(f"Graph visualization saved to: {output_path}")

        except ImportError:
            print("Visualization requires: pip install pygraphviz")
        except Exception as e:
            print(f"Failed to generate visualization: {e}")

    def get_state(self, config: dict[str, Any]) -> dict:
        """
        Get the current state of a running agent.

        Args:
            config: LangGraph configuration with thread_id

        Returns:
            Current state dictionary
        """
        return self.app.get_state(config)
