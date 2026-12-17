"""Focused integration tests for Python CLI and FastMCP rule selection."""

from apply import run
from file_io import load_json
from file_io import read_text
from pathlib import Path
import tempfile


PYTHON_CLI = "project_type/PYTHON_CLI.md"
PYTHON_MCP = "implementation_flow_addons/mcp_server_python.md"
BASE_RULES = ["COMMON_RULES.md", "IMPLEMENTATION_FLOW.md", "PYTHON_RULES.md"]
GRAPHIFY_RULES = [
    "implementation_flow_addons/graphify.md",
    "implementation_flow_addons/graphify_flow.md",
]
UNRELATED_RULE_TITLES = (
    "# MCP Server via OpenAPI (Optional Addon)",
    "# MCP Server over stdio (Rust, Optional Addon)",
    "# Python Web Service Rules (FastAPI / ASGI)",
)


def _apply(project, plugin_root, rules):
    report = run(project, plugin_root, rules, "neither")
    assert not report["errors"], report
    assert not report["needs_user_decision"], report
    return report


def _assert_rule_once(text, title):
    assert text.count(title) == 1, (title, text.count(title))


def _assert_applied(project, expected_rules, plugin_root):
    complete = read_text(project / "CODING_RULES.md")
    flow = read_text(project / "IMPLEMENTATION_FLOW.md")
    manifest = load_json(project / "coding-rules.json", {})
    versions = load_json(plugin_root / "rules" / "versions.json", {})

    assert set(expected_rules).issubset(manifest["rules"]), manifest["rules"]
    for relative_path in expected_rules:
        assert manifest["rules"][relative_path] == versions[relative_path]

    for relative_path in (PYTHON_CLI, PYTHON_MCP):
        if relative_path in expected_rules:
            source = read_text(plugin_root / "rules" / relative_path)
            title = next(line for line in source.splitlines()
                         if line.startswith("# ") and line != "# Version")
            _assert_rule_once(complete, title)
            assert relative_path not in flow
            for step_file in (
                "CODING_RULES_PLAN.md",
                "CODING_RULES_REVIEW.md",
                "CODING_RULES_CODE.md",
            ):
                _assert_rule_once(read_text(project / step_file), title)

    if PYTHON_MCP not in expected_rules:
        assert PYTHON_MCP not in complete
        assert PYTHON_MCP not in manifest["rules"]


def _test_fresh_cli_and_mcp(plugin_root):
    project = Path(tempfile.mkdtemp())
    requested = BASE_RULES + [PYTHON_CLI, PYTHON_MCP] + GRAPHIFY_RULES
    _apply(project, plugin_root, requested)
    _assert_applied(project, requested, plugin_root)

    complete = read_text(project / "CODING_RULES.md")
    assert all(title not in complete for title in UNRELATED_RULE_TITLES)
    assert "Cargo.toml" not in complete
    assert "schemars" not in complete
    assert "FastAPI" not in complete


def _test_cli_only(plugin_root):
    project = Path(tempfile.mkdtemp())
    requested = BASE_RULES + [PYTHON_CLI]
    _apply(project, plugin_root, requested)
    _assert_applied(project, requested, plugin_root)


def _test_existing_project_and_idempotence(plugin_root):
    project = Path(tempfile.mkdtemp())
    baseline = BASE_RULES + GRAPHIFY_RULES
    _apply(project, plugin_root, baseline)

    project_rules_path = project / "CODING_RULES.md"
    project_notes = "\n## Project-owned note\nPreserve this local workflow note.\n"
    project_rules_path.write_text(
        read_text(project_rules_path) + project_notes,
        encoding="utf-8",
    )

    requested = baseline + [PYTHON_CLI, PYTHON_MCP]
    _apply(project, plugin_root, requested)
    _assert_applied(project, requested, plugin_root)
    first_complete = read_text(project_rules_path)
    assert "## Project-owned note\nPreserve this local workflow note." in first_complete

    rerun = _apply(project, plugin_root, requested)
    assert all(item["status"] == "unchanged" for item in rerun["rules"]), rerun
    assert read_text(project_rules_path) == first_complete
    assert "## Project-owned note\nPreserve this local workflow note." in first_complete


def _test_applicability_documentation(plugin_root):
    apply_skill = read_text(plugin_root / "skills" / "apply" / "SKILL.md")
    project_types = read_text(plugin_root / "rules" / "PROJECT_TYPES.md")
    phase_a = apply_skill.split("## Phase A — Determine applicable rule files", 1)[1]
    phase_a = phase_a.split("## Delegation choice", 1)[0]
    cli_type = project_types.split(
        "## Python CLI — `project_type/PYTHON_CLI.md`", 1
    )[1].split("## PHP Library", 1)[0]

    for term in (
        "project_type/PYTHON_CLI.md",
        "implementation_flow_addons/mcp_server_python.md",
        "FastMCP",
        "stdio",
        "argparse",
        "loopback",
        "PYTHON_WEB_SERVICE.md",
    ):
        assert term.casefold() in phase_a.casefold(), term
    assert "only after the user opts in" in phase_a.casefold()
    for term in (
        "project_type/PYTHON_CLI.md",
        "implementation_flow_addons/mcp_server_python.md",
        "PYTHON_WEB_SERVICE.md",
        "FastMCP",
        "CLI-only",
    ):
        assert term.casefold() in cli_type.casefold(), term


def self_test(plugin_root=None):
    shipped_root = plugin_root or Path(__file__).resolve().parents[2]
    _test_fresh_cli_and_mcp(shipped_root)
    _test_cli_only(shipped_root)
    _test_existing_project_and_idempotence(shipped_root)
    _test_applicability_documentation(shipped_root)


if __name__ == "__main__":
    self_test()
