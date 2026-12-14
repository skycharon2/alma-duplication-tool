# Thin browser interface contract

The [shared entry](assessment_entry.md) and configuration preflight are
implemented; [status](../../status.md) owns the reviewed implementation baseline.
The [current form](ui_proposed_form.md) owns input mapping and interaction;
the [earlier form sketch](../../history/proposed_observation_form.md) is historical.
The [request API](proposed_observation_api.md) owns validation; [rules](rules.md)
own scientific formulas and aggregation.

The [browser assessment flow](ui_offline_assessment.md) uses explicit Archive
NONE/replay/live TAP configuration and optional Queue CSV. Live TAP can use
separately configured [post-TAP AQ](../archive/live_aq_assessment.md). Replay and live TAP
are mutually exclusive, and live failures do not fall back to replay.

New non-solar Single Pointing browser runs retain [matching-detail v6](matching_report.md): full
matching calculations and decision summaries for other retained contexts. Shared
entry/CLI defaults remain full v4; Solar exemptions retain v4. The viewer reads
v4/v5/v6 with inspection v3. Display limits do not change scientific evaluation.

## Three actions

1. Edit proposed observation plus search options; call the existing validator.
   Show ERROR at the affected field; distinguish selected-branch MISSING from
   EVIDENCE provenance notes. Valid partial inputs can search. AUTO scope is the browser default;
   explicit-radius requests remain supported. LINE and CONTINUUM REST frequencies
   require explicit redshift for evaluation; planned resolution can use frequency
   or velocity units. Missing noise bandwidth alone does not block the confirmed
   direct line method. Invalid supplied fields still fail validation.
2. Call [assess_observation](assessment_entry.md) and display its report. Candidate
   selection does not set FDM, confer continuum bandwidth eligibility, fill missing
   RMS or supply a scientific verdict. Valid SUN produces the existing no-search
   exemption. Queue mappings keep their source-specific limitations.
   The browser runs fixed Single Pointing and [Mosaic assessments](unified_browser_assessment.md).
   SUN can be validated/exported, while its backend exemption is tested separately.
   The separate [continuum setup confirmation](../../continuum_setup_declaration.md)
   can provide USER_DECLARED qualification evidence. Display its distinct method
   and any contradiction; ordinary purpose selection is not this confirmation.
3. Read matching context/pair comparisons, optionally open the report explorer,
   or export the **same saved report**. In v6, other retained contexts carry
   decision summaries rather than full calculations. Never rebuild criteria from
   a displayed subset or calculate scientific aggregation in the browser. Optional
   inspection and original exports do not replace an understandable report page.

## Effective backend configuration

Selecting Queue as a source does not enable its formal science methods.
`evaluate_candidate_search()` still defaults `queue_continuum` and `queue_line`
to False. The UI integration must explicitly enable the formal Queue option for
each selected intent when Queue is selected, and display the report's effective
`evaluation_configuration`. Reuse the existing option implications/validation;
do not create an independent UI method-selection policy. Solar exemption must
continue to run before source access.

The [shared LINE precision contract](line_precision.md) separates exact decision
operands from display floats. Display the backend results; never reconstruct a
comparison from rounded values or parse rational evidence to run browser rules.

## Call order and execution errors

Construct `request`, `search_options` and explicit `AssessmentOptions` first,
then call `assess_observation()`. When `AssessmentResult.document` is present,
render and export that returned document; derive the optional gap view with
`inspect_report(document, inspection_version="3")`. Inspection is a report
consumer, not a step that selects Queue methods or precedes assessment.

Invalid/non-search-ready input returns validation details without a document.
Source failures can leave a usable report with independent source states.
Configuration and provider-construction exceptions may propagate: display an
execution error without inventing a report or a scientific outcome. Valid Solar
requests return the exemption before method checks and source access. See the
[application contract](assessment_entry.md) for the exact execution boundary.

## Labels and ownership

| Report path / state | Display meaning | Forbidden inference |
| --- | --- | --- |
| report_kind=SOLAR_EXEMPTION | Solar observation: assessment not applicable; search not performed | Zero duplicate candidates after a completed search |
| branches[].status=CRITERIA_MET | Meets the criteria for this branch and context | Entire proposal/search confirmed duplicate |
| branches[].status=CRITERIA_NOT_MET | Does not meet this branch's criteria in this context | No duplicates exist anywhere or in the other branch |
| branches[].status=INDETERMINATE | Insufficient evidence or unsupported scope; expand reasons | False / safe to ignore |
| criterion.outcome=null | Not computed; display evaluation/applicability/reasons | Numeric zero, failed condition or unavailable value borrowed from another pair |
| criterion.approval=PROVISIONAL | Method remains provisional | Formal approval just because an outcome was computed |
| top-level NOT_AGGREGATED | Inspect independent context branches; no whole-search assessment | A failed run or “no duplication” |
| zero context_evaluations | No evaluated retained candidates within this run | Proof of absence |
| sources[].status FAILED/INCOMPLETE/NOT_PROVIDED | Source not successfully covered; show other available results | A completed empty source |
| result_limit / display_truncated | Display cap; show retained, shown and evaluated counts | Retrieval cap or skipped hidden evaluation |
| line_pairing.assessment=NOT_EVALUATED | Preparation builder did not judge criteria | LINE evaluator did not run; read line_pairs and branches |

Both intents render separate branches; neither branch silently overrides the other.
The UI must not turn UNKNOWN into a binary boolean. Preserve new/unrecognized
reason codes as visible details rather than guessing their meaning.

## Pair details and source scope

Use `context_evaluations[].line_pairs[]`. Show proposed window and candidate
Source–SPW/component together. Keep the reference associated with all six criteria.
Render each result/evidence value according to the unit defined by its backend
field/report contract. For `derived` key/value arrays, preserve the field-specific
unit indicated by the field name and report contract; do not apply one
source-agnostic label. Queue LINE includes MHz resolution quantities and mJy
candidate/comparable RMS alongside proposed mJy/beam. A blocked RMS has null
computed values; explain the dependency and show the available resolution.
No condition from another pair may be substituted for a missing one.

Show original input and mode provenance in expandable evidence details. Where
the report contains a reference rather than full raw content, link to the retained
capture only if that artifact is available; do not invent raw values. A source
status of COMPLETED does not establish all-sky coverage or an up-to-date Queue.
Show capture/snapshot date, effective filters and retrieval limitations separately
from display truncation. The report's generated timestamp is not a capture date.

## Optional gap inspection

`report_inspection.inspect_report(report_document)` is a read-only report consumer.
It neither re-evaluates science nor modifies the saved report. The default
`inspection_version="3"` provides branch counts, source statuses, scope and
traceable gap occurrences. Versions 1 and 2 remain explicitly callable to
reproduce their historical behavior; new consumers use version 3.

Version 3 retains the version 2 categories:

- USER_INPUT_MISSING: missing proposed evidence.
- ARCHIVE_EVIDENCE_MISSING: unavailable Archive candidate evidence; not a demand to edit the proposal.
- QUEUE_EVIDENCE_MISSING: unavailable Queue candidate evidence; not a demand to edit the proposal.
- ASSOCIATION_UNRESOLVED: source/SPW/reference cannot be safely linked.
- SCOPE_UNSUPPORTED: geometry, array/source mapping or branch applicability is outside scope.
- SOURCE_OR_SEARCH_INCOMPLETE: missing/failed/incomplete sources or unevaluated requested filters.
- METHOD_OR_DEPENDENCY: unapproved method or blocked calculation such as coarse resolution.
- UNCLASSIFIED: a reason not safely mapped by the selected consumer version; preserve its code and location.

Versions 2 and 3 classify Queue candidate-side missing quantities as
Queue evidence, position-scope unresolved reasons as scope limitations and Queue
resolution-coarser-than-planned as a method/dependency blocker. It reports
`REQUESTED_FILTERS_NOT_FULLY_EVALUATED` only for a `COMPLETED` source; the false
property value that necessarily accompanies `NOT_SELECTED`, `NOT_PROVIDED`,
`FAILED` or `INCOMPLETE` is not a second filter-completeness gap. Version 1 keeps
the prior category vocabulary and mappings unchanged.

Counts concern unevaluable evidence, including issues in otherwise false or true
branches. They are not counts of duplicate observations. Multiple reasons can
refer to one context; do not sum category totals as candidate totals. Shared
POS-SINGLE and ANGULAR count once per context, not once per pair. Distinct line
pairs and request-level diagnostics remain separate occurrences. Each group
reports unique affected contexts, unscoped occurrences and reason-code counts.
Source/filter gaps remain distinguishable through their original code/location.
Do not label every unresolved reason “missing user input”.

For pair gaps, v3 adds `pair_identity` with context, proposed window, pair index
and the original source-specific reference. Its `location` is a JSON Pointer to
the criterion in this exact report. Distinct SPWs must remain separate even if
they share the same reason. An unresolved reference can be null; do not invent
an association. Other location strings retain their existing convention. Report
indices are not cross-run identifiers. See the [inspection contract](report_inspection.md).

## UI acceptance gate

Use the [pinned catalog](../../validation/acceptance_cases.md). Compare the UI-exported report with
the backend report from the same run without dropping any saved fields. Match
source/method configuration and report-detail mode for separate UI/CLI runs;
exclude only execution timestamps specified by the
[parity contract](ui_offline_assessment.md#offline-uicli-parity-gate), which also
defines separate input-file hash assertions.
Keep input/capture hashes, methods, associations, all retained contexts and outcomes
identical. The UI must demonstrate guide A/B, mixed intents, missing RMS, coarse
resolution blocking, multi-window pair expansion, source-not-provided and display
truncation. Add a Solar exemption check and explicit unsupported request handling.
No formula or independent aggregation implementation belongs in the browser.
Human review of actual proposal cases remains visibly separate from UI/CLI parity.


## Report lifecycle and explorer

Temporary storage has count, disk and age limits. [Database storage](browser_report_storage.md)
retains completed assessments across restarts. Progress snapshots are process-local. The
assessment POST needs concurrent request handling for polling; multiple server
processes require a separate shared-state design. Report expiry, eviction and
server restart must remain distinguishable from an assessment outcome.

The [single-pointing explorer](ui_report_browser.md#single-pointing-report-explorer)
is a separate page bound to an existing report. Linked position/frequency panels
select the same context, pair and beam variant. Plotting stored operands does
not create new evidence or verdicts. Missing evidence stays unavailable; the
30-comparison drawing limit and Member pagination are presentation limits only.
Report reads, charts and downloads must not call TAP, AQ or Queue acquisition.
