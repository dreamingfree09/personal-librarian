"""Synthetic read projections for the schema-10 disposable desktop fixture."""
from __future__ import annotations

from unittest.mock import Mock

WHEN = "2026-04-22T11:15:00+00:00"
SOURCE = "Demo / Coast / Κυκλάδες / Blue horizon.png"
DEST = "Demo / Holding / Coastal walk / Blue horizon.png"


def populate(service):
    # Nothing in these lists is inserted into the database or resolved on disk.
    decisions = [
        dict(event_id=f"decision-{i}", sequence=i, owner=actor, action=action, reason=reason,
             canonical_scope=scope, occurred_at=WHEN, recorded_at=WHEN,
             context_type="exact" if i % 2 else "similar", context_id=i,
             physical_instance_id=100 + i, content_identity_id=None,
             related_event_id="decision-3" if i == 5 else None, secondary_related_event_id=None)
        for i, (actor, action, scope, reason) in enumerate((
            ("Alex", "abstain", "archival", "Wait for the original."),
            ("Mira", "reject", "display_export", "The crop cuts off the horizon."),
            ("Alex", "nominate", "archival", "Full resolution scan."),
            ("Νίκη", "supersede", "display_export", "Updated preview."),
            ("Alex", "approve", "archival", "The full frame preserves the original colours."),
        ), 1)
    ][::-1]
    plans = [
        dict(plan_id=f"coastal-plan-{i}", policy="preserve-originals", status=status,
             context_type="exact", context_id=i, canonical_scope="archival", action_type="quarantine",
             destination_root="Demo / Holding / Coastal walk", created_at=WHEN,
             item_count=1, total_bytes=5242880)
        for i, status in enumerate(("preflight_passed", "draft", "preflight_failed", "invalidated", "stale"), 1)
    ]
    executions = [
        dict(execution_id=f"move-{i}", plan_id=f"archive-{i}", item_id=f"photo-{i}",
             status=status, quarantine_state=location, requested_at=WHEN, actor="Alex",
             source_path=SOURCE, destination_path=DEST, size_bytes=5242880, sha256="ab" * 32,
             failure_reason="Destination could not be confirmed." if i in (1, 3) else None)
        for i, (status, location) in enumerate((
            ("recovery_required", "recovery_required"), ("restored", "restored"),
            ("failed", "pending"), ("succeeded", "quarantined"), ("verifying", "pending"),
            ("moving", "pending"), ("requested", "pending"), ("validating", "pending"),
        ), 1)
    ]
    operational = dict(backup_id="coast-2026-04", backup_class="operational-local", created_at=WHEN,
                       backup_database_size_bytes=15728640, status="accepted", backup_sha256="cd" * 32,
                       verification_status="accepted-at-creation", backup_reason="Before import",
                       device_independence="not-required", manifest_path="Demo / Backups / coast.manifest.json")
    service.decisions = Mock(return_value=decisions)
    service.plans = Mock(return_value=dict(plans=plans, limit=50, offset=0))
    service.plan = Mock(side_effect=lambda key: dict(
        next(r for r in plans if r["plan_id"] == key),
        items=[dict(source_current_path=SOURCE, destination_path=DEST)], events=[]))
    service.quarantine = Mock(return_value=dict(executions=executions, limit=100, offset=0))
    service.quarantine_detail = Mock(side_effect=lambda key: dict(
        next(r for r in executions if r["execution_id"] == key), events=[], location_history=[]))
    service.backups = Mock(return_value=dict(
        operational=dict(count=1, backups=[operational]),
        independent=dict(count=0, backups=[], unavailable=True, error="Independent drive unavailable"),
        health=dict(summary="WARN", disaster_recovery=dict(summary="NOT_ASSESSED"))))
