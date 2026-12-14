# Documentation

| Reader | Guide | Reference |
| --- | --- | --- |
| Astronomer | [Check an observation](user-guide.md) | [Scope and limitations](user-guide.md#scope-and-limitations) |
| Scientific reviewer | [Scientific methods](scientific-methods.md) | [Validation results](status.md#verification-register) |
| Developer or administrator | [Deployment and maintenance](deployment-guide.md) | [Architecture](architecture.md) · [Cycle updates](deployment-guide.md#annual-cycle-update) |

<a id="next-delivery"></a>

## Delivery status and remaining work

[Implementation status](status.md) · [Validation results](status.md#verification-register) ·
[Roadmap](roadmap.md) · [Delivery history](history/delivery_notes.md)

## Technical references

| Topic | Documents |
| --- | --- |
| Requests | [Input schema](proposed_observation_api.md), [frequency preparation](proposed_frequency.md), [assessment entry](assessment_entry.md), [CLI](evaluation_cli.md) |
| Retrieval | [AUTO](automatic_retrieval.md), [candidate search](candidate_search.md), [comparison contexts](comparison_contexts.md) |
| Archive | [TAP](archive_client_contract.md), [AQ](live_aq_assessment.md), [array evidence](archive_array_evidence.md), [field definitions](archive_data_dictionary.md) |
| Queue | [CSV](queue_csv_contract.md), [snapshots](queue_snapshot_store.md), [activation](queue_active_snapshot.md), [operations](queue_operations_deployment.md) |
| Scientific criteria | [Decision register](duplication_rule_inputs.md#7-scientific-decision-register), [rules](rules.md), [Archive LINE](line_pairing_design.md), [Queue LINE](queue_line_pairing.md), [Queue continuum](queue_continuum.md) |
| Mosaic | [OT import](ot_pointings_backend.md), [Archive regions](mosaic_s_region_position.md), [Queue geometries](unified_browser_assessment.md), [research records](research/mosaic/README.md) |
| Browser | [Form](ui_proposed_form.md), [batches](multi_source_assessment.md), [reports](ui_report_browser.md), [storage](browser_report_storage.md), [OIDC](authentication_workspaces.md) |
| Development | [Data model](data_model.md), [acceptance cases](acceptance_cases.md), [batch replay](../examples/acceptance/batch/README.md), [live checks](live_archive_smoke.md) |

## Development records

- [Earlier form design](history/proposed_observation_form.md) and [Single Pointing workflow](history/ui_scientific_workflow.md)
- [Persistence schema](development/persistence/persistence_foundation.md), [repositories](development/persistence/persistence_repositories.md) and [artifacts](development/persistence/persistent_artifacts.md)
- [LINE scope](development/line-scope/README.md), [Single Pointing to Mosaic](development/single-point-mosaic/) and [Mosaic reconstruction and acceptance](research/mosaic/README.md)

## Current capabilities and status meanings

| Axis / value | Current meaning | Does not establish |
| --- | --- | --- |
| Request `is_valid=True` | No ERROR issues; partial scientific evidence is allowed | Search readiness or candidate comparability; there is no VALID/INVALID enum |
| Request `SearchReadiness.READY` | Valid fixed single-pointing ICRS position, a valid explicit radius or resolved AUTO scope, and selected source(s) | Query execution, executable filters or rule readiness |
| Context source `COMPLETE` | Construction succeeded for the supplied complete query/file | Agreement with the current plan, all-sky completeness or complete Queue policy coverage |
| Query binding `MATCHED` | Recorded Archive query agrees with the current builder's plan | Successful/complete remote retrieval; a matching overflow remains incomplete |
| Spatial evidence `AVAILABLE` | The relevant supported evidence is available in `SpatialStatus` | A selection result, general STC-S support or approved beam coverage |
| Spatial selection `INSIDE` | One supported planned selection condition holds | Formal position criterion or duplication |
| Individual selection `NOT_EVALUATED` | Evidence, interpretation or method does not permit a definite check | OUTSIDE/NO_MATCH; it cannot justify silent exclusion |
| Plan `NOT_EXECUTED` | Declarative plan marker; execution is recorded separately by the service | Whether a service run has finished |
| Service `FINISHED` | Orchestration ended; inspect each source and filter outcome | All sources succeeded, all filters ran or a duplication verdict |
| Search assessment `NOT_EVALUATED` | Candidate-search stage made no formal assessment | A negative duplication verdict |
| Evaluation assessment `NOT_AGGREGATED` | No search-wide verdict; inspect context branches for independent continuum/LINE results | Formal duplication or non-duplication |

The individual `OUTSIDE` or angular `NO_MATCH` result only concerns its explicit
predicate. Missing/unresolved checks and source completeness must remain visible.
The full supported grammar, interpretation requirements and numerical boundary
behavior belong to the [search/spatial contract](search_plan_spatial.md).
