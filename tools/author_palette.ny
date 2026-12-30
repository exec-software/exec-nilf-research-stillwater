# The same formula runs as a scalar and as one self-contained HVB graph.
module author_palette
import nil.std.core
import nil.std.io
import nil.std.hive

@kernel(build_channel)
fn channel(a: i32, b: i32, n: i32, w: i32, factor: i32) -> i32
    let lo = (a / factor) % 256
    let hi = (b / factor) % 256
    return (lo + (hi - lo) * n / w) * factor
end fn

@kernel(build_blend)
fn blend(a: i32, b: i32, n: i32, w: i32) -> i32
    let red = channel(a, b, n, w, 65536)
    let green = channel(a, b, n, w, 256)
    let warm = red + green
    return warm + channel(a, b, n, w, 1)
end fn

# Repack only the gradient colors. Leave the geometry and solid inks intact.
fn moonlight(rgb: HiveValue) -> HiveValue
    let graph = hive_graph_of(rgb)
    let red = hive_find_literal(rgb, 65536)
    let green = hive_int(graph, 256)
    let blue_ink = rgb / red
    let green_ink = (rgb / green % green) * hive_int(graph, 3) / hive_int(graph, 4)
    let red_ink = (rgb % green) / hive_int(graph, 2)
    return red_ink * red + green_ink * green + blue_ink
end fn

fn main() -> i32
    let rgb = build_blend("stillwater")
    let daylight = hive_inline(rgb)
    let moon = hive_inline(moonlight(rgb))
    if write_bytes_atomic("blend.hvb", daylight, false).is_error() then return 1 end if
    if write_bytes_atomic("moon.hvb", moon, false).is_error() then return 2 end if
    println(blend(0x002040, 0x40A0C0, 1, 2))
    return 0
end fn
