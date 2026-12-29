# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
module motion_pixel

import nil.std.core
import nil.std.collections
import old_scene
import landscape
import raster

# Check the visible commands independently of the pre-clipping VM probe.
fn main() -> i32
    let old_pixels = new_with_value(512 * 288, 0)
    let new_pixels = new_with_value(512 * 288, 0)
    let old_land = new_with_value(512 * 288, 0)
    let new_land = new_with_value(512 * 288, 0)
    let old_samples = new_with_value(118 * 72, 0)
    let new_samples = new_with_value(118 * 72, 0)
    let before = new_with_value(8192, 0)
    let after = new_with_value(8192, 0)
    if old_scene::stage(old_pixels, 37, 0, old_samples, old_land) != 0 then return 1 end if
    if landscape::stage(new_pixels, 37, 0, new_samples, new_land) != 0 then return 2 end if
    for j in range(512 * 288)
        if old_pixels[j] != new_pixels[j] or old_land[j] != new_land[j] then
            println("Stage mismatch at pixel " + Convert.i32_to_text(j))
            return 3
        end if
    end for
    for t in range(3)
        let n = old_scene::motion(before, old_land, 37, 0, t + 2)
        let m = landscape::motion(after, new_land, 37, 0, t + 2)
        if n <= 0 or n > before.len() or n % 4 != 0 or m != n then
            println("Invalid or mismatched stroke counts")
            return 4
        end if
        let mut diffs = 0
        for j in range(n)
            if before[j] != after[j] then
                diffs = diffs + 1
                if t != 1 or j % 4 != 1 or before[j] != 170 or after[j] != 171 then
                    println("Unexpected stroke edit at tick " + Convert.i32_to_text(t + 2))
                    return 5
                end if
                if before[j - 1] != 378 or before[j + 1] != 1 then
                    println("Expected a single pixel at x=378")
                    return 6
                end if
                println("Changed command " + Convert.i32_to_text(j / 4 + 1) + " of " + Convert.i32_to_text(n / 4))
            end if
        end for
        if t == 1 then
            if diffs != 1 then
                println("Expected exactly one changed row")
                return 7
            end if
            raster::stamp(old_pixels, before, n)
            raster::stamp(new_pixels, after, m)
            let mut pixels = 0
            for j in range(512 * 288)
                if old_pixels[j] != new_pixels[j] then
                    if j != 170 * 512 + 378 and j != 171 * 512 + 378 then
                        println("Unexpected pixel change at index " + Convert.i32_to_text(j))
                        return 8
                    end if
                    pixels = pixels + 1
                end if
            end for
            if pixels != 2 or old_pixels[170 * 512 + 378] != new_pixels[171 * 512 + 378] then
                println("Expected the fleck to move down one row with the same color")
                return 9
            end if
        end if
    end for
    println("Native animation moved one pixel from (378, 170) to (378, 171). Both adjacent ticks matched.")
    return 0
end fn
