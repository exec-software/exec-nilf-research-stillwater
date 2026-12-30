module terrain_cost
import terrain_kernels

fn main() -> i32
    let mut x: i32 = -320
    let mut sum: i32 = 0
    while x <= 320 do
        let depth = (x + 320) % 120
        sum = sum + centerline(depth) + phase(x, 37) + distance(x) + scatter(x, depth, 37)
        x = x + 1
    end while
    println(sum)
    return 0
end fn
