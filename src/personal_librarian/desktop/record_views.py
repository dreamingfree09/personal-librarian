"""Read-only presentation of bounded service reports. No path resolution or I/O."""
from __future__ import annotations

import json
from html import escape
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QTabWidget, QTextEdit, QVBoxLayout, QWidget

from .quiet_archive import TOKENS, text_label
from .ui_helpers import display_timestamp, format_bytes, owner_state_label

Record = dict[str, Any]

PLAN_STATES = {
    "draft": "Draft proposal. Checks have not been recorded.",
    "preflight_passed": "Checks passed for the proposal. This does not confirm execution.",
    "preflight_failed": "Checks failed. Review the item evidence.",
    "stale": "Conditions changed. The earlier checks are out of date.",
    "invalidated": "This proposal is no longer valid.",
}

EXECUTION_STATES = {
    "requested": "Requested. No outcome recorded.",
    "validating": "Validation recorded. No outcome confirmed.",
    "moving": "Move started. Completion is unconfirmed.",
    "verifying": "Verification started. Completion is unconfirmed.",
    "succeeded": "Recorded as successful at the time of execution.",
    "failed": "Execution failed. Check the failure and location history.",
    "recovery_required": "Recovery required. Seek operator review before relying on either location.",
    "restored": "Recorded as restored. Current file location has not been checked here.",
}

WARNINGS = {"stale", "invalidated", "preflight_failed", "failed", "recovery_required"}


def state(value: object) -> str:
    return owner_state_label(value, empty="Not recorded")


def cell_text(key: str, value: object) -> str:
    if key.endswith("_bytes") and isinstance(value, (int, float)):
        return format_bytes(value)
    if key.endswith("_at"):
        return display_timestamp(value)
    if key in {"status", "quarantine_state", "action", "canonical_scope", "backup_class",
               "context_type", "action_type"}:
        return state(value)
    return str(value if value is not None else "—")


def metrics(kind: str, rows: list[Record], report: Any) -> list[tuple[str, str, str]]:
    def count(key, value):
        return str(sum(row.get(key) == value for row in rows))

    if kind == "event_id":
        return [("History", str(len(rows)), "Latest 100 at most"),
                ("Archival", count("canonical_scope", "archival"), "Preservation choices"),
                ("Display / export", count("canonical_scope", "display_export"), "Presentation choices")]
    if kind == "plan_id":
        return [("Proposals", str(len(rows)), "Up to 50 plans"),
                ("Items", str(sum(r["item_count"] for r in rows)), "Across listed plans"),
                ("Planned size", format_bytes(sum(r["total_bytes"] for r in rows)), "Before execution")]
    if kind == "execution_id":
        recovery = sum("recovery_required" in (r.get("status"), r.get("quarantine_state")) for r in rows)
        return [("History", str(len(rows)), "Up to 100 executions"),
                ("Failed", count("status", "failed"), "Recorded failures"),
                ("Recovery required", str(recovery), "Needs operator review" if recovery else "In this list")]
    independent = report["independent"]
    health = report.get("health") or {}
    dr = (health.get("disaster_recovery") or {}).get("summary")
    return [
        ("Operational", str(len(report["operational"]["backups"])), "Local catalogue copies"),
        ("Independent", "Unavailable" if independent.get("unavailable") else str(len(independent["backups"])),
         "Disaster recovery · " + state(dr or "not_assessed")),
        ("Catalogue health", {"WARN": "Warning", "FAIL": "Failed", "PASS": "Passed"}.get(
            health.get("summary"), state(health.get("summary") or "not_assessed")), "Separate from backup status"),
    ]


class Metrics(QWidget):
    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.cards = []
        for _ in range(3):
            card = QFrame()
            card.setObjectName("recordCard")
            box = QVBoxLayout(card)
            box.setContentsMargins(14, 11, 14, 12)
            box.setSpacing(3)
            labels = [text_label("", name=n) for n in ("cardTitle", "cardValue", "helpText")]
            for label in labels:
                box.addWidget(label)
            layout.addWidget(card, 1)
            self.cards.append(labels)

    def display(self, values):
        for labels, data in zip(self.cards, values, strict=True):
            title, value, _ = data
            warn = (value in {"Unavailable", "Warning", "Failed", "Not assessed"}
                    or (title in {"Recovery required", "Failed"} and value != "0"))
            labels[1].setObjectName("cardWarning" if warn else "cardValue")
            labels[1].style().polish(labels[1])
            for label, value in zip(labels, data, strict=True):
                label.setText(value)


def summary(kind: str, row: Record, detail: Record, note: str) -> str:
    """Only escaped, inert text enters the rich text view, including filenames."""
    parts = []

    def line(value, size=14, colour="ink", bold=False):
        text = escape(str(value if value not in (None, "") else "Not recorded")).replace("\n", "<br>")
        parts.append(f'<p style="margin:0 0 6px;color:{TOKENS[colour]};'
                     f'font-size:{size}px;font-weight:{600 if bold else 400}">{text}</p>')

    def field(label, value):
        line(label, 12, "muted", True)
        line(value)

    def context():
        field("Review context", f'{state(row.get("context_type"))} · {cell_text("context_id", row.get("context_id"))}')
        field("Scope", state(row.get("canonical_scope")))

    status = row.get("status")
    if kind == "event_id":
        line(state(row.get("action")), 20, "accent", True)
        line(display_timestamp(row.get("occurred_at")), colour="muted")
        field("Recorded by", row.get("owner"))
        field("Reason", row.get("reason"))
        context()
        field("Physical instance", row.get("physical_instance_id"))
        field("Content identity", row.get("content_identity_id"))
        field("Decision ID", row.get(kind))
        field("Related decision", row.get("related_event_id"))
        field("Secondary link", row.get("secondary_related_event_id"))
    elif kind == "backup_id":
        line(state(row.get("backup_class")), 20, "accent", True)
        line(display_timestamp(row.get("created_at")), colour="muted")
        field("Manifest status", state(status))
        verification = row.get("verification_status")
        field("Verification on record",
              "Accepted at creation" if verification == "accepted-at-creation" else verification)
        independence = row.get("device_independence")
        field("Device independence at creation",
              "Not required" if independence == "not-required" else state(independence))
        field("Catalogue size", cell_text("backup_database_size_bytes", row.get("backup_database_size_bytes")))
        field("Reason", row.get("backup_reason"))
        field("Backup ID", row.get(kind))
        field("Manifest", row.get("manifest_path"))
        field("SHA-256", row.get("backup_sha256"))
    else:
        plan = kind == "plan_id"
        states = PLAN_STATES if plan else EXECUTION_STATES
        if not plan and row.get("quarantine_state") == "recovery_required":
            status = "recovery_required"
        line(state(status), 20, "warning" if status in WARNINGS else "ink", True)
        line(states.get(status, "Outcome unknown. Inspect the evidence."), colour="muted")
        if note:
            line(note, colour="warning", bold=True)
        if plan:
            field("Proposal", state(row.get("action_type")))
            field("Policy", row.get("policy"))
            field("Items", f'{row["item_count"]} · {format_bytes(row["total_bytes"])}')
            field("Destination", row.get("destination_root"))
            context()
            field("Plan ID", row.get(kind))
            if detail.get("invalidation_reason"):
                field("Invalidated because", detail["invalidation_reason"])
            for index, item in enumerate(detail.get("items", []), 1):
                field(f"Item {index} · source", item.get("source_current_path"))
                field("Proposed location", item.get("destination_path"))
                field("Last check", (item.get("latest_preflight") or {}).get("overall_state"))
        else:
            field("Recorded state", state(row.get("quarantine_state")))
            if row.get("failure_reason"):
                field("Failure", row["failure_reason"])
            field("Original location", row.get("source_path"))
            field("Quarantine location", row.get("destination_path"))
            field("Requested", display_timestamp(row.get("requested_at")))
            field("Recorded by", row.get("actor"))
            field("Execution ID", row.get(kind))
            field("Last reconciliation", detail.get("last_reconciliation_state"))
            for event in detail.get("location_history", []):
                field(state(event.get("action")), event.get("to_path"))
    return "".join(parts)


class Inspector(QTabWidget):
    def __init__(self, backups: bool):
        super().__init__()
        self.setAccessibleName("Record inspection")
        self.setUsesScrollButtons(False)
        self.tabBar().setAccessibleName("Record views")
        self.overview = self._pane("Summary")
        self.raw = self._pane("Evidence")
        if backups:
            self.health = self._pane("Health")

    def _pane(self, title: str) -> QTextEdit:
        pane = QTextEdit()
        pane.setReadOnly(True)
        pane.setTabChangesFocus(True)
        pane.setAccessibleName(title + " · read only")
        pane.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        pane.setFocusPolicy(Qt.StrongFocus)
        pane.document().setDocumentMargin(15)
        self.addTab(pane, title)
        return pane

    def clear_selection(self, message: str):
        self.overview.setPlainText(message)
        self.raw.clear()
        self.setTabEnabled(1, False)

    def show_record(self, kind, row, detail=None, note=""):
        self.overview.setHtml(summary(kind, row, detail or {}, note))
        evidence = {"record": row}
        if detail is not None:
            evidence["detail"] = detail
        if note:
            evidence["detail_status"] = note
        self.raw.setPlainText(json.dumps(evidence, indent=2, ensure_ascii=False, default=str))
        self.setTabEnabled(1, True)

    def show_health(self, report):
        data = {key: {k: v for k, v in report[key].items() if k != "backups"}
                for key in ("operational", "independent")}
        data["health"] = report.get("health") or {"summary": "Not assessed"}
        health = data["health"]
        lines = ["Catalogue health · " + state(health.get("summary")),
                 "Disaster recovery · " + state((health.get("disaster_recovery") or {}).get("summary") or "not_assessed")]
        if data["independent"].get("unavailable"):
            lines.append("Independent backups unavailable. Recovery cannot be inferred from local copies.")
        for key in ("failures", "warnings"):
            lines.extend(health.get(key, []))
        lines.extend(["", "Report evidence", json.dumps(data, indent=2, ensure_ascii=False, default=str)])
        self.health.setPlainText("\n".join(lines))
