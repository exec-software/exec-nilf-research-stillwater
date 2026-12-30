# Check the scalar formulas against the freshly generated declarations.
module compare_kernels
import terrain_kernels
import contours
inline hive "fold.hvb"
inline hive "trail.hvb"

fn mismatch(name: text, x: i32) -> i32
    println(name)
    println(x)
    return 1
end fn

fn main() -> i32
    let mut x: i32 = -320
    while x <= 320 do
        let depth = (x + 320) % 120
        if terrain_kernels::centerline(depth) != centerline(depth) then
            return mismatch("centerline", x)
        end if
        if terrain_kernels::phase(x, 37) != phase(x, 37) then
            return mismatch("phase", x)
        end if
        if terrain_kernels::distance(x) != contours::distance(x) then
            return mismatch("distance", x)
        end if
        if terrain_kernels::scatter(x, depth, 37) != contours::scatter(x, depth, 37) then
            return mismatch("scatter", x)
        end if
        x = x + 1
    end while
    println(x + 320)
    return 0
end fn
