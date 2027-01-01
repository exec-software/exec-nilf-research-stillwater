# ADR 0049 — Inspect stroke commands through text and stereo samples

Accepted January 1, 2027.

## Problem

A pixel picks out the last visible record. It cannot select a stroke
that a later command covered. An offline debugger needs a way to
inspect those records too, and to check which other representations
the same observed visit affected.

## Decision

Add a portable [track builder](../../tools/motion_tracks.py) that
reopens the [saved run](0048-persistent-writers.md) by its approved
root. Require a complete set of directly attributed, whole 16-byte
commands for each revision. Check the buffer bound, the single
512 × 288 frame and each stroke's extent and color. Fork the capture
with the SDK. Leave the parent unchanged.

Derive one UTF-8 line and one 64-frame stereo PCM16 window from each
record in submission order. Each window is a bipolar triangle. At
sample k its gain is the absolute distance from 32 minus 16. Multiply
the gain by X on the left and Y on the right. The first sample pair
therefore gives the exact coordinates after division by 16. Use the
SDK's Unicode and sound selectors to bind ranges. The WAV header and
line separators have no writer. All added ranges refer to their source
record, including records with no surviving pixels.

## Tradeoffs

These tracks are derived locally after the run. The recorded graph
wrote the commands. The host supplies the text and audio transformation.
A visit may have emitted several commands. Its related outputs can
include all of them. The diagnostic clock follows command order and
does not synchronize to a movie or represent sound from the landscape.

The original capture remains reproducible. The child embeds source
and runtime evidence again and needs a separately trusted root. No
capture is committed. The tool adds no work to a live tick or mobile build.

## Verification

Run `python3 -IB tools/test_motion_tracks.py -v` against the matched
SDK. Check overdraw, incomplete command attribution, invalid geometry,
a wrong pin, a repeat destination and unchanged input. Then run the
[cross-media example](../terrain.md#follow-a-stroke-across-text-sound-and-pixels)
for direct and forwarded calls. Each revision has 277 records, of
which 273 survive in the frame. Each WAV contains 17,728 sample frames.
