# Stillwater development notes

The project folder is `exec-nilf-research-stillwater`. Djinn uses `djinn.nilf-research-stillwater.nildata` for its project identity and audit policy. The NIL manifest names the application `stillwater`. Its entry point is `code/terrain/main.hvb`.

Start with [the build and run instructions](../readme.md), [the renderer guide](../docs/terrain.md) and [the roadmap](../docs/roadmap.md). The inherited Djinn project history is preserved in [the starter notes](https://github.com/exec-software/exec/tree/8269b4dd81143b5ae93544a9e5cd831b3ea39148).

## Working agreements

- Keep Hivemind source binary. Pass the `.hvb` entry point to the existing NIL compiler and use `nilassembler --hvb-check`, `--hvb-dump` and `--hvb-roundtrip` for inspection. Preserve the binary attribute in `.gitattributes`.
- Keep the optional binary-construction script and all four Hivemind files synchronized. Rebuilding the application with Djinn reads the binary, Ny and Matrix sources directly.
- Work from the project root. Point `NIL_SDK` at a Hivemind-capable framework checkout or installed SDK. A source checkout needs the compiler, interpreter, project driver and test runner in `build/bin`.
- Run Djinn's checks and embedded tests. Validate the actual built application with `tools/verify_render.py`. A visual change needs a fresh render and review before changing the expected image.
- Use `python3 tools/verify_live.py --native` to check cross-language calls, inline declarations, reloads and image parity in a scratch copy. For a desktop session run `python3 -I tools/preview.py`. For a machine-readable frame use `python3 -I tools/preview.py --headless --frames 1`.
- The integrity detector compares scanned files against its previous manifest and updates that manifest on each audit. Investigate every reported change. The following clean run alone cannot establish whether an edit was intentional.

For regeneration, point `NIL_SDK` at a framework checkout or SDK with `hive.zip` supporting graph tests, typed arrays, early returns and reload points. Use `python3 tools/sculpt.py --check` for a read-only comparison. The inspector should find 24 graph bodies across `main.hvb`, `contours.hvb`, `fold.hvb` and `trail.hvb`, one for every Hivemind function and embedded test. Address a test graph by prefixing its exact description with `test:`.

The checked-in preview uses seed 37, camera 0 and scale 2. The verifier stores full unscaled TGA digests for that scene, seed 38 and camera −42. Preserve all three baselines when refactoring.
