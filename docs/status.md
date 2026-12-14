# Current implementation status

The 2026-12-14 checks cover the application at [25320f0](https://github.com/skycharon2/alma-duplication-tool/commit/25320f080f332806b2ff38ef0f9754dfe7a0e4c6)
with the reorganised documentation and acceptance catalog.
The previous review covered `c207b10` on 2026-11-05.

See the [user guide](user-guide.md) for the browser workflow and
[roadmap](roadmap.md) for open work. Scientific decisions are recorded in
the [decision register](reference/assessment/duplication_rule_inputs.md#7-scientific-decision-register).

## Supported workflow

| Capability | Archive | Queue |
| --- | --- | --- |
| Source access | Configured live TAP or offline replay; optional post-TAP live AQ or captured source-bound array evidence | Local startup acquisition with [browser retry](reference/queue/queue_managed_ui.md) after failure, explicit CSV or managed snapshot. Check the source date separately from the latest download |
| Retrieval | Browser defaults to bounded AUTO scope; explicit-radius requests remain supported; incomplete retrieval stays visible | All supplied rows enter AUTO retrieval before optional filters; unsupported or unresolved evidence is not silently discarded |
| Single-point position and angular comparison | Candidate beam or [identified Mosaic footprint](development/single-point-mosaic/step03_position.md). Array evidence is bound to the exact source | Versioned row/array interpretation, supported blank-Mosaic offsets and complete 7-m/12-m beam alternatives |
| Fixed-target Mosaic | Browser OT pointing upload; per-Archive-context `s_region` position and shared non-position criteria | Same proposed pointings evaluated separately against Single Field, Custom Pointing and Rectangular Mosaic candidates from a pinned CSV snapshot |
| Single Pointing to Queue mosaics | Existing fixed-target Single Pointing assessment remains separate from Mosaic | Additional Custom/Rectangle candidate assessments, with independent arrays and model status |
| CONTINUUM | Proposed setup qualification, candidate position, angular resolution, representative frequency and aggregate RMS | Same branch structure with Queue-specific usable-bandwidth and sensitivity mappings |
| LINE | Coherent proposed-window/candidate-SPW FDM, coverage, resolution and RMS checks, plus common conditions | Same-row/SPW pairing with scoped mode evidence, unit preparation and comparable RMS |
| Evidence and results | Independent source states, method versions, missing reasons and exact associations | Independent source states and snapshot identity; no cross-source or cross-SPW borrowing |

Exact scientific scope belongs to [Archive array evidence](reference/archive/archive_array_evidence.md),
[Queue common](reference/queue/queue_common.md), [Queue continuum](reference/queue/queue_continuum.md),
[Queue LINE](reference/queue/queue_line_pairing.md), [rules](reference/assessment/rules.md) and
[shared LINE precision](reference/assessment/line_precision.md). Older provisional paths remain distinct.

## Archive Mosaic backend

The [default region method](mosaic_s_region_position.md) evaluates each
candidate’s footprint independently. [Discovery](reference/mosaic/mosaic_candidate_discovery.md)
keeps the query and candidate identity. Auxiliary products are only needed
for [separate reconstruction studies](research/mosaic/README.md).

## Browser and report capabilities

- The [proposed form](reference/assessment/ui_proposed_form.md) validates input and calls the
  [shared assessment entry](reference/assessment/assessment_entry.md) with explicit source/method
  options. LINE and CONTINUUM can both be selected. Shared
  [REST/SKY preparation](proposed_frequency.md) supports explicit redshift;
  [continuum setup confirmation](continuum_setup_declaration.md) is a separate
  evidence route with conflict handling.
- [Live AQ](reference/archive/live_aq_assessment.md) is implemented when explicitly configured.
  It runs after TAP over retained linked Members, independently of display
  limits. Failed/incomplete acquisition retains TAP candidates with unresolved
  array evidence; the live-AQ path does not fall back to TAP antenna names.
- [Reports](reference/assessment/ui_report_browser.md) lead with matching comparisons grouped by
  Member, preserving target, execution, SPW and beam identities. Technical
  records are optional. Original report, request and inspection exports remain
  available. New non-solar single-pointing browser assessments use [report v6](reference/assessment/matching_report.md);
  the shared entry/CLI default remains full v4, and Solar exemptions retain v4.
  Inspection v3 reads v4/v5/v6; historical inspection versions remain explicit.
- The [single-pointing explorer](reference/assessment/ui_report_browser.md#single-pointing-report-explorer)
  links spatial and frequency panels to the same saved comparison. It draws
  recorded position/beam evidence and LINE intervals or CONTINUUM frequency
  markers. Unified Queue geometry matches are displayed with their saved,
  model-conditional coverage evidence. It does not query sources or recompute
  scientific decisions.
- [Multi-source](user-guide.md) supports preview, validation, separate target
  and purpose results, retries of failed assessments and indexed batch PDFs.
  Single Pointing and Mosaic reports also support PDF export.
- [Browser database storage](reference/assessment/browser_report_storage.md) retains completed
  assessments across restarts for the same browser profile. The **Existing reports** page
  supports search, filtering, renaming, settings reuse when available, Trash
  and storage usage. The seven-day lifetime starts at creation. Trash permits
  up to 24 hours within that lifetime.
- Temporary storage remains the local default. Active assessments and progress
  remain process-local in both local storage modes. [OIDC access](reference/assessment/authentication_workspaces.md)
  has separate route restrictions.

## Known limits and scientific interpretation

The form executes supported fixed-target Single Pointing and Mosaic
assessments, including independently configured Archive and Queue sources for
Mosaic. Archive uses per-context region evidence; Queue uses model-bound Custom,
Rectangle and Single Field coverage. Model acceptance is project-scoped, not an
independent verification of array ownership or a search-wide duplicate verdict.
Queue [Galactic grids](reference/queue/queue_galactic_coordinates.md) use a project model.
Independent OT parity and spectral scan expansion remain open. Live
dual-source failure testing on the target deployment is still needed. Moving
targets are unsupported. Solar observations are exempt.

[TP data](evidence/tp_duplication_exclusion_2026-11-13.md) are retained for
provenance and excluded from duplication assessment, including confirmed
TP-only records. Genuine 7 m and 12 m branches remain independent. Ambiguous
evidence does not establish a TP-only classification.

Continuum and LINE branches are reported independently. A matching SPW or pair
is not a whole-Member verdict. Missing evidence, failed sources, unsupported
scope and completed-empty retrieval are not “no duplication”. AUTO is bounded;
no search-wide absence claim is made. Display and plot limits do not reduce
retained-context evaluation.

## Verification register

Local checks on 2026-12-14 used macOS arm64, Python 3.12.15 and Node.js 24.22.3
with the local automatic Queue configuration tested in isolation.
The [acceptance catalog](../examples/acceptance/catalog.json)
contains 15 engineering cases. All remain `AWAITING_INDEPENDENT_REVIEW`.

| Check | Result | Scope |
| --- | --- | --- |
| Default Python suite | 3,808 passed, 44 skipped | 3 external snapshot, 9 live and 32 PostgreSQL tests skipped |
| Queue acceptance with pinned CSV | 4 passed | Repeats one offline test and exercises the three snapshot checks, including mode evidence |
| JavaScript | 119 passed | Node interaction tests |
| Offline acceptance CLI | 15 of 15 passed | 9 synthetic numerical, 1 real capture engineering, 1 hybrid diagnostic and 4 source failure engineering cases |

The [user guide](user-guide.md) CSV example parsed as two valid targets.
With source acquisition disabled, the Flask test client received HTTP 200
from the health endpoint and all three proposal forms. An empty temporary
Queue store returned `NO_ACTIVE_SNAPSHOT` and a `CRITICAL` health status.

The Queue snapshot contains 3,200 rows dated 2026-03-03, SHA-256
`8657108b59295c62d3f1f6635bf3571404f5d43bc5800c4a2e7ea3ba51a111b5`.
The historical [mode census](evidence/queue_mode_census_2026-09-22.md)
describes the same bytes. Counts from different runs overlap.

### Reproduce from the repository root

Use an isolated environment. The default tests do not need ALMA credentials.
Use a fresh output directory for each catalog run.

```bash
python -m pip install -e '.[test,ui,persistence,auth]'
python -m pytest -q -rs
node --test tests/ui/*.test.cjs
python -m alma_duplicate.cli.acceptance --catalog examples/acceptance/catalog.json \
  --output-dir "reports/acceptance-$(date +%Y%m%d-%H%M%S)"
```

For the additional Queue checks, set `ALMA_QUEUE_CSV_SNAPSHOT` to the
absolute path of the pinned CSV and run `python -m pytest -q tests/acceptance`.
The full operational file is external. Preserve the existing expected hashes.

### Checks on earlier revisions

- At [0b03dc7](https://github.com/skycharon2/alma-duplication-tool/commit/0b03dc7a7423a1ddcb21c8fc79a2c9810093870a), the default Python suite passed 3,801 tests and skipped 44
  before the browser retry tests were added.
- On revision `6f26e8e`, three live TAP smoke tests passed
  and a direct AQ client query for `uid://A001/X5a3/X18c` returned four hits.
  These were limited transport and parsing checks. For a fresh TAP check run
  `python -m pytest -q --run-live tests/live/test_archive_tap_smoke.py`.
- [PostgreSQL and Dex](validation/persistence_integration_gate.md),
  [Mosaic display](evidence/mosaic_comparison_coverage_2026-11-13.md),
  [batch parity](evidence/batch_catalog_acceptance_2026-11-16.md) and
  [Archive region replay](../tests/fixtures/archive/s_region_acceptance_2026_10_26/README.md)
  have separate baselines. This run did not repeat institutional login,
  hosted browser trials, production recovery or live dual-source acceptance.

Earlier verification records retain their original scope.

| Verification | Recorded baseline / scope | Evidence |
| --- | --- | --- |
| Archive Mosaic regression | PR #178 development validation: 2683 passed, 12 skipped; final affected tests and Pyflakes checks passed | [Region contract](mosaic_s_region_position.md), [capture fixtures](../tests/fixtures/archive/s_region_acceptance_2026_10_26/README.md) |
| Archive Mosaic live and replay | 2026-10-26: 214 discovered candidates; selected four continuum and two line candidates, including an earlier no-auxiliary case; exact per-context replay parity | [Captured acceptance](../tests/fixtures/archive/s_region_acceptance_2026_10_26/README.md); engineering inputs, not independent proposal labels |
| Earlier recorded full regression | 2026-10-12 retrieval-first work: `a920761` plus the documented local changes; 1932 passed, 12 skipped | [Measurement and limits](evidence/tap_retrieval_first_2026-10-12.md) |
| Four browser workflows | Merged PR #134: live Archive and snapshot Queue, each CONTINUUM and LINE; self-retrieval, original downloads, AUTO provenance and timing | [Browser regression](evidence/browser_regression_pr134_2026-10-12.md) |
| Single-pointing visualization | PR #138 implementation: 271 UI tests; saved Archive LINE/CONTINUUM and synthetic Queue browser checks; no new source acquisition | [Explorer verification](reference/assessment/ui_report_browser.md#single-pointing-report-explorer) |
| Deterministic scientific engineering acceptance | Pinned 15-case catalog and references; source/SPW isolation and incomplete-source cases | [Acceptance contract](validation/acceptance_cases.md), [UI/CLI parity](reference/assessment/ui_offline_assessment.md#offline-uicli-parity-gate) |

The [2026-10-13 browser-to-explorer acceptance](evidence/browser_explorer_acceptance_2026-10-13.md)
ran on merged PR #139 (`f3e15f5`): four newly entered Archive/Queue
CONTINUUM/LINE cases, plot-to-report operand checks and 271 UI tests passed.
The evidence records the fixed Queue snapshot, timings, lifecycle coverage and
one non-blocking Queue SPW-label clarification. It is engineering verification,
not independent supervisor scientific acceptance.

## Queue experimental boundary

The [processor experiment](experiments/queue_processor_consensus.md) is conditional
and does not establish native configuration enumeration or general formal mode
coverage. The separate [accepted adapter scope](reference/queue/queue_mode_adapter.md) supplies
bounded formal evidence. Historical experiment outputs and provisional methods
retain their original meaning.

## History and maintenance

[Previous status and delivery notes](history/delivery_notes.md) preserve the
prior PR-by-PR narrative and measurements. Dated evidence, historical report
versions and acceptance-reference hashes remain unchanged.

Each verification record identifies the revision, input data and scope of
the checks. Earlier measurements are retained with their original baseline.
