# D2B — Quiet Archive Exact / Similar review and optional Light Table

**Draft implementation for independent Aether technical and visual review. No merge or release.**
Related to [issue #25](https://github.com/dreamingfree09/personal-librarian/issues/25) and its [owner kickoff](https://github.com/dreamingfree09/personal-librarian/issues/25#issuecomment-6904673975).

Base: `366e3fd126192b7be67ecde21dd8cea8fe6b7d99`, tree `4a8eef5c7beff434e1e4431b96301c230ed1b0b9`.
Direction: the accepted [D1 Quiet Archive concepts](../d1/README.md), with Light Table confined to optional two-image comparison. Existing D1 artwork and D2A sources/evidence are preserved.

## Owner workflow

1. Select a bounded Exact or Similar group. No file is automatically selected for an owner decision.
2. Select a file in the returned-members table, or click a thumbnail. The inspection pane shows that physical instance's preview and metadata. File details disclose its full path, SHA-256 and stable IDs. The thumbnail strip remains limited to 12 returned files; every returned table member can be inspected and enlarged, including with Enter while the table has focus.
3. **Exact only:** scroll to the explicit owner-choice card. Supply the actor and optional reason, choose the independent Archival or Display/export scope, then nominate. Approval, rejection, supersession and abstention remain separate existing operations with default-Cancel confirmations. Selection is not nomination. Nothing moves or gets deleted. The history link opens the existing Decisions section.
4. **Similar only:** confidence, pHash/dHash ranges, algorithm/run provenance and large/ambiguous warnings remain visible. The member table, preview metadata and enlarged viewer omit Exact approval fields. No owner-choice widget is offered.
5. Optionally open **Light Table**. Its two independent choosers and Previous/Next controls navigate all physical members returned by the current detail response. The first two returned files are the initial display positions, not recommendations; they may even represent copies of the same content identity. A displayed pair is not proof of a relationship, ranking or keeper. The caption distinguishes returned files, represented identities and the service's reported identity total. No extra membership is fetched.
6. **Return to Quiet Archive** restores the group/detail splitter sizes. Light Table is not the default, is reset on group refresh, and adds no preference schema. Image fit/zoom/100%/pan continue to use the existing enlarged viewer.

At constrained sizes the detail area scrolls vertically, and the technical member table has horizontal scrolling. Actor/action rows wrap. Tab traversal and scrollbars reach the complete owner controls without activating them. The group/detail divider remains adjustable. Light Table temporarily hides the group list to give the two images space; saved splitter preferences retain the standard-view sizes, even if the window closes in comparison mode.

## Source mapping and preserved contracts

- `main_window.py`: changes are confined to ReviewPage presentation/request handling, a per-image request wrapper, and small MainWindow history, responsive-page and splitter-preference wiring. Eight canonical section indexes are unchanged.
- `review_widgets.py`: pure presentation panes and Similar-specific metadata. It does not open files, decode images, query SQL, persist decisions or create worker threads.
- Existing `PreviewBinding` still supplies context type/ID, physical-instance ID, path and generation. Per-slot request serials additionally reject A→B→A delayed results, cross-slot substitution and obsolete enlarged dialogs. Page/detail/health results are generation-bound and delivered through bound receivers; errors remain explicit and health errors disable decision presentation.
- The same ThumbnailService/ThumbnailTask pipeline retains existing path safety, decoder limits and cache identity. The strip requests at most 12 thumbnails. Only explicitly selected pane members request bounded 1600×1200 previews; opening comparison requests two, rather than preloading a large group. Failed or empty images clear the pane and never reuse a different member's image.
- WorkerSignals, Worker and AsyncPage are AST-identical to the base. The existing decision method, success handler, scopes, clipboard operations, binding validator and preview diagnostics are AST-identical. Original SQL, services, safety code, dependency pins, preferences schema, viewer, thumbnail implementation and D2A presentation modules are unchanged.
- `test_desktop_review.py` adds 26 real-Qt regressions. `review_fixtures.py` creates disposable synthetic schema-10 data/images; one test constructs a separate schema-9 fixture without migrating it. No owner content or production catalogue is used.

## Actual Qt evidence — synthetic and offscreen only

**Every image is an actual offscreen Qt prototype rendering over disposable synthetic data. None is a native interactive screenshot, installed build, packaged acceptance, owner-media preview or AI-generated design concept.** The permanent image banner identifies this limitation. Fixture paths shown in screenshots are relative synthetic paths, not private workstation paths.

The initial asynchronous baseline capture had an empty detail view. Its original logs/captures and the subsequent assertion failure are retained privately. The published **before** layouts therefore use an explicitly recorded synchronous synthetic service projection into the original, unchanged ReviewPage. This demonstrates original widget presentation, **not baseline async acceptance**. All published **after** captures use the normal asynchronous D2B workflow. Both paths verify the disposable catalogue's byte hash is unchanged. No baseline defect cause is claimed from that observation alone.

### Exact — inspection

![Actual Qt, synthetic offscreen Exact inspection at 1280](captures/after-exact-standard-1280.png)

### Exact — explicit owner actions after scrolling

![Actual Qt, synthetic offscreen Exact actions at 1040](captures/after-exact-owner-actions-1040.png)

### Similar — distinct-content evidence

![Actual Qt, synthetic offscreen Similar review at 1280](captures/after-similar-standard-1280.png)

### Optional Light Table — read-only two-up

![Actual Qt, synthetic offscreen optional comparison at 1040](captures/after-similar-light-table-1040.png)

| Layout | 1040 × 840 | 1280 × 840 | 1920 × 1080 |
|---|---|---|---|
| Before Exact, direct synthetic detail | [Image](captures/before-exact-standard-1040.png) | [Image](captures/before-exact-standard-1280.png) | [Image](captures/before-exact-standard-1920.png) |
| Before Similar, direct synthetic detail | [Image](captures/before-similar-standard-1040.png) | [Image](captures/before-similar-standard-1280.png) | [Image](captures/before-similar-standard-1920.png) |
| After Exact inspection | [Image](captures/after-exact-standard-1040.png) | [Image](captures/after-exact-standard-1280.png) | [Image](captures/after-exact-standard-1920.png) |
| After Exact owner actions | [Image](captures/after-exact-owner-actions-1040.png) | [Image](captures/after-exact-owner-actions-1280.png) | [Image](captures/after-exact-owner-actions-1920.png) |
| After Similar | [Image](captures/after-similar-standard-1040.png) | [Image](captures/after-similar-standard-1280.png) | [Image](captures/after-similar-standard-1920.png) |
| After optional Light Table | [Image](captures/after-similar-light-table-1040.png) | [Image](captures/after-similar-light-table-1280.png) | [Image](captures/after-similar-light-table-1920.png) |

[Capture provenance and SHA-256 inventory](capture-manifest.json). The window dimensions above exclude a separate 42px evidence-label strip. Captured working-tree source hashes bind the renders to the implementation; HEAD identifies the preceding commit while the captured working-tree file hashes bind the pending implementation/correction.

## Validation and evidence boundaries

- Focused D2B + existing usability + D2A suite: **60 tests, OK, child/PowerShell exit 0**. Includes the actual MainWindow at all three sizes, complete owner-control rectangles, row/arrow/Tab/Enter access, Light Table image visibility, zero catalogue mutation, repeated/group-size 1/2/3/57 cases, long duplicate basenames, loading/error/empty states, stale/invalid/out-of-order results and a real delayed worker closed before delivery.
- Final native full suite: **415 tests, 409 passes, two errors, four skips; child PID 60680 exit 1, observer PID 52556 / PowerShell exit 1; no timeout**. Both errors are the retained WinError 1314 synthetic symlink-creation failures in `test_linked_cache_is_not_read` and `test_preference_file_links_neither_read_nor_write_external_content`. Skips are the existing symlink/long-path host limitations. No test or privilege was weakened. Local runtime: Python 3.13.1, PySide6/Shiboken 6.11.2, Pillow 12.3.0; it is not the hosted qualified dependency combination.
- Earlier native runs (412 and 414 tests, same two errors/four skips), initial test-helper argument failures and baseline capture failure remain retained. The final native run followed the added hide/restore regression and its correction; it was not a rerun to manufacture green evidence.
- Compilation and CRLF-aware whitespace checks passed. Targeted credential/private-path scans and visual review precede publication. All 20 pre-existing worktrees/HEADs/statuses and 1,005 historical evidence files were verified unchanged.
- Hosted standard Windows CI and both Python 3.13.16/3.13.17 lifecycle jobs are separate exact-revision acceptance gates. Their run/job identities, raw subprocess summaries, dependency inventories, checkout/test-merge trees and observer exits are reported in the draft PR handover. Qualified pins remain PySide6/Shiboken 6.11.2 and Pillow 13.0.0; the workflows and dependency file are unchanged.

The initial candidate incorrectly invalidated completed pane bindings on hide/show, leaving Enlarge enabled but inactive after restoration. A dedicated real-widget test reproduced the failure. The correction retains pane bindings during hide/show, suppresses delayed modal dialogs on hide, and invalidates all pane requests on page/window close. The failing test and superseded candidate are preserved; 60 focused tests and the final 415-test native process cover the correction.

## Limitations retained for independent review

- Native 125%/150% scaling and screen-reader use are unverified. Programmatic accessibility names and real-widget keyboard tests are not a screen-reader acceptance claim.
- At 1040/1280, some standard-view metadata and owner actions require vertical scrolling; wide technical tables also scroll horizontally. The optional comparison keeps its images together, with detailed metadata and enlargement controls below when space is constrained.
- The service's returned member list remains authoritative. D2B adds no member fetch, pairwise inference, threshold change or background decoding campaign.
- No worker-lifetime architecture, backend, SQL, schema, security boundary, external dependency, physical operation, catalogue production state or media source was changed.
- C2 interactive packaged acceptance (#20) remains blocked. Issue #9, draft/unmerged diagnostic PR #10, Qt 6.12 shutdown, native accessibility/scaling and historical G3/G4 limitations remain unresolved.
- No package build, installation, merge, release or D2C work. Aether's independent exact-revision technical and visual review is required.
