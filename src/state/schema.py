"""State schema definitions for the Ansible Playbook Agent."""

from typing import TypedDict, Annotated, Sequence, Any
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field
import operator


class Intent(BaseModel):
    """Parsed user intent."""

    action: str = Field(description="The action to perform (e.g., 'discover', 'configure', 'deploy')")
    targets: list[str] = Field(description="Target resources (e.g., ['certificates', 'keys'])")
    platform: str = Field(description="Target platform (e.g., 'hashicorp_vault', 'aws', 'azure')")
    domain: str = Field(description="Domain area (e.g., 'pki', 'networking', 'database')")
    raw_query: str = Field(description="Original user query")


class Collection(BaseModel):
    """Ansible Galaxy collection metadata."""

    namespace: str
    name: str
    fqcn: str  # Fully Qualified Collection Name
    version: str
    download_count: int
    last_updated: str
    ansible_version_min: str
    description: str
    score: float = 0.0  # Computed relevance score


class ModuleDoc(BaseModel):
    """Documentation for an Ansible module."""

    fqcn: str  # Fully Qualified Collection Name (e.g., community.hashi_vault.vault_read)
    short_description: str
    description: list[str]
    options: dict  # Parameter schema
    return_values: dict
    examples: list[str]


class PlanStep(BaseModel):
    """A single step in the execution plan."""

    step_id: int
    description: str
    module_fqcn: str | None = None
    endpoint: str | None = None  # For custom API calls
    method: str | None = None  # HTTP method for custom calls
    parameters: dict = Field(default_factory=dict)
    depends_on: list[int] = Field(default_factory=list)
    task_type: str = Field(default="module")  # "module" or "custom_api"


class AgentState(TypedDict):
    """
    LangGraph state schema for the Ansible Playbook Agent.

    This state flows through all nodes in the graph and accumulates
    information as the agent progresses through its workflow.
    """

    # Conversation history
    messages: Annotated[Sequence[BaseMessage], operator.add]

    # Intent parsing
    intent: Intent | None

    # Routing decision
    route: str | None  # "galaxy" | "docs" | "hybrid"

    # Galaxy path data
    collections: list[dict]  # Raw Galaxy search results
    selected_collection: Collection | None
    module_docs: dict[str, ModuleDoc]  # fqcn -> ModuleDoc mapping

    # Docs/RAG path data
    doc_chunks: list[str]  # Retrieved document chunks
    doc_source: str | None  # "openapi" | "html" | "pdf"

    # Planning
    plan: list[PlanStep]
    task_blocks: list[str]  # Drafted YAML task strings

    # Playbook generation
    playbook_draft: str | None

    # Reflection & validation
    lint_errors: list[str]
    security_issues: list[str]
    retry_count: int

    # Final output
    final_playbook: str | None
    approved: bool
    user_feedback: str | None

    # Collection download and analysis
    collection_path: str | None
    collection_temp_dir: str | None
    collection_modules: list[str]
    collection_examples: dict[str, Any]

    # Enhanced outputs
    gcm_config: str | None
    test_script: str | None
    ui_config: str | None
    wrapper_playbook: str | None
    archive: dict[str, Any] | None
    gcm_result: dict[str, Any] | None
    test_result: dict[str, Any] | None

    # Metadata
    workflow_start_time: str | None
    current_node: str | None
