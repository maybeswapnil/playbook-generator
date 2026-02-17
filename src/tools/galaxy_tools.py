"""Tools for interacting with Ansible Galaxy."""

import httpx
from langchain_core.tools import tool
from typing import Any


@tool
def galaxy_search_tool(query: str, max_results: int = 10) -> list[dict[str, Any]]:
    """
    Search Ansible Galaxy for collections matching the query.

    Args:
        query: Search query string (e.g., "vault", "aws ec2", "kubernetes")
        max_results: Maximum number of results to return

    Returns:
        List of collection metadata dictionaries with keys:
        - namespace, name, fqcn, version, download_count, last_updated, description
    """
    base_url = "https://galaxy.ansible.com/api/v3"
    search_url = f"{base_url}/plugin/search/"

    params = {
        "keywords": query,
        "order_by": "-download_count",
        "page_size": max_results,
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(search_url, params=params)
            response.raise_for_status()
            data = response.json()

            collections = []
            for item in data.get("data", []):
                collection_version = item.get("collection_version", {})
                collection = {
                    "namespace": collection_version.get("namespace"),
                    "name": collection_version.get("name"),
                    "fqcn": f"{collection_version.get('namespace')}.{collection_version.get('name')}",
                    "version": collection_version.get("version"),
                    "download_count": item.get("download_count", 0),
                    "last_updated": collection_version.get("created_at"),
                    "description": collection_version.get("description", ""),
                    "ansible_version_min": collection_version.get("requires_ansible", "2.9"),
                }
                collections.append(collection)

            return collections

    except httpx.HTTPError as e:
        return [{"error": f"Failed to search Galaxy: {str(e)}"}]


@tool
def galaxy_module_docs_tool(collection_fqcn: str, module_name: str = None) -> dict[str, Any]:
    """
    Fetch module documentation from Ansible Galaxy for a given collection.

    Args:
        collection_fqcn: Fully qualified collection name (e.g., "community.hashi_vault")
        module_name: Optional specific module name (e.g., "vault_read")

    Returns:
        Dictionary with module documentation including:
        - modules: list of available modules
        - docs: detailed documentation for each module (options, examples, return values)
    """
    base_url = "https://galaxy.ansible.com/api/v3"

    # First, get collection details to find available modules
    namespace, name = collection_fqcn.split(".")
    collection_url = f"{base_url}/collections/{namespace}/{name}/"

    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            # Get collection info
            response = client.get(collection_url)
            response.raise_for_status()
            collection_data = response.json()

            # For simplicity, we'll return structured data about common modules
            # In production, you'd parse the actual collection docs or download the collection
            result = {
                "collection_fqcn": collection_fqcn,
                "namespace": namespace,
                "name": name,
                "version": collection_data.get("latest_version", {}).get("version"),
                "modules": [],
                "docs": {}
            }

            # Placeholder for module docs structure
            # In a real implementation, you would:
            # 1. Download the collection tarball
            # 2. Extract it
            # 3. Parse the DOCUMENTATION strings from each module
            # 4. Or use ansible-doc command

            if "hashi_vault" in collection_fqcn:
                result["modules"] = [
                    "vault_read",
                    "vault_write",
                    "vault_list",
                    "vault_kv_get",
                    "vault_kv_put",
                    "vault_kv_list",
                    "vault_pki_generate_certificate"
                ]
                result["docs"] = {
                    "vault_read": {
                        "short_description": "Read data from HashiCorp Vault",
                        "options": {
                            "url": {"required": True, "type": "str", "description": "Vault server URL"},
                            "token": {"required": True, "type": "str", "description": "Vault authentication token"},
                            "path": {"required": True, "type": "str", "description": "Path to read from"},
                        },
                        "examples": [
                            "- name: Read secret\n  community.hashi_vault.vault_read:\n    url: https://vault:8200\n    token: '{{ vault_token }}'\n    path: secret/data/mysecret"
                        ]
                    },
                    "vault_list": {
                        "short_description": "List paths in HashiCorp Vault",
                        "options": {
                            "url": {"required": True, "type": "str", "description": "Vault server URL"},
                            "token": {"required": True, "type": "str", "description": "Vault authentication token"},
                            "path": {"required": True, "type": "str", "description": "Path to list"},
                        },
                        "examples": [
                            "- name: List certificates\n  community.hashi_vault.vault_list:\n    url: https://vault:8200\n    token: '{{ vault_token }}'\n    path: pki/certs"
                        ]
                    }
                }

            return result

    except httpx.HTTPError as e:
        return {"error": f"Failed to fetch module docs: {str(e)}"}


@tool
def galaxy_collection_install_tool(collection_fqcn: str, version: str = None) -> dict[str, str]:
    """
    Generate ansible-galaxy install command for a collection.

    Args:
        collection_fqcn: Fully qualified collection name
        version: Optional version specifier

    Returns:
        Dictionary with install command and requirements.yml content
    """
    version_spec = f":{version}" if version else ""

    return {
        "command": f"ansible-galaxy collection install {collection_fqcn}{version_spec}",
        "requirements_yml": f"---\ncollections:\n  - name: {collection_fqcn}\n    version: '{version or '>=1.0.0'}'\n"
    }
