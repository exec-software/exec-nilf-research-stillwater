# ADR 0051 — Preview stroke edits in a persistent track session

Accepted January 1, 2027.

## Problem

Reopening a recorded tick, generating the original tracks and saving a
new capture for every preview costs more work than updating a command.
When a developer experiments with a stroke, its value can come from
hand input or a recorded VM visit. Conflating those sources would make
the debugger's answer misleading.

## Decision

Offer a local JSON lines driver in `tools/track_session.py`. The host
supplies the trusted SDK library, input capture, expected root and
optional new destination at startup. Validate both recorded buffers
and create the original tracks once. Keep them open for the lifetime
of one Hivemind data session. Share encoders and stroke checks with the
[batch builder](0050-incremental-motion.md).

Start at revision zero on the original recording. Bind either recording,
inspect a zero-based record, edit one or more stroke fields, undo, redo
or freeze. Every mutation and freeze requires the current revision.
A manual change uses an unobserved scratch buffer. Its cue and sound
can still be inspected. Binding a recording or restoring a recorded
snapshot recovers the corresponding writer. Each reply includes the
current revision. Flush after each reply. Reject invalid requests
individually and drain the rest of an oversized line.

## Tradeoffs

The session edits the command ledger and stereo diagnostic track.
The recorded AVI frames stay intact. Use the live motion watch for a
repaint and fresh VM evidence. The fixed-size mapping requires equal
record counts. The tracked history is bounded and disappears on EOF.
Only an explicit freeze creates an independent file. Keep it private
because it includes recorded source and visits.

## Verification

Run `python3 -B -m unittest test_track_session test_motion_tracks` in
`tools` with the matched SDK. Follow the
[session walkthrough](../terrain.md#preview-stroke-edits-in-one-session)
with direct and forwarded captures. Check record 166, its right sample,
the unknown writer on a manual edit, undo, redo, stale requests and
byte-for-byte agreement with a full build after restoring the recording.
