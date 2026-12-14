# Runtime architecture

The shared assessment entry accepts Archive replay or live TAP queries,
optional post-TAP AQ queries and a Queue CSV. For a fixed ICRS Mosaic, the
browser sends the same proposed pointing list to each selected source.
Single Pointing reports also include supported Queue Custom and Rectangle
candidates. Each source and geometry retains its own scientific results.

[Implementation status](status.md) records the revision and verification scope.
The [deployment guide](deployment-guide.md) describes storage and authentication.
The [object index](reference/assessment/data_model.md) and [documentation guide](README.md) link the
data definitions and individual contracts.

| Stage | Current implementation and boundary |
| --- | --- |
| Input | Request validation returns typed proposed evidence and separate search controls; valid partial science input is allowed. |
| Plan | Search planning defines source operations, query binding and intended predicates. A plan does not establish execution. |
| Source access | Archive querying retains query/run metadata and completeness; Queue ingestion retains file provenance and strict parse status. |
| Association | Reconstruction and comparison construction retain row/component or real Queue associations, including alternatives. Member grouping does not authorize mixing them. |
| Search execution | Candidate search orchestrates source calls, binding, local selectors and independent execution reports; failed or incomplete sources remain visible. |
| Presentation | Grouping organizes candidate rows for display while retaining their contexts and filter records. |
| Criteria | Archive continuum/LINE and the supported Queue common/continuum/LINE methods feed source-bound per-context branch aggregation. Queue LINE keeps same-row/same-SPW evidence; no branch aggregation crosses candidate contexts or sources. |
| Report and inspection | Shared entry/CLI default to full v4; non-solar Single Pointing browser runs use matching-detail v6. Inspection v3 consumes v4/v5/v6 without recomputing criteria. |

The [evaluation entry point](../src/alma_duplicate/rules/evaluation.py) takes the
original plan request and selects branches by intents. For CONTINUUM it evaluates
CONT-SETUP once and four candidate conditions for every retained context, including
candidates hidden by the display limit. It keeps the search
result and candidate objects intact. The [rule contract](reference/assessment/rules.md) specifies
computation, outcome, applicability, approval and multi-side diagnostics.
A successful search, a display group and an approved criterion remain different
objects with different completeness requirements. Continuum and LINE context aggregation are implemented for the supported Archive and Queue paths; search-wide and cross-source conclusions are not.
Valid SUN requests exit through a typed request-level exemption before search;
no source clients or replay loaders are invoked.

## Archive Mosaic branch

`assessment.assess_observation()` accepts a `MosaicAssessmentInput` alongside a
fixed Mosaic request. It dispatches to `mosaic_backend.run_mosaic_backend()` with
the default `S_REGION` coverage model:

1. Import proposal OT pointings and confirm their frame and completeness.
2. Discover Archive Member/target candidates across geometries.
3. Retrieve normal Archive metadata, validate identity and build comparison contexts.
4. Evaluate each context's own region through `rules.position_region`; combine
   that result with the shared angular, continuum and LINE conditions.

This branch returns `archive_mosaic_backend_2`, separate from the single-point
v4/v6 presentation formats above. It does not call package preparation or require
execution completeness. The browser supports this path through fixed-target OT
upload and source-specific report assembly. The [region contract](mosaic_s_region_position.md)
owns the numerical policy.

The acceptance CLI captures selected discovered Members and replays exact metadata
queries through the production parser and shared entry. Replay requires saved
discovery and explicit REPLAY source mode. The old `RECONSTRUCTED` branch remains
an explicit research path. Queue Mosaic is instead evaluated from a pinned
CSV snapshot using separate Custom, Rectangle and Single Field scientific adapters;
it does not use Archive `s_region` or reuse Archive reconstruction. See
[unified browser assessment](reference/assessment/unified_browser_assessment.md).

## Dependencies and focused follow-up

Python and the declared dependencies remain in [pyproject.toml](../pyproject.toml).
PyVO supplies TAP access; source adapters and typed domain objects preserve the
project's stronger provenance and evidence contracts. Notebook/plotting tooling
supports exploration. The present dependency lists do not establish a tested
minimum/maximum compatibility matrix; changing bounds needs separate validation.
The browser presentation layer uses Flask and Jinja; it consumes backend
contracts without reimplementing scientific rules.

ANGULAR and CONT-SETUP share exact canonical-scalar arithmetic. POS-SINGLE
uses spherical floating-point geometry: Archive has an inclusive <= boundary;
the supported Queue workflow uses the versioned row-beam method documented in
[Queue common](reference/queue/queue_common.md), while legacy Queue method versions retain their
historical meaning.
The shared LINE preparation preserves exact decision operands, with floating-point
values reserved for display; see the [precision contract](reference/assessment/line_precision.md).
Inspection v3 preserves pair references and report-local locations; see the
[inspection contract](reference/assessment/report_inspection.md). These fixes and the bounded extractions below are implemented.

### Dependency responsibilities and delivered extractions

| Layer | Allowed responsibility/dependency direction |
| --- | --- |
| CLI and browser UI | Call application orchestration; own arguments/forms, file handling and presentation, not scientific formulas. |
| Application orchestration | Validate, handle Solar exemption, configure sources, search, evaluate and serialize. The shared `assessment.assess_observation()` entry owns this coordination, including configuration preflight before source access; see [application contract](reference/assessment/assessment_entry.md). |
| Source and association adapters | Parse source-specific evidence into domain objects and preserve provenance; do not depend on UI rendering or branch verdicts. |
| Scientific rules and aggregation | Consume coherent request/context/pair evidence and numerical helpers; retain source-specific mappings and combine whole criteria/pairs. |
| Reports and inspection | Consume evaluation output; do not call source clients or recompute scientific conditions. |
| Pure helpers | Geometry and numeric transformations may depend on math, Astropy and required value types; they must not import strategy dispatch, source clients or rules. |

These are maintenance boundaries, not a claim that every current import already
follows the target direction. The LINE helper, pure geometry and spatial evidence extractions are complete;
their preserved boundaries are explicit:

- Archive/Queue LINE now share `rules.numeric.rational_to_display()` and
  `explicit_unit_quantity()`, plus `rules.aggregation.criterion_truth()`.
  These were identical implementations before extraction; display overflow,
  underflow, square-root handling, unit scales and formal eligibility gates are
  preserved. Source-specific result construction, evidence and RMS formulas
  remain separate. Scientific method and report versions are unchanged.
- `geometry` owns `angular_separation_deg()` and `primary_beam_fwhm_deg()`.
  Its runtime imports are standard-library only; the coordinate annotation is
  type-checking-only. It interprets neither source evidence nor frame/beam scope.
  Formula bodies and operation order are unchanged. `spatial._separation` and
  `primary_beam.primary_beam_fwhm_deg` remain compatibility exports of the same
  functions. Legacy `at_boundary()` and `covers()` stay in `primary_beam`;
  formal inclusive position comparisons remain in the source rules.
- `spatial_evidence` now owns `adapt_spatial()` and its four parsing helpers.
  It depends on source/domain contracts, array classification and geometry, not
  strategy dispatch, search planning or scientific rules. `spatial` retains
  `evaluate_spatial()` and compatibility exports for the moved functions.
  `queue_position`, `candidate_search` and the Archive position rule import the
  adapter directly from its owner. Thus Queue strategy no longer imports
  `spatial` back. Independent-process tests cover this dependency boundary and
  import order. This closes the targeted spatial adaptation/dispatch cycle,
  not an audit or elimination of every possible repository import cycle.
- `queue_mode_reference` owns the supported configuration catalog, matching,
  representation tolerances and typed conditional TP counterpart mapping. Both
  the formal `queue_mode_adapter` and the experimental `queue_processor_mode`
  consume this layer; the formal adapter never reads an experiment report.
  The experiment retains compatibility exports and its provisional report
  contract. The older census retains its distinct BLC catalog. Mapping remains
  conditional, enumeration incomplete, and N16 scope unchanged.
- `assessment.assess_observation()` owns validation, Solar handling, method
  selection, search/evaluation and report assembly. CLI retains JSON/file
  handling, lazy provider construction, overwrite guards and exit codes.
  [Application contract](reference/assessment/assessment_entry.md) documents the callable boundary;
  browser form/rendering integration now consumes that boundary through the
  configured replay/live source adapter.

The [delivery history](history/delivery_notes.md#bounded-maintenance-increments)
retains their original verification. The [roadmap](roadmap.md#change-and-verification-gates)
owns current change and acceptance gates. Compatibility exports, explicit legacy/provisional paths,
experiment CLIs, pinned captures and exploratory notebooks are not deletion
candidates merely because they are outside the default formal path. Preserve
scientific versions when code only moves, and fix discovered behavior defects
in separate changes. No general rule engine or directory redesign is required.

Project plans and historical measurement records describe their dated baseline.
Current implementation status belongs to executable contracts and tests; a plan's
older statement about missing request/search functionality does not override them.

## Read-only browser reports

Preloaded reports use `ui/reports.py`. Generated reports are read from their
configured store. Report views and downloads consume saved results without
rerunning the scientific evaluation. Renaming, trash and restoration change
library metadata. Reusing saved settings creates a new assessment.

## Browser storage and execution

| Boundary | Implementation and lifetime |
| --- | --- |
| Application factory | [ui/app.py](../src/alma_duplicate/ui/app.py) selects source, authentication and storage configuration. Default local startup checks Queue unless explicitly disabled or a file or managed root is supplied. |
| Queue retry | [ui/queue_retry.py](../src/alma_duplicate/ui/queue_retry.py) handles session-protected `POST /queue/retry` requests in local automatic mode. A retry uses the startup validation and activation rules. Only the Queue status panel refreshes. Explicit CSV files and operator-managed stores have no retry route. |
| Temporary reports | A process-local index locates bounded disk artifacts. Count, age and disk budgets apply. |
| Browser database | [ui/browser_persistence.py](../src/alma_duplicate/ui/browser_persistence.py) scopes completed reports and batches to a signed browser cookie. PostgreSQL holds metadata. A private artifact directory holds report files and indexes. Restore both together. |
| Retention | [ui/report_management.py](../src/alma_duplicate/ui/report_management.py) manages library actions and expiry. The [cleanup script](../deploy/systemd/run-browser-cleanup.sh) purges expired records and reclaims unreferenced artifacts separately. |
| Workspace identity | [ui/auth.py](../src/alma_duplicate/ui/auth.py) restricts authenticated routes. Browser database storage requires local mode. |
| Batch execution | [ui/batch_routes.py](../src/alma_duplicate/ui/batch_routes.py) and [ui/batch_assessment.py](../src/alma_duplicate/ui/batch_assessment.py) coordinate preview, per-target preflight, bounded work, a pinned Queue snapshot and failed-purpose retries. |
| Export | [ui/pdf_download.py](../src/alma_duplicate/ui/pdf_download.py) renders print HTML with server-side Chrome or Chromium. [Batch PDF](../src/alma_duplicate/ui/batch_pdf.py) assembles the multi-target export. |

In-flight uploads, progress and running jobs remain process-local. Local
database mode saves a completed batch as a whole. A restart can interrupt
active work even when earlier reports remain readable. See [storage and
cleanup](reference/assessment/browser_report_storage.md) for browser ownership and retention.

## Proposed form boundary

`ui/proposed.py` maps submitted strings into the existing request wire schema.
`/proposed` calls `validate_proposed_observation()` directly and displays its
diagnostics/readiness. Validation and request download do not access sources.
The separate Run assessment action delegates to `ui/runs.py`, which constructs
explicit options and lazy Archive replay/live TAP and Queue CSV providers for
`assess_observation()`. Replay and live TAP are mutually exclusive. The live
Archive client is constructed only for a search-ready assessment that selected
ARCHIVE; validation, request download, Solar and unselected Archive paths do not
construct it, and failures do not fall back to replay. Each returned report is
serialized and saved under a run ID. Concurrent request handling lets polls
run alongside assessment. See the [browser assessment contract](reference/assessment/ui_offline_assessment.md).
Window row tokens survive editing; window IDs bind each LINE sensitivity.
Request JSON downloads revalidate the current form and contain no report verdict.


## Source configuration and post-TAP AQ

`ui/runs.py` passes lazy providers to `assess_observation()`. Live AQ requires
explicit operator configuration in addition to live TAP and is mutually exclusive
with a captured array catalog. The shared entry selects retained linked Members
after TAP; it owns acquisition timing, exact binding and failure behavior. The
browser does not build a second binding or scientific fallback path. Failed or
incomplete AQ acquisition retains TAP candidates with unresolved array evidence.
See [live AQ assessment](reference/archive/live_aq_assessment.md) and
[browser configuration](reference/assessment/ui_offline_assessment.md#explicit-live-aq-configuration).
Queue consumes the configured CSV snapshot; provenance does not imply freshness.

## Report presentation and visualization

`ui/report_pages.py` projects saved metadata and selects complete Member groups;
`ui/report_view.py` formats recorded comparisons. New non-solar Single Pointing browser runs use
[matching-detail v6](reference/assessment/matching_report.md): all retained contexts keep decisions,
while full calculation details are retained for matching contexts. This is a
serialization policy, not a retrieval or evaluation limit.

`ui/visualization.py` prepares read-only display data for the
[single-pointing explorer](reference/assessment/ui_report_browser.md#single-pointing-report-explorer).
The position panel uses exact-context centers and stored half-power radii; the
frequency panel uses recorded LINE intervals or CONTINUUM representative
frequencies. Spherical projection and zoom are display transformations. They do
not establish new geometry, recalculate beam size or change a verdict. Report,
explorer, pagination and downloads share the same report identity and lifecycle.
