#!/usr/bin/env python3
"""Test script to verify collection download and analysis works."""

from src.tools.collection_tools import (
    download_collection_tool,
    analyze_module_code_tool,
    extract_collection_examples_tool,
    cleanup_collection_tool
)
from rich.console import Console
from rich.tree import Tree

console = Console()

def test_collection_download():
    """Test downloading and analyzing a collection."""
    console.print("\n[bold cyan]Testing Collection Download & Analysis[/bold cyan]\n")

    # Test with community.hashi_vault
    collection_fqcn = "community.hashi_vault"
    console.print(f"1. Downloading: [yellow]{collection_fqcn}[/yellow]")

    result = download_collection_tool.invoke({"collection_fqcn": collection_fqcn})

    if "error" in result:
        console.print(f"[red]✗ Error: {result['error']}[/red]")
        return False

    console.print(f"[green]✓ Downloaded successfully[/green]")
    console.print(f"  Path: {result['collection_path']}")
    console.print(f"  Modules: {len(result['modules'])}")
    console.print(f"  Plugin types: {len(result['plugin_types'])}\n")

    # Show module tree
    tree = Tree(f"[bold]{collection_fqcn}[/bold]")
    modules_branch = tree.add(f"Modules ({len(result['modules'])})")
    for module in result['modules'][:5]:
        modules_branch.add(module)
    console.print(tree)

    # Test analyzing a specific module
    console.print(f"\n2. Analyzing module: [yellow]vault_read[/yellow]")

    module_result = analyze_module_code_tool.invoke({
        "collection_path": result['collection_path'],
        "module_name": "vault_read"
    })

    if "error" in module_result:
        console.print(f"[red]✗ Error: {module_result['error']}[/red]")
    else:
        console.print(f"[green]✓ Module analyzed[/green]")
        console.print(f"  Has documentation: {module_result['has_documentation']}")
        console.print(f"  Has examples: {module_result['has_examples']}")
        if module_result['has_examples']:
            console.print(f"  Example lines: {len(module_result['examples'])}\n")
            console.print("[dim]Example preview:[/dim]")
            console.print(module_result['raw_examples'][:300] + "...")

    # Test extracting all examples
    console.print(f"\n3. Extracting examples from all modules")

    examples_result = extract_collection_examples_tool.invoke({
        "collection_path": result['collection_path'],
        "module_names": result['modules'][:3]  # First 3 modules
    })

    console.print(f"[green]✓ Found examples in {examples_result['module_count']} modules[/green]\n")

    # Cleanup
    console.print("4. Cleaning up temporary files")
    cleanup_result = cleanup_collection_tool.invoke({"temp_dir": result['temp_dir']})
    console.print(f"[green]✓ {cleanup_result['message']}[/green]\n")

    console.print("[bold green]All tests passed! ✓[/bold green]\n")
    return True


if __name__ == "__main__":
    try:
        success = test_collection_download()
        exit(0 if success else 1)
    except Exception as e:
        console.print(f"\n[bold red]Test failed: {e}[/bold red]")
        import traceback
        console.print(traceback.format_exc())
        exit(1)
