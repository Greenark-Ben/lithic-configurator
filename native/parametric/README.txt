LITHIC Fixed Window — isolated parametric proof candidate

Status: native execution pending. The checked baseline is a fixed-size family.
The new constraints have not yet passed a live Revit run. This ZIP does not
constitute a released or verified parametric Revit family.

Requires desktop Revit 2024 and pyRevit. Run from a blank project with the
included baseline.rfa closed. Your active project is never a transaction target.

1. Extract the ZIP and run Install.ps1. Alternatively copy the supplied
   LITHICParametricProof.extension folder into %APPDATA%\pyRevit\Extensions.
2. Reload pyRevit. Open a blank Revit 2024 project.
3. Click LITHIC > Native > Fixed Flex Proof and select an output folder.
4. Retain parametric-report.json, any candidate RFA and saved test RVTs.

The proof installs constraints once on an isolated copy of the exact measured
1200 x 1500 baseline. It then changes ONLY native Width and Height controls,
including width-only, height-only, mixed, boundary and return-to-baseline cases.
It does not rebuild forms or reload a replacement family between sizes.

Acceptance includes stable form/opening/symbol identities, all 22 native solids,
fixed sections, empty glazing cavities, joints, material bindings, all plan line
coordinates/styles, five placements (100/200/300/500 mm hosts), wall openings,
schedule values, material takeoff volumes/areas, zero warnings and saved/reopened
states. Original Width/Height controls must be editable without fixed formulas.

The first failing constraint or native check stops the experiment. A candidate
from a failed report must not be used in a real project or promoted to the Site.
Successful technical checks still require visual review and do not establish
manufacturer approval or manufacturer size availability. The tested 300–3000 mm
bounds are prototype limits only. Material area is total modelled surface area,
not purchasing quantity or clear opening area.

This report deliberately has a separate experimental schema. Do not import it
through the production fixed-size report importer. Bring it to the LITHIC thread
or local Codex session for investigation and review before any release change.
