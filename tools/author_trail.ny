# Author the inline graph consumed by erosion.matrix.
module author_trail
import nil.std.core
import nil.std.io
import nil.std.hive

fn to_world(offset: i32) -> i32
    return 164 + offset
end fn

@signature(trail)
@decorate(to_world)
fn centerline(depth: i32) -> i32
    return (depth - 43) * 4
end fn

fn main() -> i32
    let graph = hive_graph("erosion", "centerline", trail_names())
    let depth = hive_param(graph, 0)
    let offset = (depth - hive_int(graph, 43)) * hive_int(graph, 4)
    let origin = hive_int(graph, 164)
    let path = origin + offset
    let original = hive_inline(path)
    hive_edit(origin, 180)
    let shifted = hive_inline(path)
    if write_bytes_atomic("trail.hvb", original, false).is_error() then return 1 end if
    if write_bytes_atomic("shifted.hvb", shifted, false).is_error() then return 2 end if

    # An independent, scalar reference for the live path check.
    let shift: i32 = 16
    let moved = close_over(shift, fn(d: i32) -> i32
        return centerline(d) + shift
    end fn)
    println(trail())
    println(centerline(44))
    println(moved(44))
    return 0
end fn
