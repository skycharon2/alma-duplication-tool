# Proposed observation input API

Request model version: **3**. Validation report version: **8**.

For the versioned LINE migration, see the
[scope gate](../../development/line-scope/line_scope_step02_contract.md),
[separated input contract](../../development/line-scope/step03ba_separated_contract.md)
and [stage index](../../development/line-scope/README.md). These records distinguish
accepted legacy evaluation from the separated input preparation/export boundary.

Version 7 adds the explicit [continuum setup declaration](../../continuum_setup_declaration.md).
The optional `continuum_setup_declaration` accepts only
`AT_LEAST_TWO_USABLE_WINDOWS_GT_1_8_GHZ` or absence/null. It records researcher
evidence independently of intent and list completeness; existing inputs remain valid.

Implements the request-side subset of
[design 0.3](duplication_rule_inputs.md). No candidate search, policy verdict,
candidate-side readiness or changes to ingestion adapters are included.

## Entry point and result

```python
from alma_duplicate.request_validation import validate_proposed_observation

report = validate_proposed_observation(request_input, search_options_input)
```

Data structures live in `domain/proposed_observation.py`; a single entry module
organizes shape parsing, normalization, reference validation and the report.
Archive/Queue ingestion and source-specific normalization are separate from this
entry point. Request-side validation does not determine candidate usability.

Any ERROR produces `request=None`, `search_options=None`, and BLOCKED. The report
retains detached raw input and all diagnostics. A valid partial request is
returned even if coordinates or search radius are missing; search stays BLOCKED
until its spatial prerequisites exist. READY means fixed single-pointing ICRS
position, a valid explicit radius or resolved AUTO scope, and at least one selected source. It does not
mean every predicate is executable, a query was performed or a rule is satisfied.
The standalone validator returns UNSUPPORTED for MOVING/MOSAIC without degrading
into fixed single pointing. For fixed Archive Mosaic requests, the shared
assessment entry accepts a separate validated OT collection through
`MosaicAssessmentInput` and enables that backend route. The request JSON alone
does not contain the collection. See the [application boundary](assessment_entry.md#archive-mosaic-input).
Moving targets remain unsupported;
SUN returns NOT_APPLICABLE when no input errors exist. Radius and source selection
are not required for SUN; the CLI exports exemption without data-source access.

Issues have category ERROR/MISSING/CAPABILITY/EVIDENCE, code, path, message,
optional rule ID and side PROPOSED/METHOD. No CANDIDATE-side claims are emitted.
ERROR covers malformed supplied input even for an unselected branch. MISSING
covers selected-branch/search prerequisites; CAPABILITY identifies relevant
unimplemented methods such as aggregate noise-bandwidth conversion. EVIDENCE preserves
raw provenance limitations and unselected-branch notes, with no active rule ID.
REST frequencies and unknown frames remain raw evidence notes. Selected continuum
accepts representative SKY or REST + redshift through [shared preparation](../../proposed_frequency.md). UNKNOWN frame alone does not contradict the
confirmed CONT-FREQ comparison. Unsupported RMS units such as K remain errors.
There are no EVALUABLE or duplicate flags in this API.

## Wire format

See [complete runnable example](../../../examples/proposed_observation.json).
Use plain string-keyed mappings, lists/tuples and Python str/int/float/bool/None.
The validator snapshots these recursively into read-only mappings/tuples. Cycles,
non-string keys and arbitrary Python objects are errors; unsupported objects
are represented by a diagnostic marker, not retained by reference. This API
does not accept NumPy or Astropy objects as wire values. Explicit NaN/inf in a
quantity is invalid, not a missing Archive scalar. Unknown fields are errors
so a misspelt input is not silently ignored.

Required structural fields: `target_kind`, `geometry`, `setup_id`. Setup/window/
sensitivity IDs are client-generated stable internal labels, not project IDs;
the browser form generates them without asking for Archive identifiers.
Optional `setup_complete` is Boolean or absent and refers only to enumeration.
Empty windows may coexist with independent frequency, angular resolution and RMS.

| Object | Accepted fields |
| --- | --- |
| Request | target_kind, geometry, target_name, position, setup_id, setup_complete, continuum_setup_declaration, intents, angular_resolution, representative_frequency, representative_window_id, spectral_windows, sensitivities, array_context, source_redshift |
| Position | ra, dec, ra_format (DEG/HMS), dec_format (DEG/DMS), frame (explicit ICRS) |
| Quantity | value, unit; supported units below |
| Frequency | value, unit, kind (SKY/REST/UNKNOWN), frame, origin |
| Origin | kind (USER_DECLARED/OT_COPIED/IMPORTED/UNKNOWN), raw_label, source, version, target, epoch |
| Window | window_id, representation, center, bandwidth, bandwidth_kind, lower, upper, correlator_mode, mode_origin, channel_spacing, spectral_resolution |
| Sensitivity | sensitivity_id, purpose, scope, setup_id, window_ids, rms, basis, aggregate_path, reference_frequency, bandwidth_used_for_sensitivity, bandwidth_meaning, bandwidth_origin, target_aggregate_bandwidth, smoothing_resolution, context |
| Search options | radius_mode (EXPLICIT by default; AUTO optional), radius, sources (ARCHIVE/QUEUE), result_limit, predicates |
| Predicate | field, operator, quantity, basis, context |

Coordinates accept decimal numbers/numeric text, or colon-separated HMS/DMS.
RA must be [0,360), Dec [-90,90], with minutes/seconds below 60 and no extra
components at a pole. RA 24:00:00 is rejected rather than silently wrapped.
Negative-zero DMS sign is preserved in conversion. ICRS is explicitly selected;
other coordinate frames are not converted by this first implementation.

Frequency frames: TOPOCENTRIC/BARYCENTRIC/LSRK/LSRD/HELIOCENTRIC/UNKNOWN.
These enumerate preserved declarations, not supported frame transformations.
OT_COPIED never implies a frame. UNKNOWN defaults describe absent evidence only.

| Quantity | Input units | Canonical |
| --- | --- | --- |
| Frequency/window width/bounds | Hz, kHz, MHz, GHz | GHz |
| Resolution/spacing/noise width | Hz, kHz, MHz, GHz | MHz |
| Angular resolution | mas, arcsec | arcsec |
| Search radius | arcsec, arcmin, deg | deg; at most 180 |
| RMS | Jy/beam, mJy/beam | mJy/beam |
| Spectral resolution and optional noise/smoothing velocity width | m/s, km/s | km/s; no frequency or noise conversion |

All supplied quantities are finite and positive before and after conversion.
Units are explicit and case-sensitive. Missing quantities are omitted or None;
an object with an absent/blank numeric value is malformed, not a missing object.
No channel-spacing/resolution/noise-bandwidth substitution is performed.
Numeric parsing rejects nonzero inputs that underflow to floating-point zero.
Decimal degree coordinates are range-checked before float rounding can hide a
violation. Exact signed zero is valid. Already rounded Python floats cannot
recover lost precision; decimal strings preserve the original numeric evidence.

## Roles, partial coverage and association

CENTER_BANDWIDTH/BOUNDS/PARTIAL preserve representation intent; absent components
remain partial. Width and bounds cannot both describe the interval. A center may
accompany bounds as an independent role. BOUNDS computes midpoint/span only,
never a SPW center. Mismatched bound references are retained with a method-side
notice and no interval; comparable reversed or collapsed bounds are errors.
NOMINAL/UNKNOWN center-width arithmetic retains that kind without scientific
approval. USABLE scalar width alone does not locate coverage, so no interval is
inferred. Bounds may record declared usable coverage but remain unvalidated.
Representative-window membership is checked only for comparable, nominal
intervals. Other interval semantics retain unresolved membership evidence.

For independently declared centers and nominal bounds, explicit equal frequency
references require `lower <= center <= upper`; the center need not be the
midpoint. Usable coverage does not impose this constraint. Missing references
produce `MISSING_EVIDENCE` on `PROPOSED`; known differing kinds or frames produce
`INCOMPATIBLE_REFERENCE` on `METHOD`, requiring conversion before direct
comparison. Both reasons can coexist and neither blocks spatial search.

No continuum qualifying count or line-match conclusion is computed here.
Enumeration completeness does not block search. Incomplete line lists explicitly
cannot support exhaustive negatives. Width qualification is implemented in the
rule layer; validation no longer emits an unconditional unimplemented-method
warning. A derived BOUNDS interval is available width evidence, whose semantics
are still interpreted by CONT-SETUP.

Sensitivity basis is AGGREGATE/NATIVE_CHANNEL/SMOOTHED/UNKNOWN. Scope is
SETUP/WINDOW/UNRESOLVED. WINDOW requires one existing ID; SETUP requires the actual
setup ID and is used for continuum, with optional contributor IDs. Missing scope
is preserved as UNRESOLVED; dangling IDs or incompatible scope/basis are errors.
AGGREGATE requires DIRECT_DECLARATION or CONVERT_FROM_REFERENCE to prevent
misinterpreting a reference RMS as an already-converted value. DIRECT_DECLARATION
does not require noise width or contributor list. When contributors are supplied,
unique valid subset or complete-window references are accepted by CONT-RMS. Conversion retains the reference
RMS and reports absent bandwidths/method; it produces no converted RMS.

LINE requests report a request-side missing-RMS notice for each listed window
without a WINDOW-scoped LINE sensitivity containing an RMS value. This does not
block spatial search or imply an exhaustive negative result. Association alone
does not establish RMS comparability; basis/context checks remain necessary and
RMS values are never copied between windows.

Sensitivity context accepts stokes_basis, polarization_basis, beam_context,
weighting_context, smoothing, spectral_averaging, velocity_convention and method.
Array context accepts description/origin. These are opaque, immutable provenance,
not validated computational evidence: any later beam/noise calculation must
validate them explicitly before use. An arbitrary method label is not approval.

Predicate fields: frequency/angular_resolution/spectral_resolution/sensitivity;
operators: <, <=, =, >=, >. One-sided predicates remain one-sided and never fill
requested observing parameters. Sensitivity basis uses the four RMS basis labels;
UNKNOWN is retained with a notice that the filter cannot be silently applied.
Predicate context (frequency_reference, reference_frequency,
bandwidth_used_for_sensitivity, origin) is retained as opaque provenance. No
predicate is translated to ArchiveQuerySpec or executed by this API. The separate
search-planning/candidate-search layers validate executable context and report
which filters were actually applied.

## Offline demonstration and tests

```bash
python examples/validate_proposed_observation.py
python -m pytest -q tests/unit/test_proposed_observation.py tests/integration/test_request_validation.py
```

The demo prints a report summary, not full historical object serialization. A
valid partial example exits 0 even with missing evidence; invalid input exits 1.
The unit tests cover coordinates, equivalent units, independent widths/roles,
mutation isolation, bad values, intervals, references, partial RMS, unsupported
units versus missing methods, modes and one-sided predicates. Integration tests
exercise the wire example, raw-input revalidation and invalid-output suppression.
Candidate retrieval, coherent source-context pairing and per-context provisional
rule evaluation are downstream layers documented in [candidate search](candidate_search.md),
[comparison contexts](comparison_contexts.md) and [rules](rules.md). This API
remains request-only and does not inherit those responsibilities.

## Line preparation (request model 2)

Optional `source_redshift` uses the same finite numeric input convention as other
request numbers (including decimal numeric text); Boolean and z <= -1 are errors,
even if LINE is not selected. Omitted/None stays missing, never zero. It is
preserved in raw and normalized reports. REST centers need z for
`nu_sky = nu_rest / (1+z)`; SKY centers are used directly. No frame transformation
or continuum representative-frequency fallback is performed.

Each listed line window must resolve exactly one LINE / WINDOW sensitivity to
prepare its RMS association. Multiple declarations produce an unresolved reason;
the validator does not pick the lowest RMS. A missing RMS is a preparation gap,
not a negative outcome. `spectral_resolution` now accepts m/s or km/s as well as
frequency units; `channel_spacing` remains a distinct frequency-width field.
The requested resolution can come from the linked sensitivity's existing
`smoothing_resolution` or the window's `spectral_resolution`. One is sufficient;
if both are supplied they must agree after conversion. Frequency widths are
interpreted at the derived sky center: `dv = 299792.458 * dnu_MHz/(1000*nu_GHz)`.
No rest-frame width transformation is invented. Quantities describe the planned
observed resolution; REST applies to the line center.

The preparation compares exact decimal spellings of canonical scalars, with no
epsilon; derived report values are finite floats. Disagreeing resolutions produce
CONFLICTING_PLANNED_RESOLUTIONS and no selected value. Unrepresentable derived
values remain null with a reason. Missing redshift, resolution, mode or RMS is
reported separately from malformed input; bounded spatial search can still run.
Noise bandwidth and channel spacing never replace spectral resolution. Validation version 6 removes obsolete line-evaluator/smoothing capability warnings.
An optional velocity noise bandwidth is retained as EVIDENCE, not used as the
planned resolution. Actual candidate-dependent computation belongs to the
[rule evaluator](rules.md#confirmed-archive-line-evaluation), not validation.

## Automatic retrieval (validation version 8)

[Automatic retrieval](automatic_retrieval.md) defines AUTO normalization, the
versioned bounded envelope, conflicting-radius errors and legacy compatibility.
The normalized radius describes retrieval only; scientific position methods
continue to use candidate evidence.
