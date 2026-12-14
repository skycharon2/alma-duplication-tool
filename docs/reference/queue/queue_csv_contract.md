# Current-Cycle Queue CSV Ingestion Contract v1

## Purpose

This document defines the production-ingestion boundary for the public ALMA
current-cycle duplication-check CSV. It translates the evidence established in
`notebooks/05_queue_csv_exploration.ipynb` into a versioned contract for the
Queue CSV client, parser, adapter, and reconstruction pipeline.

The Queue CSV is proposal-side evidence for observations that are still in the
observing queue. It is not an Archive table, a normalized relational export, or
an authoritative representation of every internal Science Goal or Scheduling
Block relationship.

The ingestion layer must preserve the file as delivered, validate its physical
and logical structure, normalize only documented quantities, and reconstruct
only relationships that are explicitly represented by source rows.

A malformed, partially adapted, or structurally incompatible Queue snapshot
must never support a negative duplication conclusion.

## Scope

The v1 ingestion contract is responsible for:

- recording source and snapshot provenance before parsing;
- preserving the source description, embedded dictionary, secondary header,
  operational header, raw values, and raw unit declarations;
- validating the versioned 79-column operational schema;
- assigning a stable internal identity to every physical source row;
- interpreting the 16 numbered SPW slots as aligned triples;
- distinguishing regular-SPW rows from spectral-scan rows;
- preserving spatial, spectral, sensitivity, array, and polarization evidence;
- normalizing documented units without overwriting their raw representation;
- deriving Queue-side sky-frequency intervals with explicit provenance;
- reconstructing spatial, spectral, and request components from observed rows;
- preserving exact export multiplicity; and
- reporting schema drift, unit conflicts, unsupported values, and failed
  consistency checks through structured issues.

The v1 ingestion contract does not:

- query the ALMA Science Archive;
- compare Queue rows with Archive candidates;
- apply Appendix A duplication thresholds;
- infer an official Science Goal, Scheduling Block, or execution identifier;
- infer authoritative TDM/FDM mode from bandwidth or resolution;
- reconstruct individual windows inside a spectral scan;
- align Queue velocity frames with Archive frequency frames;
- calculate HPBW mosaic overlap;
- convert requested `mJy` sensitivity into achieved `mJy/beam`; or
- classify moving or Solar System targets from names or zero coordinates.

Those operations belong to later shared-comparison and policy layers.

## Evidence snapshot

This section defines runtime provenance. Historical populations are linked below.

### Runtime provenance (client 2, parser 7)

Current version constants are maintained in
[`queue_csv_client.py`](../../../src/alma_duplicate/clients/queue_csv_client.py),
[`queue_csv.py`](../../../src/alma_duplicate/parsers/queue_csv.py) and
[`queue_reconstruction.py`](../../../src/alma_duplicate/queue_reconstruction.py).

Parser 7 retains the parser-5 exact-decimal checks before accepting values that
would underflow to floating-point zero. RA/Dec ranges are checked using the
original decimal value, so rounding cannot hide an out-of-range coordinate.
RA also requires its canonical float to remain in `[0, 360)` degrees: a valid
decimal just below 360 that rounds to `360.0` is rejected, not wrapped to zero
or clamped.
Exact zero (including signed zero) remains valid for fields that allow zero,
such as velocity and offsets. Existing blank/required-field rules are unchanged.
Failures retain the raw row, text and `INVALID_NUMERIC_VALUE` diagnostic and
follow the existing incomplete-result gate; this does not introduce partial
snapshot reconstruction. Parser 6 additionally recognizes the source-documented
`Mosaic = N/A` literal as `SINGLE_FIELD`, alongside the existing blank-with-zero-
offset single-field convention. Blank-with-nonzero offsets remains unresolved;
`Custom` and `Rectangle` remain mosaic evidence.

Queue reconstruction version 2 rejects duplicate `QueueRawRowId` values at its
public entry point before factorization, including iterable inputs. Equal
content with different source-row IDs remains distinct. Stored historical
parser/reconstruction versions are provenance and must not be rewritten.

Queue file reads do not establish when bytes were downloaded. The production
client records the following separate facts on every result, including decode
and layout errors:

| Field | Contract |
|---|---|
| `retrieved_at` | Caller-supplied actual retrieval time; unknown stays None |
| `parsed_at` | Start of this parse invocation; client clock, or explicit parser argument |
| `source_as_of` | Date parsed only from an explicit supported source-description declaration |
| `source_as_of_raw` | Uninterpreted date clause(s); full description also retained |
| `source_as_of_status` | PARSED, MISSING, INVALID, UNRECOGNIZED, AMBIGUOUS; NOT_PARSED for unprocessed direct snapshots |
| `snapshot_sha256` | SHA-256 of exact input bytes, independent of all timestamps |
| `source_url` | Caller-provided source location, preserved verbatim |
| `source_url_kind` | SOURCE_PAGE, DOWNLOAD_URL, or UNSPECIFIED |
| `captured_at` | Legacy field retained verbatim with unknown time semantics |
| `legacy_capture_status` | LEGACY_UNINTERPRETED when captured_at is provided; otherwise NOT_PROVIDED |
| `provenance_version` | 2 |

The default known duplications URL is labelled SOURCE_PAGE. Custom URLs are
UNSPECIFIED unless explicitly labelled; a `.csv` suffix is not evidence of
the URL's role. New retrieval/parse timestamps require timezone-aware datetime
values and retain the supplied timezone. No time is derived from a filename,
file mtime, checksum or source date. The historical exploration's retrieval
date below is not injected into runtime results and has no invented time of day.

Source dates support `as of YYYY Month D` with full English month names and
`as of YYYY-MM-DD`, terminated by a period or line end. Calendar-invalid dates
stay INVALID, unsupported declarations UNRECOGNIZED, absent declarations MISSING,
and multiple declarations AMBIGUOUS. These are provenance diagnostics and do
not weaken or replace the existing CSV completeness gates.

Compatibility: `captured_at=` remains accepted by the client and parser, but
is never defaulted from the clock or automatically copied to `retrieved_at`.
Old client versions sometimes populated it at parse time. Migrating a known
download timestamp requires independent confirmation and explicit `retrieved_at=`.
Legacy values, including naive datetimes, remain uninterpreted. When both old
and new parameters are provided, they remain separate facts.

`QueueCsvClient.load(path, retrieved_at=known_time)` and `parse_bytes` always
record a fresh parsed_at from the client clock. The source-neutral parser
accepts explicit parsed_at for deterministic testing/replay; otherwise it uses
the current UTC time. Re-reading the same bytes with the same supplied retrieval
provenance preserves checksum, source date, raw rows and metadata; only parsed_at
changes. With no supplied retrieval time it stays None on every read. The client
does not itself retain retrieval metadata between instances or write a manifest.
`QueueSnapshotStore` provides explicit disk persistence separately: source bytes
and acquisition facts are published before parsing; each reparse writes a new
summary. Historical reads do not invoke the parser. See
[Queue snapshot storage](queue_snapshot_store.md) for the versioned format,
integrity checks, and limits of historical summaries.

Notebook 05's existing mtime display is a historical local-file observation,
not a source of runtime retrieved_at. Its historical outputs are not rewritten.

### Historical reference

Notebook 05's source dates, checksum, sample counts and duplicate statistics are
maintained in the [pinned snapshot register](../../evidence/exploration_snapshots.md#queue-pinned-snapshot).
Compatible new snapshots may change populations; they still need their own
provenance and the same ingestion gates.

## Physical file layout

The file contains source description, embedded dictionary, operational header,
secondary header/unit row and data records. Their recorded line numbers are
[historical layout evidence](../../evidence/exploration_snapshots.md#queue-physical-line-layout),
not fixed offsets in the parser contract.

The parser must identify sections by structural anchors and then validate their
positions. It must not assume that an arbitrary future file always begins its
operational table on line 40.

Required anchors include:

```text
Column Heading,Units,Description
```

and an operational header containing the complete versioned column set,
including:

```text
Project Code
Target Name
RA
Dec
Ref.Frequency
SPS Start Freq.
Freq SPW 1
Bandwidth SPW 1
Spec.Res. SPW 1
```

CSV parsing must use standard CSV quoting rules. The checksum is calculated
from the original bytes before decoding. UTF-8 with an optional byte-order mark
is accepted. Pandas must not be the source-of-truth ingestion boundary because
implicit NA, boolean, and numeric coercion can alter raw evidence.

## Operational schema

### Scalar columns

The operational table begins with 31 scalar or conditionally populated
columns:

```text
Project Code
Target Name
RA
Dec
RA_HMS
Dec_DMS
Long Offset
Lat Offset
Velocity
Vel. Frame
Vel. Convention
Mosaic
Mos. Length
Mos. Width
Mos. PA
Mos. Spacing
Mos. Coord.
Band
Req. Ang. Res.
Req. LAS
Use 7-m?
Use TP?
Polarization
Ref.Frequency
Ref.Freq.Width
Req.Sensitivity
Is Sky Freq?
SPS Start Freq.
SPS End Freq.
SPS Bandwidth
SPS Spec. Res.
```

### Numbered SPW columns

The remaining 48 columns reserve 16 numbered SPW slots for three aligned
properties:

```text
Freq SPW 1 ... Freq SPW 16
Bandwidth SPW 1 ... Bandwidth SPW 16
Spec.Res. SPW 1 ... Spec.Res. SPW 16
```

The physical column order groups values by property. The logical structure
groups them by slot number:

```text
SPW N = Freq SPW N
      + Bandwidth SPW N
      + Spec.Res. SPW N
```

The 48 columns therefore represent 16 aligned triples, not 16 frequencies ×
16 bandwidths × 16 resolutions and not an observed relationship between every
spatial and spectral component.

All 79 baseline operational columns remain required. Parser 7 additionally
accepts optional `standAlone_ACA`, preserving its raw token for the versioned
[row-beam resolver](queue_common.md); empty/invalid values remain unresolved in
that rule, and every other unexpected column remains an error.
All 79 baseline operational columns are required schema columns. Individual values may
be blank only where the field's row-level semantics permit it.

## Embedded dictionary and secondary header

The source exposes field documentation in two representations:

1. the embedded three-column dictionary; and
2. the row immediately below the operational header.

The second representation is not a pure unit row. For `Mos. Coord.`, its token
is `Ref. Sys.`, which continues the field name `Mos. Coord. Ref. Sys.` rather
than declaring a unit. The production model must therefore call this the
`secondary_header_row` and classify each nonblank token as one of:

```text
UNIT
HEADER_CONTINUATION
UNEXPECTED
```

Blank tokens remain blank evidence and are not rewritten as a unit category.

The parser must preserve both source representations even after resolving them
to a canonical field name or unit.

## Known schema and unit discrepancies

Notebook 05 established seven explicit differences between the embedded
dictionary and operational table:

| Topic | Embedded dictionary | Operational representation | v1 handling |
|---|---|---|---|
| SPS bandwidth unit | `[MHz]` | `[GHz]` | Preserve both; normalize the pinned schema as MHz with a structured warning |
| Velocity unit spelling | `[km/s]` | `[kms/s]` | Normalize to `km/s`; preserve both raw strings |
| Mosaic datatype | `[boolean]` | `Custom`, `Rectangle`, or blank | Treat as a categorical value, never a boolean |
| `standAlone_ACA` | Present | Absent in pinned snapshot; optional in parser 7 | Preserve raw operational evidence if supplied; dictionary presence alone is not source status. Versioned beam inference is separately recorded; absence never fabricates a standalone value. |
| SPW resolution template | `Spec.Res SPW [N]` | `Spec.Res. SPW N` | Use an explicit template alias |
| Mosaic reference-system field | `Mos. Coord. Ref. Sys` | `Mos. Coord.` plus `Ref. Sys.` | Join only at the metadata layer; preserve both source tokens |
| Requested LAS spelling | `Req.LAS` | `Req. LAS` | Use an explicit alias |

These mappings are versioned contract decisions, not general fuzzy matching.
Unknown near-matches must produce schema drift rather than being guessed from
string similarity.

### SPS bandwidth decision

The [pinned SPS example and numerical reasoning](../../evidence/exploration_snapshots.md#queue-sps-bandwidth-evidence)
support the schema-specific MHz interpretation below.

For the pinned schema, the parser therefore uses MHz as the normalized unit
while retaining:

- the dictionary declaration;
- the secondary-header declaration;
- the raw numeric value;
- the chosen normalized unit;
- the resolution method; and
- a `CONFLICTING_UNIT_DECLARATION` warning.

A future change in either declaration must be revalidated. It must not silently
inherit this evidence-based resolution.

This is an ingestion decision for the pinned snapshot, not an official ALMA
unit declaration. Until the unit is confirmed by the supervisor or ALMA
Helpdesk, later comparison code must retain the conflict status and must not
present SPS-bandwidth-dependent policy results as authoritative.

## Field semantics and canonical units

### Identity, coordinate, and spatial fields

| Operational field | Canonical type | Canonical unit | Row-level interpretation |
|---|---|---|---|
| `Project Code` | text | — | Proposal/project label; required, but not a raw-row key |
| `Target Name` | text | — | Raw target label; not a physical-target identifier |
| `RA`, `Dec` | float | deg | Decimal coordinates; zero is a valid source value and is not missing |
| `RA_HMS`, `Dec_DMS` | text | — | Source-formatted coordinate evidence |
| `Long Offset`, `Lat Offset` | float | arcsec | RA/Dec or galactic offsets according to mosaic reference system |
| `Mosaic` | category | — | `Custom`, `Rectangle`, or blank in the pinned snapshot |
| `Mos. Length`, `Mos. Width` | float | arcsec | Rectangle geometry when applicable |
| `Mos. PA` | float | deg | Rectangle position angle |
| `Mos. Spacing` | float | arcsec | Requested mosaic spacing |
| `Mos. Coord.` | text | — | Mosaic coordinate reference system; blank, `ICRS`, or `galactic` observed |
| `Band` | text | — | Raw ALMA band label, such as `ALMA_RB_06` |

The embedded dictionary uses the quote-symbol notation `["]` for angular
offset and mosaic-size fields. The operational secondary header makes the
intended unit explicit as arcseconds. Both source forms remain available.

### Velocity, request, and sensitivity fields

| Operational field | Canonical type | Canonical unit | Row-level interpretation |
|---|---|---|---|
| `Velocity` | float | km/s | Coordinate defined by the declared convention; not one generic physical-speed field |
| `Vel. Frame` | category | — | `lsrk`, `hel`, and `topo` observed |
| `Vel. Convention` | category | — | `RADIO`, `OPTICAL`, and `RELATIVISTIC` observed |
| `Req. Ang. Res.` | float | arcsec | Requested angular resolution |
| `Req. LAS` | float | arcsec | Requested largest angular scale; non-negative, with source `0.0` preserved without assigning policy semantics |
| `Use 7-m?` | boolean | — | Proposal requests the ACA 7-m array |
| `Use TP?` | boolean | — | Proposal requests Total Power |
| `Polarization` | category | — | Raw proposal-side polarization request |
| `Ref.Frequency` | float | GHz | Reference frequency for requested sensitivity |
| `Ref.Freq.Width` | float | MHz | Independent bandwidth/smoothing width for requested sensitivity |
| `Req.Sensitivity` | float | mJy | User-requested RMS evidence; not achieved Archive sensitivity |
| `Is Sky Freq?` | boolean | — | Whether SPW/SPS source frequencies are already sky frequencies |

`Req.Sensitivity` must remain `mJy`. The ingestion layer must not append
`/beam`, convert it to an Archive sensitivity field, or label it achieved RMS.

### Spectral fields

| Operational field | Canonical type | Canonical unit | Population rule |
|---|---|---|---|
| `SPS Start Freq.` | float | GHz | Required only for a spectral-scan row |
| `SPS End Freq.` | float | GHz | Required only for a spectral-scan row |
| `SPS Bandwidth` | float | MHz | Per-window scan bandwidth under the v1 evidence resolution |
| `SPS Spec. Res.` | float | MHz | Scan spectral resolution |
| `Freq SPW N` | float | GHz | Central frequency for regular SPW N |
| `Bandwidth SPW N` | float | MHz | Full bandwidth for regular SPW N |
| `Spec.Res. SPW N` | float | MHz | Spectral resolution for regular SPW N |

Raw and canonical units are both part of the ingested evidence. A production
quantity retains the raw token, parsed raw numeric value, embedded-dictionary
unit, physical secondary-header token, canonical value and unit, and a
unit-interpretation status. For the known SPS conflict this makes the
dictionary-based MHz decision explicit instead of making `1000.0 [GHz]`
appear to have been silently converted. Conversion must never overwrite source
strings.

## Raw-row identity and preservation

One operational data record becomes one `RawQueueRow`. Its internal identity
is scoped to the exact snapshot:

```text
(snapshot_sha256, physical_start_line)
```

If a valid quoted CSV record spans multiple physical lines, the parser also
records the ending line, but the starting physical line remains part of the
identity.

Every raw row preserves:

- all 79 source values as strings;
- source column order;
- physical line provenance;
- snapshot checksum;
- a deterministic content fingerprint;
- parser and schema versions; and
- any row-scoped issues.

The content fingerprint is diagnostic evidence, not identity. Exact duplicate
exports retain distinct raw-row IDs and distinct observed associations. A
summary may group identical fingerprints and report their multiplicity, but it
must retain all contributing source lines.

## Regular SPW representation

For each slot `N` from 1 through 16, the three aligned fields must be either:

```text
all blank
```

or:

```text
all populated and numerically valid
```

A partially populated triple is `PARTIAL_SPW_TRIPLE` and prevents the file
from being treated as a complete policy input.

Populated slots are retained with their source numbers. If a future row
contains slots 1, 2, and 4 while slot 3 is blank, the parser must preserve
1, 2, and 4 and report `NONCONTIGUOUS_SPW_SLOTS`; it must not renumber slot 4.

Historical slot occupancy is recorded in the
[SPW snapshot](../../evidence/exploration_snapshots.md#queue-spw-occupancy). All reserved
slots remain valid schema fields regardless of the pinned sample occupancy.

## Spectral-scan representation

The four SPS fields form one separate spectral representation. They must be
either all blank or all populated.

Each row must satisfy exactly one of:

```text
regular SPW fields populated and SPS fields blank
```

or:

```text
SPS fields populated and all regular SPW fields blank
```

See [historical representation counts](../../evidence/exploration_snapshots.md#queue-spectral-representation-counts)
for the pinned file; these are not required population counts.

The SPS range is not expanded into synthetic ordinary SPWs. The CSV does not
provide the individual scan-window centres, number, spacing, or overlap
required to reconstruct those windows authoritatively. The normalized model
therefore uses a tagged union such as:

```text
QueueSpectralSetup.evidence: RegularSpwEvidence | SpectralScanEvidence
```

and records spectral-scan window expansion as unavailable.

## Spatial interpretation

The spatial signature is scoped to the raw project, target, and band context
and preserves at least:

```text
RA
Dec
Long Offset
Lat Offset
Mosaic
Mos. Length
Mos. Width
Mos. PA
Mos. Spacing
Mos. Coord.
```

Notebook 05 selected `1e-6 arcsec` as the zero-classification tolerance for
offsets and mosaic geometry. This tolerance determines whether a value is
effectively zero for classification; it does not round, replace, or hash the
raw value.

The [spatial census](../../evidence/exploration_snapshots.md#queue-spatial-census) records
the historical evidence at this tolerance.

The ingestion interpretation is:

- `Mosaic` is categorical, not boolean;
- blank `Mosaic` does not prove that all offsets or geometry are zero;
- repeated rows do not create new spatial components; and
- aggregate rectangle geometry is not silently expanded into pointings.

Unknown future mosaic categories must be preserved and reported rather than
coerced into one of the current categories.

## Frequency and velocity normalization

`Is Sky Freq?` determines how SPW and SPS source frequencies are interpreted.
If it is true, the source frequency is already a sky frequency in the row's
declared context. If it is false, the source frequency is a rest frequency and
the Queue-side observed frequency is derived from `Velocity`, `Vel. Frame`, and
`Vel. Convention`.

With `c = 299792.458 km/s` and `beta = v/c`, the v1 Queue-side conversions are:

```text
RADIO:
    observed = rest * (1 - beta)

OPTICAL:
    observed = rest / (1 + beta)

RELATIVISTIC:
    observed = rest * sqrt((1 - beta) / (1 + beta))
```

The mathematical domains are validated per convention:

```text
RADIO:        beta < 1
OPTICAL:      1 + beta > 0
RELATIVISTIC: abs(beta) < 1
```

An optical convention value may numerically exceed `c` because it commonly
represents the coordinate `cz`; it must not be rejected by a generic physical
speed check.

Every derivation preserves:

- raw frequency and unit;
- raw velocity and unit;
- velocity frame;
- velocity convention;
- declared sky/rest status;
- derived sky frequency;
- Doppler factor;
- formula/convention;
- derivation version; and
- validation status.

For a rest-frequency row, only the SPW centre is Doppler converted. The
`Bandwidth SPW N` value is a nominal correlator bandwidth: it is converted from
MHz to GHz, but is not multiplied by the centre-frequency Doppler factor.
`Spec.Res. SPW N` is likewise preserved in its declared MHz unit; no Doppler
scaling is applied without an authoritative source definition.

```text
doppler_factor = derived_sky_frequency / source_frequency
nominal_bandwidth_ghz = bandwidth_mhz / 1000
nominal_lower = derived_sky_frequency - nominal_bandwidth_ghz / 2
nominal_upper = derived_sky_frequency + nominal_bandwidth_ghz / 2
```

The model retains the source `bandwidth_mhz` quantity and the normalized
`nominal_bandwidth_ghz` separately from the derived sky centre. A compatibility
property named `sky_bandwidth_ghz` returns the same unscaled nominal width; it
must not be interpreted as a Doppler-derived quantity.

Scientific coverage also carries a separately derived usable width. The
finite mapping is reproduced from `getUsableBandwidth()` in the portal-
provided `plotobs_cycle13.py` v1.3.1 script and is versioned as
`cycle13-portal-plotobs-v1.3.1-v2`. The portal describes that script as
user-contributed, distributed as-is, and not an official supported ALMA
product. It is therefore traceable derived evidence, not yet an authoritative
project policy:

| Nominal MHz | Usable MHz |
|---:|---:|
| 62.5 | 58.6 |
| 125 | 117.2 |
| 250 | 234.4 |
| 500 | 468.8 |
| 1000 | 937.5 |
| 1875 | 1875 |
| 2000 | 1875 |

Usable bounds are centred on the same derived sky frequency. They are not
Doppler-scaled. Nominal inputs are matched with the script's `1e-4 MHz`
tolerance. Values already equal to a usable width are recognized with its
`0.1 MHz` tolerance. Each result records `NOMINAL_MAPPED`, `ALREADY_USABLE`, or
`UNRECOGNIZED`. Recognition of an already-usable value preserves its source
width; it does not round upward to the table value. Unknown mappings retain
the typed row and nominal interval, emit `USABLE_BANDWIDTH_UNAVAILABLE`, and
set all three usable width/bound fields to `None`. Consumers must check for
missing usable coverage before performing arithmetic or formal comparison.

`Is Sky Freq? = True` permits missing, unused velocity/frame/convention
fields. Rest-frequency conversion still requires these fields; malformed
supplied numeric values remain errors. A reference frequency numerically
outside derived sky coverage emits
`REFERENCE_FREQUENCY_ASSOCIATION_UNVERIFIED` as a warning because its reference
has not been established. Successful reconstruction does not establish
cross-source comparability or a formal duplication decision.

Every successfully derived SPW currently carries
`PENDING_ARRAY_PROCESSOR_CONFIRMATION`. This is ingestion-level provenance: the
CSV itself does not establish one universal source-native processor interpretation
for every requested 12-m, 7-m, and TP context. It is not a blanket gate on all
downstream Queue science.

Versioned downstream contracts may adopt the derived usable-width evidence
within an explicitly bounded scientific scope. The current
[Queue continuum](queue_continuum.md) and
[Queue LINE](queue_line_pairing.md) contracts do so with their own applicability,
provenance and completeness gates; the
[mode adapter](queue_mode_adapter.md) owns its separate scoped processor/mode
interpretation. Unsupported or unresolved array/processor cases remain unknown
rather than inheriting a universal mapping.

The historical question of whether the `plotobs_cycle13.py` mapping applies
uniformly to every requested array remains part of the provenance behind these
bounded decisions; it is not a current prerequisite for enabling the delivered
formal Queue methods in their documented scope.

Nominal bounds remain available for conservative discovery. The reference-frequency
diagnostic uses a numerical boundary tolerance of `1e-12 GHz`. Values outside
every derived nominal interval produce a warning; they do not exclude the row
while its reference remains unverified. Historical results are recorded in the
[reference-frequency check](../../evidence/exploration_snapshots.md#queue-reference-frequency-consistency).

This is an internal Queue consistency check. It does not prove that the derived
frequency is already in the same reference frame as an Archive candidate.
Archive/Queue frame alignment remains a comparison-layer requirement.

## Requested-sensitivity semantics

The three proposal-side fields form one inseparable requested-sensitivity
record:

```text
Ref.Frequency [GHz]
Ref.Freq.Width [MHz]
Req.Sensitivity [mJy]
```

The sensitivity triple belongs to spectral/setup evidence, not target identity.
`Ref.Freq.Width` remains an independent request value: the parser must not
recompute it from SPW bandwidth or resolution. The
[reference-width census and SPS example](../../evidence/exploration_snapshots.md#queue-requested-sensitivity-evidence)
preserve the numerical evidence supporting this distinction.

Requested Queue sensitivity and estimated Archive sensitivity must remain
separate evidence types until the rule layer defines an approved smoothing and
unit-comparison method.

## Reconstruction and observed associations

Only complete ingestion enters reconstruction. The [current data model](../assessment/data_model.md#queue-row-associations)
owns Queue component identities, row associations and cardinality invariants.
A context uses a real `QueueRowAssociation`; factored components are never
combined into unobserved pairs. [Historical counterexamples](../../evidence/exploration_snapshots.md#queue-sparse-associations)
remain available independently of the current object contract.

## Component signatures

The [signature contract](../assessment/data_model.md#component-signatures) defines exact-raw-value
identity and order independence. Unit conversion below never changes identity
by rounding normalized values.

## Missing and categorical values

Empty source strings are preserved before interpretation. Their meaning is
field-specific:

- blank SPS fields are expected on a regular-SPW row;
- blank regular-SPW fields are expected after the last populated slot and on
  an SPS row;
- blank mosaic label is a current category, not automatically missing spatial
  evidence;
- blank mosaic reference system is permitted where no source value is given;
- zero coordinates, offsets, or geometry values are numeric values, not
  missing values;
- `Req. LAS = 0.0` is valid source evidence in the pinned snapshot; ingestion
  preserves it and leaves any sentinel or policy meaning to a later contract;
  and
- absent operational `standAlone_ACA` cannot be reconstructed from its
  dictionary description.

Boolean parsing accepts only the versioned source literals `True` and `False`
after surrounding whitespace handling. Unknown literals are preserved and
reported. Category parsing preserves unknown future values and never silently
maps them by substring or capitalization heuristics.

## Result and issue contract

The Queue client exposes immutable status and issue objects. The
minimum ingestion statuses are:

| Status | Meaning | May enter reconstruction? |
|---|---|---:|
| `COMPLETE` | Compatible schema and all required consistency gates passed without warnings | Yes |
| `COMPLETE_WITH_WARNINGS` | Compatible and complete; known non-destructive discrepancies are preserved | Yes |
| `ERROR` | Layout, schema, required value, or scientific consistency validation failed | No |

The pinned snapshot is expected to be `COMPLETE_WITH_WARNINGS` because the SPS
bandwidth source declarations conflict even though the v1 evidence resolution
permits normalization.

At minimum, structured issues distinguish:

```text
LAYOUT_NOT_FOUND
DUPLICATE_COLUMN
MISSING_REQUIRED_COLUMN
UNEXPECTED_COLUMN
ROW_WIDTH_MISMATCH
INVALID_NUMERIC_VALUE
INVALID_BOOLEAN_VALUE
UNSUPPORTED_CATEGORY
PARTIAL_SPW_TRIPLE
NONCONTIGUOUS_SPW_SLOTS
PARTIAL_SPS_RECORD
MIXED_REGULAR_AND_SPS
MISSING_SPECTRAL_REPRESENTATION
CONFLICTING_UNIT_DECLARATION
REFERENCE_FREQUENCY_ASSOCIATION_UNVERIFIED
SCHEMA_DRIFT
```

[`QueueParseIssue`](../../../src/alma_duplicate/domain/queue.py) records diagnostic
kind, severity and message, with optional `row_id`, `column`, `slot_number`
and `raw_value`. Issues that do not refer to a particular row may have no
`row_id`.

Snapshot identity and parser/schema versions come from the containing
`QueueCsvParseResult` and its `snapshot`; they are not fields of each issue.
When exporting an issue independently, retain a reference to that containing
result/source record so its provenance remains recoverable. A standalone issue
must not be treated as a complete snapshot provenance record.

`REFERENCE_FREQUENCY_OUTSIDE_COVERAGE` remains a compatibility enum name;
the current parser emits `REFERENCE_FREQUENCY_ASSOCIATION_UNVERIFIED` warnings
for reference associations it cannot verify. This is not a confirmed exclusion.
The list above is a diagnostic overview, not an exhaustive enum copy; see
[`QueueIssueKind`](../../../src/alma_duplicate/domain/queue.py) for the complete vocabulary.

Raw rows and available diagnostics may be retained for an `ERROR` result, but
the result is not complete and cannot support candidate absence or enter the
policy pipeline.

## Schema-drift policy

Schema validation uses the declared operational header, not keys inferred from
the first data row. This allows the client to validate even a syntactically
valid zero-data snapshot.

The v1 policy is:

| Change | Handling |
|---|---|
| Missing required operational column | `ERROR` |
| Duplicate operational column | `ERROR` |
| Row width differs from declared header | `ERROR` |
| New unrecognized column | Preserve the header and return `ERROR / SCHEMA_DRIFT` pending review; do not guess semantics |
| Reordered known columns | Read by declared name, preserve source order, and return `COMPLETE_WITH_WARNINGS` if no semantic information is lost |
| Changed source unit | Preserve both metadata sources and return `ERROR / SCHEMA_DRIFT` unless the exact conflict has a versioned resolution |
| New category value | Preserve the raw value; return `ERROR` when required normalization is impossible, otherwise retain an explicit `UNKNOWN` value with a warning |
| Changed SPW numbering/template | Return `ERROR / SCHEMA_DRIFT`; do not renumber or fuzzy-match |

An unknown field or changed unit is never silently ignored merely because the
current parser does not yet use it for policy decisions.

## Capability boundary

A complete Queue parse does not imply that every future duplication rule is
decidable. The parsed batch must expose unavailable capabilities separately
from ingestion completeness.

The pinned schema does not provide:

- authoritative per-SPW TDM/FDM mode;
- a stable Science Goal, Scheduling Block, or spectral-setup identifier;
- an explicit moving-object or Solar-observation flag;
- an ephemeris identity;
- individual spectral-scan window centres or spacing; or
- a completed Archive/Queue reference-frame mapping.

Missing capabilities must not be filled by target-name heuristics, bandwidth
thresholds presented as correlator mode, or undocumented Web endpoints.

Bandwidth-based continuum criteria and formal Queue LINE evaluation are defined
by their downstream versioned rule contracts; they do not turn this ingestion
layer into authoritative source-native TDM/FDM telemetry. The current
[Queue continuum](queue_continuum.md), [Queue LINE](queue_line_pairing.md) and
[mode adapter](queue_mode_adapter.md) define the supported bounded
interpretations and failure behavior. Outside those scopes, unavailable mode or
processor evidence remains explicit and must not be guessed.

## Production pipeline boundary

The implemented ingestion/reconstruction flow is:

```text
source bytes (read transiently and fingerprinted)
    -> QueueSnapshot
    -> RawQueueRow collection
    -> typed Queue row projection
    -> QueueSpatialComponent
    -> QueueSpectralSetup
    -> QueueRequestContext
    -> observed QueueRowAssociation
    -> QueuePipelineBatch
```

Normalization and reconstruction may run only when the full ingestion result
is complete. The raw snapshot, raw rows, unit evidence, issues, and derivation
provenance remain reachable from the final batch.

Queue reconstruction remains separate from Archive reconstruction. The implemented
[comparison builders](../assessment/comparison_contexts.md) consume completed source batches
without forcing either source into the other's raw schema. They construct
unfiltered contexts, not candidate-search or formal-assessment results.

The v1 implementation is split across these source-independent boundaries:

| Responsibility | Module |
|---|---|
| Versioned columns, aliases, units, and tolerances | `alma_duplicate.queue_csv_contract` |
| Raw-byte parsing and typed row projection | `alma_duplicate.parsers.queue_csv` |
| Queue-side Doppler and interval derivation | `alma_duplicate.queue_normalization` |
| Observed-association reconstruction | `alma_duplicate.queue_reconstruction` |
| Local snapshot read boundary | `alma_duplicate.clients.queue_csv_client` |
| Completeness gate and pipeline batch | `alma_duplicate.clients.queue_csv_adapter` |

## Offline test boundary

Ordinary unit and integration tests must be deterministic and network-free.
They require:

- a small local CSV fixture preserving the full physical layout;
- all 79 operational columns;
- the mixed secondary header/unit row;
- regular rows with multiple numbered SPWs;
- one complete SPS row;
- an exact-content duplicate with distinct source lines;
- a sparse spatial–spectral pairing example;
- custom centre and offset examples;
- a rectangle example; and
- explicit malformed cases for partial SPWs, partial SPS, mixed spectral
  representations, row-width errors, and schema drift.

The central sparse-association test must demonstrate that two spatial and two
spectral components represented by two source rows produce two associations,
not four.

Expected counts for the optional acceptance fixture are recorded with its
[historical snapshot](../../evidence/exploration_snapshots.md#queue-full-snapshot-regression-expectations).

The complete public snapshot does not need to become the only CI fixture. Its
checksum and counts are snapshot-specific and will change when ALMA publishes
a new queue export.

The optional full-snapshot acceptance test is run with:

```bash
ALMA_QUEUE_CSV_SNAPSHOT=/absolute/path/to/duplication-check.csv \
python -m pytest -q tests/acceptance/test_queue_csv_snapshot.py
```

## Versioning

The following versions are independent:

- Queue schema-contract version;
- parser version;
- unit-normalization version;
- frequency-derivation version;
- usable-bandwidth-derivation version;
- spatial-signature version;
- spectral-signature version; and
- reconstruction version.

The schema-contract version changes when required columns, aliases, source
unit interpretation, or population rules change. Algorithm versions change
when the implementation changes without redefining the source schema.

Every newly downloaded cycle or replacement snapshot must record a checksum,
retrieval time when known, separate parse time, source description and date,
field dictionary, operational header,
secondary header, and validation result. New evidence may extend this
contract, but it must not retroactively change the preserved interpretation of
an earlier snapshot without an explicit migration.

## Closure decision

Notebook 05 provides sufficient evidence for Queue CSV ingestion and
reconstruction v1. The production implementation now enforces this contract
with offline unit/integration fixtures and an optional pinned-snapshot
acceptance test.

Remaining questions about authoritative correlator mode, moving objects,
spectral-scan expansion, Archive-frame alignment, mosaic overlap, and
sensitivity comparison are real policy or cross-source limitations. They are
not reasons to continue broad CSV structure exploration or to weaken raw-data
preservation and association safety.


## Current assessment beam inference

[Queue common](queue_common.md) consumes the typed row using
`QUEUE_ARRAY_BEAM_INFERENCE_3`. Consistent operational standalone status has
priority; conflicting standalone true/Use 7-m false remains unresolved. Absent
fields use Use 7-m? and the fixed band/AR table; TP never supplies a diameter. The resolver recognizes source band labels such as `ALMA_RB_06` without
changing their raw values. MIX means two assessment hypotheses for one source
row. It does not alter parser grouping, signatures, row IDs or CSV snapshots.

## Current TP interpretation (2026-10-16)

The [supervisor clarification](../../evidence/single_point_tp_exclusion_decision_2026-10-16.md) supersedes TP-derived D12 hypotheses in the earlier version-2 discussion. Current profile is `QUEUE_ARRAY_BEAM_INFERENCE_3`; raw CSV parsing is unchanged.
