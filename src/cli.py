"""Command-line interface for the Ansible Playbook Agent."""

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from dotenv import load_dotenv
import os

from .agent import AnsiblePlaybookAgent

# Load environment variables
load_dotenv()

app = typer.Typer(
    help="Ansible Playbook Generation Agent - AI-powered playbook creation",
    add_completion=False,
)
console = Console()


@app.command()
def generate(
    query: str = typer.Argument(..., help="Natural language description of what to automate"),
    output: str = typer.Option(None, "--output", "-o", help="Output file path (default: print to stdout)"),
    stream: bool = typer.Option(False, "--stream", "-s", help="Show intermediate steps"),
    visualize: bool = typer.Option(False, "--visualize", "-v", help="Generate graph visualization"),
):
    """
    Generate an Ansible playbook from a natural language query.

    Examples:

        \b
        $ playbook-agent generate "Discover certificates and keys on HashiCorp Vault"

        \b
        $ playbook-agent generate "Deploy nginx with SSL on AWS EC2" -o deploy.yml

        \b
        $ playbook-agent generate "Configure PostgreSQL replication" --stream
    """
    console.print(Panel.fit("🤖 Ansible Playbook Agent", style="bold blue"))
    console.print(f"\n[bold]Query:[/bold] {query}\n")

    # Check for API key
    if not os.getenv("ANTHROPIC_API_KEY"):
        console.print("[bold red]Error:[/bold red] ANTHROPIC_API_KEY not found in environment")
        console.print("Please set your API key: export ANTHROPIC_API_KEY=your_key")
        raise typer.Exit(1)

    try:
        # Initialize agent
        agent = AnsiblePlaybookAgent()

        if visualize:
            console.print("[dim]Generating graph visualization...[/dim]")
            agent.visualize("agent_graph.png")

        # Generate playbook
        # Stream mode shows all steps
        console.print("\n[bold cyan]Execution Steps:[/bold cyan]\n")

        states = agent.generate(query, stream=True)

        step_num = 0
        for state_update in states:
            for node_name, node_state in state_update.items():
                step_num += 1

                # Print step header
                console.print(f"[bold green]{step_num}. {node_name}[/bold green]")

                # Print current node info
                if "current_node" in node_state:
                    console.print(f"   [dim]Current: {node_state['current_node']}[/dim]")

                # Print route if available
                if "route" in node_state and node_state["route"]:
                    console.print(f"   [yellow]Route: {node_state['route']}[/yellow]")

                # Print intent if parsed
                if "intent" in node_state and node_state["intent"]:
                    intent = node_state["intent"]
                    console.print(f"   [blue]Action: {intent.action}, Platform: {intent.platform}[/blue]")

                # Print messages
                if "messages" in node_state and node_state["messages"]:
                    for msg in node_state["messages"]:
                        if hasattr(msg, "content"):
                            content = msg.content[:150] + "..." if len(msg.content) > 150 else msg.content
                            console.print(f"   [dim]{content}[/dim]")

                console.print()

        # Get final playbook from last state
        last_state = states[-1] if states else {}
        playbook = list(last_state.values())[0].get("final_playbook", "") if last_state else ""

        # Display result
        console.print("\n[bold green]✓ Playbook generated successfully![/bold green]\n")

        if output:
            # Write to file
            with open(output, "w") as f:
                f.write(playbook)
            console.print(f"[dim]Saved to: {output}[/dim]")
        else:
            # Print to stdout
            console.print(Panel(playbook, title="Generated Playbook", border_style="green"))

    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {str(e)}")
        raise typer.Exit(1)


@app.command()
def validate(
    playbook_path: str = typer.Argument(..., help="Path to playbook file"),
):
    """
    Validate an existing playbook.

    Runs ansible-lint, YAML validation, and security audit.
    """
    from .tools.validation_tools import ansible_lint_tool, yaml_validate_tool, security_audit_tool

    console.print(Panel.fit("🔍 Playbook Validator", style="bold blue"))

    try:
        with open(playbook_path, "r") as f:
            playbook_content = f.read()

        console.print(f"\n[bold]Validating:[/bold] {playbook_path}\n")

        # YAML validation
        console.print("[cyan]1. YAML Syntax Check[/cyan]")
        yaml_result = yaml_validate_tool.invoke({"content": playbook_content})
        if yaml_result["valid"]:
            console.print("   [green]✓ Valid YAML[/green]")
        else:
            console.print("   [red]✗ YAML Errors:[/red]")
            for error in yaml_result["errors"]:
                console.print(f"     - {error}")

        # Ansible-lint
        console.print("\n[cyan]2. Ansible Lint[/cyan]")
        lint_result = ansible_lint_tool.invoke({"playbook_content": playbook_content})
        if lint_result["passed"]:
            console.print("   [green]✓ No lint errors[/green]")
        else:
            console.print(f"   [yellow]⚠ {len(lint_result['errors'])} issues found[/yellow]")
            for error in lint_result["errors"][:5]:
                console.print(f"     - {error}")

        # Security audit
        console.print("\n[cyan]3. Security Audit[/cyan]")
        security_result = security_audit_tool.invoke({"playbook_content": playbook_content})
        if security_result["passed"]:
            console.print("   [green]✓ No security issues[/green]")
        else:
            severity_color = {"high": "red", "medium": "yellow", "low": "blue"}
            color = severity_color.get(security_result["severity"], "white")
            console.print(f"   [{color}]⚠ {len(security_result['issues'])} issues ({security_result['severity']} severity)[/{color}]")
            for issue in security_result["issues"][:5]:
                console.print(f"     - Line {issue['line']}: {issue['message']}")

        console.print("\n[bold green]✓ Validation complete[/bold green]")

    except FileNotFoundError:
        console.print(f"[bold red]Error:[/bold red] File not found: {playbook_path}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        raise typer.Exit(1)


@app.command()
def version():
    """Show version information."""
    from . import __version__
    console.print(f"Ansible Playbook Agent v{__version__}")


if __name__ == "__main__":
    app()
