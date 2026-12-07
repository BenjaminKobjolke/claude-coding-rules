"""Self-tests for the PHP session authentication rule variant."""

from file_io import read_text


def self_test(shipped_root, shipped_versions):
    rule_path = "project_type/rest_api/SESSION_AUTH.md"
    assert shipped_versions.get(rule_path) == 1
    rule = read_text(shipped_root / "rules" / rule_path)
    assert rule.startswith("# Version\n1\n")
    assert all(term in rule for term in (
        "session_regenerate_id", "use_strict_mode", "X-Session-Id",
        "health_api_key", "hash_equals", "RequireRoleMiddleware", "machine",
        "401", "403", "session_write_close",
    ))

    for path in (
        "rules/project_type/REST_API.md",
        "rules/PROJECT_TYPES.md",
        "skills/apply/SKILL.md",
    ):
        assert "rest_api/SESSION_AUTH.md" in read_text(shipped_root / path)

    apply_skill = read_text(shipped_root / "skills" / "apply" / "SKILL.md")
    detection = apply_skill.split("- REST API auth variants:", 1)[1].split("\n- ", 1)[0]
    assert "session_start()" in detection and "health" in detection.lower()
