"""Focused phase helpers for the coding-rules apply runner."""

from dataclasses import dataclass
from pathlib import Path

import step_rules

from apply_constants import DELEGATION_PERMS, FLOW_FILE, LEGACY_RELS, RULES_FILE
from file_io import load_json, read_text, write_text
from project_setup import (
    apply_pointer,
    install_delegate_wrappers,
    merge_json_permissions,
    rebuild_headers,
    uninstall_local_hooks,
)
from rule_blocks import (
    process_rules,
    read_coding_rules,
    reconcile_manifest,
    write_coding_rules,
)
from rule_migration import (
    build_title_index,
    destination_for,
    migrate_flow_blocks,
    migrate_legacy,
    split_supplements,
)


@dataclass
class ApplyContext:
    project: Path
    plugin_root: Path
    versions: dict
    manifest: dict
    report: dict


def new_report():
    return {
        "rules": [], "split_kept": [], "pointer": None, "delegation": None,
        "hooks": None, "needs_user_decision": [], "errors": [], "step_files": [],
    }


def load_manifest(project):
    manifest = load_json(project / "coding-rules.json", {})
    manifest.setdefault("rules", {})
    # Old manifests key flow rules by their former paths.
    manifest["rules"] = {
        LEGACY_RELS.get(rel, rel): ver for rel, ver in manifest["rules"].items()
    }
    return manifest


def migrate_claude_md(ctx, requested_rules):
    claude_path = ctx.project / "CLAUDE.md"
    claude_text = read_text(claude_path) if claude_path.exists() else ""
    title_to_rel = build_title_index(ctx.plugin_root, ctx.versions)
    claude_text, migrated, unrecognized, tailored = migrate_legacy(
        claude_text, title_to_rel, ctx.plugin_root
    )
    requested = list(dict.fromkeys(
        LEGACY_RELS.get(rel, rel) for rel in requested_rules
    ))
    for rel in tailored:
        if rel in requested:
            requested.remove(rel)
        ctx.report["needs_user_decision"].append({
            "phase": "B",
            "detail": (
                f"Tailored legacy block in CLAUDE.md: {rel} — hand-merge required"
            ),
        })
    for rel, version in migrated.items():
        ctx.manifest["rules"].setdefault(rel, version)
        if rel not in requested:
            requested.append(rel)
    for title in unrecognized:
        ctx.report["needs_user_decision"].append({
            "phase": "B",
            "detail": f"Unrecognized versioned block in CLAUDE.md: {title}",
        })
    return claude_path, claude_text, title_to_rel, migrated, requested


def _classify_rule_report(ctx, rules_report):
    for item in rules_report:
        status = item["status"]
        if status in ("conflict", "tailored-stale"):
            ctx.report["needs_user_decision"].append({
                "phase": "C", "detail": f"{item['rule']}: {item['detail']}"
            })
        elif status == "error":
            ctx.report["errors"].append({
                "phase": "C", "detail": f"{item['rule']}: {item['detail']}"
            })


def merge_rule_blocks(ctx, requested, migrated, title_to_rel):
    crm_path = ctx.project / RULES_FILE
    flow_path = ctx.project / FLOW_FILE
    crm_header, crm_blocks = read_coding_rules(crm_path)
    flow_header, flow_blocks = read_coding_rules(flow_path)
    crm_blocks, flow_blocks, _moved = migrate_flow_blocks(crm_blocks, flow_blocks)
    ctx.report["split_kept"] = split_supplements(
        ctx.project, crm_blocks, migrated, ctx.manifest["rules"], requested,
        title_to_rel,
    )
    requested.extend(ctx.report["split_kept"])

    merged = []
    rules_report = []
    for destination, blocks in ((RULES_FILE, crm_blocks), (FLOW_FILE, flow_blocks)):
        subset = [rel for rel in requested if destination_for(rel) == destination]
        blocks, ctx.manifest["rules"], dest_report = process_rules(
            blocks, ctx.plugin_root, subset, ctx.manifest["rules"], ctx.versions
        )
        merged.append(blocks)
        rules_report.extend(dest_report)
    crm_blocks, flow_blocks = merged

    ctx.report["rules"] = rules_report
    _classify_rule_report(ctx, rules_report)
    ctx.manifest["rules"] = reconcile_manifest(
        crm_blocks + flow_blocks, ctx.manifest["rules"], title_to_rel
    )
    return crm_header, crm_blocks, flow_header, flow_blocks


def write_rule_files(ctx, crm_header, crm_blocks, flow_header, flow_blocks,
                     delegation):
    crm_path = ctx.project / RULES_FILE
    flow_path = ctx.project / FLOW_FILE
    new_crm_header, new_flow_header, resolved_delegation = rebuild_headers(
        crm_header, flow_header, delegation
    )
    write_coding_rules(crm_path, new_crm_header, crm_blocks)
    generated_blocks = step_rules.step_blocks(crm_blocks)
    for step, filename in step_rules.STEP_FILES.items():
        blocks = generated_blocks[filename]
        step_path = ctx.project / filename
        if blocks:
            write_coding_rules(
                step_path, step_rules.step_header(new_crm_header, step), blocks
            )
            ctx.report["step_files"].append(filename)
        elif step_path.exists():
            step_path.unlink()
    if flow_blocks or flow_path.exists():
        write_coding_rules(flow_path, new_flow_header, flow_blocks)
    return resolved_delegation


def apply_delegation(ctx, resolved_delegation):
    ctx.manifest["delegation"] = resolved_delegation
    ctx.report["delegation"] = resolved_delegation
    if resolved_delegation not in DELEGATION_PERMS:
        return
    install_delegate_wrappers(ctx.project, ctx.plugin_root)
    settings_local = ctx.project / ".claude" / "settings.local.json"
    _changed, error = merge_json_permissions(
        settings_local, DELEGATION_PERMS[resolved_delegation]
    )
    if error:
        ctx.report["errors"].append({
            "phase": "D2", "file": str(settings_local), "error": error
        })


def apply_pointer_phase(ctx, claude_path, claude_text):
    pointer_version = ctx.versions.get("pointer", 1)
    new_claude_text, resolved_pointer_version, pointer_status = apply_pointer(
        claude_text, ctx.manifest.get("pointerVersion"), pointer_version
    )
    write_text(claude_path, new_claude_text)
    ctx.manifest["pointerVersion"] = resolved_pointer_version
    ctx.report["pointer"] = pointer_status
    if pointer_status == "conflict":
        ctx.report["needs_user_decision"].append({
            "phase": "D",
            "detail": (
                f"CLAUDE.md pointer version {ctx.manifest.get('pointerVersion')} "
                f"> source {pointer_version}"
            ),
        })


def clear_legacy_hooks(ctx):
    ctx.manifest.pop("python", None)
    hook_status = uninstall_local_hooks(ctx.project)
    ctx.report["hooks"] = hook_status
    if hook_status == "error":
        ctx.report["errors"].append({
            "phase": "E",
            "file": str(ctx.project / ".claude" / "settings.json"),
            "error": "invalid_json",
        })
