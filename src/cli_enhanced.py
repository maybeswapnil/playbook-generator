"""Enhanced CLI with collection download and full workflow support."""

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.tree import Tree
from dotenv import load_dotenv
import os
import json

from .agent.enhanced_graph import EnhancedAnsiblePlaybookAgent

load_dotenv()

app = typer.Typer(
    help="Enhanced Ansible Playbook Agent with collection analysis",
    add_completion=False,
)
console = Console()


@app.command()
def generate(
    query: str = typer.Argument(..., help="Natural language description"),
    output_dir: str = typer.Option("./output", "--output-dir", "-d", help="Output directory for all artifacts"),
    mode: str = typer.Option("enhanced", "--mode", "-m", help="Mode: 'basic' or 'enhanced'"),
):
    """
    Generate complete playbook package with collection analysis.

    The enhanced mode will:
    1. Download the actual collection from Galaxy
    2. Analyze Python module source code
    3. Use real examples from modules
    4. Generate multiple outputs (playbook, tests, configs)
    5. Create archive with all artifacts
    """
    console.print(Panel.fit("🚀 Enhanced Ansible Playbook Agent", style="bold blue"))
    console.print(f"\n[bold]Query:[/bold] {query}")
    console.print(f"[bold]Mode:[/bold] {mode}")
    console.print(f"[bold]Output:[/bold] {output_dir}\n")

    if not os.getenv("ANTHROPIC_API_KEY"):
        console.print("[bold red]Error:[/bold red] ANTHROPIC_API_KEY not set")
        raise typer.Exit(1)

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    try:
        agent = EnhancedAnsiblePlaybookAgent()

        # Show execution steps
        console.print("\n[bold cyan]Execution Steps:[/bold cyan]\n")

        states = agent.generate(query, stream=True)

        step_num = 0
        for state_update in states:
            for node_name, node_state in state_update.items():
                step_num += 1

                # Print step
                console.print(f"[bold green]Step {step_num}: {node_name}[/bold green]")

                # Show key info
                if "current_node" in node_state:
                    console.print(f"  [dim]→ {node_state['current_node']}[/dim]")

                if "route" in node_state and node_state["route"]:
                    console.print(f"  [yellow]Route: {node_state['route']}[/yellow]")

                if "intent" in node_state and node_state["intent"]:
                    intent = node_state["intent"]
                    console.print(f"  [blue]{intent.action} on {intent.platform}[/blue]")

                if "selected_collection" in node_state and node_state["selected_collection"]:
                    coll = node_state["selected_collection"]
                    console.print(f"  [magenta]Collection: {coll.fqcn}[/magenta]")

                if "collection_modules" in node_state and node_state["collection_modules"]:
                    modules = node_state["collection_modules"]
                    console.print(f"  [cyan]Downloaded {len(modules)} modules[/cyan]")

                if "plan" in node_state and node_state["plan"]:
                    console.print(f"  [green]Plan: {len(node_state['plan'])} steps[/green]")

                # Print messages
                if "messages" in node_state and node_state["messages"]:
                    for msg in node_state["messages"]:
                        if hasattr(msg, "content"):
                            content = msg.content[:120] + "..." if len(msg.content) > 120 else msg.content
                            console.print(f"  [dim]• {content}[/dim]")

                console.print()

        # Extract result from final state
        last_state = states[-1] if states else {}
        final_node_state = list(last_state.values())[0] if last_state else {}

        result = {
            "playbook": final_node_state.get("final_playbook"),
            "wrapper": final_node_state.get("wrapper_playbook"),
            "test_script": final_node_state.get("test_script"),
            "gcm_config": final_node_state.get("gcm_config"),
            "ui_config": final_node_state.get("ui_config"),
            "archive": final_node_state.get("archive"),
            "test_result": final_node_state.get("test_result"),
        }

        # Save all artifacts
        console.print("\n[bold green]✓ Generation complete![/bold green]\n")

        artifacts_tree = Tree("📦 [bold]Generated Artifacts[/bold]")

        # Save playbook
        if result.get("playbook"):
            playbook_file = os.path.join(output_dir, "playbook.yml")
            with open(playbook_file, "w") as f:
                f.write(result["playbook"])
            artifacts_tree.add(f"✓ playbook.yml ({len(result['playbook'])} chars)")

        # Save wrapper
        if result.get("wrapper"):
            wrapper_file = os.path.join(output_dir, "wrapper.yml")
            with open(wrapper_file, "w") as f:
                f.write(result["wrapper"])
            artifacts_tree.add(f"✓ wrapper.yml ({len(result['wrapper'])} chars)")

        # Save test script
        if result.get("test_script"):
            test_file = os.path.join(output_dir, "test.sh")
            with open(test_file, "w") as f:
                f.write(result["test_script"])
            os.chmod(test_file, 0o755)
            artifacts_tree.add("✓ test.sh (executable)")

        # Save GCM config
        if result.get("gcm_config"):
            gcm_file = os.path.join(output_dir, "gcm_config.yml")
            with open(gcm_file, "w") as f:
                f.write(result["gcm_config"])
            artifacts_tree.add("✓ gcm_config.yml")

        # Save UI config
        if result.get("ui_config"):
            ui_file = os.path.join(output_dir, "ui_config.json")
            with open(ui_file, "w") as f:
                f.write(result["ui_config"])
            artifacts_tree.add("✓ ui_config.json")

        # Save archive metadata
        if result.get("archive"):
            archive_file = os.path.join(output_dir, "archive.json")
            with open(archive_file, "w") as f:
                json.dump(result["archive"], f, indent=2)
            artifacts_tree.add(f"✓ archive.json (ID: {result['archive'].get('archive_id', 'N/A')})")

        # Save test results
        if result.get("test_result"):
            test_result_file = os.path.join(output_dir, "test_result.json")
            with open(test_result_file, "w") as f:
                json.dump(result["test_result"], f, indent=2)
            artifacts_tree.add("✓ test_result.json")

        console.print(artifacts_tree)
        console.print(f"\n[dim]All artifacts saved to: {output_dir}[/dim]")

        # Show quick start
        console.print("\n[bold cyan]Quick Start:[/bold cyan]")
        console.print(f"  cd {output_dir}")
        console.print("  ./test.sh              # Run tests")
        console.print("  ansible-playbook playbook.yml  # Execute")

    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {str(e)}")
        import traceback
        console.print(traceback.format_exc())
        raise typer.Exit(1)


@app.command()
def analyze(
    collection: str = typer.Argument(..., help="Collection FQCN (e.g., community.hashi_vault)"),
):
    """
    Download and analyze a collection to see available modules and examples.
    """
    console.print(Panel.fit("🔍 Collection Analyzer", style="bold blue"))

    from .tools.collection_tools import download_collection_tool, extract_collection_examples_tool

    console.print(f"\n[bold]Downloading:[/bold] {collection}\n")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Downloading collection...", total=None)

        result = download_collection_tool.invoke({"collection_fqcn": collection})

        progress.update(task, completed=True)

    if "error" in result:
        console.print(f"[bold red]Error:[/bold red] {result['error']}")
        raise typer.Exit(1)

    console.print(f"[green]✓ Downloaded successfully[/green]\n")

    # Show modules
    tree = Tree(f"[bold]{collection}[/bold]")

    modules_branch = tree.add(f"📦 Modules ({len(result['modules'])})")
    for module in result["modules"][:10]:  # Show first 10
        modules_branch.add(f"• {module}")
    if len(result["modules"]) > 10:
        modules_branch.add(f"... and {len(result['modules']) - 10} more")

    plugins_branch = tree.add(f"🔌 Plugin Types ({len(result['plugin_types'])})")
    for ptype in result["plugin_types"]:
        plugins_branch.add(f"• {ptype}")

    console.print(tree)

    # Extract examples
    console.print("\n[bold]Extracting examples...[/bold]")
    examples_result = extract_collection_examples_tool.invoke({
        "collection_path": result["collection_path"],
        "module_names": result["modules"][:5]  # First 5 modules
    })

    console.print(f"Found examples in {examples_result['module_count']} modules\n")

    # Show sample examples
    for module_name, examples in list(examples_result["examples"].items())[:2]:
        console.print(f"[cyan]Module: {module_name}[/cyan]")
        console.print(Panel(examples["raw_examples"][:300] + "...", border_style="dim"))

    # Cleanup
    from .tools.collection_tools import cleanup_collection_tool
    cleanup_collection_tool.invoke({"temp_dir": result["temp_dir"]})
    console.print("\n[dim]Temporary files cleaned up[/dim]")


@app.command()
def version():
    """Show version."""
    from . import __version__
    console.print(f"Enhanced Ansible Playbook Agent v{__version__}")


if __name__ == "__main__":
    app()
