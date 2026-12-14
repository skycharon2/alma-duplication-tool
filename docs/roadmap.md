# Engineering delivery roadmap

[Status](status.md) records the implemented scope and verification results.
The project plan describes the long-term design. The
[rule inputs](reference/assessment/duplication_rule_inputs.md) record scientific decisions.

The [verification register](status.md#verification-register) lists completed
checks. Earlier work is recorded in [delivery history](history/delivery_notes.md).

## Remaining delivery order

| Proposed order | Work still to be verified | Evidence for completion |
| --- | --- | --- |
| 1. Independent scientific review | Select representative proposals with the reviewer and record expected results independently. Check retrieval recall as well as comparison thresholds. | Reviewer, date, exact evidence, criterion-level agreement and documented resolution of discrepancies. See [case review](validation/acceptance_cases.md#review-and-extension). |
| 2. Live dual-source trial | On a restricted deployment, run fresh OT uploads against live Archive and a recorded Queue snapshot. Include mirror failure, partial results and unavailable sources. | Match the UI and exports to the saved comparisons. Verify surviving results, visible gaps and separate geometry and purpose results. |
| 3. Operational acceptance | Verify access boundaries, concurrent polling, restart during a batch, settings reuse, PDF rendering, expiry, file reclamation and restore. | Record the environment, browser isolation checks and recovery results following the [deployment guide](deployment-guide.md). |
| 4. Handover | Confirm who will maintain the service and review scientific changes, test a [cycle update](deployment-guide.md#annual-cycle-update) and resolve copyright and licensing with the institution. | Record a release revision, support contacts, policy scope and a tested [handover checklist](deployment-guide.md#handover). |

Repeat affected workflows after runtime or source configuration changes.
Saved-report checks alone cannot validate fresh acquisition.

## Deferred extensions

- Moving targets, Queue spectral scans and array-specific pointing ownership.
- Independent OT checks for Galactic grids and nondefault Rectangle spacing.
- Account-based submission and recovery of running jobs if required by the host.
- Additional sky layers and exports following user feedback.

## Change and verification gates

For documentation-only changes, check current claims against their contracts,
relative paths/anchors and diff whitespace. Preserve dated evidence and pinned
reference bytes. Run the acceptance checks if their references are affected.

For runtime changes, run affected tests and the applicable acceptance/parity
gates. Scientific refactoring must preserve values, reasons, methods,
associations and outcomes; code relocation alone does not change a scientific
method version. The [UI/CLI parity contract](reference/assessment/ui_offline_assessment.md#offline-uicli-parity-gate)
specifies permitted execution-time normalization and input-hash handling.
Keep source acquisitions opt-in and distinguish fake-source tests from live checks.

## Weekly report measures

Record retained/assessed contexts by source; evaluable/pass/fail/unknown counts;
blocking reasons; independent numerical versus reviewed real cases; source and
retrieval completeness; and method versions. Record data freshness and stage
runtime separately. More passing tests alone do not establish scientific acceptance.
