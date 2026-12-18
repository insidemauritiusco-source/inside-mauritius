# Professional reliability review — 18 December 2026

Review only. Do not merge or deploy until the owner approves and all live-source checks are green. Production data, media, recordings, and the existing `main` branch are not changed by this review.

## Changes and evidence

- **DWD ICON:** Updated the source URL to the official versioned ICON parameter/run/step directory. A real 18 December 06 UTC GRIB2 T_2M sample returned HTTP 200; ecCodes identified native grid UUID `a27b8de618c411e4820ab5b098c6a5c0`, 2,949,120 values, correct initialization and validity. The new decoder checks both timestamps and UUID, and samples native grid cell centers to the existing two-degree format. The DWD tutorial identifies the MPI-M native grid file, but its HTTPS URL returned 503 in the test environment; the documented HTTP URL was reachable. Do not weaken transport validation; provide an independently trusted grid file via `ICON_GRID_FILE` or verify a secure source before release. Full ICON grid publication is **not verified**.
- **NOAA OISST:** Real daily preliminary 16 December file has `sst` units `Celsius`, correctly decoded into 16,200 cells with 10,741 nonmissing values in a disposable test. Exact coordinate, timestamp, dimensions, bounds and age checks remain.
- **NOAA satellite:** A real 18 December 07 UTC GMGSI v3 file has `long_name = 0-255 Brightness Temperature` and `units = K`. The renderer now treats that exact description as display brightness counts, not physical temperature. A real frame rendered and passed the coverage and PNG validation checks. Retain older originals and fresh cached observations if refresh fails.
- **Natural Voice V3:** Based on the successful 29 November review (30 generation attempts, zero failures), pin the core Kokoro, Torch, Transformers, Hub, spaCy, Thinc and Misaki versions observed in that run. Add real French/English MP3 smoke test and diagnostic traceback; do not delete old recordings when registry entries retire. Actual synthesis on this review remains pending the isolated CI job.
- **FMP Media:** New attributed section reads the existing public authorised media manifest from `fmp-no7-news`. Only approved HTTPS source posts with valid dates are rendered; no automatic political claims, images, scraping, or reposting. The manifest currently contains no authorised items. The homepage has a responsive section and explicit empty/unavailable status.

## Verification

- 16 local Python regression tests passed; JS feed checks and syntax also passed. Real NOAA samples and the new DWD GRIB metadata were validated using temporary files; no generated data or samples are committed.
- Mobile browser verification is pending because the local Chromium binary was unavailable and the Playwright download was blocked. A browser fixture checks 360px, 412px and desktop widths in the isolated review workflow; it does not certify a physical Samsung A25.
- The review-only GitHub Actions workflow runs regression, official-source checks and MP3 smoke tests using `contents: read` and does not push, deploy or upload production data.

## Step 3 — DWD secure coordinate recovery

The first isolated GitHub Actions review completed four of five jobs successfully: all regression/browser checks (including 360/412/1366 px viewport fixtures), real French/English MP3 synthesis, NOAA marine refresh and NOAA satellite refresh. ICON alone failed because the external grid server refused HTTPS connections.

DWD's official HTTPS ICON v1 parameter directory now supplies `CLAT` and `CLON` as native-grid GRIB2 files at the initialization time. They are approximately 2.6 MB each and avoid the retired remapping archive and the unavailable 1.86 GB external netCDF grid. Real 18 December 06 UTC fields have the matching grid UUID `a27b8de618c411e4820ab5b098c6a5c0`, grid reference 26/1, expected latitude/longitude metadata, exactly 2,949,120 values, and zero missing values. The mapper now validates both coordinate fields against their run, geometry, parameter identifiers, units, value ranges and each forecast field's UUID/reference before selecting the 16,380 two-degree target cells. A failed coordinate fetch tries an older complete cycle and never replaces the existing snapshot with partial data.

All 20 Python regression tests passed locally, including wrong coordinate units, mismatched coordinate grids, wrong grid references, and preservation after a source failure. JavaScript checks also passed. No production data or output from the live-source tests is committed.

**Real complete ICON cycle:** 18 December 2026 06 UTC: direct HTTPS downloads of both coordinate files and all 16 official GRIB fields successfully decoded. Four forecast frames at +0, +12, +24 and +48 hours passed grid, parameter, time and value validation, each with 16,380 points for wind U/V, pressure and temperature. Output was generated in a temporary directory and not committed. This replaces the earlier "full ICON grid publication is not verified" limitation for local live-source decoding; the isolated GitHub review rerun still needs to pass before deployment.

## Step 6 — Final validation correction (review branch only)

The FMP media parser now rejects invalid Gregorian dates, impossible times, unzoned timestamps and invalid UTC offsets rather than accepting JavaScript date rollover. Date-only entries are interpreted as Mauritius calendar days (UTC+04:00); timestamped entries require an explicit timezone. Future dates are rejected. The existing homepage asset version is updated so cached scripts cannot hide this correction. No feed items, audio, news or photos are changed. Source authorisation is still pending.

The regression suite covers leap-year and calendar boundaries, explicit offsets, a Mauritius midnight boundary, unsafe URLs, duplicates, and HTML-like captions rendered as plain text with safe external-link attributes. Independent timezone runs use UTC, Mauritius and New York.

The read-only professional review CI now audits the actual installed weather and voice Python dependency environments using pip check and pip-audit in an isolated scanner environment. Audit findings or collection failures are not suppressed and no packages are automatically changed. The existing full V3 workflow also runs its validation job on the professional review branch; no generated audio artifacts are uploaded from this branch, and the existing install and hourly approval jobs remain restricted to their original branch/event guards. Release remains gated by audit results, physical Samsung A25 verification and owner approval.

The first Step 6 audit identified 42 advisory records for Pillow 12.3.0, all with 13.0.0 listed as the fixed version. The weather review workflow and the main-gated satellite workflow now require Pillow 13.x (at least 13.0.0); the upstream official release notes confirm the security improvements. The review regression suite uses the same minimum. This changes dependencies only, not any existing media. A fresh read-only audit and real satellite rendering check must pass before release.
