"""Integration tests for the Composer web-framework library rule selection."""

from apply import run
from apply_constants import FLOW_FILE
from apply_constants import FLOW_RELS
from apply_constants import RULES_FILE
from file_io import load_json
from file_io import read_text
from file_io import save_json
from pathlib import Path
from rule_blocks import parse_source_version_title
from rule_blocks import read_coding_rules
from rule_blocks import split_orphan_tail
from rule_blocks import write_coding_rules
import re
import step_rules
import tempfile


FRAMEWORK = "project_type/PHP_WEB_FRAMEWORK.md"
SCSSPHP = "scss/SCSSPHP.md"
BROWSER_SCRIPTS = "javascript/BROWSER_SCRIPTS.md"
SETUP_GUIDE = "php_setup_files/WEB_FRAMEWORK.md"
PHP_LIBRARY = "project_type/PHP_LIBRARY.md"
SERVER_RENDERED = "project_type/SERVER_RENDERED_FRONTEND.md"
PHP_APP = "php/APP.md"
BASE_RULES = ["COMMON_RULES.md", FLOW_FILE, "PHP_RULES.md"]
FRAMEWORK_RULES = BASE_RULES + [
    FRAMEWORK, "DESIGN_RULES.md", SCSSPHP, BROWSER_SCRIPTS,
]
GRAPHIFY_RULES = [
    "implementation_flow_addons/graphify.md",
    "implementation_flow_addons/graphify_flow.md",
]
CONFLICTING_RULES = [
    PHP_LIBRARY, PHP_APP, SERVER_RENDERED, "project_type/REST_API.md",
    "project_type/rest_api/JWT_AUTH.md", "project_type/rest_api/API_KEY_AUTH.md",
    "project_type/rest_api/SESSION_AUTH.md", "project_type/FRONTEND.md",
    "SCSS_RULES.md", "JAVASCRIPT_RULES.md", "javascript/BROWSER_WIDGET.md",
]
PACKAGE_FILES = {
    "public/index.php": "<?php\n// front controller\n",
    "config/routes.php": "<?php\nreturn [];\n",
    "src/Container.php": "<?php\nfinal class Container {}\n",
    "templates/base.twig": "{% block content %}{% endblock %}\n",
    "resources/scss/main.scss": "@import 'variables';\n",
    "public/js/dashboard.js": "window.xidaDashboard = {};\n",
    "tools/run_tests.bat": "@echo off\r\nrem project owned\r\n",
}
APPLY_OUTPUT = {
    RULES_FILE, FLOW_FILE, "CLAUDE.md", "coding-rules.json",
    *step_rules.STEP_FILES.values(),
}


def _make_package():
    project = Path(tempfile.mkdtemp())
    save_json(project / "composer.json", {
        "name": "xida/dashboard",
        "type": "library",
        "require": {
            "php": ">=8.4", "twig/twig": "^3", "symfony/form": "^7",
            "cycle/orm": "^2", "scssphp/scssphp": "^2",
        },
    })
    for relative_path, content in PACKAGE_FILES.items():
        path = project / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    return project


def _snapshot(project):
    return {path.relative_to(project).as_posix(): path.read_bytes()
            for path in project.rglob("*") if path.is_file()}


def _apply(project, root, rules, delegation="keep"):
    report = run(project, root, rules, delegation)
    assert not report["errors"], report
    assert not report["needs_user_decision"], report
    return report


def _title(root, relative_path):
    return parse_source_version_title(read_text(root / "rules" / relative_path))[1]


def _titles(path):
    return [block["title"] for block in read_coding_rules(path)[1]]


def _manifest_rules(project):
    return load_json(project / "coding-rules.json", {})["rules"]


def _assert_selection(project, root, selection):
    versions = load_json(root / "rules" / "versions.json", {})
    assert _manifest_rules(project) == {rel: versions[rel] for rel in selection}

    flow_titles = sorted(_title(root, rel) for rel in selection if rel in FLOW_RELS)
    quality_titles = sorted(
        _title(root, rel) for rel in selection if rel not in FLOW_RELS
    )
    assert sorted(_titles(project / FLOW_FILE)) == flow_titles
    for filename in (RULES_FILE, *step_rules.STEP_FILES.values()):
        assert sorted(_titles(project / filename)) == quality_titles, filename


def _test_fresh_selection(root):
    project = _make_package()
    before = _snapshot(project)
    _apply(project, root, FRAMEWORK_RULES, "neither")
    _assert_selection(project, root, FRAMEWORK_RULES)

    after = _snapshot(project)
    assert {name: after.get(name) for name in before} == before
    assert after.keys() - before.keys() == APPLY_OUTPUT, after.keys()


def _test_repeat_apply(root):
    project = _make_package()
    selection = FRAMEWORK_RULES + GRAPHIFY_RULES
    _apply(project, root, selection, "codex")
    rules_path = project / RULES_FILE
    note = "# Project Notes\n\nPHP 8.4 stays the minimum.\n"
    rules_path.write_text(read_text(rules_path) + "\n" + note, encoding="utf-8")

    _apply(project, root, selection)
    first = _snapshot(project)
    again = _apply(project, root, selection)
    assert all(item["status"] == "unchanged" for item in again["rules"]), again
    assert _snapshot(project) == first
    assert note in read_text(rules_path)
    assert "<!-- codex: enabled -->" in read_text(project / FLOW_FILE)
    _assert_selection(project, root, selection)


def _install_conflicting_rules(project, root):
    """An older install: PHP v4 before its split, and a tailored JavaScript block."""
    old_selection = BASE_RULES + [
        PHP_LIBRARY, SERVER_RENDERED, "SCSS_RULES.md", "JAVASCRIPT_RULES.md",
    ]
    _apply(project, root, old_selection, "codex")
    header, blocks = read_coding_rules(project / RULES_FILE)
    old_text = {
        _title(root, "PHP_RULES.md"): "\n## Template Engine\n\nold twig rules\n",
        _title(root, "JAVASCRIPT_RULES.md"): (
            "\n<!-- tailored -->\ntailored body\n\n"
            "# Project Notes\n\nkeep the child overrides\n"
        ),
    }
    for block in blocks:
        if block["title"] in old_text:
            block["text"] = (
                f"# Version\n4\n\n{block['title']}\n" + old_text[block["title"]]
            )
    write_coding_rules(project / RULES_FILE, header, blocks)
    manifest = load_json(project / "coding-rules.json", {})
    manifest["rules"].update({"PHP_RULES.md": 4, "JAVASCRIPT_RULES.md": 4})
    save_json(project / "coding-rules.json", manifest)


def _remove_superseded(project, root, superseded):
    """The migration the apply skill documents: keep notes, drop block and key."""
    header, blocks = read_coding_rules(project / RULES_FILE)
    sources = {_title(root, rel): read_text(root / "rules" / rel)
               for rel in superseded}
    kept, notes = [], []
    for block in blocks:
        if block["title"] not in sources:
            kept.append(block)
            continue
        _, note = split_orphan_tail(block["text"], sources[block["title"]])
        if note:
            notes.append({"title": None, "text": note})
    write_coding_rules(project / RULES_FILE, header, kept + notes)
    manifest = load_json(project / "coding-rules.json", {})
    for rel in superseded:
        manifest["rules"].pop(rel, None)
    save_json(project / "coding-rules.json", manifest)


def _test_migration(root):
    project = _make_package()
    before = _snapshot(project)
    _install_conflicting_rules(project, root)

    # Crossing the PHP v5 split adds php/APP.md even though it was not requested,
    # and unrequested blocks stay until they are removed.
    first = _apply(project, root, FRAMEWORK_RULES)
    assert first["split_kept"] == [PHP_APP], first
    assert {PHP_APP, PHP_LIBRARY, "SCSS_RULES.md"} <= _manifest_rules(project).keys()

    _remove_superseded(project, root, CONFLICTING_RULES)
    for _ in range(2):
        report = _apply(project, root, FRAMEWORK_RULES)
        assert report["split_kept"] == [], report
        _assert_selection(project, root, FRAMEWORK_RULES)
    final = read_text(project / RULES_FILE)
    assert final.count("# Project Notes\n\nkeep the child overrides") == 1
    assert "old twig rules" not in final and "tailored body" not in final
    assert "<!-- codex: enabled -->" in read_text(project / FLOW_FILE)
    after = _snapshot(project)
    assert {name: after.get(name) for name in before} == before


def _test_neighbouring_types(root):
    for selection in (
        BASE_RULES + [PHP_LIBRARY],
        BASE_RULES + [PHP_APP, SERVER_RENDERED, "DESIGN_RULES.md", "SCSS_RULES.md"],
    ):
        project = Path(tempfile.mkdtemp())
        _apply(project, root, selection, "neither")
        _assert_selection(project, root, selection)


def _flat(text):
    return " ".join(text.split())


def _test_rule_clauses(root):
    clauses = {
        FRAMEWORK: (
            "extension points", "child-before-framework", "`NullLogger`",
            "never requires changing the login owner", "CSRF", "major version",
            "the child owns", "php_setup_files/WEB_FRAMEWORK.md",
        ),
        SCSSPHP: (
            "`@import` stays valid", "child-before-framework", "cache",
            "needs its own approved change", "Do not add Node",
        ),
        BROWSER_SCRIPTS: (
            "type=\"module\"", "textContent", "CSRF", "idempotent",
            "Do not add Bun", "logger",
        ),
        "PHP_RULES.md": ("PHP 8.5", "PHP 8.4", "never raises", FRAMEWORK),
        PHP_LIBRARY: (FRAMEWORK,),
        SERVER_RENDERED: (FRAMEWORK, SCSSPHP, BROWSER_SCRIPTS),
        "SCSS_RULES.md": (SCSSPHP,),
        "JAVASCRIPT_RULES.md": (BROWSER_SCRIPTS,),
    }
    for relative_path, terms in clauses.items():
        text = _flat(read_text(root / "rules" / relative_path))
        for term in terms:
            assert term in text, (relative_path, term)


def _test_documentation(root):
    skill = read_text(root / "skills" / "apply" / "SKILL.md")
    phase_a = skill.split("## Phase A", 1)[1].split("## Delegation choice", 1)[0]
    overview = read_text(root / "rules" / "PROJECT_TYPES.md")
    section = overview.split(f"— `{FRAMEWORK}`", 1)[1].split("\n## ", 1)[0]
    example = phase_a.split("### PHP web framework library selection", 1)[1]
    for text in (example, section):
        selected = re.search(r"select exactly:\n\n(.*?)\n\n", text, re.DOTALL)
        assert selected, text
        assert re.findall(r"`([^`]+\.md)`", selected[1]) == FRAMEWORK_RULES
        excluded = re.search(r"Do not combine (.*?)\n\n", text + "\n\n", re.DOTALL)
        assert excluded, text
        for rel in (PHP_LIBRARY, PHP_APP, SERVER_RENDERED, "project_type/REST_API.md",
                    "SCSS_RULES.md", "JAVASCRIPT_RULES.md"):
            assert f"`{rel}`" in excluded[1], rel
        assert "PHP 8.4" in text and "opt-in" in text and SETUP_GUIDE in text
    assert "never pass it to `--rules`" in _flat(example)
    assert "headless" in _flat(phase_a)
    assert "WEB_FRAMEWORK.md" in read_text(
        root / "rules" / "php_setup_files" / "README.md"
    )

    guide = read_text(root / "rules" / SETUP_GUIDE)
    for term in ("--testsuite unit --debug", "--testsuite integration --debug",
                 "exit /b %TESTRESULT%", "PHP 8.4", "FAST_TESTS.md"):
        assert term in guide, term
    assert not any(line.strip().lower() == "pause" for line in guide.splitlines())


def self_test(shipped_root):
    _test_fresh_selection(shipped_root)
    _test_repeat_apply(shipped_root)
    _test_migration(shipped_root)
    _test_neighbouring_types(shipped_root)
    _test_rule_clauses(shipped_root)
    _test_documentation(shipped_root)


if __name__ == "__main__":
    self_test(Path(__file__).resolve().parents[2])
