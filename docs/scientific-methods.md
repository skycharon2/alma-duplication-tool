# Reviewing the scientific comparison

The external references are [Cycle 13 Users’ Policies, Appendix A](https://almascience.eso.org/documents-and-tools/cycle13/alma-user-policies#page=24)
and the [duplication guidance](https://almascience.eso.org/proposing/duplications).
The [scientific decision register](reference/assessment/duplication_rule_inputs.md#7-scientific-decision-register)
records the project's interpretations of source fields, units and geometry.
Use the method IDs in the saved result when reviewing older calculations.

## Trace one comparison

A target can have several comparisons within one Archive Member. Each
comparison identifies the source and component. For Queue, the corresponding
identifiers are the snapshot, row or group and array. In a LINE comparison,
coverage and sensitivity must refer to the same proposed window and candidate
spectral window (SPW).

Use positive quantities in consistent units below. Subscripts **p** and **c**
denote the proposal and candidate. The tests below describe supported evidence.

| Condition | Test | Evidence to inspect |
| --- | --- | --- |
| Single Pointing | For the supported beam model, separation ≤ half of `1.13 λ / D` radians. For a mosaic candidate test the point against its coverage. | Candidate wavelength and dish diameter, or [region classification](development/single-point-mosaic/step03_position.md). The AUTO search radius only finds candidates. |
| Proposed Mosaic | `2 × covered centres > total proposed centres` | [Archive region](mosaic_s_region_position.md) or [Queue coverage](reference/queue/queue_mosaic_position.md) for one candidate and array. |
| Angular resolution | `max(θp, θc) / min(θp, θc) ≤ 2` | Comparable angular resolutions and [array scope](reference/queue/queue_common.md). |
| Continuum setup | At least two distinct proposed windows each have usable width strictly above 1.8 GHz. | [Setup evidence or explicit declaration](continuum_setup_declaration.md). Check for contradictory window data. |
| Continuum frequency | `max(νp, νc) / min(νp, νc) ≤ 1.3` | Representative observing frequencies. For supported REST inputs use [νsky = νrest / (1 + z)](proposed_frequency.md). |
| Continuum sensitivity | `σc ≤ 2 × σp` for aggregate RMS | Archive aggregate evidence or [Queue conversion](reference/queue/queue_continuum.md) using `σref × sqrt(Bref / Bunion)`. Overlapping usable intervals count once. |
| LINE | Both windows require FDM evidence. The requested centre must lie within the candidate interval. The candidate must support the requested spectral resolution. | [Archive pairing](reference/assessment/line_pairing_design.md), [Queue pairing](reference/queue/queue_line_pairing.md) and [mode limits](reference/queue/queue_mode_adapter.md). |

## Reproduce the LINE sensitivity check

A coarser candidate fails resolution compatibility and blocks the dependent
sensitivity check. For a compatible pair, the RMS calculation depends on the source.

- [Archive](../src/alma_duplicate/rules/line.py) uses
  `σat_plan = σ10 × sqrt(10 / Δvp)` with the reference RMS at 10 km/s
  and planned velocity resolution in km/s.
- [Queue](../src/alma_duplicate/rules/queue_line.py) uses
  `σat_plan = σref × sqrt(Δνref / Δνp)` with both widths in MHz.
- Both apply `σcomparable = σat_plan × (θp / θc)²` and test
  `σcomparable ≤ 2 × σp`. The [precision contract](reference/assessment/line_precision.md)
  explains why squared exact operands take priority over rounded plot labels.

The RMS test is directional. With a proposed RMS of 0.10 mJy/beam, a comparable
candidate RMS of 0.20 passes at equality and 0.21 fails. This example tests
one criterion only.

## Interpret missing evidence

Position, angular resolution and the selected spectral conditions must hold
together. A known failure can settle a conjunction even with another unknown.
Otherwise a missing required value leaves it unresolved. A single complete
passing LINE pair can qualify. Check the [LINE scope](development/line-scope/README.md)
before inferring a negative from a list of submitted requirements. Legacy
setup enumeration and submitted-window scope have different completeness rules.

Review each purpose and source separately. Keep [TP exclusions](evidence/tp_duplication_exclusion_2026-11-13.md),
search completeness and [independent review status](status.md#verification-register)
visible alongside the result.

## Independent review

The [case protocol](validation/acceptance_cases.md#review-and-extension) and
[Mosaic review guidance](research/mosaic/acceptance/mosaic_scientific_acceptance.md) cover positive,
negative, boundary and unresolved examples. Assess retrieval recall separately
from agreement on individual criteria. Record the expected result before
examining the tool output, then document the input provenance, versions,
reviewer, date and any unresolved differences. Keep unpublished data private.
