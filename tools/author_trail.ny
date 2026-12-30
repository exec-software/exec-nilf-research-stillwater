# Author the terrain shared by waves.ny, erosion.matrix and the live walk.
module author_trail
import nil.std.core
import nil.std.io
import nil.std.hive
import terrain_kernels

fn main() -> i32
    let path = build_centerline("erosion")
    let origin = hive_find_literal(path, 164)
    let original = hive_inline(path)
    hive_edit(origin, 180)
    let shifted = hive_inline(path)
    let fold = hive_inline(build_phase("waves"))
    let contours = hive_module([build_distance("contours"), build_scatter("contours")])
    if write_bytes_atomic("trail.hvb", original, false).is_error() then return 1 end if
    if write_bytes_atomic("shifted.hvb", shifted, false).is_error() then return 2 end if
    if write_bytes_atomic("fold.hvb", fold, false).is_error() then return 3 end if
    if write_bytes_atomic("contours.hvb", contours, false).is_error() then return 4 end if

    let shift: i32 = 16
    let moved = close_over(shift, fn(d: i32) -> i32
        return centerline(d) + shift
    end fn)
    println(trail())
    println(centerline(44))
    println(moved(44))
    return 0
end fn
