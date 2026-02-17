"""Unit tests for the Ansible Playbook Agent."""

import pytest
from unittest.mock import Mock, patch
from langchain_core.messages import HumanMessage

from src.state.schema import AgentState, Intent, Collection
from src.nodes.intent_parser import intent_parser_node
from src.nodes.flow_router import flow_router_node, route_to_next_node
from src.nodes.galaxy_nodes import collection_scorer_node


class TestIntentParser:
    """Tests for intent parsing."""

    def test_intent_parser_vault_query(self):
        """Test parsing a HashiCorp Vault query."""
        state = {
            "messages": [HumanMessage(content="Discover certificates and keys on HashiCorp Vault")],
        }

        result = intent_parser_node(state)

        assert result["intent"] is not None
        assert result["intent"].action in ["discover", "find", "list"]
        assert result["intent"].platform in ["hashicorp_vault", "vault"]
        assert "current_node" in result

    def test_intent_parser_aws_query(self):
        """Test parsing an AWS query."""
        state = {
            "messages": [HumanMessage(content="Deploy web application on AWS EC2")],
        }

        result = intent_parser_node(state)

        assert result["intent"] is not None
        assert result["intent"].action in ["deploy", "create", "install"]
        assert result["intent"].platform == "aws"


class TestFlowRouter:
    """Tests for flow routing."""

    def test_route_to_galaxy_for_vault(self):
        """Test routing to Galaxy for HashiCorp Vault."""
        state = {
            "intent": Intent(
                action="discover",
                targets=["certificates"],
                platform="hashicorp_vault",
                domain="pki",
                raw_query="test"
            ),
            "messages": [],
        }

        result = flow_router_node(state)

        assert result["route"] in ["galaxy", "hybrid"]

    def test_route_to_docs_for_unknown(self):
        """Test routing to docs for unknown platform."""
        state = {
            "intent": Intent(
                action="configure",
                targets=["database"],
                platform="unknown_platform",
                domain="database",
                raw_query="test"
            ),
            "messages": [],
        }

        result = flow_router_node(state)

        assert result["route"] == "docs"

    def test_route_to_next_node_galaxy(self):
        """Test conditional edge routing for galaxy."""
        state = {"route": "galaxy"}

        next_node = route_to_next_node(state)

        assert next_node == "galaxy_search"

    def test_route_to_next_node_docs(self):
        """Test conditional edge routing for docs."""
        state = {"route": "docs"}

        next_node = route_to_next_node(state)

        assert next_node == "doc_ingestor"


class TestCollectionScorer:
    """Tests for collection scoring."""

    def test_collection_scoring(self):
        """Test collection scoring logic."""
        state = {
            "collections": [
                {
                    "namespace": "community",
                    "name": "hashi_vault",
                    "fqcn": "community.hashi_vault",
                    "version": "3.0.0",
                    "download_count": 500000,
                    "last_updated": "2024-01-01",
                    "ansible_version_min": "2.9",
                    "description": "HashiCorp Vault collection for Ansible",
                },
                {
                    "namespace": "other",
                    "name": "vault",
                    "fqcn": "other.vault",
                    "version": "1.0.0",
                    "download_count": 1000,
                    "last_updated": "2023-01-01",
                    "ansible_version_min": "2.9",
                    "description": "Some vault thing",
                },
            ],
            "intent": Intent(
                action="discover",
                targets=["certificates"],
                platform="hashicorp_vault",
                domain="pki",
                raw_query="test"
            ),
            "messages": [],
        }

        result = collection_scorer_node(state)

        assert result["selected_collection"] is not None
        assert result["selected_collection"].fqcn == "community.hashi_vault"
        assert result["selected_collection"].score > 0


class TestTools:
    """Tests for tools."""

    @patch("src.tools.galaxy_tools.httpx.Client")
    def test_galaxy_search_tool(self, mock_client):
        """Test Galaxy search tool."""
        from src.tools.galaxy_tools import galaxy_search_tool

        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "data": [
                {
                    "collection_version": {
                        "namespace": "community",
                        "name": "hashi_vault",
                        "version": "3.0.0",
                        "description": "HashiCorp Vault",
                        "created_at": "2024-01-01",
                        "requires_ansible": "2.9",
                    },
                    "download_count": 500000,
                }
            ]
        }
        mock_response.raise_for_status = Mock()

        mock_client.return_value.__enter__.return_value.get.return_value = mock_response

        result = galaxy_search_tool.invoke({"query": "vault", "max_results": 10})

        assert isinstance(result, list)
        assert len(result) > 0
        assert result[0]["fqcn"] == "community.hashi_vault"

    def test_yaml_validate_tool_valid(self):
        """Test YAML validation with valid content."""
        from src.tools.validation_tools import yaml_validate_tool

        yaml_content = """---
- name: Test playbook
  hosts: localhost
  tasks:
    - name: Debug task
      debug:
        msg: "Hello"
"""

        result = yaml_validate_tool.invoke({"content": yaml_content})

        assert result["valid"] is True
        assert len(result["errors"]) == 0

    def test_yaml_validate_tool_invalid(self):
        """Test YAML validation with invalid content."""
        from src.tools.validation_tools import yaml_validate_tool

        yaml_content = """---
- name: Test
  invalid: [
"""

        result = yaml_validate_tool.invoke({"content": yaml_content})

        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_security_audit_tool_hardcoded_password(self):
        """Test security audit detects hardcoded passwords."""
        from src.tools.validation_tools import security_audit_tool

        playbook_content = """---
- name: Bad playbook
  hosts: localhost
  vars:
    password: mysecretpassword123
  tasks:
    - name: Use password
      debug:
        msg: "{{ password }}"
"""

        result = security_audit_tool.invoke({"playbook_content": playbook_content})

        assert result["passed"] is False
        assert len(result["issues"]) > 0
        assert result["severity"] in ["high", "medium"]


@pytest.fixture
def mock_agent():
    """Fixture for creating a mock agent."""
    with patch("src.agent.graph.ChatAnthropic"):
        from src.agent import AnsiblePlaybookAgent
        return AnsiblePlaybookAgent(checkpoint=False)


class TestAgent:
    """Integration tests for the full agent."""

    def test_agent_initialization(self, mock_agent):
        """Test that agent initializes correctly."""
        assert mock_agent.app is not None
        assert mock_agent.workflow is not None

    def test_agent_has_all_nodes(self, mock_agent):
        """Test that all required nodes are in the graph."""
        graph = mock_agent.app.get_graph()
        node_names = [node.id for node in graph.nodes.values()]

        expected_nodes = [
            "intent_parser",
            "flow_router",
            "galaxy_search",
            "collection_scorer",
            "module_inspector",
            "task_planner_a",
            "doc_ingestor",
            "rag_retriever",
            "chain_of_thought_planner",
            "step_executor",
            "playbook_generator",
            "reflector",
            "human_review_gate",
        ]

        for node in expected_nodes:
            assert node in node_names, f"Missing node: {node}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
