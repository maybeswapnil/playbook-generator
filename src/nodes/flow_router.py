"""Flow router - decides which path to take (Galaxy, Docs, or Hybrid)."""

from ..state.schema import AgentState


# Known platforms with good Galaxy collection support
GALAXY_SUPPORTED_PLATFORMS = {
    "hashicorp_vault": ["community.hashi_vault"],
    "aws": ["amazon.aws", "community.aws"],
    "azure": ["azure.azcollection"],
    "gcp": ["google.cloud"],
    "kubernetes": ["kubernetes.core", "community.kubernetes"],
    "vmware": ["community.vmware", "vmware.vmware_rest"],
    "docker": ["community.docker"],
    "postgresql": ["community.postgresql"],
    "mysql": ["community.mysql"],
    "mongodb": ["community.mongodb"],
    "nginx": ["community.general"],
    "redis": ["community.general"],
}


def flow_router_node(state: AgentState) -> dict:
    """
    Determine which path to take based on intent and platform.

    Routes to:
    - "galaxy": Platform has well-maintained Galaxy collections
    - "docs": Platform needs custom documentation/API integration
    - "hybrid": Use both paths for comprehensive coverage
    """
    intent = state["intent"]

    if not intent:
        return {
            "route": "docs",  # Default to docs if no intent
            "current_node": "flow_router",
        }

    platform = intent.platform.lower()

    # Check if platform has Galaxy support
    has_galaxy = platform in GALAXY_SUPPORTED_PLATFORMS

    # Determine routing strategy
    if has_galaxy:
        # Check if it's a complex scenario that might benefit from hybrid
        is_complex = (
            len(intent.targets) > 2 or
            intent.action in ["discover", "audit", "validate"] or
            intent.domain in ["pki", "security", "compliance"]
        )

        if is_complex:
            route = "hybrid"
        else:
            route = "galaxy"
    else:
        route = "docs"

    return {
        "route": route,
        "current_node": "flow_router",
        "messages": [],  # No new messages
    }


def route_to_next_node(state: AgentState) -> str:
    """
    Conditional edge function for LangGraph.

    Returns the next node name based on the route.
    """
    route = state.get("route", "docs")

    if route == "galaxy":
        return "galaxy_search"
    elif route == "docs":
        return "doc_ingestor"
    elif route == "hybrid":
        return "hybrid_fanout"  # Special node that triggers both paths
    else:
        return "doc_ingestor"  # Default fallback
