# ADR 0006 — Keep the Hivemind toolchain pinned through the NIL rename

Superseded by [ADR 0008](0008-framework-source-units.md) for the current build.

## Decision

Use `exec-software/exec-nilf` for the framework link, setup guide and Git
remote. The compiler patch applies to revision `68c2b8e`. Keep the guide
and detached checkout on that same revision so they describe the sources
that receive the patch.

The checkout directory remains `stillwater-nil`. Developers with an existing
patched tree can continue to point `NIL_SDK` at it.
