# Stillwater development notes

The project folder is `exec-nilf-research-stillwater`. Djinn uses `djinn.nilf-research-stillwater.nildata` for its project identity and audit policy. The NIL manifest names the application `stillwater`. Its entry point is `code/terrain/main.hvb`.

Start with [the build and run instructions](../readme.md), [the renderer guide](../docs/terrain.md) and [the roadmap](../docs/roadmap.md). The inherited Djinn project history is preserved in [the starter notes](https://github.com/exec-software/exec/tree/8269b4dd81143b5ae93544a9e5cd831b3ea39148).

## Working agreements

- Keep Hivemind source binary. Pass the `.hvb` entry point to the existing NIL compiler and use `nilassembler --hvb-check`, `--hvb-dump` and `--hvb-roundtrip` for inspection. Preserve the binary attribute in `.gitattributes`.
- Keep the optional generator and all five terrain Hivemind files synchronized. Djinn reads the binary, Ny and Matrix sources directly.
- From Stillwater, run `.execute/djinn.an package --project ../exec-nilf` after changing the framework revision and updating its submodules. Then run `NIL_SDK="$(python3 -I tools/nil_paths.py)" && export NIL_SDK`. An old `build/bin` can still exist alongside a new package. Use the same package for Djinn, Python and mobile host tools.
- Run `.execute/djinn.an ci` and validate the result with `python3 tools/verify_render.py --bundle .execute/djinn-void/stillwater/stillwater`. A visual change needs a fresh render and review before changing the expected image.
- Use `python3 tools/verify_live.py --djinn --native` to check cross-language calls, inline declarations, reloads and image parity in a scratch copy. For a desktop session run `python3 -I tools/preview.py`. For a machine-readable frame use `python3 -I tools/preview.py --headless --frames 1`.
- The integrity detector compares scanned files against a recorded baseline. Review every reported change before accepting an intentional update with `.execute/djinn.an audit --accept-integrity`.

Use `python3 tools/sculpt.py --check` for a read-only comparison of `main.hvb`, `landscape.hvb`, `contours.hvb`, `fold.hvb` and `trail.hvb`. Address a test graph by prefixing its exact description with `test:`.

The checked-in preview uses seed 37, camera 0 and scale 2. The verifier stores full unscaled TGA digests for that scene, seed 38 and camera −42. Preserve all three baselines when refactoring.
