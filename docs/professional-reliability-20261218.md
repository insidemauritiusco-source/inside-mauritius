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
