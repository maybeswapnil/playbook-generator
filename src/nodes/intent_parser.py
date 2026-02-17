"""Intent parsing node - extracts action, target, platform from user input."""

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from ..state.schema import AgentState, Intent
import os
import json


def intent_parser_node(state: AgentState) -> dict:
    """
    Parse user intent from the input message.

    Extracts:
    - action: what to do (discover, configure, deploy, etc.)
    - targets: what resources (certificates, keys, servers, etc.)
    - platform: where (vault, aws, azure, kubernetes, etc.)
    - domain: technical domain (pki, networking, database, etc.)
    """
    messages = state["messages"]
    last_message = messages[-1]

    # Initialize Claude
    system_content = """You are an intent parser for an Ansible automation system.

Extract the following information from the user's query:
1. action: The primary action verb (discover, list, configure, deploy, update, delete, backup, etc.)
2. targets: List of target resources/objects (certificates, keys, servers, databases, etc.)
3. platform: Target platform/system (hashicorp_vault, aws, azure, gcp, kubernetes, vmware, etc.)
4. domain: Technical domain (pki, networking, storage, database, security, etc.)

Return ONLY a JSON object with these fields. No additional text.

Example:
User: "Discover certificates and keys on HashiCorp Vault"
Output: {
  "action": "discover",
  "targets": ["certificates", "keys"],
  "platform": "hashicorp_vault",
  "domain": "pki"
}"""

    model = ChatAnthropic(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    response = model.invoke([last_message], system=system_content)

    try:
        # Parse JSON response
        intent_data = json.loads(response.content)

        intent = Intent(
            action=intent_data.get("action", "unknown"),
            targets=intent_data.get("targets", []),
            platform=intent_data.get("platform", "unknown"),
            domain=intent_data.get("domain", "general"),
            raw_query=last_message.content if isinstance(last_message, HumanMessage) else str(last_message),
        )

        return {
            "intent": intent,
            "current_node": "intent_parser",
            "messages": [
                SystemMessage(
                    content=f"Intent parsed: action={intent.action}, "
                    f"targets={intent.targets}, platform={intent.platform}, domain={intent.domain}"
                )
            ],
        }

    except json.JSONDecodeError as e:
        # Fallback parsing
        query_text = last_message.content if isinstance(last_message, HumanMessage) else str(last_message)
        query_lower = query_text.lower()

        # Simple keyword extraction
        action = "unknown"
        if any(word in query_lower for word in ["discover", "find", "list", "show", "get", "retrieve"]):
            action = "discover"
        elif any(word in query_lower for word in ["configure", "setup", "set", "integrate", "integration"]):
            action = "configure"
        elif any(word in query_lower for word in ["deploy", "install", "create", "provision"]):
            action = "deploy"
        elif any(word in query_lower for word in ["update", "upgrade", "patch"]):
            action = "update"
        elif any(word in query_lower for word in ["backup", "snapshot"]):
            action = "backup"

        platform = "unknown"
        if "vault" in query_lower or "hashicorp" in query_lower:
            platform = "hashicorp_vault"
        elif "aws" in query_lower or "amazon" in query_lower:
            platform = "aws"
        elif "azure" in query_lower:
            platform = "azure"
        elif "kubernetes" in query_lower or "k8s" in query_lower:
            platform = "kubernetes"
        elif "postgresql" in query_lower or "postgres" in query_lower:
            platform = "postgresql"
        elif "mysql" in query_lower:
            platform = "mysql"

        intent = Intent(
            action=action,
            targets=["resource"],
            platform=platform,
            domain="general",
            raw_query=query_text,
        )

        return {
            "intent": intent,
            "current_node": "intent_parser",
            "messages": [
                SystemMessage(content=f"Intent parsed (fallback): {intent.action} on {intent.platform}")
            ],
        }
