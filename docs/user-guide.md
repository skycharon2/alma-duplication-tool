# Checking a proposed observation

Open the tool on the server provided by your group or follow the
[local installation steps](../README.md#run-locally-from-github).
Live searches send sky queries to the Archive. Before uploading an unpublished
proposal, check who operates the server and how the files are stored.
Use public examples for training.

## Choose a form

| Open | Use it for | Check before running |
| --- | --- | --- |
| `/proposed` | One fixed Single Pointing | ICRS right ascension and declination, units and target label |
| `/proposed/mosaic` | One fixed ICRS Mosaic | Complete OT Absolute pointing list and proposed array |
| `/proposed/batch` | Independent fixed Single Pointing targets with shared observing requirements | One row per target, with individual redshifts for REST |

In Single Pointing, enter RA in degrees or hours, minutes and seconds. Use
degrees or signed degrees, minutes and seconds for Dec. A name labels a fixed
target. Its coordinates determine the search.

For a **Mosaic**, export Absolute coordinates from the ALMA Observing Tool
(OT) as TXT or CSV. Keep the column headings. Sexagesimal, Degrees and Radians
are supported. Re-export offsets as Absolute coordinates. Compare the preview
count and centres with the OT. Preview circles illustrate the proposal. Each
candidate supplies its own coverage for the test.

For **Multi-source**, upload UTF-8 CSV or whitespace-separated TXT with a
header, up to 20 targets and 100 KB. Choose **Preview source list**. Each row
is assessed separately. This example uses SKY frequencies.

```csv
name,ra,dec
Example-A,150.0,-30.0
Example-B,151.0,-30.5
```

For REST, add a fourth column named `redshift` and supply a finite value
greater than −1 for every target. Quote TXT names containing spaces.

## Enter the science requirements

1. Enter the requested angular resolution. Select **Continuum**, **Spectral line**
   or both. The report keeps their results separate.
2. For Continuum, enter the representative frequency and aggregate RMS noise
   per beam. Confirm the setup only if at least two distinct windows each
   exceed 1.8 GHz of usable bandwidth. Distinguish nominal and usable widths.
3. For Spectral line, enter each requested FDM window centre, resolution and
   RMS at that resolution. Only declare the setup complete if you included
   every window. A missing window can leave an apparent negative unresolved.
4. Choose SKY for an observing frequency or REST with the source redshift.
   Check the units next to each value before validating.
5. Select Archive and Queue for both recorded and planned observations.
   Check the Queue **Data as of** date. **Validate input** checks the form.
   **Run assessment** searches the selected sources.

If the Queue download fails, select **Retry download** when available.
Your entries stay in the form. After verification, **Last checked** shows
when the server checked the file. **Data as of** stays the same if ALMA
has not published a newer version. If the retry fails, you can still use
the previous snapshot shown on screen. If no snapshot is available, you
can deselect Queue and run an Archive-only assessment.

## Read the result

Check source availability and search limits first. Then select a target,
purpose and comparison. In Explore, follow the same comparison across the
sky and frequency plots. Check the project, Member or Queue row, array and
spectral window (SPW) before interpreting a match.

| Finding | What to do |
| --- | --- |
| Matching comparison | Inspect all conditions for that comparison. Review possible duplication and any scientific justification with the team. |
| Criteria not met | Inspect the failing condition. This result applies to that comparison only. |
| Indeterminate | Read the missing evidence or conflicting values. Correct proposal inputs where possible and flag source gaps for review. |
| Source unavailable, incomplete or empty | Distinguish a failed search from a completed search with zero candidates. Check the other source and the limits of retrieval. |
| Solar exemption | No search was performed. |

For example, if Archive returns a match while Queue fails, keep the Archive
finding and record Queue as unchecked. In a batch, use **Retry** for failed
targets under the affected purpose when offered. Compare the new batch with
the original and check source dates again.

## Keep a record

Download the PDF for reading and the available JSON exports for audit.
Keep the original OT export or source list. **Existing reports** lets you
reopen saved results. **Reuse settings** starts a fresh assessment when saved
inputs are available. A new search can return different records.

In browser database mode, keep the same browser profile. Reports expire seven
days after creation. Trash allows up to 24 hours within that period. Temporary
reports may disappear sooner, including on restart. Download important results
promptly.

## Scope and limitations

A single pointing is checked against the candidate beam or mosaic footprint.
For a proposed mosaic, one candidate must cover more than half of the proposed
centres. Three of four centres pass the position test. Two of four fail.

- Archive uses each identified mosaic’s `s_region`. Missing or invalid
  footprints can leave candidates outside the [AUTO search](reference/assessment/automatic_retrieval.md).
  A failed [AQ lookup](reference/archive/live_aq_assessment.md) may leave the array unknown.
- Queue checks Single Field, Custom Pointing and Rectangular Mosaic candidates.
  The [grid model](queue_rectangle_grid.md) still needs independent OT checks
  for some Galactic grids and nondefault spacings. Regular SPW comparisons
  do not expand complete spectral scans.
- The 7 m and 12 m arrays are assessed separately. Total Power data are
  excluded. Solar observations are exempt. Other moving targets are unsupported.
- A search can miss candidates. Check source dates, incomplete queries and
  unresolved comparisons before interpreting an empty report.

See [scientific methods](scientific-methods.md) for the numerical tests and
[implementation status](status.md) for source-specific details.
