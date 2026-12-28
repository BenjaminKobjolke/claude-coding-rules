"""Self-tests for shipped language rules and optional rule variants."""

from apply import run
from file_io import load_json
from file_io import read_text
from pathlib import Path
import re
import step_rules
import tempfile


def _test_gradle_task_timing_shipping(rules):
    payload = "kotlin_setup_files/tools/task_timing.gradle"
    collector = rules / payload
    assert tuple(rules.rglob("task_timing.gradle")) == (collector,)
    report = "diagnostics/gradle-task-timing.txt"
    ticket_path = r"tickets/\d+/"
    wrapper_path = rules / "flutter_setup_files/tools/build_debug.bat"
    for template in (collector, wrapper_path):
        contents = read_text(template).replace("\\", "/")
        assert report in contents, template
        assert "comparison.md" not in contents, template
        assert not re.search(ticket_path, contents), template

    for guide, destination in (
        ("flutter/APP.md", "android/gradle/task_timing.gradle"),
        ("KOTLIN_RULES.md", "gradle/task_timing.gradle"),
    ):
        contents = read_text(rules / guide)
        assert all(term in contents for term in (
            payload, destination, 'apply(from = "gradle/task_timing.gradle")',
            'providers.environmentVariable("TICKETS_GRADLE_TASK_TIMING").orNull == "1"',
            report,
        )), guide


def self_test():
    shipped_root = Path(__file__).resolve().parents[2]
    _test_gradle_task_timing_shipping(shipped_root / "rules")
    shipped_versions = load_json(shipped_root / "rules" / "versions.json", {})
    apply_skill = read_text(shipped_root / "skills" / "apply" / "SKILL.md")
    language_rules = (
        ("wordpress/BROWSER_JAVASCRIPT.md", "# WordPress Browser JavaScript Rules"),
        ("CPP_RULES.md", "# C++ Rules"),
        ("RUST_RULES.md", "# Rust Rules"),
        (
            "javascript/BROWSER_WIDGET.md",
            "# Browser Widget Rules (JavaScript, npm + webpack)",
        ),
        (
            "javascript/THUNDERBIRD_EXTENSION.md",
            "# JavaScript Rules (Thunderbird WebExtension)",
        ),
        (
            "typescript/OBSIDIAN_PLUGIN.md",
            "# Obsidian Plugin Rules (TypeScript)",
        ),
        ("rust/SLINT.md", "# Slint Desktop UI Rules (Rust)"),
        (
            "implementation_flow_addons/mcp_server_rust.md",
            "# MCP Server over stdio (Rust, Optional Addon)",
        ),
    )

    delta_project = Path(tempfile.mkdtemp())
    first_delta = run(delta_project, shipped_root, ["COMMON_RULES.md"], "neither")
    assert any(
        item["rule"] == "COMMON_RULES.md" and item["status"] == "updated"
        for item in first_delta["rules"]
    ), first_delta
    step_heading = "## Coding-Rules Plugin Updates in Tickets Watcher Runs"
    for step_file in step_rules.STEP_FILES.values():
        assert step_heading in read_text(delta_project / step_file), step_file

    for rule, title in language_rules:
        assert rule in shipped_versions, rule
        assert rule in apply_skill, rule
        report = run(
            delta_project, shipped_root, ["COMMON_RULES.md", rule], "neither"
        )
        statuses = {item["rule"]: item["status"] for item in report["rules"]}
        assert statuses[rule] == "updated", report
        assert statuses["COMMON_RULES.md"] == "unchanged", report
        manifest = load_json(delta_project / "coding-rules.json", {})
        assert rule in manifest["rules"], manifest
        assert title in read_text(delta_project / "CODING_RULES.md")

    assert "rust/SLINT.md" in read_text(
        shipped_root / "rules" / "DESIGN_RULES.md"
    )
    common_rules = read_text(shipped_root / "rules" / "COMMON_RULES.md")
    assert "## Upstream Forks" in common_rules
    assert step_heading in common_rules
    assert "claude plugin list --json" in common_rules
    assert "| Rust" in common_rules
