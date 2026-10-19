# Side-hung cloud generation 0.1.0

The private LITHIC site can generate the reviewed **880 × 1180 mm LITHIC
Side-Hung Outward Window** in APS Revit 2024. The custom browser viewer remains
unchanged. Approve the definition, choose finishes and a diagnostic opening
angle, then choose **Build Revit family**. Checked downloads and build history
use the same private, visitor-scoped service as the fixed window.

One actual paid proof ran on 19 October 2026 with white interior/exterior and
45° starting angle. Its report passed 48 hosted cases, 15 nested material
checks, persisted host openings and three saved opening angles. The exact
downloaded RFA was then loaded into an isolated desktop Revit project:

- 29 solids; 8 sweeps, 21 solid extrusions and 16 native void extrusions.
- No FreeFormElement or DirectShape elements.
- 0°, 45° and 90° placements, host cuts, selected materials and save/reopen
  checks passed without warnings. The active user project was preserved.
- Agent inspection of exported 3D views and fine plans found the expected
  open/closed assembly and rotating plan profiles. This is prototype review,
  not manufacturer approval or exhaustive drawing/clearance validation.

The proof request, output hashes and release limits are recorded in
[the evidence receipt](evidence/side-hung-cloud-0.1.0.json). The cloud report
continues to say `visualReviewPassed: false`: a headless job never approves
its own appearance. Each generated family still needs project-use review.

## Runtime and boundaries

`cloud/package_sidehung.py` packages the pinned desktop native modules and
existing IronPython DBApplication host into a separate APS AppBundle. The
window and generic-model templates remain private inputs. No template is
served under a public route or distributed in a browser handoff ZIP.

The entry point creates its own sentinel document and uses the desktop builder
in fresh owned documents. Its preservation check applies to that headless
sentinel, not a user's desktop project. Temporary files stay in the APS job
workspace. A console-only timer emits heartbeat messages; Revit API calls
remain on the DB thread, as required by the
[APS runtime restrictions](https://aps.autodesk.com/en/docs/design-automation/v3/developers_guide/restrictions/)
and [heartbeat rules](https://aps.autodesk.com/en/docs/design-automation/v3/developers_guide/rate-limits/da-rate-limits/).

The original fixed-window bundle is retained byte for byte. Build-time payload
compaction shares identical compressed ZIP-member bytes between the two private
bundles. Runtime reconstruction concatenates those bytes without recompressing
or changing either ZIP. Result reports are product/version/request/bundle-bound;
both returned model files must match their report hashes before download.

Normal side-hung submission is enabled only when `cloud/sidehung-release.json`
records a successful cloud proof and desktop review for the exact packaged
bundle hash. A changed bundle disables the capability until reviewed again.
The private proof endpoint reserves a single request per bundle; uncertain
submissions are recovered, never automatically submitted again. Existing daily
limits and visitor locks apply across both products.

## Deliberate limits

Only the left-hand 880 × 1180 mm snapshot is supported. Width/Height remain
fixed; Opening Angle and Window Setback are native instance controls. Angle
0–90° is diagnostic travel. Manufacturer hinge hardware, mechanism, maximum
travel, right-hand native control and other sizes remain unverified. Coarse
graphics and other view/detail combinations need further review; persisted
view presence does not prove every drawing representation.
