# Author the terrain shared by waves.ny, erosion.matrix and the live walk.
module terrain_kernels
import nil.std.hive

@signature(trail)
@kernel(build_centerline)
pub fn centerline(depth: i32) -> i32
    return 164 + (depth - 43) * 4
end fn

@kernel(build_phase)
pub fn phase(x: i32, w: i32) -> i32
    return (x + w * 4096) % (w * 2) - w
end fn

@kernel(build_distance)
pub fn distance(x: i32) -> i32
    return if x < 0 then -x else x end if
end fn

@kernel(build_scatter)
pub fn scatter(x: i32, y: i32, seed: i32) -> i32
    let n = (x * 113 + y * 307 + seed * 83 + 900000) % 4093
    return (n * (n * 97 + 31) % 104729) % 1000
end fn
