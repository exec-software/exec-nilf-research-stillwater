# ADR 0008 — Build Stillwater with the pinned NIL source units

Accepted December 28, 2026. Supersedes the bootstrap in
[ADR 0006](0006-nil-repository-links.md). The graph behavior from
[ADR 0007](0007-short-circuit-terrain.md) stays the same.

## Problem

Stillwater carried patches for Hivemind while the framework was being
developed. The framework now ships those features in independently
versioned Git submodules. A plain clone leaves the component directories
empty. Applying the previous patches to this layout would mix sources
from different framework revisions.

The current project driver also builds a bundled executable by default.
The old verification instructions expected a separate text NIL file and
passed guest options directly to the executable. The bundled interpreter
handles its own `--help` and `--version` before the guest sees them.

## Decision

Use [framework 7666887](https://github.com/exec-software/exec-nilf/tree/76668871ca2a4da85434397f6640cb777ea52cdb)
as the tested host source. Check out the parent first, initialize its
submodules at their recorded revisions and build from the assembled root.
The parent selects all 21 inputs, including Hivemind at `d4261fc` and
`nilprofile` at `6220609`. Do not update individual units to their branch
tips when reproducing the build.

The Python tools accept an explicit SDK or mobile kit first. They prefer
`exec-nilf` and `exec-nilf-mobile` beside the application and recognize
the previous names. A source checkout exposes `hive/__init__.py`. An
installed SDK exposes `hive.zip`. If the selected source tree is missing
Hivemind, explain how to initialize it and stop before importing another
copy.

Keep the [mobile kit](https://github.com/exec-software/exec-nilf-mobile/tree/73b71e557c9ef92e5852a8f2ef4c083790e43c05)
on its own target runtime pin, `7fe6044`. The temporary build directory
uses the host compiler, assembler and project driver with the kit's
target libraries, headers and notices.

Use `verify_render.py --bundle` to pass guest options after the interpreter's
`--` separator. Generate a separate text artifact with `--no-bundle` when
inspecting the linked calls. The verifier still accepts a native program
or a text artifact with an explicit interpreter.

## Tradeoffs

This removes local compiler patching from the normal build. A fresh
checkout needs access to the component repositories. A framework upgrade
must advance the parent pin and repeat the scene and mobile checks.

For historical builds only, the [frontend patch](../../research/hivemind.patch)
and [condition helpers](../../research/short-circuit.patch) applied in that
order to framework `68c2b8e64e30364f0b854eb218a0953d0ed1592b`. Both patches
remain available to reproduce that experiment.

## Verification

Follow the [build instructions](../../readme.md#build-the-toolchain) and
[renderer checks](../../readme.md#verify-the-renderer). Confirm that
`git submodule status` shows all 21 entries at their pinned revisions,
the five graphs match byte for byte and the VM and native tests pass.
The live test checks all six language directions, both inline graphs and
recovery after a rejected Matrix edit. Use the [mobile procedure](../../mobile/readme.md#build-a-test-apk)
to verify the Android package separately.
