"""Integration tests for applying docs-and-skills rules to temporary projects."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory

from apply import run
from apply_constants import FLOW_FILE, FLOW_RELS, RULES_FILE
from file_io import load_json, read_text, save_json, write_text
from rule_blocks import (
    parse_source_version_title,
    read_coding_rules,
    write_coding_rules,
)
from step_rules import STEP_FILES


DOCS_AND_SKILLS = "project_type/DOCS_AND_SKILLS.md"
STANDALONE_SCRIPTS = "python/STANDALONE_SCRIPTS.md"
SETUP_GUIDE = "python_setup_files/STANDALONE_SCRIPTS.md"
PYTHON_BASE = "PYTHON_RULES.md"
PYTHON_CLI = "project_type/PYTHON_CLI.md"
WINDOWS_HELPERS = "project_type/WINDOWS_CLI_HELPERS.md"
GRAPHIFY_SELECTION = [
    "implementation_flow_addons/graphify.md",
    "implementation_flow_addons/graphify_flow.md",
]
COMMON_SELECTION = ["COMMON_RULES.md", FLOW_FILE]
DOCS_SELECTION = [*COMMON_SELECTION, DOCS_AND_SKILLS]
SCRIPT_SELECTION = [*DOCS_SELECTION, STANDALONE_SCRIPTS]
MANIFEST_FILE = "coding-rules.json"
PROJECT_NOTES = (
    "# Project Notes\n\nUse Python >=3.11,<3.13 for the rendering helpers.\n"
)
RENDERING_NOTES = (
    "# Rendering Notes\n\nKeep the checked-in Python range >=3.11,<3.13.\n"
)
TAILORED_NOTE = "Pass the entry script absolute paths when invoked from a skill."
COPIED_GRAPHIFY_TOOL = {
    "tools/graphify_update.bat": "@echo off\r\nrem Existing graph scope\r\n",
}
SKILL_DIR = ".claude/skills/graphic-run"
SCRIPT_METADATA = (
    '# /// script\n'
    '# requires-python = ">=3.11,<3.13"\n'
    '# dependencies = ["pillow>=10,<12"]\n'
    '# ///\n\n'
)
SKILL_FILES = {
    f"{SKILL_DIR}/SKILL.md": "# Graphic run\n\nPass a label to the helper.\n",
    "CLAUDE.md": PROJECT_NOTES,
    "tools/run_tests.bat": "@echo off\r\nrem Existing copied tool\r\n",
    "tools/run_integration_tests.bat": "@echo off\r\nrem Existing copied tool\r\n",
}
DEPENDENCY_FREE_FILES = {
    f"{SKILL_DIR}/place_in_concat.py": "from render import label\n",
    f"{SKILL_DIR}/render.py": "def label() -> str:\n    return 'frame'\n",
}
SCRIPT_FILES = {
    f"{SKILL_DIR}/run_overlay.py": SCRIPT_METADATA + "from render import label\n",
    f"{SKILL_DIR}/animate_run.py": SCRIPT_METADATA + "from render import label\n",
    **DEPENDENCY_FREE_FILES,
}
APPLY_OUTPUT = {RULES_FILE, FLOW_FILE, MANIFEST_FILE, *STEP_FILES.values()}


def _write_fixture(project: Path, files: dict[str, str]) -> None:
    for relative_path, content in files.items():
        path = project / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))


def _snapshot(project: Path) -> dict[str, bytes]:
    return {
        path.relative_to(project).as_posix(): path.read_bytes()
        for path in project.rglob("*")
        if path.is_file()
    }


def _titles(path: Path) -> list[str]:
    blocks = read_coding_rules(path)[1]
    return sorted(block["title"] for block in blocks if block["title"])


def _expected_titles(root: Path, selection: list[str]) -> list[str]:
    return sorted(
        parse_source_version_title(read_text(root / "rules" / rule_path))[1]
        for rule_path in selection
    )


def _assert_selection(project: Path, root: Path, selection: list[str]) -> None:
    versions = load_json(root / "rules" / "versions.json", {})
    installed = load_json(project / MANIFEST_FILE, {})["rules"]
    assert set(installed) == set(selection), installed
    assert installed == {rule_path: versions[rule_path] for rule_path in selection}

    flow_rules = [rule_path for rule_path in selection if rule_path in FLOW_RELS]
    quality_rules = [rule_path for rule_path in selection if rule_path not in FLOW_RELS]
    assert _titles(project / FLOW_FILE) == _expected_titles(root, flow_rules)
    quality_titles = _expected_titles(root, quality_rules)
    for filename in (RULES_FILE, *STEP_FILES.values()):
        assert _titles(project / filename) == quality_titles, filename


def _assert_fixture_preserved(project: Path, before: dict[str, bytes]) -> None:
    after = _snapshot(project)
    assert after.keys() - before.keys() == APPLY_OUTPUT, after.keys()
    assert PROJECT_NOTES in read_text(project / "CLAUDE.md")
    assert {name: after.get(name) for name in before if name != "CLAUDE.md"} == {
        name: content for name, content in before.items() if name != "CLAUDE.md"
    }


def _apply(
    project: Path, root: Path, selection: list[str], delegation: str = "keep",
) -> None:
    report = run(project, root, selection, delegation)
    assert not report["errors"] and not report["needs_user_decision"], report
    assert not report["split_kept"], report


def _assert_step_content(project: Path) -> None:
    for step, filename in STEP_FILES.items():
        rules = read_text(project / filename)
        assert "external connector" in rules and "supported Python range" in rules
        assert ("### Running checks" in rules) == (step != "plan"), step
        assert (f"`{SETUP_GUIDE}`" in rules) == (step != "plan"), step
    assert "### Running checks" in read_text(project / RULES_FILE)


def _test_fresh_selection(root: Path) -> None:
    with TemporaryDirectory() as directory:
        project = Path(directory)
        _write_fixture(project, SKILL_FILES | SCRIPT_FILES)
        before = _snapshot(project)
        _apply(project, root, SCRIPT_SELECTION, "neither")
        _assert_selection(project, root, SCRIPT_SELECTION)
        _assert_step_content(project)
        _assert_fixture_preserved(project, before)


def _move_project_notes_and_remove_python(
    project: Path, root: Path, superseded: list[str], notes: str,
) -> None:
    """Exercise the guide's manual block-and-key migration in the test fixture."""
    header, blocks = read_coding_rules(project / RULES_FILE)
    removed_titles = _expected_titles(root, superseded)
    kept = [block for block in blocks if block["title"] not in removed_titles]
    kept.append({"title": None, "text": notes})
    write_coding_rules(project / RULES_FILE, header, kept)
    manifest_path = project / MANIFEST_FILE
    manifest = load_json(manifest_path, {})
    for rule_path in superseded:
        manifest["rules"].pop(rule_path)
    save_json(manifest_path, manifest)


def _test_migration(root: Path) -> None:
    for superseded, addons in (
        ([], []),
        ([PYTHON_BASE], []),
        ([PYTHON_BASE, PYTHON_CLI], GRAPHIFY_SELECTION),
    ):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            files = SKILL_FILES | SCRIPT_FILES
            if addons:
                files |= COPIED_GRAPHIFY_TOOL
            _write_fixture(project, files)
            _apply(project, root, COMMON_SELECTION + superseded + addons, "codex")
            installed = _snapshot(project)
            rules_path = project / RULES_FILE
            notes = RENDERING_NOTES
            if superseded:
                header, blocks = read_coding_rules(rules_path)
                python_title = _expected_titles(root, [PYTHON_BASE])[0]
                python_block = next(
                    block for block in blocks if block["title"] == python_title
                )
                python_block["text"] += "\n" + notes
                if PYTHON_CLI in superseded:
                    python_block["text"] = python_block["text"].replace(
                        python_title + "\n",
                        f"{python_title}\n\n<!-- tailored -->\n\n{TAILORED_NOTE}\n",
                        1,
                    )
                    notes += f"\n{TAILORED_NOTE}\n"
                write_coding_rules(rules_path, header, blocks)
                _move_project_notes_and_remove_python(project, root, superseded, notes)
            else:
                write_text(rules_path, read_text(rules_path) + "\n" + notes)

            selection = SCRIPT_SELECTION + addons
            _apply(project, root, selection)
            _assert_selection(project, root, selection)
            rules = read_text(rules_path)
            assert rules.count(notes) == 1
            assert "## Project Setup Scripts" not in rules
            assert "<!-- tailored -->" not in rules
            assert "<!-- codex: enabled -->" in read_text(project / FLOW_FILE)
            after = _snapshot(project)
            assert after.keys() == installed.keys()
            assert PROJECT_NOTES in read_text(project / "CLAUDE.md")
            for name in installed.keys() - APPLY_OUTPUT:
                assert after[name] == installed[name], name
            _apply(project, root, selection)
            assert _snapshot(project) == after


def _test_selection_boundaries(root: Path) -> None:
    for selection, files in (
        (DOCS_SELECTION, {}),
        (SCRIPT_SELECTION, DEPENDENCY_FREE_FILES),
        (COMMON_SELECTION + [PYTHON_BASE, PYTHON_CLI], {
            "pyproject.toml": '[project]\nname = "watcher"\nversion = "1.0"\n'
                              '[project.scripts]\nwatcher = "watcher:main"\n',
            "watcher.py": "def main() -> None:\n    return None\n",
        }),
        (COMMON_SELECTION + [WINDOWS_HELPERS], {
            "README.md": "# PATH helpers\n\nAdd this folder to PATH.\n",
            "run-helper.cmd": '@python "%~dp0helper.py" %*\r\n',
            "helper.py": "print('ready')\n",
        }),
    ):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            _write_fixture(project, SKILL_FILES | files)
            before = _snapshot(project)
            _apply(project, root, selection, "neither")
            _assert_selection(project, root, selection)
            _assert_fixture_preserved(project, before)


def _test_documentation(root: Path) -> None:
    skill = read_text(root / "skills" / "apply" / "SKILL.md")
    overview = read_text(root / "rules" / "PROJECT_TYPES.md")
    for doc, heading in (
        (skill, "### Docs and skills selection"),
        (overview, f"## Docs and Skills — `{DOCS_AND_SKILLS}`"),
    ):
        section = doc.split(heading + "\n", 1)[1].split("\n##", 1)[0]
        selected = section.split("select exactly:\n\n", 1)[1].split("\n\n", 1)[0]
        assert re.findall(r"`([^`]+\.md)`", selected) == SCRIPT_SELECTION
        omit_note = f"Omit `{STANDALONE_SCRIPTS}` when there are no Python helpers"
        assert omit_note in section
        assert SETUP_GUIDE in section and "Keep the guide out of `--rules`" in section
        assert "opt-in" in section

    guide = read_text(root / "rules" / SETUP_GUIDE)
    for term in (
        "--script", "--no-project --isolated", "requires-python", ">=3.11,<3.13",
        "Importing it does\nnot activate its inline metadata",
        "--with \"pillow>=10,<12\"", "py_compile", "ruff check", "mypy",
        "-m pytest", "--delegation keep", "BLOCKER:",
    ):
        assert term in guide, term

    graphify = read_text(root / "rules" / "graphify_setup_files" / "SETUP.md")
    flat_root = skill.split("- graphify on a project with code mixed with prose:", 1)[1]
    flat_root = flat_root.split("\n\n", 1)[0]
    assert SKILL_DIR in flat_root and "Preserve code-bearing" in flat_root
    assert f"/graphify {SKILL_DIR} tools/media --directed" in graphify
    assert f'graphify update "$PWD/{SKILL_DIR}"' in graphify
    exclude = graphify.split("```gitignore\n", 1)[1].split("```", 1)[0]
    assert "!*.py" in exclude and "graphify-out/" in exclude
    assert {".claude/", "skills/", "tools/"}.isdisjoint(exclude.splitlines())


def self_test(root: Path) -> None:
    _test_fresh_selection(root)
    _test_migration(root)
    _test_selection_boundaries(root)
    _test_documentation(root)


if __name__ == "__main__":
    self_test(Path(__file__).resolve().parents[2])
