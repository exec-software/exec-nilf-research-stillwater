# ADR 0009 — Use one Djinn package for Stillwater's host tools

Accepted December 28, 2026. Updates the build and SDK lookup in
[ADR 0008](0008-framework-source-units.md). The mobile runtime pin stays
with the mobile kit.

## Problem

The framework now builds in Djinn's output directory. A fresh checkout
has no host tools in `build/bin`. An older checkout can still have working
executables there, so a graph edit could use a different compiler from
the running preview. The previous framework pin also stopped at Djinn's
inspection of the PostgreSQL test fixture.

## Decision

Use [NIL 05af9de](https://github.com/exec-software/exec-nilf/tree/05af9de5454bce0c9bdc35593bf94a52695aadde).
Initialize its 21 pinned submodules, then run
`.execute/djinn.an package --project ../exec-nilf` from Stillwater. This
revision fixes the fixture and updates the linker, debugger and agent
include paths. Using Stillwater's own driver keeps the framework and
application builds on one version of Djinn.

Copy the Linux bundle at `.execute/djinn.an` and the matching source and
providers under `.execute/djinn/` together from
[Execute ad806a6](https://github.com/exec-software/exec/tree/ad806a663b933b35d7dfb36cdf22b795634f3937).
Keep Stillwater's own manifests, project setup and output paths. Run
`.execute/djinn.an ci` for the application.

Resolve `--sdk` for mobile builds before `NIL_SDK`, then try the sibling
checkouts. Select the package matching the checkout's `VERSION`. Check the
host tools, standard library and `hive.zip` together. A partial package
must be rebuilt. Export the resolved directory for Djinn and Python so
the editor, live session and Android build all agree on the host compiler.
The mobile kit still supplies the target libraries and notices.

## Tradeoffs

The application carries a copy of the driver and its providers. Refresh
them together when changing starter revisions. Package staging costs disk
space and the first run requires network access. A version can span several
framework commits, so rerun the package command after changing the framework
revision even if the directory name stays the same.

## Verification

Follow the [build instructions](../../readme.md#build-the-toolchain) from
a fresh clone. Run `python3 -B -m unittest tools.test_nil_paths` to cover
version selection, incomplete packages and explicit overrides. Run
`python3 -I tools/sculpt.py --check` and `.execute/djinn.an ci`. Use the
[renderer checks](../../readme.md#verify-the-renderer) to compare the
bundled output with the saved images. Run
`python3 -I tools/verify_live.py --djinn --native` to exercise linked calls,
live edits and recovery.
Verify the [Android build](../../mobile/readme.md#build-a-test-apk) separately.
