# Report inspection v3: pair identity

The reader also accepts [matching-detail reports v5/v6](matching_report.md). Summary
contexts preserve all criterion diagnostics and pair references; omission of
calculation payloads is explicit and does not create a missing-evidence issue.
The inspection's `report_version` identifies its actual input version.

`inspect_report(document)` now defaults to inspection version `3`. Report v4
and scientific evaluator methods are unchanged. This is a report-consumer fix,
not a new duplication decision or a change to scientific evidence.

Each pair-specific gap has:

- `location`: a JSON Pointer to its exact criterion occurrence in the input report, such as
  `/context_evaluations/0/line_pairs/2/criteria/5`;
- `pair_identity.context_id`, `proposed_window_id` and `pair_index`;
- `pair_identity.reference`: the original source-specific pairing reference.
  Queue includes the row/SPW identity; Archive includes its assigned component.
  Unresolved Archive attempts retain a null reference and their report location.

In v6 SUMMARY contexts the criterion occurrence is an integer reference, rather
than an inline criterion. `criterion_record_location` then points to the actual
record in `/summary_criteria/<index>`. Shared storage does not merge occurrence
identities or diagnostic counts. V4/v5 and v6 FULL contexts keep inline records.

Indices locate occurrences within this report, not across reports or reorderings.
Use the pairing reference for scientific source identity. No identity is guessed
when an association is unresolved. Only pair locations are JSON Pointers;
existing non-pair locations retain their earlier convention.

Deduplication remains per location, reason code and side. Different candidate
SPWs or proposed windows retain separate occurrences. Repeated identical issues
within the same criterion count once. POS-SINGLE and ANGULAR are read from the
context criteria once; their copies in line pairs are not counted again.
Counts describe evidence occurrences, not duplicate observations or independent
missing user inputs. A missing planned RMS affecting four SPWs produces four
pair occurrences, even though one input correction may resolve all four.

Versions `1` and `2` remain explicitly callable to reproduce historical summaries:
`inspect_report(document, inspection_version="2")`. Their historical pair
undercount is retained for reproducibility; use version 3 for new consumers.
The active acceptance catalog updates only three inspection-version assertions.
Pinned scientific references and expected evaluator outcomes remain unchanged.

Regressions cover an actual four-SPW Queue evaluation with missing planned RMS,
shared common criteria, repeated issues, distinct windows, unresolved Archive
references and exact report lookup. Source failures, empty results and the
absence of a search-wide verdict retain their existing behavior.


## Queue beam-variant extension

For new MIX reports, v3 traverses both `beam_variants`. Common-condition gaps are
counted once per variant, excluding their copies in LINE pairs. Pair pointers
include `/beam_variants/<index>/`, and `pair_identity.beam_variant_id` distinguishes
the hypotheses while `context_id` and source pairing references remain original.
Context branch counts still count each original observation once. Historical
reports without this optional extension produce their original inspection output.
Versions 1/2 also traverse variants if supplied, retaining their older within-pair
location convention; they remain unchanged for historical flat reports.

## Live AQ acquisition evidence

For the [optional shared-entry AQ path](../archive/live_aq_assessment.md), inspection v3 adds
one `ARCHIVE_AQ_FAILED` or `ARCHIVE_AQ_INCOMPLETE` source-level occurrence when
acquisition fails or is incomplete, even when TAP status remains COMPLETED.
It uses SOURCE_OR_SEARCH_INCOMPLETE and the location
`sources/ARCHIVE/array_evidence/acquisition`. Successful empty queries and skipped
acquisition do not produce a false acquisition failure. Existing candidate gaps
are still reported. Historical reports and explicit v1/v2 behavior are unchanged.
