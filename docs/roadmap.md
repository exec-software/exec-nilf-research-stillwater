# Stillwater roadmap

Updated December 28, 2026.

## Verified in v1-rc.1

| Area | Evidence |
| --- | --- |
| Framework source units | [ADR 0008](adr/0008-framework-source-units.md) records the source split and mobile pin. [ADR 0009](adr/0009-djinn-host-package.md) selects the Djinn host package for desktop and Android builds. The four desktop graphs and the Android landscape graph regenerate byte for byte with the framework's Hivemind unit. |
| Mixed-language terrain | Linked NIL includes calls in all six directions between Hivemind, Ny and Matrix. Ny includes a wave phase from `fold.hvb` and Matrix includes a centerline from `trail.hvb`. |
| Terrain scratchpads | [ADR 0021](adr/0021-terrain-scratchpads.md) tracks three identical walks across a rerun and an inline path edit. Ny, Matrix and Hivemind each keep the same VM process and coordinate. |
| Live output | [ADR 0022](adr/0022-live-probe-output.md) compares three live VMs one step at a time. All 384 samples matched across two 64-step walks, including a path edit at step three. |
| Replay and profiling | [ADR 0023](adr/0023-replay-trail.md) pairs 64 positions on both sides of a path edit. Reusing Hivemind graph values saved 15 VM instructions per sample and 24 bytes of source. |
| Instruction costs | [ADR 0024](adr/0024-instruction-costs.md) accounts for each file on both sides of the edit. The compiler saved 43 instructions per sample in every language and 8.45% across 120 animation ticks. |
| Debugger comparison | [ADR 0025](adr/0025-probe-replay.md) replays 34 graph operations in each generation and compares every visible input with a saved report. |
| Shared regression checks | [ADR 0026](adr/0026-framework-probe-regression.md) uses the SDK checker and compares eight stops in `phase` across Ny, Matrix and Hivemind. |
| Source line checks | [ADR 0027](adr/0027-line-regression.md) checks eight locals and the cursor across all three callers and detects a hidden ridge edit in one live VM. |
| Animation traces | [ADR 0028](adr/0028-motion-trace.md) locates a one-pixel change at the third stroke of the second measured frame and verifies the restored animation. |
| All water strokes | [ADR 0029](adr/0029-all-water-strokes.md) compares 1,261 visits per revision, locates one changed input at frame two, hit 293, and matches every visit after restore. |
| Stroke caller | [ADR 0030](adr/0030-stroke-caller.md) follows the changed row through call 159 in `motion` and checks the rewired argument against both source snapshots. |
| Forwarded row | [ADR 0031](adr/0031-forwarded-stroke.md) routes all 40 calls through one helper and follows its unchanged parameter back to the edited argument in `motion`. |
| Calculated row | [ADR 0032](adr/0032-calculated-row.md) follows a changed row through two arithmetic operations and excludes the unchanged stroke width. |
| Returned row | [ADR 0033](adr/0033-returned-row.md) follows the earlier of two completed coordinate calls to the changed row and checks that the column stays fixed. |
| Return chain | [ADR 0034](adr/0034-return-chain.md) follows the changed row through two completed helpers that swap the row and width arguments. |
| Desktop and headless preview | One Djinn session refreshes a Tk window or emits JSON frame records. The viewer preserves the last frame and shows diagnostics until the edit is repaired. |
| Live rendering | Frame boundaries allow updates while retaining the VM process and the frame counter. The live verifier edits all three languages in a temporary source copy. |
| Frame comparison | [ADR 0010](adr/0010-frame-comparison.md) covers the draggable reference, pixel map and headless bounds. The sail edit changed four logical pixels in the seven-generation test. |
| Motion and seed playback | [ADR 0012](adr/0012-lake-motion.md) covers the native animation, frame-paced VM playback and headless clip verifier. Five paused views match the original pixel grid. |
| Live motion profiling | [ADR 0013](adr/0013-motion-windows.md) covers the checked span writer and 120 matching warm ticks per revision. The revised foreground scan used 13.44% fewer VM instructions at 340 flecks. Both it and a temporary 200-fleck edit reused the same heap storage. |
| Lazy color and wave choices | [ADR 0014](adr/0014-lazy-motion.md) records a further 14.16% reduction at 340 flecks. Both graphs emitted identical commands for all 47,525 frames in the full-loop comparison. |
| Generator profiles | [ADR 0015](adr/0015-generator-origins.md) traces VM work to the Python that emitted it. Sharing sampling arithmetic saved another 8.11% of VM instructions with the same 12,202,229 strokes. |
| Measured graph nodes | [ADR 0016](adr/0016-measured-nodes.md) ranks individual operations on a line. Sharing graph literals and scanning the mask in groups of four cut VM instructions by another 17.64% with identical output. |
| Paired motion | [ADR 0017](adr/0017-paired-motion.md) compares matching ticks and native batches. Fixed color ramps, a simpler wave and loop literal hoisting saved 21.76% of VM instructions. All 120 ticks improved. |
| Checked writer | [ADR 0018](adr/0018-checked-writer.md) groups costs by operation, checks 103 mask and buffer cases and adds unprofiled VM timing. Short-circuit validation saved a further 7.77% of VM instructions. |
| Water and mask paths | [ADR 0019](adr/0019-water-paths.md) tracks work added and saved per helper. Specializing sunlight and point strokes saved 9.36% of VM instructions. Six fleck settings matched across 285,150 frames. |
| Visible runs | [ADR 0020](adr/0020-visible-runs.md) inspects a single retained tick and tests 632 mask and buffer cases. Alternating hidden and visible runs saved another 2.70% of VM instructions and 12.40% of native motion time. |
| Hivemind SDK feedback | [ADR 0011](adr/0011-profiled-spans.md) records how exact literal edits and grouping profiles by function helped verify an eleven-pixel drawing loop. VM instructions fell by 12.38% at the default view. |
| Named state | The `--state` check adds a Ny setting beside the Hivemind frame counter. It verifies that a new default preserves the running value, a type change is rejected and a repaired edit renders in the same VM. |
| Shared authoring API | `tools/sculpt.py` uses the shared framework modules. The SDK traces 20 functions using `@fn` and four tests using `@test`. The assembler reports 24 graph bodies and 20 assertions. Graph arrays and coordinate tuples drive the lookout and flock, and a byte array holds the TGA header. |
| Execute starter kit | Setup verified the managed folders. The installed Djinn passed inspection, checking, test, build and run with the root manifest. |
| Terrain and drawing | The renderer samples a staggered height grid and draws lit column faces, trees, a lookout and water reflections. Seed and horizontal camera controls change the resulting pixels. |
| Short-circuit conditions | On the default warm frame, the [terrain guards](adr/0007-short-circuit-terrain.md) reduced Matrix path-distance calls from 17,799 to 3,124. The image and logical allocation total stayed the same. |
| Rendering tests | All four embedded tests passed on both VM and native backends. Eight reference frames matched their pre-migration TGA files byte for byte on each backend, including both camera limits and all three scales. The verifier checks three complete reference frames, exact 2× expansion, invalid arguments and a failed output write. |
| Binary integrity | Djinn records the digest of Hivemind source as raw bytes. Its isolated audit regression detected a one-byte edit after embedded NULs and still caught a text finding in a nested directory. |

## Next experiments

1. Add a second camera angle and test occlusion where the path meets the water. The current camera pans across a fixed isometric projection.
2. Measure framebuffer allocation and draw time separately across larger scenes. The current function comparison measures instruction counts at the default view.

For the inherited build tool's history, see [the original Djinn roadmap](https://github.com/exec-software/exec/blob/8269b4dd81143b5ae93544a9e5cd831b3ea39148/docs/roadmap.md).
