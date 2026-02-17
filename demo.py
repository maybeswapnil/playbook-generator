#!/usr/bin/env python3
"""
Demo script for Ansible Playbook Agent.

This script demonstrates the agent's capabilities without requiring an API key
by showing the architecture and flow.
"""

import os
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.tree import Tree
from rich.table import Table

console = Console()


def show_banner():
    """Display banner."""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║       ANSIBLE PLAYBOOK GENERATION AGENT                      ║
║       AI-Powered Playbook Creation with Claude & LangGraph   ║
╚══════════════════════════════════════════════════════════════╝
"""
    console.print(banner, style="bold cyan")


def show_architecture():
    """Show architecture tree."""
    console.print("\n[bold yellow]🏗️  Architecture Overview[/bold yellow]\n")

    tree = Tree("🤖 [bold]Ansible Playbook Agent[/bold]")

    # Intent & Routing
    intent_branch = tree.add("📝 [cyan]Intent & Routing[/cyan]")
    intent_branch.add("intent_parser_node - Extract action, target, platform")
    intent_branch.add("flow_router_node - Route to Galaxy/Docs/Hybrid")

    # Galaxy Path
    galaxy_branch = tree.add("🌌 [green]Galaxy Path (Flow A)[/green]")
    galaxy_branch.add("galaxy_search_node - Search Ansible Galaxy")
    galaxy_branch.add("collection_scorer_node - Rank collections")
    galaxy_branch.add("module_inspector_node - Fetch module docs")
    galaxy_branch.add("task_planner_a_node - Plan with Galaxy modules")

    # Docs Path
    docs_branch = tree.add("📚 [blue]Docs Path (Flow B)[/blue]")
    docs_branch.add("doc_ingestor_node - Load & embed docs")
    docs_branch.add("rag_retriever_node - Semantic search")
    docs_branch.add("chain_of_thought_planner_node - ReAct planning")
    docs_branch.add("step_executor_node - Convert to tasks")

    # Shared
    shared_branch = tree.add("🔧 [magenta]Shared Path[/magenta]")
    shared_branch.add("playbook_generator_node - Assemble YAML")
    shared_branch.add("reflector_node - Validate & retry (up to 3x)")
    shared_branch.add("human_review_gate_node - Approval checkpoint")

    console.print(tree)


def show_features():
    """Show key features."""
    console.print("\n[bold yellow]✨ Key Features[/bold yellow]\n")

    features = [
        ("🧠", "Natural Language Input", "Convert plain English to Ansible playbooks"),
        ("🔀", "Multi-Path Routing", "Galaxy, Docs, or Hybrid approach"),
        ("🤔", "ReAct Planning", "Chain-of-thought reasoning"),
        ("🔄", "Self-Healing", "Auto-validate and retry (ansible-lint + security)"),
        ("👤", "Human-in-the-Loop", "Approval gate before final output"),
        ("🔒", "Security Audit", "Detect hardcoded secrets, missing no_log"),
        ("📦", "10+ Platforms", "Vault, AWS, Azure, K8s, Docker, PostgreSQL, etc."),
    ]

    for emoji, title, desc in features:
        console.print(f"{emoji} [bold]{title}[/bold]: {desc}")


def show_example_flow():
    """Show example flow."""
    console.print("\n[bold yellow]🔄 Example Flow[/bold yellow]\n")

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Step", style="cyan", width=5)
    table.add_column("Node", style="green", width=25)
    table.add_column("Action", style="white", width=50)

    steps = [
        ("1", "intent_parser", "User: 'Discover certs on Vault' → action='discover', platform='vault'"),
        ("2", "flow_router", "Has Galaxy collection? → route='galaxy'"),
        ("3", "galaxy_search", "Search Galaxy API → community.hashi_vault found"),
        ("4", "collection_scorer", "Score collections → community.hashi_vault (score: 85.5)"),
        ("5", "module_inspector", "Fetch docs → vault_list, vault_read, vault_kv_get"),
        ("6", "task_planner_a", "Plan: 1) list certs, 2) read details, 3) get keys"),
        ("7", "playbook_generator", "Generate YAML with 3 tasks"),
        ("8", "reflector", "Validate → ansible-lint ✓, security ✓"),
        ("9", "human_review_gate", "Approve → final_playbook"),
    ]

    for step, node, action in steps:
        table.add_row(step, node, action)

    console.print(table)


def show_usage():
    """Show usage examples."""
    console.print("\n[bold yellow]💻 Usage Examples[/bold yellow]\n")

    console.print("[bold cyan]CLI:[/bold cyan]")
    console.print("  $ [green]playbook-agent generate[/green] 'Discover certificates on HashiCorp Vault'")
    console.print("  $ [green]playbook-agent generate[/green] 'Deploy nginx on AWS' -o nginx.yml")
    console.print("  $ [green]playbook-agent validate[/green] playbook.yml")

    console.print("\n[bold cyan]Python API:[/bold cyan]")
    code = """
from src.agent import AnsiblePlaybookAgent

agent = AnsiblePlaybookAgent()
playbook = agent.generate("Configure PostgreSQL replication")
print(playbook)
"""
    console.print(Panel(code, title="Python", border_style="blue"))


def show_stats():
    """Show project statistics."""
    console.print("\n[bold yellow]📊 Project Statistics[/bold yellow]\n")

    stats = Table(show_header=False)
    stats.add_column("Metric", style="cyan")
    stats.add_column("Value", style="green", justify="right")

    stats.add_row("Total Files", "35+")
    stats.add_row("Python Code", "~2,661 lines")
    stats.add_row("Graph Nodes", "13 nodes")
    stats.add_row("Tools", "8 tools")
    stats.add_row("Supported Platforms", "10+")
    stats.add_row("Documentation Pages", "8")

    console.print(stats)


def check_setup():
    """Check if setup is complete."""
    console.print("\n[bold yellow]⚙️  Setup Status[/bold yellow]\n")

    api_key = os.getenv("ANTHROPIC_API_KEY")

    if api_key:
        console.print("✅ [green]ANTHROPIC_API_KEY set[/green]")
        console.print("✅ [green]Ready to generate playbooks![/green]")
        console.print("\n[bold]Try it:[/bold]")
        console.print("  playbook-agent generate 'Discover certificates on HashiCorp Vault'")
    else:
        console.print("⚠️  [yellow]ANTHROPIC_API_KEY not set[/yellow]")
        console.print("\n[bold]Setup:[/bold]")
        console.print("1. Get API key: https://console.anthropic.com/")
        console.print("2. Set key: export ANTHROPIC_API_KEY=your_key_here")
        console.print("3. Or copy .env.example to .env and add your key")


def main():
    """Main demo."""
    show_banner()
    show_architecture()
    show_features()
    show_example_flow()
    show_usage()
    show_stats()
    check_setup()

    console.print("\n" + "="*70)
    console.print("[bold cyan]📚 Documentation:[/bold cyan]")
    console.print("  - QUICKSTART.md - Get started in 5 minutes")
    console.print("  - docs/USER_GUIDE.md - Complete manual")
    console.print("  - docs/ARCHITECTURE.md - Technical deep-dive")
    console.print("  - docs/FLOW_DIAGRAM.md - Detailed flow diagrams")
    console.print("="*70 + "\n")


if __name__ == "__main__":
    main()
