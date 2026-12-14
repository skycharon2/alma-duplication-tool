# Automatic retrieval scope

Fixed Single Pointing browser requests default to
`search_options.radius_mode = "AUTO"`. The search plan records the retrieval
policy `auto_fixed_single_2`. A proposed fixed ICRS Mosaic uses the
[OT pointing workflow](unified_browser_assessment.md) instead.

## Request compatibility

```json
{"radius_mode": "AUTO", "sources": ["ARCHIVE", "QUEUE"], "result_limit": 20}
```

Omit `radius` (or supply null) with AUTO. A non-null radius is a diagnosed
`AUTO_RADIUS_CONFLICT`, never silently discarded. Missing `radius_mode` means
EXPLICIT in the backend: old radius requests retain their conversions and
region/point-cone selection. EXPLICIT still needs a valid radius to search.
Unknown modes are invalid. Browser POSTs from the older form that contain a
radius continue to use EXPLICIT; fresh forms use AUTO without a radius input.

AUTO requires fixed single-point ICRS coordinates and a selected source.
It does not infer a scientific frequency from missing inputs. Solar observations
are exempt and moving-target assessment remains unsupported.

AUTO cannot be combined with legacy request-beam or Queue candidate-beam
selection. Configuration conflicts are rejected before source providers run.
Existing replay manifests must match the actual mode, radius and complete ADQL;
a legacy centre-only query cannot satisfy the current combined AUTO query.

## Archive: centre cone and Mosaic footprints

The envelope is the largest candidate half-power radius within the supported
profile: candidate frequency at least 35 GHz and aperture diameter at least 7 m.
The existing beam model is `FWHM = 1.13 c / (frequency × diameter)` in radians.
The [official beam explanation](https://help.almascience.org/kb/articles/how-do-i-model-the-alma-primary-beam-and-how-can-i-use-that-model-to-obtain-the-sensitivity-pr)
describes the coefficient; **35 GHz is this retrieval policy's declared lower
bound**, not a value inferred for missing candidate metadata.

`R = FWHM(35 GHz, 7 m) / 2`, rounded outward to `0.0396119023 deg`
(about `142.603 arcsec`). Because the radius decreases with frequency and
aperture, this encloses the half-power discs for 7-m and 12-m candidates within
that profile. TP contributes no position/beam branch under the current
[single-point decision](../../evidence/single_point_tp_exclusion_decision_2026-10-16.md).
Retrieval can return TP metadata. The [current exclusion rule](../../evidence/tp_duplication_exclusion_2026-11-13.md)
keeps confirmed TP-only records out of assessment.

TAP retrieves rows whose centres fall inside the cone **or** whose identified
Mosaic footprint (`is_mosaic = 'T'`) intersects a 0.002 arcsec circle around
the proposed position. The [discovery margin](../../development/single-point-mosaic/step02_discovery.md)
applies only to retrieval. LINE, continuum and mixed intents use the same search
area regardless of display limits.

For a proposed single pointing, the [position test](../../development/single-point-mosaic/step03_position.md)
checks the target against each identified Mosaic candidate’s own `s_region`.
For a [proposed mosaic](../../mosaic_s_region_position.md), more than 50% of the
proposed pointing centres must fall within the same candidate’s coverage.
The calculation counts pointing centres. It does not measure the area of overlap.

**Coverage limits:** The cone alone cannot guarantee retrieval for missing
centres or for lower or unknown frequencies outside the supported profile.
Outside the cone, unidentified mosaics and missing or invalid footprints can
also leave candidates undiscovered. Results cannot establish a search-wide
absence of duplication.

## Queue: the supplied file

AUTO loads the whole supplied CSV through the existing parser and reconstructs
all valid contexts, with no radius prefilter. Missing frame/beam evidence and
large separations do not remove contexts at this stage. Malformed files retain
the existing failure behavior; AUTO does not bypass source validation.

Explicit API scalar predicates can still filter contexts and are recorded in
the plan. The browser supplies none. Candidate-specific position, array branches
and other scientific criteria are evaluated separately from retrieval.
The [browser](unified_browser_assessment.md) checks supported Single Field,
Custom Pointing and Rectangular Mosaic candidates independently for each
supported array. [Total Power data](../../evidence/tp_duplication_exclusion_2026-11-13.md)
remain in source records and are excluded from duplication assessment.

## Limits, audit and display

- `result_limit` limits display only; all retained contexts are assessed and all
  linked retained Archive Members remain eligible for AQ retrieval.
- TAP overflow/count mismatch/failure remains unavailable or incomplete source
  evidence. The assessment does not shrink the cone, retry with a smaller scope,
  substitute replay, or accept a partial catalogue as complete.
- Report `request.raw_search_options` retains AUTO without invented raw radius;
  `request.search_options.radius` stores the resolved radius in degrees.
- `plan.retrieval_policy` records the method, numerical envelope, strategies and
  limitations. Existing source provenance records actual ADQL, counts and status.
- The report page renders its stored scope, including when opened later with a
  different server configuration. JSON, request and inspection downloads remain
  the original artifacts of that run. Historical explicit reports need no edit.

Offline tests cover envelope bounds, malformed/conflicting modes, legacy
compatibility, display independence, TAP-to-AQ binding, incomplete retrieval,
Queue retention, browser downloads and saved report rendering. The earlier
[real LINE smoke](../../evidence/live_browser_line_aq_smoke_2026-10-05.md) used an explicit
radius and is not live validation of this new AUTO policy.
