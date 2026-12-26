# AFKC native parameter work — 22 December 2026

## Status

The existing fixed-window service passed a fresh 1200 × 1500 cloud generation and checked downloads on 22 December. All 22 component checks and four host-thickness cases passed, including reopening, with zero warnings. The downloaded RFA hash matches its native report. See `evidence/afkc-restart-20261222.json`. The interactive browser journey stopped at sign-in; a browser visual pass is not claimed.

The new Width/Height work is an **experimental constraint candidate with native execution pending**. It is not a verified parametric family or production release. The released builder, its accepted hashes, existing downloads, production importer and public `nativeParameterFlex=false` statements have not been changed.

## Baseline discrepancy

The current published Site source is `56c372314b775eabaf37c709bc3fa9d4bf23f49f`, containing fixed builder 0.3.1, side-hung variants and later input work. GitHub main retains the earlier AFKC 0.2.2 baseline. This change adds independent experimental modules rather than overwriting either baseline or importing unrelated Site changes into main.

The proof packager requires the actual accepted 0.3.1 native source, checks all six native module hashes against its existing evidence, and requires the exact measured 1200 × 1500 RFA and report. It packages trusted helper definitions without executing the desktop main function. No licensed template, APS secret or cloud bundle is included.

## Candidate implementation

`native/parametric/constraints.py` removes the constant Width/Height formulas in an isolated copy. It introduces parameter-labelled reference-plane distances and sketch alignments. Extrusion lengths follow Width or Height minus fixed section offsets; native sweep paths change while their section profiles remain rigid. Existing plan X datums become Width-dependent, the opening sketch follows the same extents, and symbolic endpoints retain section offsets. Plan curves are rehosted to the base plane once during conversion.

Coordinates are affine source rules: for example, the right glass edge is `Width / 2 - 40.5 mm`. Section dimensions and depth coordinates are never scaled. Pure tests compare the resulting bounds against independently calculated native component specifications across nine steps, including width-only, height-only, mixed, boundary and return-to-baseline changes. An additional run against the actual deployed source passed 1,188 bound comparisons. These software tests cannot establish Revit solver behaviour.

## Native acceptance gate

`proof.py` must be run in Revit 2024. The constraint installation is a single conversion transaction. Every family flex after that changes only the native Width and Height parameters and calls Regenerate. It must preserve every form, opening and symbolic-curve identity. No family regeneration, geometry replacement, updater or repeated build can substitute for native flex.

The gate compares all 22 solids with the source model, joints, cavities, material bindings, shared parameters, every plan endpoint/style, the native host opening, five placements including 100/200/300/500 mm hosts, schedule dimensions, material volumes and areas, zero warnings and saved/reopened projects. It loads the family once; placed tests edit the native type controls without reloading it. The active project is never a transaction target, and its modified flag/element count are compared before and after the proof.

The first constraint or check failure stops the experiment and leaves `nativeParameterFlex=false`. A full technical pass remains subject to visual review and does not establish manufacturer approval or manufactured size availability. The generated report has a separate experimental schema; it cannot be submitted to the released fixed-size importer.

## Run and release

The packaged pyRevit command is `LITHIC > Native > Fixed Flex Proof`. Its README and installer are included in the private candidate ZIP. Open a blank Revit 2024 project with the included baseline family closed. Retain `parametric-report.json`, any candidate RFA and saved test RVTs. Local Codex can inspect and repair an actual solver failure using this report.

Only after that native gate and visual review pass should a separate release integrate the new family into cloud generation, bump the builder/source schema and update download/report validation. Existing fixed-size history must remain interpretable as fixed-size history. A production `nativeParameterFlex=true` claim is explicitly blocked until this evidence exists.

### Desktop acceptance changes

The runner repeats all nine family steps after reopening the RFA. It checks editable type controls and 22 measured components at each step. Five distinct placements must retain the same type, face the host exterior and cut the expected volume in the 100, 200, 300, 500 and repeat 200 mm walls. The itemized window schedule must show the expected Width and Height for marks Q1 through Q5, independently of the material takeoff and type readings. Every RVT is checked again after reopening.

The 300 mm case brings the inner mitre-cut vertex to the centreline. A fixed reference on the opposite side keeps its labelled distance positive. Joined diagonal vertices reuse the adjacent edge constraint where it already controls the coordinate.

These changes still require Revit 2024 execution. Python tests cover dimension arithmetic and rejection of missing steps, stale rows, duplicate placements and incomplete persistence evidence.
