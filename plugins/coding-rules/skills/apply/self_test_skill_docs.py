"""Self-tests for the apply skill's documented examples."""

import re
from pathlib import Path

from apply_constants import POINTER_BLOCK_TEMPLATE
from file_io import load_json, read_text


def self_test():
    skill_text = read_text(Path(__file__).with_name("SKILL.md"))
    phase_d = skill_text.split("## Phase D", maxsplit=1)[1]
    pointer_match = re.search(r"```markdown\n(.*?)\n```", phase_d, re.DOTALL)
    assert pointer_match, "Phase D must show its pointer block in a markdown fence"

    rules_dir = Path(__file__).parents[2] / "rules"
    versions = load_json(rules_dir / "versions.json", {})
    expected_pointer = POINTER_BLOCK_TEMPLATE.format(version=versions["pointer"])
    assert pointer_match.group(1).strip() == expected_pointer.strip(), (
        "Phase D pointer block differs from the generated template"
    )

    phase_f = skill_text.split("## Phase F", maxsplit=1)[1]
    assert f'"pointerVersion": {versions["pointer"]}' in phase_f, (
        "Phase F pointerVersion differs from versions.json"
    )
