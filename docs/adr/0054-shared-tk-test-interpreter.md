# ADR 0054 — Share one Tk interpreter across the editor tests

Accepted January 1, 2027.

## Problem

The preview and [stroke studio](0052-stroke-studio.md) tests each
created a Tk application and destroyed it after their class finished.
Both passed alone. In a single discovery run under Xvfb, forcing keyboard
focus on the studio canvas after the preview tests could crash Tk and
stop the rest of the suite.

## Decision

Create one hidden Tk application on the first GUI test and destroy it
at process exit. Give every test its own top-level window and destroy
that window during teardown. Keep the real focus changes, generated
mouse and keyboard events, and pixel and history assertions.

## Tradeoffs

The interpreter lives longer and any interpreter-wide changes can affect
later tests. Keep bindings and state local to each window. The application
and the SDK have no dependency on the test helper.

## Verification

Set `NIL_SDK` to the matching SDK and run the following from the
repository root with Tk and Xvfb installed.

```sh
xvfb-run -a python3 -B -X faulthandler -m unittest discover -s tools -p 'test_*.py'
```

Run the two GUI suites in both orders in one process per order. The
studio must respond to the Down key after a shift-click, and the
following tests must run to completion.

```sh
cd tools
xvfb-run -a python3 -B -m unittest test_preview_ui test_stroke_studio
xvfb-run -a python3 -B -m unittest test_stroke_studio test_preview_ui
```
