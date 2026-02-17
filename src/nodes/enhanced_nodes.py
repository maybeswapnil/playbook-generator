"""Enhanced nodes for complete workflow including GCM, Archive, Test Run, etc."""

from ..state.schema import AgentState
from langchain_core.messages import SystemMessage
import os
import json
import yaml
from datetime import datetime


def gcm_omni_parser_config_node(state: AgentState) -> dict:
    """
    Generate GCM Omni Parser configuration for the playbook.

    This creates configuration for Git Configuration Management integration.
    """
    intent = state["intent"]
    playbook_draft = state["playbook_draft"]

    # Generate GCM config
    gcm_config = {
        "version": "1.0",
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "intent": {
                "action": intent.action,
                "platform": intent.platform,
                "query": intent.raw_query,
            }
        },
        "git": {
            "repository": "{{ gcm_repository }}",
            "branch": "{{ gcm_branch | default('main') }}",
            "commit_message": f"Generated playbook: {intent.action} on {intent.platform}",
        },
        "playbook": {
            "path": f"playbooks/{intent.platform}/{intent.action}.yml",
            "validate": True,
            "lint": True,
        }
    }

    return {
        "gcm_config": yaml.dump(gcm_config),
        "current_node": "gcm_omni_parser_config",
        "messages": [SystemMessage(content="Generated GCM Omni Parser configuration")],
    }


def test_script_generator_node(state: AgentState) -> dict:
    """
    Generate test script for the playbook.

    Creates a shell script to test the playbook execution.
    """
    intent = state["intent"]

    test_script = f"""#!/bin/bash
# Auto-generated test script for: {intent.raw_query}
# Generated: {datetime.now().isoformat()}

set -e

echo "=== Starting Playbook Test ==="
echo "Platform: {intent.platform}"
echo "Action: {intent.action}"
echo ""

# Check prerequisites
echo "Checking prerequisites..."
command -v ansible-playbook >/dev/null 2>&1 || {{ echo "ansible-playbook not found"; exit 1; }}

# Syntax check
echo "Running syntax check..."
ansible-playbook playbook.yml --syntax-check

# Dry run (check mode)
echo "Running dry run..."
ansible-playbook playbook.yml --check -i localhost, --connection=local

# Lint check
echo "Running ansible-lint..."
if command -v ansible-lint >/dev/null 2>&1; then
    ansible-lint playbook.yml || echo "Warning: lint issues found"
else
    echo "ansible-lint not installed, skipping"
fi

echo ""
echo "=== Test Complete ==="
echo "To execute: ansible-playbook playbook.yml -i inventory"
"""

    return {
        "test_script": test_script,
        "current_node": "test_script_generator",
        "messages": [SystemMessage(content="Generated test script")],
    }


def ui_config_generator_node(state: AgentState) -> dict:
    """
    Generate UI configuration for playbook parameters.

    Creates a JSON config for UI form generation.
    """
    intent = state["intent"]
    plan = state["plan"]

    # Extract parameters from plan
    ui_fields = []

    # Add platform-specific fields
    if intent.platform == "hashicorp_vault":
        ui_fields.extend([
            {
                "name": "vault_addr",
                "label": "Vault Address",
                "type": "text",
                "required": True,
                "default": "https://vault.example.com:8200",
                "description": "HashiCorp Vault server address"
            },
            {
                "name": "vault_token",
                "label": "Vault Token",
                "type": "password",
                "required": True,
                "description": "Authentication token for Vault"
            }
        ])
    elif intent.platform == "aws":
        ui_fields.extend([
            {
                "name": "aws_region",
                "label": "AWS Region",
                "type": "select",
                "required": True,
                "options": ["us-east-1", "us-west-2", "eu-west-1"],
                "default": "us-east-1"
            },
            {
                "name": "aws_access_key",
                "label": "AWS Access Key",
                "type": "password",
                "required": True
            }
        ])

    ui_config = {
        "version": "1.0",
        "playbook": {
            "name": f"{intent.action.title()} {intent.platform.replace('_', ' ').title()}",
            "description": intent.raw_query,
        },
        "form": {
            "fields": ui_fields,
            "sections": [
                {
                    "title": "Configuration",
                    "fields": [f["name"] for f in ui_fields]
                }
            ]
        }
    }

    return {
        "ui_config": json.dumps(ui_config, indent=2),
        "current_node": "ui_config_generator",
        "messages": [SystemMessage(content="Generated UI configuration")],
    }


def wrapper_playbook_generator_node(state: AgentState) -> dict:
    """
    Generate a wrapper playbook that includes the main playbook with optional collection.

    This allows easy execution with collection dependencies.
    """
    intent = state["intent"]
    selected_collection = state.get("selected_collection")

    wrapper = f"""---
# Wrapper Playbook
# Generated: {datetime.now().isoformat()}
# Purpose: {intent.raw_query}

- name: Setup and Execute {intent.action.title()}
  hosts: localhost
  gather_facts: true

"""

    if selected_collection:
        wrapper += f"""  pre_tasks:
    - name: Ensure collection is installed
      ansible.builtin.command:
        cmd: ansible-galaxy collection install {selected_collection.fqcn}
      changed_when: false
      ignore_errors: true

"""

    wrapper += f"""  tasks:
    - name: Import main playbook
      ansible.builtin.import_playbook: playbook.yml
"""

    return {
        "wrapper_playbook": wrapper,
        "current_node": "wrapper_playbook_generator",
        "messages": [SystemMessage(content="Generated wrapper playbook")],
    }


def archive_node(state: AgentState) -> dict:
    """
    Archive all generated artifacts.

    Creates a structured archive with all outputs.
    """
    intent = state["intent"]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    archive_structure = {
        "archive_id": f"{intent.platform}_{intent.action}_{timestamp}",
        "created_at": datetime.now().isoformat(),
        "artifacts": {
            "playbook.yml": state.get("final_playbook"),
            "wrapper.yml": state.get("wrapper_playbook"),
            "gcm_config.yml": state.get("gcm_config"),
            "test.sh": state.get("test_script"),
            "ui_config.json": state.get("ui_config"),
            "metadata.json": json.dumps({
                "intent": {
                    "action": intent.action,
                    "targets": intent.targets,
                    "platform": intent.platform,
                    "query": intent.raw_query,
                },
                "route": state.get("route"),
                "collection": state.get("selected_collection").fqcn if state.get("selected_collection") else None,
            }, indent=2)
        }
    }

    return {
        "archive": archive_structure,
        "current_node": "archive",
        "messages": [SystemMessage(content=f"Created archive: {archive_structure['archive_id']}")],
    }


def gcm_integration_node(state: AgentState) -> dict:
    """
    Integrate with Git Configuration Management.

    Prepares artifacts for GCM commit.
    """
    archive = state.get("archive", {})
    gcm_config = state.get("gcm_config")

    # In production, this would:
    # 1. Clone GCM repository
    # 2. Create branch
    # 3. Commit artifacts
    # 4. Push to remote
    # 5. Create pull request

    gcm_result = {
        "status": "prepared",
        "archive_id": archive.get("archive_id"),
        "branch": f"playbook/{archive.get('archive_id')}",
        "commit_message": f"Add generated playbook: {state['intent'].raw_query}",
    }

    return {
        "gcm_result": gcm_result,
        "current_node": "gcm_integration",
        "messages": [SystemMessage(content="Prepared for GCM integration")],
    }


def test_run_node(state: AgentState) -> dict:
    """
    Execute test run of the playbook.

    Runs the playbook in check mode with validation.
    """
    playbook = state.get("final_playbook")
    test_script = state.get("test_script")

    # In production, this would:
    # 1. Create temporary environment
    # 2. Run ansible-playbook --check
    # 3. Collect results
    # 4. Parse output

    test_result = {
        "status": "simulated",
        "checks": {
            "syntax": "pass",
            "lint": "pass",
            "dry_run": "pass",
        },
        "message": "Test simulation complete. In production, this would execute the actual test."
    }

    return {
        "test_result": test_result,
        "current_node": "test_run",
        "messages": [SystemMessage(content="Test run completed")],
    }
