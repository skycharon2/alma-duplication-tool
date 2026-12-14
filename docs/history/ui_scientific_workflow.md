# Scientific workflow in the browser

This record describes the Single Pointing workflow before browser Mosaic
integration. For current behaviour see [the form](../reference/assessment/ui_proposed_form.md)
and [Mosaic assessment](../reference/assessment/unified_browser_assessment.md).

This map follows `ノート 3.pdf` (17 pages; scientific content on pages 3–17).
It describes implementation, not a new scientific policy. The notes remain
unchanged. The [request contract](../reference/assessment/proposed_observation_api.md),
[Queue mapping](../reference/queue/queue_csv_contract.md) and versioned rule decisions own semantics.
The [form contract](../reference/assessment/ui_proposed_form.md) owns visible inputs;
[browser assessment](../reference/assessment/ui_offline_assessment.md) owns source configuration;
[report presentation](../reference/assessment/ui_report_browser.md) owns tables and plots.
[Status](../status.md) records current capabilities and verification baselines.

## Researcher inputs and candidate evidence

The browser sends the proposal to `validate_proposed_observation()` and
`assess_observation()`. `BrowserAssessment.assess()` enables formal Queue common,
continuum and line methods for the selected purposes. Researchers do not need
to re-enter candidate windows, reference noise widths or array flags.

| Notes | Input / source evidence | Backend | Browser |
| --- | --- | --- | --- |
| 3, 7–8 | RA/Dec, fixed target, single pointing | Validation, retrieval and candidate position rules | Position inputs; separation, candidate frequency, diameter and half-power radius |
| 4, 7 | Requested window REST/lab centre and redshift, or SKY centre | `proposed_line.prepare_line_window()` with shared `proposed_frequency.prepare_frequency()` | LINE frequency/reference and shared redshift; per-pair preparation panel |
| 5, 7 | Planned spectral resolution in velocity or frequency units | Shared preparation and LINE resolution compatibility | Resolution input; entered units, prepared km/s and candidate resolution |
| 5–7 | Planned LINE RMS and angular resolution | Archive per-SPW 10 km/s RMS, spectral scaling and angular correction in `rules/line.py` | LINE RMS and angular inputs; source RMS, RMS at planned resolution and corrected RMS |
| 5–6 | Same target, execution and SPW; FDM on both sides | Exact Archive pairing and mode evidence | Member → target/execution → SPW comparisons; mode criterion |
| 9 | Representative SKY frequency or REST frequency with shared redshift; aggregate RMS and setup qualification | Shared frequency preparation and source-specific continuum/setup rules | One representative frequency/reference for the setup; separate aggregate RMS, declaration and optional SPW widths |
| 10–12 | Candidate nominal width, resolution, polarization and response | `queue_normalization.py`, `queue_mode_adapter.py` | Automatic preparation; recorded mode criterion. Unknown mode stays unresolved |
| 13 | Queue geometry, candidate array, position, angular resolution | `rules/queue_common.py` and candidate beam paths | Common criteria; separate 7 m / 12 m hypotheses where recorded |
| 14 | Queue nominal widths → usable intervals → union; reference RMS/width | `rules/queue_continuum.py` | Aggregate RMS, expandable nominal/usable SPW table, union bandwidth and reference RMS |
| 15 | Queue sky/rest flag, velocity convention and frame | `queue_normalization.py` | Per-line candidate frequency, Doppler factor, convention and frame |
| 15–17 | Queue SPW resolution, reference noise width, planned resolution/RMS | `rules/queue_line.py`, same proposed window and candidate row/SPW | Separate resolution, reference-width, spectral-scaling and angular-correction steps |

The form accepts frequency units GHz/MHz/kHz/Hz, spectral resolution km/s, m/s
or frequency units, angular resolution arcsec/mas, and RMS mJy/beam or Jy/beam.
These are passed to the existing validator. JavaScript does not convert science
quantities. Queue mJy values retain their source unit; the comparison uses the
documented requested-flux-density interpretation, not measured image RMS.

## Frequency and window evidence

Both purposes accept SKY directly or REST with an explicit shared redshift.
The [frequency contract](../proposed_frequency.md) owns conversion and its evidence;
missing redshift is not assumed to be zero. Frequency frame remains UNKNOWN;
redshift preparation does not infer an observing reference frame.

For CONTINUUM, one representative frequency describes the proposed setup.
Individual SPW widths can establish CONT-SETUP without their centre frequencies.
Alternatively, the separate researcher declaration supplies setup-qualification
evidence. Neither route establishes frequency or RMS compatibility with a
candidate. The aggregate RMS is supplied directly; selecting contributing
windows records its association and does not combine or rescale their noise.

For LINE, enter the requested correlator windows relevant to the check, each with
its own centre, mode, planned resolution and RMS. There is no required four-SPW
list and no copying of one window's sensitivity to another. Proposed bandwidth
is optional for the centre-in-candidate-coverage criterion; candidate coverage
still needs usable interval evidence. Incomplete requested lists limit negative
conclusions. Detailed field mapping belongs to the form contract.

## Usable bandwidth: two paths

Page 14 describes **Queue candidate** processing. The browser already invokes
that backend path: supported nominal widths become usable widths, overlapping
intervals are counted once, and reference RMS is scaled over the complete
aggregate usable bandwidth. Missing evidence cannot produce a partial aggregate
RMS. The main comparison now shows stored `aggregate_rms_mjy`, rather than
the original `Req.Sensitivity` at its reference width.

**Proposed** nominal widths now use the approved `continuum_setup_4` mapping
through shared assessment, following the [2026-10-07 adoption](../evidence/proposed_usable_bandwidth_decision_2026-10-07.md).
The report shows entered values, derived usable widths and qualifications.
Unrecognized wide nominal values remain unresolved. Researchers can also supply
known USABLE widths or explicitly confirm the setup declaration. Selecting
CONTINUUM alone does not qualify a setup. Candidate conversion remains separate.

## Reading the calculations

Each criterion has **How this comparison was made**. Each LINE pair has
**Input and frequency preparation for this line**. These show stored operands,
units and missing values. They do not evaluate formulas, supply missing evidence,
borrow another window's RMS, change a verdict or fetch source data. Raw inputs
appear only when setup/window/sensitivity identities bind unambiguously.

The default results view shows recorded matching contexts, grouped by Archive
Member where identity is unambiguous. A matching SPW is not a verdict on every
observation in its Member. The [report explorer](../reference/assessment/ui_report_browser.md#single-pointing-report-explorer)
plots the same stored position and frequency evidence without new calculations.
Historical reports with absent evidence remain readable. In
[matching-detail v6](../reference/assessment/matching_report.md), other contexts retain decision summaries;
omitted calculation details are not new missing-science diagnostics. Exports
preserve the saved report, not a reconstructed full-evidence report.

## Clarifications when transcribing the notes

- Page 11's handwritten 500 MHz mapping reads 466.8 MHz. The versioned
  [Queue table](../reference/queue/queue_csv_contract.md) and implementation use **468.8 MHz**;
  this UI work retains that implementation.
- Page 15 interchanges velocity convention and frame labels. RADIO, OPTICAL
  and RELATIVISTIC are conventions; frame metadata is kept separately.
- Page 16's planned resolution example is approximately **0.3836 MHz** at
  230 GHz and 0.5 km/s; the isolated GHz label is not used as an input unit.
- Representative continuum frequency remains an explicit input, not an average
  invented from window centres.
- Channel spacing, spectral resolution and RMS reference noise bandwidth remain
  distinct. Neither reference noise width nor channel spacing fills a missing
  planned resolution. Selecting LINE does not itself establish FDM mode.

## Verification and remaining scope

`tests/ui/test_calculation_view.py` checks the notes' Archive example against an
actual backend report: 225.134765625 GHz sky frequency, approximately
0.2828427125 mJy/beam after spectral scaling and 0.4072935060 mJy/beam after
angular correction. Queue tests use four 1000 MHz nominal windows, each mapped
to 0.9375 GHz usable: the union is 3750 MHz for separated windows and 937.5 MHz
for coincident windows. Tests cover missing aggregates, ambiguous bindings,
HTML escaping and unchanged downloads. Deliberately inconsistent stored values
prove that presentation does not recalculate them.

Existing browser/CLI parity tests exercise both sources and equivalent input
units. Backend tests cover Queue LINE numerics and velocity conventions.

This work exposes supported methods. It does not enable mosaic/moving-target
evaluation, Kelvin conversion, arbitrary frame transformations, new correlator
inference or universal proposed nominal-to-usable conversion. Solar exemption
remains distinct from unsupported moving objects. These limits remain explicit
when incomplete inputs are accepted for search.
