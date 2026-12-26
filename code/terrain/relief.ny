module relief

import contours
import erosion

# Each island falls away from its summit at different rates along the two axes.
fn island(u: i32, depth: i32, x: i32, z: i32, summit: i32, slope_x: i32, slope_z: i32) -> i32
    let dx = contours::distance(u - x) / slope_x
    let dz = contours::distance(depth - z) / slope_z
    return summit - dx - dz
end fn

fn higher(a: i32, b: i32) -> i32
    return if a > b then a else b end if
end fn

pub fn ridges(u: i32, depth: i32, seed: i32) -> i32
    let west = higher(island(u, depth, 59, 45, 19, 12, 3), island(u, depth, 20, 96, 21, 11, 2))
    let east = higher(island(u, depth, 524, 77, 21, 8, 2), island(u, depth, 472, 15, 9, 8, 2))
    return higher(west, east) + erosion::roughness(u, depth, seed)
end fn
