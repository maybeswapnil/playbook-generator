"""Tools for document processing and RAG."""

import httpx
from bs4 import BeautifulSoup
from langchain_core.tools import tool
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import Any
import yaml
import json
import os

# Disable tokenizers parallelism warning
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# Use updated imports to avoid deprecation warnings
try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    from langchain_community.embeddings import HuggingFaceEmbeddings

try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma


# Global vector store instance (initialized on first use)
_vector_store = None
_embeddings = None


def get_embeddings():
    """Get or create embeddings model."""
    global _embeddings
    if _embeddings is None:
        _embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
    return _embeddings


def get_vector_store():
    """Get or create vector store."""
    global _vector_store
    if _vector_store is None:
        persist_directory = os.getenv("VECTOR_STORE_PATH", "./data/vector_store")
        _vector_store = Chroma(
            persist_directory=persist_directory,
            embedding_function=get_embeddings()
        )
    return _vector_store


@tool
def openapi_load_tool(source: str) -> dict[str, Any]:
    """
    Load and parse an OpenAPI specification.

    Args:
        source: URL or file path to OpenAPI spec (YAML or JSON)

    Returns:
        Dictionary containing parsed OpenAPI spec with keys:
        - openapi_version, info, servers, paths, components
        - endpoint_count, path_list
    """
    try:
        content = None

        # Load from URL or file
        if source.startswith(("http://", "https://")):
            with httpx.Client(timeout=30.0, follow_redirects=True) as client:
                response = client.get(source)
                response.raise_for_status()
                content = response.text
        else:
            with open(source, "r") as f:
                content = f.read()

        # Parse YAML or JSON
        try:
            spec = yaml.safe_load(content)
        except yaml.YAMLError:
            spec = json.loads(content)

        # Extract key information
        result = {
            "openapi_version": spec.get("openapi", spec.get("swagger")),
            "info": spec.get("info", {}),
            "servers": spec.get("servers", []),
            "paths": spec.get("paths", {}),
            "components": spec.get("components", {}),
            "endpoint_count": len(spec.get("paths", {})),
            "path_list": list(spec.get("paths", {}).keys()),
        }

        # Chunk and embed the spec for RAG
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )

        # Convert paths to text documents
        documents = []
        for path, methods in spec.get("paths", {}).items():
            for method, details in methods.items():
                doc_text = f"Path: {path}\nMethod: {method.upper()}\n"
                doc_text += f"Summary: {details.get('summary', 'N/A')}\n"
                doc_text += f"Description: {details.get('description', 'N/A')}\n"

                # Add parameters
                if "parameters" in details:
                    doc_text += "Parameters:\n"
                    for param in details["parameters"]:
                        doc_text += f"  - {param.get('name')}: {param.get('description', '')}\n"

                documents.append(doc_text)

        # Split and add to vector store
        chunks = text_splitter.create_documents(documents)
        vector_store = get_vector_store()
        vector_store.add_documents(chunks)

        result["chunks_indexed"] = len(chunks)
        return result

    except Exception as e:
        return {"error": f"Failed to load OpenAPI spec: {str(e)}"}


@tool
def html_scrape_tool(url: str, selector: str = None) -> dict[str, Any]:
    """
    Scrape and convert HTML documentation to markdown for RAG.

    Args:
        url: URL of the HTML documentation
        selector: Optional CSS selector to extract specific content

    Returns:
        Dictionary with keys: url, title, content_markdown, chunks_indexed
    """
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
            html_content = response.text

        soup = BeautifulSoup(html_content, "lxml")

        # Extract title
        title = soup.find("title")
        title_text = title.get_text() if title else "Untitled"

        # Extract content
        if selector:
            content_elem = soup.select_one(selector)
            content = content_elem if content_elem else soup.body
        else:
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            content = soup.body if soup.body else soup

        # Convert to markdown-like text
        markdown_text = content.get_text(separator="\n", strip=True)

        # Chunk and embed
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        chunks = text_splitter.create_documents([markdown_text])

        vector_store = get_vector_store()
        vector_store.add_documents(chunks)

        return {
            "url": url,
            "title": title_text,
            "content_markdown": markdown_text[:5000],  # Preview
            "chunks_indexed": len(chunks),
        }

    except Exception as e:
        return {"error": f"Failed to scrape HTML: {str(e)}"}


@tool
def doc_rag_query_tool(question: str, top_k: int = 5) -> list[str]:
    """
    Query the document vector store for relevant chunks.

    Args:
        question: Question or query string
        top_k: Number of top results to return

    Returns:
        List of relevant document chunks
    """
    try:
        vector_store = get_vector_store()
        results = vector_store.similarity_search(question, k=top_k)

        chunks = [doc.page_content for doc in results]
        return chunks

    except Exception as e:
        return [f"Error querying RAG: {str(e)}"]


@tool
def clear_vector_store_tool() -> dict[str, str]:
    """
    Clear the vector store. Useful for starting fresh.

    Returns:
        Status message
    """
    global _vector_store
    try:
        persist_directory = os.getenv("VECTOR_STORE_PATH", "./data/vector_store")
        if os.path.exists(persist_directory):
            import shutil
            shutil.rmtree(persist_directory)

        _vector_store = None
        return {"status": "success", "message": "Vector store cleared"}

    except Exception as e:
        return {"status": "error", "message": f"Failed to clear vector store: {str(e)}"}
