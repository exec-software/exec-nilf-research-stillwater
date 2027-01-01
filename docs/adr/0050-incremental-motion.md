# ADR 0050 — Recompute changed track ranges and moving stroke footprints

Accepted January 1, 2027.

## Problem

A small edit in the motion graph usually affects very little output.
The cue sheet and diagnostic track have fixed locations, while a
stroke that moves can uncover a background pixel or an older stroke.
Reusing a map of previously visible writes alone would miss those
new destinations and exposed values.

## Decision

Add independent opt-in `--incremental` checks for the live motion watch
and the offline track builder. Preserve existing defaults.

For the watch, capture the unpainted BGR background in the temporary
meter output. Require it to agree across revisions and check undo.
Compare submitted records after clipping. Union the old and new
footprints of changed commands per row. Start each changed run from
the background, then replay intersecting edited strokes in submission
order, including unchanged strokes. Patch the original AVI only where
the resulting bytes differ. Compare its root to a full render produced
independently by the VM. The edited image supplies no patch values.

For the tracks, validate both command streams, including records that
will be reused. Build the original tracks, then use the SDK's fixed
range updater with the same pure cue and sample encoders as a full
build. Keep line endings and the WAV header constant. Every added
range refers to the edited command, including ranges where an encoder
returned identical bytes. Require equal command counts.

## Tradeoffs

This is a test and authoring path. It still generates the reference
frame and verifies the whole archive. The live meter does extra work
to capture the background. Its instruction counts and therefore its
evidence root can differ from a regular watch. The background stays
in temporary storage. A previously saved image alone cannot recover
an unobserved background. There is no extra work on the regular
animation loop or the Android build.

## Verification

Run the [full and incremental comparison](../terrain.md#rebuild-only-the-affected-ranges)
directly and with `--chain`. Check two dirty pixels, one updated cue
and one updated stereo window. Compare complete files, roots and
new writer identities. Run the fixtures for overdraw, exposure, splits,
unchanged data, a color-only edit, invalid records and unequal counts.

```sh
python3 -IB tools/test_motion_tracks.py -v
python3 -IB tools/test_check_motion.py WriterMap MotionTrace.test_incremental_watch -v
```
