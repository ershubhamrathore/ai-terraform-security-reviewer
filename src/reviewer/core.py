from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_FINDINGS = 2_000


class ReviewError(ValueError):
    """Raised when an input document cannot be reviewed safely."""


@dataclass(frozen=True)
class ResourceChange:
    address: str
    resource_type: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    check_id: str
    check_name: str
    resource: str
    file_path: str
    severity: str


@dataclass(frozen=True)
class Review:
    changes: tuple[ResourceChange, ...]
    findings: tuple[Finding, ...]

    def summary(self) -> dict[str, int]:
        action_counts = {"create": 0, "update": 0, "delete": 0, "read": 0}
        for change in self.changes:
            for action in change.actions:
                if action in action_counts:
                    action_counts[action] += 1
        return {
            "resources_changed": len(self.changes),
            "creates": action_counts["create"],
            "updates": action_counts["update"],
            "deletes": action_counts["delete"],
            "reads": action_counts["read"],
            "replacements": sum(
                "create" in change.actions and "delete" in change.actions
                for change in self.changes
            ),
            "failed_checks": len(self.findings),
        }


def _read_json(path: Path) -> Any:
    try:
        size = path.stat().st_size
        if size > MAX_INPUT_BYTES:
            raise ReviewError(f"{path} exceeds the {MAX_INPUT_BYTES}-byte input limit")
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReviewError(f"{path} is not valid JSON: {exc}") from exc


def _required_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReviewError(f"{label} must be a non-empty string")
    return value.strip()


def load_review(plan_path: Path, checkov_path: Path) -> Review:
    plan = _read_json(plan_path)
    if not isinstance(plan, dict) or not isinstance(plan.get("resource_changes"), list):
        raise ReviewError("Terraform plan must contain a resource_changes array")

    changes: list[ResourceChange] = []
    for index, item in enumerate(plan["resource_changes"]):
        label = f"resource_changes[{index}]"
        if not isinstance(item, dict) or not isinstance(item.get("change"), dict):
            raise ReviewError(f"{label} must be an object with a change object")
        actions = item["change"].get("actions")
        valid_actions = {"create", "update", "delete", "read", "no-op", "forget"}
        if not isinstance(actions, list) or not all(
            isinstance(action, str) and action in valid_actions for action in actions
        ):
            raise ReviewError(f"{label}.change.actions must contain valid Terraform actions")
        if "no-op" in actions:
            continue
        changes.append(
            ResourceChange(
                address=_required_string(item.get("address"), f"{label}.address"),
                resource_type=_required_string(item.get("type"), f"{label}.type"),
                actions=tuple(actions),
            )
        )

    report = _read_json(checkov_path)
    results = report.get("results") if isinstance(report, dict) else None
    failed_checks = results.get("failed_checks") if isinstance(results, dict) else None
    if not isinstance(failed_checks, list):
        raise ReviewError("Checkov report must contain results.failed_checks")
    if len(failed_checks) > MAX_FINDINGS:
        raise ReviewError(f"Checkov report exceeds the {MAX_FINDINGS}-finding limit")

    findings: list[Finding] = []
    for index, item in enumerate(failed_checks):
        label = f"results.failed_checks[{index}]"
        if not isinstance(item, dict):
            raise ReviewError(f"{label} must be an object")
        findings.append(
            Finding(
                check_id=_required_string(item.get("check_id"), f"{label}.check_id"),
                check_name=_required_string(item.get("check_name"), f"{label}.check_name"),
                resource=_required_string(item.get("resource"), f"{label}.resource"),
                file_path=_required_string(item.get("file_path"), f"{label}.file_path"),
                severity=str(item.get("severity") or "UNKNOWN").upper(),
            )
        )

    return Review(changes=tuple(changes), findings=tuple(findings))


def render_markdown(review: Review) -> str:
    summary = review.summary()
    lines = [
        "## Terraform security review",
        "",
        "| Plan impact | Count |",
        "| --- | ---: |",
        f"| Resources changed | {summary['resources_changed']} |",
        f"| Creates | {summary['creates']} |",
        f"| Updates | {summary['updates']} |",
        f"| Deletes | {summary['deletes']} |",
        f"| Replacements | {summary['replacements']} |",
        f"| Checkov failed checks | {summary['failed_checks']} |",
        "",
    ]

    if review.changes:
        lines.extend(["### Resource changes", "", "| Address | Type | Actions |", "| --- | --- | --- |"])
        for change in review.changes:
            lines.append(
                f"| `{_markdown_cell(change.address)}` | `{_markdown_cell(change.resource_type)}` "
                f"| `{', '.join(change.actions)}` |"
            )
        lines.append("")

    if review.findings:
        lines.extend(
            [
                "### Checkov findings",
                "",
                "| Severity | Check | Resource | File |",
                "| --- | --- | --- | --- |",
            ]
        )
        for finding in review.findings:
            check = f"{finding.check_id}: {finding.check_name}"
            lines.append(
                f"| {_markdown_cell(finding.severity)} | {_markdown_cell(check)} "
                f"| `{_markdown_cell(finding.resource)}` | `{_markdown_cell(finding.file_path)}` |"
            )
        lines.append("")
    else:
        lines.extend(["No failed Checkov checks were reported.", ""])

    return "\n".join(lines)


def _markdown_cell(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("`", "&#96;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\r", " ")
        .replace("\n", " ")
    )
