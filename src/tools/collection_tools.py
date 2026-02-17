"""Tools for downloading and analyzing Ansible collections."""

import subprocess
import tempfile
import shutil
import os
import re
from pathlib import Path
from langchain_core.tools import tool
from typing import Any


@tool
def download_collection_tool(collection_fqcn: str, version: str = None) -> dict[str, Any]:
    """
    Download an Ansible collection from Galaxy and extract it.

    Args:
        collection_fqcn: Fully qualified collection name (e.g., "community.hashi_vault")
        version: Optional version specifier

    Returns:
        Dictionary with:
        - collection_path: Path to extracted collection
        - modules: List of module names
        - plugins: List of plugin types
        - metadata: Collection metadata
    """
    try:
        # Create temporary directory
        temp_dir = tempfile.mkdtemp(prefix="ansible_collection_")

        # Download collection
        version_spec = f":{version}" if version else ""
        cmd = [
            "ansible-galaxy", "collection", "install",
            f"{collection_fqcn}{version_spec}",
            "-p", temp_dir,
            "--force"
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            return {
                "error": f"Failed to download collection: {result.stderr}",
                "collection_path": None
            }

        # Find collection path
        namespace, name = collection_fqcn.split(".")
        collection_path = Path(temp_dir) / "ansible_collections" / namespace / name

        if not collection_path.exists():
            return {
                "error": "Collection not found after download",
                "collection_path": None
            }

        # Find modules
        modules_dir = collection_path / "plugins" / "modules"
        modules = []
        if modules_dir.exists():
            for module_file in modules_dir.glob("*.py"):
                if not module_file.name.startswith("_"):
                    modules.append(module_file.stem)

        # Find other plugins
        plugins_dir = collection_path / "plugins"
        plugin_types = []
        if plugins_dir.exists():
            for plugin_type_dir in plugins_dir.iterdir():
                if plugin_type_dir.is_dir() and not plugin_type_dir.name.startswith("_"):
                    plugin_types.append(plugin_type_dir.name)

        # Read metadata
        manifest_file = collection_path / "MANIFEST.json"
        metadata = {}
        if manifest_file.exists():
            import json
            with open(manifest_file) as f:
                metadata = json.load(f)

        return {
            "collection_path": str(collection_path),
            "temp_dir": temp_dir,
            "modules": modules,
            "plugin_types": plugin_types,
            "metadata": metadata,
            "success": True
        }

    except subprocess.TimeoutExpired:
        return {"error": "Collection download timed out", "collection_path": None}
    except Exception as e:
        return {"error": f"Failed to download collection: {str(e)}", "collection_path": None}


@tool
def analyze_module_code_tool(collection_path: str, module_name: str) -> dict[str, Any]:
    """
    Analyze a module's Python code to extract documentation and examples.

    Args:
        collection_path: Path to extracted collection
        module_name: Name of the module (without .py)

    Returns:
        Dictionary with:
        - documentation: Parsed DOCUMENTATION string
        - examples: Parsed EXAMPLES string
        - return_docs: Parsed RETURN string
        - argument_spec: Module argument specification
    """
    try:
        module_file = Path(collection_path) / "plugins" / "modules" / f"{module_name}.py"

        if not module_file.exists():
            return {"error": f"Module file not found: {module_name}"}

        with open(module_file, 'r') as f:
            content = f.read()

        # Extract DOCUMENTATION string
        doc_match = re.search(
            r'DOCUMENTATION\s*=\s*r?[\'\"]{3}(.*?)[\'\"]{3}',
            content,
            re.DOTALL
        )
        documentation = doc_match.group(1) if doc_match else ""

        # Extract EXAMPLES string
        examples_match = re.search(
            r'EXAMPLES\s*=\s*r?[\'\"]{3}(.*?)[\'\"]{3}',
            content,
            re.DOTALL
        )
        examples = examples_match.group(1) if examples_match else ""

        # Extract RETURN string
        return_match = re.search(
            r'RETURN\s*=\s*r?[\'\"]{3}(.*?)[\'\"]{3}',
            content,
            re.DOTALL
        )
        return_docs = return_match.group(1) if return_match else ""

        # Parse YAML documentation
        import yaml
        parsed_doc = {}
        parsed_examples = []
        parsed_return = {}

        try:
            if documentation:
                parsed_doc = yaml.safe_load(documentation)
        except:
            pass

        try:
            if examples:
                parsed_examples = examples.strip().split('\n')
        except:
            pass

        try:
            if return_docs:
                parsed_return = yaml.safe_load(return_docs)
        except:
            pass

        # Extract argument_spec from code
        arg_spec_match = re.search(
            r'argument_spec\s*=\s*dict\((.*?)\)',
            content,
            re.DOTALL
        )
        argument_spec = arg_spec_match.group(1) if arg_spec_match else ""

        return {
            "module_name": module_name,
            "documentation": parsed_doc,
            "examples": parsed_examples,
            "return_docs": parsed_return,
            "raw_examples": examples,
            "has_documentation": bool(documentation),
            "has_examples": bool(examples),
        }

    except Exception as e:
        return {"error": f"Failed to analyze module: {str(e)}"}


@tool
def cleanup_collection_tool(temp_dir: str) -> dict[str, str]:
    """
    Clean up downloaded collection temporary directory.

    Args:
        temp_dir: Temporary directory path

    Returns:
        Status message
    """
    try:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            return {"status": "success", "message": f"Cleaned up {temp_dir}"}
        return {"status": "success", "message": "Nothing to clean"}
    except Exception as e:
        return {"status": "error", "message": f"Failed to cleanup: {str(e)}"}


@tool
def extract_collection_examples_tool(collection_path: str, module_names: list[str]) -> dict[str, Any]:
    """
    Extract all examples from multiple modules in a collection.

    Args:
        collection_path: Path to extracted collection
        module_names: List of module names to analyze

    Returns:
        Dictionary mapping module names to their examples
    """
    all_examples = {}

    for module_name in module_names:
        result = analyze_module_code_tool.invoke({
            "collection_path": collection_path,
            "module_name": module_name
        })

        if "error" not in result and result.get("has_examples"):
            all_examples[module_name] = {
                "examples": result.get("examples", []),
                "raw_examples": result.get("raw_examples", ""),
                "documentation": result.get("documentation", {})
            }

    return {
        "module_count": len(all_examples),
        "examples": all_examples
    }
