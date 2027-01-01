# ADR 0053 — Check the live stroke editor against native Matrix queries

Accepted January 1, 2027.

## Problem

A stroke can be present in the command buffer and hidden in the final
image. The [editor](0052-stroke-studio.md) knows both, but workers with
just the SDK need to reproduce the result after the application exits.
A screenshot cannot distinguish overdraw from an absent command.

## Decision

Use `tools/check_hivepick.py` to compare the Python session with the
framework's Matrix command. Verify a recorded capture against a trusted
root, then export the drawing commands and final BGR24 pixels as
individually pinned HVD1 leaves. Check the original, recorded edit and
one manual move. In every revision compare a 16-byte record, three
visible owners and three colors. Reject disagreement before publishing
a directory and write its manifest last. Require an explicit SDK or
workload directory for both the executable and graph library.

## Tradeoffs

The selected drawing record, rows and fixture dimensions are specific
to the motion experiment. The native tool itself accepts any matching
data graph and stays in the framework. Exporting six small graphs
duplicates bytes but removes the need to reopen the session to inspect
them. The leaf pins protect comparisons with the recorded bytes. Keep
the capture to trace VM visits. A scratch edit has no observed writer.

## Verification

Run `tools/test_hivepick.py` with the matched SDK. Check fresh background
captures from both the direct and `--chain` motion runs using the
[walkthrough](../terrain.md#check-a-stroke-with-native-matrix).
Reopen a moved export, compare the foreground and exposed background,
then verify that record 172 covers the manual stroke. Reject a wrong
root, a wrong native result and reuse of an export directory.
