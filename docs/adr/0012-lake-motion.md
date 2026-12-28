# ADR 0012 — Animate the lake and play the seed sequence

Accepted December 28, 2026.

## Problem

Tapping **New scene** repeatedly creates a flipbook. The native canvas
can also move individual elements between seed changes. Repainting all
the terrain and writing a PNG at animation speed would spend most of the
work on stationary pixels. A repeating timer in the live VM would also
queue requests faster than the renderer could finish them.

## Decision

Use the existing full-period seed walk on both surfaces. The native
canvas starts paused. During playback it advances the seed every 2.5
seconds unless the viewer turns off cycling. Pausing freezes the current
pose and returns to the event-driven canvas. Store the seed and camera
so a restart opens the corresponding still.

Trace the mountain and sail shapes into both renderers. On a new landscape,
Hivemind prepares a background without the flock or boat and a separate
foreground buffer. Nonzero foreground colors occlude moving objects.
At 24 ticks per second the graph emits clipped runs of x, y, width and RGB
into a reusable buffer. Ny draws them at the same scale as the landscape.
Tick zero reproduces the original image. The moving poses repeat every
9,504 ticks. No playback tick requires a history of previous poses.

In the desktop inspector, schedule one more request only after a completed
frame. The headless form requires a frame count and stops on a competing
source edit. Both use the running VM and preserve the active camera.

## Tradeoffs

The native host uses two foreground buffers so it can keep displaying the
previous view if the next texture fails to load. It also writes a second
private PNG per landscape. Foreground black would need a separate mask
bit because zero currently means transparent. A bounded run buffer rejects
overflow. The live inspector's seed rate depends on VM render time.

## Verification

Run [the graph verifier and Android touch checks](../../mobile/readme.md#verify-the-port)
and the [headless seed walk](../terrain.md#play-the-seeds). Check the three
seed values and one VM process. The native verifier compares five stills
pixel for pixel, checks each run against the foreground, rejects a short
buffer and repeats 300 poses one period later. With a display, run
`python3 -B -m unittest tools.test_nil_paths tools.test_preview_ui` for
timing, cancellation, manual input, frame pinning and resize coverage.
