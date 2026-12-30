#!/bin/sh
set -eu
: "${NIL_SDK:?Set NIL_SDK to the absolute SDK path}"
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
cp "$here/terrain_cost.ny" .
# A syntax or formatting change must not silently collapse the three cases.
grep -qx 'import nil[.]std[.]hive' "$here/terrain_kernels.ny"
test "$(grep -c '^@kernel(' "$here/terrain_kernels.ny")" -eq 4
# Keep the source and output paths identical across all three builds.
for variant in scalar writer kernels
do
    case "$variant" in
        scalar) sed '/^@kernel(/d; /^import nil.std.hive$/d' "$here/terrain_kernels.ny" ;;
        writer) sed '/^@kernel(/d' "$here/terrain_kernels.ny" ;;
        kernels) cat "$here/terrain_kernels.ny" ;;
    esac > terrain_kernels.ny
    "$NIL_SDK/nilcompiler" --quiet --no-stdlib --sdk-path "$NIL_SDK/nilstd" \
        -I . --emit-binary-nil --no-bundle terrain_cost.ny -o terrain_cost.nil
    "$NIL_SDK/nilinterpreter" --strict-bounds terrain_cost.nil > result.txt
    printf '559548\n' | cmp - result.txt
    count=$(wc -c < terrain_cost.nil)
    "$NIL_SDK/nilprofile" --counts-only --summary -I "$NIL_SDK/nilstd" \
        -I . --timeout 100 --save "$variant.json" terrain_cost.ny > /dev/null
    printf '%s  %s bytes  checksum 559548\n' "$variant" "$count"
    cat "$variant.json"
    if [ "$variant" = kernels ]; then cmp writer.json kernels.json; fi
done
