"""Tools for playbook validation and security auditing."""

import subprocess
import tempfile
import os
import re
import yaml
from langchain_core.tools import tool
from typing import Any


@tool
def ansible_lint_tool(playbook_content: str) -> dict[str, Any]:
    """
    Run ansible-lint on a playbook string.

    Args:
        playbook_content: YAML playbook content as string

    Returns:
        Dictionary with keys:
        - passed: bool
        - errors: list of error messages
        - warnings: list of warning messages
        - formatted_output: full lint output
    """
    try:
        # Write playbook to temporary file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(playbook_content)
            temp_file = f.name

        try:
            # Run ansible-lint
            result = subprocess.run(
                ["ansible-lint", temp_file],
                capture_output=True,
                text=True,
                timeout=30
            )

            errors = []
            warnings = []

            # Parse output
            for line in result.stdout.split("\n"):
                if "error" in line.lower():
                    errors.append(line.strip())
                elif "warning" in line.lower():
                    warnings.append(line.strip())

            return {
                "passed": result.returncode == 0,
                "errors": errors,
                "warnings": warnings,
                "formatted_output": result.stdout,
                "return_code": result.returncode,
            }

        finally:
            # Clean up temp file
            os.unlink(temp_file)

    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "errors": ["ansible-lint timed out"],
            "warnings": [],
            "formatted_output": "",
        }
    except FileNotFoundError:
        return {
            "passed": False,
            "errors": ["ansible-lint not found - please install it"],
            "warnings": [],
            "formatted_output": "",
        }
    except Exception as e:
        return {
            "passed": False,
            "errors": [f"Unexpected error: {str(e)}"],
            "warnings": [],
            "formatted_output": "",
        }


@tool
def yaml_validate_tool(content: str) -> dict[str, Any]:
    """
    Validate YAML syntax.

    Args:
        content: YAML content as string

    Returns:
        Dictionary with keys:
        - valid: bool
        - errors: list of parse errors
        - parsed_data: parsed YAML object (if valid)
    """
    try:
        parsed = yaml.safe_load(content)
        return {
            "valid": True,
            "errors": [],
            "parsed_data": parsed,
        }
    except yaml.YAMLError as e:
        return {
            "valid": False,
            "errors": [str(e)],
            "parsed_data": None,
        }


@tool
def security_audit_tool(playbook_content: str) -> dict[str, Any]:
    """
    Audit playbook for security issues.

    Checks for:
    - Hardcoded secrets (passwords, tokens, keys)
    - Missing no_log on sensitive tasks
    - Insecure variable usage
    - Use of shell/command without proper escaping

    Args:
        playbook_content: YAML playbook content as string

    Returns:
        Dictionary with keys:
        - passed: bool
        - issues: list of security issues found
        - severity: "high", "medium", "low"
    """
    issues = []
    severity = "low"

    # Pattern matching for security issues
    patterns = {
        "hardcoded_password": (
            r'password:\s*["\']?(?!{{)[^"\'\s]+',
            "high",
            "Hardcoded password detected"
        ),
        "hardcoded_token": (
            r'token:\s*["\']?(?!{{)[a-zA-Z0-9_-]{20,}',
            "high",
            "Hardcoded token detected"
        ),
        "hardcoded_api_key": (
            r'api[_-]?key:\s*["\']?(?!{{)[a-zA-Z0-9_-]{20,}',
            "high",
            "Hardcoded API key detected"
        ),
        "missing_no_log": (
            r'(password|token|secret|api_key):\s*',
            "medium",
            "Task with sensitive data may be missing no_log: true"
        ),
        "shell_injection_risk": (
            r'shell:\s*.*{{.*}}',
            "medium",
            "Shell task with variable substitution - check for injection risks"
        ),
        "command_injection_risk": (
            r'command:\s*.*{{.*}}',
            "medium",
            "Command task with variable substitution - check for injection risks"
        ),
    }

    lines = playbook_content.split("\n")

    for line_num, line in enumerate(lines, 1):
        for issue_type, (pattern, issue_severity, message) in patterns.items():
            if re.search(pattern, line, re.IGNORECASE):
                # Check if no_log is present in nearby lines for sensitive data
                if "no_log" in issue_type:
                    # Check next 3 lines for no_log: true
                    has_no_log = False
                    for check_line in lines[max(0, line_num-3):line_num+3]:
                        if "no_log:" in check_line and "true" in check_line:
                            has_no_log = True
                            break

                    if not has_no_log:
                        issues.append({
                            "line": line_num,
                            "type": issue_type,
                            "severity": issue_severity,
                            "message": message,
                            "snippet": line.strip(),
                        })
                        if issue_severity == "high":
                            severity = "high"
                        elif issue_severity == "medium" and severity != "high":
                            severity = "medium"
                else:
                    issues.append({
                        "line": line_num,
                        "type": issue_type,
                        "severity": issue_severity,
                        "message": message,
                        "snippet": line.strip(),
                    })
                    if issue_severity == "high":
                        severity = "high"
                    elif issue_severity == "medium" and severity != "high":
                        severity = "medium"

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "severity": severity if issues else None,
        "issue_count": len(issues),
    }


@tool
def playbook_dry_run_tool(playbook_content: str, inventory: str = "localhost,") -> dict[str, Any]:
    """
    Run ansible-playbook in check mode (dry run).

    Args:
        playbook_content: YAML playbook content
        inventory: Inventory string (default: localhost)

    Returns:
        Dictionary with execution results
    """
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            f.write(playbook_content)
            playbook_file = f.name

        try:
            result = subprocess.run(
                [
                    "ansible-playbook",
                    playbook_file,
                    "-i", inventory,
                    "--check",
                    "--syntax-check"
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            return {
                "syntax_valid": result.returncode == 0,
                "output": result.stdout,
                "errors": result.stderr,
            }

        finally:
            os.unlink(playbook_file)

    except Exception as e:
        return {
            "syntax_valid": False,
            "output": "",
            "errors": str(e),
        }
