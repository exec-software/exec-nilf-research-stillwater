# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
module motion_check

import nil.std.core
import nil.std.collections
import nil.std.system
import landscape
import raster

# Run the actual canvas graphs without a window. At tick zero compare
# every pixel with the original one-pass Hivemind renderer.
fn scene(seed: i32, cam: i32, first: i32, export_frames: bool) -> bool
    let backdrop = new_with_value(512 * 288, 0)
    let land = new_with_value(512 * 288, 0)
    let still = new_with_value(512 * 288, 0)
    let frame = new_with_value(512 * 288, 0)
    let samples = new_with_value(118 * 72, 0)
    let strokes = new_with_value(8192, 0)
    let repeat = new_with_value(8192, 0)
    let output = new_u8(442754, 0 as u8)
    if landscape::paint(still, seed, cam, samples) != 0 then return false end if
    if landscape::stage(backdrop, seed, cam, samples, land) != 0 then return false end if
    # A short tail must keep its original bytes, including after a
    # successful record. Later dashes cannot clear the failure cursor.
    let tiny = new_with_value(3, -77)
    if landscape::motion(tiny, land, seed, cam, 13) != -1 then return false end if
    for j in range(3)
        if tiny[j] != -77 then return false end if
    end for
    let partial = new_with_value(7, -77)
    if landscape::motion(partial, land, seed, cam, 13) != -1 then return false end if
    if landscape::motion(strokes, land, seed, cam, 13) < 8 then return false end if
    for j in range(4)
        if partial[j] != strokes[j] then return false end if
    end for
    for j in range(3)
        if partial[j + 4] != -77 then return false end if
    end for
    let mut tick = 0
    while tick <= 60 do
        let time = if tick == 0 then 0 else first + tick end if
        let used = landscape::motion(strokes, land, seed, cam, time)
        if used <= 0 or used % 4 != 0 or used > strokes.len() then return false end if
        if tick > 0 then
            if landscape::motion(repeat, land, seed, cam, time + 9504) != used then return false end if
            for j in range(used)
                if strokes[j] != repeat[j] then return false end if
            end for
        end if
        let mut i = 0
        while i < used do
            let x = strokes[i]
            let y = strokes[i + 1]
            let width = strokes[i + 2]
            if x < 0 or width <= 0 or x + width > 512 or y < 0 or y >= 288 then return false end if
            for j in range(width)
                if land[y * 512 + x + j] != 0 then return false end if
            end for
            i = i + 4
        end while
        if tick == 0 or (export_frames and tick % 2 == 0) then
            for j in range(512 * 288)
                frame[j] = backdrop[j]
            end for
            raster::stamp(frame, strokes, used)
            if tick == 0 then
                for j in range(512 * 288)
                    if still[j] != frame[j] then return false end if
                end for
            else
                let name = Convert.i32_to_text(time) + ".png"
                if not raster::write_frame(name, frame, output) then return false end if
            end if
        end if
        tick = tick + 1
    end while
    return true
end fn

fn main() -> i32
    let save = arg_count() == 1 and arg(0) == "--frames"
    if not scene(37, 0, 0, save) then return 1 end if
    if not scene(4568, 0, 60, save) then return 2 end if
    if not scene(9719, 0, 120, save) then return 3 end if
    if not scene(0, -128, 384, false) then return 4 end if
    if not scene(9999, 128, 512, false) then return 5 end if
    println("Five stills matched. 300 animation ticks passed clipping, occlusion and loop checks.")
    return 0
end fn
