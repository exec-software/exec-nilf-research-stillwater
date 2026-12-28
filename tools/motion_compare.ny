# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
module motion_compare

import nil.std.core
import nil.std.collections
import nil.std.system
import old_scene
import landscape

# Each graph stages its own scene and reuses its own stroke buffer.
# Compare the initial still and every animated tick in one full period.
fn scene(seed: i32, cam: i32) -> i32
    let view = "seed=" + Convert.i32_to_text(seed) + " camera=" + Convert.i32_to_text(cam)
    let old_pixels = new_with_value(512 * 288, 0)
    let new_pixels = new_with_value(512 * 288, 0)
    let old_mask = new_with_value(512 * 288, 0)
    let new_mask = new_with_value(512 * 288, 0)
    let old_samples = new_with_value(118 * 72, 0)
    let new_samples = new_with_value(118 * 72, 0)
    if old_scene::stage(old_pixels, seed, cam, old_samples, old_mask) != 0 then
        println(view + " baseline stage failed")
        return 1
    end if
    if landscape::stage(new_pixels, seed, cam, new_samples, new_mask) != 0 then
        println(view + " current stage failed")
        return 1
    end if
    for j in range(512 * 288)
        if old_pixels[j] != new_pixels[j] or old_mask[j] != new_mask[j] then
            println(view + " stage mismatch at pixel " + Convert.i32_to_text(j))
            return 1
        end if
    end for

    let old_out = new_with_value(8192, -1)
    let new_out = new_with_value(8192, -2)
    let mut commands = 0
    let mut tick = 0
    while tick <= 9504 do
        let before = old_scene::motion(old_out, old_mask, seed, cam, tick)
        let after = landscape::motion(new_out, new_mask, seed, cam, tick)
        if before <= 0 or before > old_out.len() or before % 4 != 0 or before != after then
            let counts = Convert.i32_to_text(before) + " vs " + Convert.i32_to_text(after)
            println(view + " tick=" + Convert.i32_to_text(tick) + " used=" + counts)
            return 1
        end if
        for j in range(before)
            if old_out[j] != new_out[j] then
                let position = " tick=" + Convert.i32_to_text(tick) + " index=" + Convert.i32_to_text(j)
                let values = Convert.i32_to_text(old_out[j]) + " vs " + Convert.i32_to_text(new_out[j])
                println(view + position + " data=" + values)
                return 1
            end if
        end for
        commands = commands + before / 4
        tick = tick + 1
    end while
    println(view + " ticks=0..9504 matching strokes=" + Convert.i32_to_text(commands))
    return 0
end fn

fn main() -> i32
    if arg_count() != 1 then return 2 end if
    let view = arg(0)
    if view == "1" then return scene(37, 0) end if
    if view == "2" then return scene(4568, 0) end if
    if view == "3" then return scene(9719, 0) end if
    if view == "4" then return scene(0, -128) end if
    if view == "5" then return scene(9999, 128) end if
    return 2
end fn
