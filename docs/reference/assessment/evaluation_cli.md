# Evaluation CLI and JSON report



Run from an installed development checkout:

```bash
python -m alma_duplicate.cli.evaluate \
  --request examples/proposed_observation.json \
  --queue-csv tests/fixtures/queue/queue_pipeline_v1.csv \
  --output reports/evaluation.json
```

The input JSON envelope contains exactly `request` and `search_options`.
Source selection remains in search_options.sources. Paths are resolved relative
to the current working directory; the implementation has no repository-root
assumption and imports no test helpers.

No Archive network client is created unless --live-archive is supplied.
A selected source without input is reported as NOT_PROVIDED.
--beam-decision-ref explicitly selects the existing formula strategy.
--aq-equivalent-filters enables the existing opt-in filter semantics.
Neither option approves a scientific method.
`--queue-candidate-beam` selects the separately versioned, source-documented Queue
profile; it cannot be combined with the legacy `--beam-decision-ref` strategy.
It derives row position/array conventions and candidate-frequency beams without
a sidecar. It does not select any nominal-to-usable conversion. See the
[profile contract](../queue/queue_candidate_beam.md).

## Exit codes

| Code | Meaning                                                                        |
| ---- | ------------------------------------------------------------------------------ |
| 0    | Report written; selected sources completed, or valid Solar request exempted. |
| 2    | Invalid invocation/input, execution value error or report write failure.       |
| 3    | Report written; at least one selected source is missing, failed or incomplete. |

A provisional criterion or insufficient scientific evidence is not a CLI error.
No-candidate reports do not establish absence of duplicates. Code 3 deliberately
allows a useful report from the other source. Unexpected programming errors
propagate; they are not relabelled as scientific missing evidence.

Existing outputs require --overwrite. Report publication uses a temporary file
in the destination directory and an atomic no-clobber link or replacement.
The output must not replace either input file.

## Report version 4

The JSON contains the raw and normalized request, validation issues, input-byte
SHA256, source plans, actual Archive query provenance, Queue snapshot provenance,
all row filtering records, display omissions, request-level criteria and all
retained context evaluations. Missing acquisition/run IDs remain missing.

Candidate reports have `report_kind=CANDIDATE_EVALUATION`; assessment remains
NOT_AGGREGATED and search assessment remains NOT_EVALUATED. Continuum and LINE results
are in `context_evaluations[].branches`. Rule result schema 2, evaluation version 5
and method versions are independent. Request validation is now version 6:
ERROR invalidates input; MISSING describes selected-branch/search requirements;
CAPABILITY describes relevant unavailable methods; EVIDENCE preserves raw input
limitations and unselected-branch notes without asserting a selected rule failed.
UI consumers should show EVIDENCE separately from blocking/missing-input notices.

Valid `target_kind=SUN` produces `report_kind=SOLAR_EXEMPTION` and
`assessment=NOT_APPLICABLE`, with reason SOLAR_EXEMPT and a versioned confirmation
reference. Search is NOT_EXECUTED, plan and search timestamps are null, sources
are NOT_QUERIED and context counts are zero. These zeros are not a completed empty
search. Neither position, radius nor selected sources is required for exemption;
supplied malformed fields still fail validation. Source flags are ignored without
opening files or creating clients. Input/output equality and no-clobber checks
remain active. For Solar only, combining --archive-replay with --overwrite is
rejected: replay response paths cannot be protected without opening the manifest.
Use a new output path and omit --overwrite in that combination.

Consumers of versions 3 and 4 must switch on report_kind before accessing plan/source
query fields. Historical reports are not rewritten.

Non-finite scalars use an explicit object such as {"non_finite": "nan"} rather
than invalid JSON numeric tokens or silent null substitution. Existing evidence
issues remain present. Unsupported serialization types fail explicitly.

This is a reviewable report, not a lossless Archive/Queue raw-data backup.
It does not serialize full original source tables or establish retrieval beyond
the executed scope. `generated_at` is set when `report_document()` constructs a
new report document. `write_report()` serializes the supplied document without
changing it, so repeated exports or downloads of that same-run document preserve
the timestamp; separately constructed report documents receive a new one.
Source-run timestamps and identities retain their original values.

See [the rule contract](rules.md) and [scientific follow-up](scientific_followup.md).

Spatial evidence is exported as row-local geometry, status and interpretation
references. The source record and full comparison context are not recursively
embedded in every row; source provenance is stored once per source.

For same-request Archive and Queue replay, use `--archive-replay` with the
[captured NGC6240 example](../../validation/dual_source_replay.md). It is mutually exclusive with
`--live-archive` and never falls back to a network query.

Current evaluation version 5 preserves source-bound branch evaluation.
Archive formal methods run from the selected intents. Supported Queue formal
methods are opt-in with `--queue-common`, `--queue-continuum` or `--queue-line`;
the latter two imply Queue common methods. `--queue-candidate-beam` remains a
search/profile option and does not by itself select a formal Queue continuum or
LINE method. Per-source `filter_summary` counts are derived from processed row
audits; excluded rows remain auditable and server-unreturned rows are outside
the count.

Candidate `CANDIDATE_EVALUATION` report v4 records the effective evaluator
selection in `evaluation_configuration`. `queue_common` is the effective value,
so it is true when either `queue_continuum` or `queue_line` implies the common
Queue methods. `nominal_conversion` records the evaluator-level continuum
conversion selection. The CLI defaults to `PORTAL_SCRIPT_V1` for proposed
CONTINUUM inputs with NOMINAL widths and no setup declaration; other paths
record null. `--nominal-conversion NONE` explicitly disables conversion. This metadata
records execution configuration only and does not create a search-wide or
cross-source assessment.

This is an additive report-v4 provenance field: historical report-v4 documents
that predate it remain valid. Absence means the effective evaluator selection
was not recorded in that historical report; consumers must not interpret a
missing field as all options being false. `SOLAR_EXEMPTION` reports omit the
field because candidate evaluation is not executed.

## Line pair export (report 4 / evaluation 5)

`context_evaluations[].line_pairing` retains the unchanged preparation-only
[builder contract](line_pairing_design.md). Its `assessment=NOT_EVALUATED` describes
the builder, not the subsequent line evaluation. RESOLVED and AVAILABLE remain
association/evidence states, never scientific success.

`context_evaluations[].line_pairs` is an ordered list matching the builder's
attempts. It is empty when LINE is not selected or no windows are listed. Each item has:

- `attempt`: proposed window, candidate context, full Source-SPW/component reference,
  prepared sky frequency/resolution, mode evidence and preparation reasons.
- `criteria`: POS-SINGLE, ANGULAR and four LINE results, each with approval,
  applicability, outcome, issues, method version, confirmation references and
  `eligible_for_formal_aggregation`.
- `truth`, `status`, `reasons`, `scope`, `method_version`, `decision_refs`:
  the coherent pair's three-valued AND result.

LINE-RMS `derived` is source-specific. Archive LINE records its 10-km/s
starting estimate, planned resolution, Archive/proposal angular values and
comparable RMS. Queue LINE records the planned resolution in MHz, Queue reference
width, Queue RMS normalized to the planned spectral width, Queue/proposal angular
values and the comparable Queue RMS. Blocked calculations remain null with
explicit reasons. LINE-COVERAGE likewise preserves the source-specific bound
interval and prepared sky center. The [rules contract](rules.md) and
[Queue LINE contract](../queue/queue_line_pairing.md) own formula and numeric semantics;
the JSON encodes `derived` and `details` as key/value arrays.

The LINE entry in `branches` is the context-local OR of whole pairs. It reports
CRITERIA_MET, CRITERIA_NOT_MET or INDETERMINATE. Incomplete proposed enumeration
adds an unknown alternative; it does not certify source/search completeness.
Continuum remains a separate branch. All retained contexts are assessed despite
display truncation; source failures produce no fabricated pair or absence verdict.
Solar remains a separate report with no source access.

Request model 2, validation 6 and context model/construction 2 identify input and
evidence semantics. Report versions 1–3 and evaluation versions through 4 retain
their historical meanings; consumers should explicitly support report version 4.

## Optional Archive array evidence

Pass `--archive-array-evidence /path/to/aq-manifest.json` with the Archive replay
or live-TAP option. This is a captured official AQ source-label catalog, not a
replacement TAP replay. Missing catalog bindings remain UNKNOWN. Source and
context evidence are included in report v4; Archive mixed labels use complete
7-m/12-m branches with their own method identity. TP is retained in source
provenance but contributes no position diameter and does not suppress a genuine
7-m or 12-m branch. Unexpected TP-only evidence has no eligible position branch;
CONTINUUM and LINE remain UNKNOWN. See the
[adapter contract](../archive/archive_array_evidence.md#enable-explicitly).

## Opt-in Queue common methods

`--queue-common` selects the [versioned Queue common rules](../queue/queue_common.md) for
the supported coherent single-field row scope. Row-beam selection follows the
contracted `standAlone_ACA` evidence (7 m or 12 m as applicable). It requires
Queue source selection, does not enable candidate-beam retrieval, and does not
complete Queue continuum/LINE branches. Without it, legacy methods are unchanged.
See the linked contract for fixed-target assumptions and source gates.

## Queue continuum option

`--queue-continuum` implies `--queue-common` and enables the selected continuum
branch within the supported coherent single-field Queue scope. It requires
CONTINUUM intent and QUEUE source selection. Default evaluation and common-only
evaluation retain their
existing behavior. See [Queue continuum](../queue/queue_continuum.md) for units,
intermediate values, versions and runnable examples. Report v4 and the top-level
assessment are unchanged.

## Queue LINE option

`--queue-line` implies `--queue-common` and enables formal Queue LINE evaluation
for selected LINE intent in the supported fixed single-field regular-SPW scope.
Every proposed-window/candidate-SPW attempt remains bound to the same physical
Queue row and SPW. FDM, coverage, resolution compatibility and Queue-specific RMS
are combined only within that pair, followed by context-local OR of whole pairs.
Incomplete enumeration remains UNKNOWN. See
[Queue LINE](../queue/queue_line_pairing.md) for versions, evidence bindings and runnable
acceptance commands. Report v4 and top-level `NOT_AGGREGATED` are unchanged.

## Row-beam correction

`--queue-common` (also included by `--queue-continuum` and `--queue-line`) selects
the current [Queue common](../queue/queue_common.md) methods. Consistent operational
standalone true selects D7; false selects D12 plus D7 if requested. An absent
operational field uses the adopted Use 7-m? and fixed band/AR inference. TP never
adds a diameter or bypasses the required AR evidence. Use TP=true/Use 7-m=false
retains main-array D12 when operational evidence is absent or consistent;
standalone true/Use 7-m=false is an unresolved conflict. Invalid or duplicate
operational fields also remain unresolved. Raw source values are unchanged.

## Coherent Queue row scope

With `--queue-continuum`, the presence of TP alone does not block row-level
ANGULAR, frequency/RMS or the continuum branch. Unresolved array evidence still
blocks formal branch scope. POS-SINGLE and ANGULAR are the shared common criteria
used by `--queue-line`; formal Queue LINE then evaluates the bound same-row/SPW
FDM, coverage, resolution and RMS conditions. D7/D12 alternatives each evaluate
complete branches before three-valued OR; conditions are never borrowed across
diameters. Queue Mosaic and moving-target scientific assessment remain unsupported;
TP is ignored in this fixed-single-point workflow. The earlier continuum-only
decision remains preserved as dated
evidence in [the 2026-09-24 record](../../evidence/queue_row_continuum_decision_2026-09-24.md).

## Archive Mosaic assessment

The general evaluator accepts `--mosaic-pointings` with a fixed Mosaic request,
Archive-only source selection, `--live-archive`, `--mosaic-array`,
`--mosaic-workdir` and an explicit `--mosaic-margin-arcsec`. Confirm fixed ICRS and
proposal completeness with `--confirm-fixed-icrs --confirm-complete`.

The default result is `archive_mosaic_backend_2`, not report v4/v6. Each context
uses its own region and metadata. `--mosaic-cache` is a retained compatibility
option and is unused by the default path. `--mosaic-resume-preparation` reuses only
matching saved discovery; it does not restore auxiliary preparation. Historical
package resource options do not bound metadata-only evaluation.

Use the [region contract](../../mosaic_s_region_position.md) for scientific scope and
`python -m alma_duplicate.cli.evaluate --help` for argument details. The separate
`mosaic_region_acceptance` CLI provides sealed multi-candidate offline replay;
`--archive-replay` on the general evaluator does not enable Mosaic replay.
