"""Deterministic core of the coding-rules:apply skill.

Owns the mechanical phases the skill used to hand-edit: version-merging rule
blocks into CODING_RULES.md, the CLAUDE.md pointer block, delegation markers +
settings.local.json permission merge, and clearing the legacy per-project
reminder-hook install (the hooks ship with the plugin now). Judgment calls
(which rule files apply, the delegation choice, an unrecognized legacy block)
stay with the skill/model -- this script reports them back via
`needs_user_decision` / `errors` instead of guessing.

State: `<project>/coding-rules.json` records what was last applied (per-rule
version, delegation, pointer version, plugin root) so a re-run only rewrites
what's stale. Source-of-truth versions come from
`<plugin-root>/rules/versions.json`; `--check-versions` guards that index
against the `# Version` header in each md file so they can't drift.

Run:  python apply.py --project <dir> --plugin-root <dir> --rules A.md,B.md
      [--delegation codex|deepseek|neither|keep] [--json]
Test: python apply.py --self-test
Guard: python apply.py --check-versions [--plugin-root <dir>]
"""

import argparse
import json
import sys
from pathlib import Path

import step_rules
from apply_constants import (
    FLOW_FILE as FLOW_FILE,
    LEGACY_RELS as LEGACY_RELS,
    RULES_FILE as RULES_FILE,
)

from apply_phases import (
    ApplyContext,
    apply_delegation,
    apply_pointer_phase,
    clear_legacy_hooks,
    load_manifest,
    merge_rule_blocks,
    migrate_claude_md,
    new_report,
    write_rule_files,
)
from file_io import load_json, read_text, save_json
from rule_blocks import block_is_tailored, parse_source_version_title


def run(project, plugin_root, requested_rules, delegation):
    versions = load_json(plugin_root / "rules" / "versions.json", {})
    manifest_path = project / "coding-rules.json"
    ctx = ApplyContext(
        project, plugin_root, versions, load_manifest(project), new_report()
    )
    claude_path, claude_text, title_to_rel, migrated, requested = migrate_claude_md(
        ctx, requested_rules
    )
    crm_header, crm_blocks, flow_header, flow_blocks = merge_rule_blocks(
        ctx, requested, migrated, title_to_rel
    )
    resolved_delegation = write_rule_files(
        ctx, crm_header, crm_blocks, flow_header, flow_blocks, delegation
    )
    apply_delegation(ctx, resolved_delegation)
    apply_pointer_phase(ctx, claude_path, claude_text)
    clear_legacy_hooks(ctx)
    ctx.manifest["pluginRoot"] = str(plugin_root)
    save_json(manifest_path, ctx.manifest)
    return ctx.report


def print_report(report):
    for item in report["rules"]:
        print(f"  rule {item['rule']}: {item['status']}")
    if report["split_kept"]:
        print(f"  kept: {', '.join(report['split_kept'])}")
    if report.get("step_files"):
        print(f"  step files: {', '.join(report['step_files'])}")
    print(f"  pointer: {report['pointer']}")
    print(f"  delegation: {report['delegation']}")
    print(f"  hooks: {report['hooks']}")
    for d in report["needs_user_decision"]:
        print(f"  NEEDS DECISION [{d['phase']}]: {d['detail']}")
    for e in report["errors"]:
        print(f"  ERROR: {e}")


# --------------------------------------------------------------- check-versions

def check_versions(plugin_root):
    """Only files that actually start with a '# Version' header are versioned
    rule docs subject to this check. Unversioned setup templates are skipped."""
    versions_path = plugin_root / "rules" / "versions.json"
    versions = load_json(versions_path, {})
    problems = []
    seen = set()
    for md in sorted((plugin_root / "rules").rglob("*.md")):
        text = read_text(md)
        first_line = text.splitlines()[0].strip() if text.strip() else ""
        if first_line != "# Version":
            continue
        rel = md.relative_to(plugin_root / "rules").as_posix()
        seen.add(rel)
        problems.extend(_rule_file_problems(rel, text, versions))
    for rel in versions:
        if rel != "pointer" and rel not in seen:
            problems.append(f"{rel}: listed in versions.json but file not found")
    if problems:
        print("check-versions: FAIL")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("check-versions: OK")


def _rule_file_problems(rel, text, versions):
    try:
        step_rules.check_markers(text)
        version, _ = parse_source_version_title(text)
    except ValueError as error:
        return [f"{rel}: invalid rule file ({error})"]

    problems = []
    if rel not in versions:
        problems.append(f"{rel}: missing from versions.json")
    elif versions[rel] != version:
        problems.append(
            f"{rel}: versions.json has {versions[rel]}, header has {version}"
        )
    if block_is_tailored(text):
        problems.append(
            f"{rel}: shipped source contains a '<!-- tailored -->' marker "
            "(project-only marker)"
        )
    return problems


# -------------------------------------------------------------------- self-test
def self_test():
    step_rules.self_test()

    # Import lazily because tests import apply, which would cycle during startup.
    from self_test_blocks import self_test as test_blocks
    from self_test_project_setup import self_test as test_project_setup
    from self_test_php_split import self_test as test_php_split
    from self_test_python_split import self_test as test_python_split
    from self_test_shipped_rules import self_test as test_shipped_rules
    from self_test_skill_docs import self_test as test_skill_docs

    for test in (
        test_blocks, test_project_setup, test_php_split, test_python_split,
        test_shipped_rules, test_skill_docs
    ):
        test()
    print("self-test OK")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    parser.add_argument("--plugin-root")
    parser.add_argument("--rules", default="")
    parser.add_argument(
        "--delegation", default="keep", choices=["codex", "deepseek", "neither", "keep"]
    )
    parser.add_argument(
        "--python", default="python", help=argparse.SUPPRESS
    )  # accepted, ignored: hooks ship with the plugin now
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--check-versions", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        self_test()
        return
    if args.check_versions:
        plugin_root = (
            Path(args.plugin_root)
            if args.plugin_root
            else Path(__file__).resolve().parents[2]
        )
        check_versions(plugin_root)
        return
    if not args.project or not args.plugin_root:
        parser.error("--project and --plugin-root are required")

    rules = [r.strip() for r in args.rules.split(",") if r.strip()]
    report = run(Path(args.project), Path(args.plugin_root), rules, args.delegation)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)


if __name__ == "__main__":
    main()
