"""Test that all imports work correctly."""

import sys


def test_state_imports():
    """Test state module imports."""
    from src.state.schema import AgentState, Intent, Collection, PlanStep
    print("✓ State imports working")


def test_tools_imports():
    """Test tools module imports."""
    from src.tools.galaxy_tools import galaxy_search_tool, galaxy_module_docs_tool
    from src.tools.doc_tools import openapi_load_tool, html_scrape_tool, doc_rag_query_tool
    from src.tools.validation_tools import ansible_lint_tool, yaml_validate_tool, security_audit_tool
    print("✓ Tools imports working")


def test_nodes_imports():
    """Test nodes module imports."""
    from src.nodes.intent_parser import intent_parser_node
    from src.nodes.flow_router import flow_router_node
    from src.nodes.galaxy_nodes import (
        galaxy_search_node,
        collection_scorer_node,
        module_inspector_node,
        task_planner_a_node,
    )
    from src.nodes.doc_nodes import (
        doc_ingestor_node,
        rag_retriever_node,
        chain_of_thought_planner_node,
        step_executor_node,
    )
    from src.nodes.playbook_nodes import (
        playbook_generator_node,
        reflector_node,
        human_review_gate_node,
    )
    print("✓ Nodes imports working")


def test_agent_imports():
    """Test agent module imports."""
    from src.agent import AnsiblePlaybookAgent, create_agent_graph
    print("✓ Agent imports working")


def test_cli_imports():
    """Test CLI module imports."""
    from src.cli import app
    print("✓ CLI imports working")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Testing Module Imports")
    print("="*60 + "\n")

    try:
        test_state_imports()
        test_tools_imports()
        test_nodes_imports()
        test_agent_imports()
        test_cli_imports()

        print("\n" + "="*60)
        print("✅ All imports successful!")
        print("="*60 + "\n")

        print("Next steps:")
        print("1. Set ANTHROPIC_API_KEY environment variable")
        print("2. Run: playbook-agent generate 'your query'")
        print("3. Or: python examples/example_usage.py")

    except Exception as e:
        print(f"\n❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
