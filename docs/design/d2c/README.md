# Quiet Archive · Records & Safety

These are **synthetic offscreen Qt captures**. Each image adds a 40 px evidence label above the unscaled application window. Frozen, interactive Windows acceptance is tracked separately in [#20](https://github.com/dreamingfree09/personal-librarian/issues/20).

## Review the changes

| Section | 1040 × 840 | 1280 × 840 | 1920 × 1080 | Technical view |
|---|---|---|---|---|
| Decisions | [Before](before-decisions-1040.png) · [After](after-decisions-1040.png) | [Before](before-decisions-1280.png) · [After](after-decisions-1280.png) | [Before](before-decisions-1920.png) · [After](after-decisions-1920.png) | [Evidence](after-decisions-evidence-1280.png) |
| Plans | [Before](before-plans-1040.png) · [After](after-plans-1040.png) | [Before](before-plans-1280.png) · [After](after-plans-1280.png) | [Before](before-plans-1920.png) · [After](after-plans-1920.png) | [Evidence](after-plans-evidence-1280.png) |
| Quarantine | [Before](before-quarantine-1040.png) · [After](after-quarantine-1040.png) | [Before](before-quarantine-1280.png) · [After](after-quarantine-1280.png) | [Before](before-quarantine-1920.png) · [After](after-quarantine-1920.png) | [Evidence](after-quarantine-evidence-1280.png) |
| Backups | [Before](before-backups-1040.png) · [After](after-backups-1040.png) | [Before](before-backups-1280.png) · [After](after-backups-1280.png) | [Before](before-backups-1920.png) · [After](after-backups-1920.png) | [Evidence](after-backups-evidence-1280.png) |

[Long Unicode reason](after-long-unicode-1040.png) · [Backup manifest](after-backup-manifest-1040.png) · [Health and unavailable drive](after-backup-health-1040.png) · [Empty](after-empty-1040.png) · [Loading](after-loading-1040.png) · [Error after late response](after-error-stale-ignored-1040.png)

## Using the pages

Search and filters apply only to the loaded list. The three cards summarise that list before filtering. The line above the table counts matches. The services still request up to 100 decision events, 50 plans and 100 executions. Backup listings come from the existing manifest service. A record missing from these views cannot establish absence across the catalogue.

Tab through search, filter, records and the inspector. Arrow keys navigate the table and switch tabs when the tab strip has focus. Use End for the last column, then Tab into the inspector and Ctrl+End for the final line. Drag the divider to change the space available to either side. Double-click a cell to copy the displayed value. Select text in Evidence for exact timestamps, identifiers, paths, hashes, and service details.

- Decisions retain both scopes and related events. Selection only inspects history.
- Plans describe proposals. An earlier preflight result cannot establish that anything ran.
- Quarantine presents recorded results and location history. Current file locations are not checked here.
- Backups distinguishes manifest acceptance at creation, independence and catalogue health. The Health tab includes recovery assessment even with no rows. An unavailable independent drive leaves uncertainty.

## Evidence boundaries

[Before](before.json) uses the clean D2B checkout at `7275bca9dc704c5168f50f5834b7ab551c03ff4a`. [After](after.json) uses the D2C working files on the same base. The manifests bind the actual Windows source bytes and PNG bytes by SHA-256. Git line-ending conversion can affect source byte hashes. Python 3.13.17, PySide6 6.11.2, Segoe UI, Windows offscreen plugin.

The real MainWindow uses a disposable schema-10 catalogue. The four service projections in `tests/record_fixtures.py` supply synthetic rows and detail responses. The before views retain the observed baseline, including pending detail text where present. The error sequence holds a first completion until after a newer failure. No drive was disconnected or file moved. The catalogue digest matched before and after capture. Tests additionally check schema-9 fallback, unchanged synthetic images and selection races. No live catalogue, backup, owner decision, packaged GUI, native scaling or screen-reader acceptance is implied.

Run `python tools/capture_d2c.py --name new-after` from this checkout. Add `--before <clean-base-worktree>` with a different fresh name to capture the old pages. Keep the entire generated fixture under ignored tmp. Only the labelled images and manifests are intended for review.
