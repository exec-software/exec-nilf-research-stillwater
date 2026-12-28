# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
module motion_timing

import nil.std.core
import nil.std.collections
import old_scene
import landscape

@ifdef MOTION_VM
import nil.std.datetime
import nil.std.system
@else
@interop("host")
fn motion_clock_ns(cpu: i64) -> i64
end fn

@interop("host")
fn motion_batch_pairs() -> i64
end fn
@endif

fn batch(out: array<i32>, mask: array<i32>, previous: bool) -> i64
    let mut digest = 0 as i64
    let mut tick = 2
@ifdef MOTION_VM
    let wall = monotonic_milliseconds()
@else
    let wall = motion_clock_ns(0 as i64)
    let cpu = motion_clock_ns(1 as i64)
@endif
    while tick <= 121 do
        let n = if previous then old_scene::motion(out, mask, 37, 0, tick) else landscape::motion(out, mask, 37, 0, tick) end if
        if n <= 0 or n > 8192 then return -1 as i64 end if
        digest = digest + (n as i64) + (out[n - 1] as i64)
        tick = tick + 1
    end while
@ifdef MOTION_VM
    let wall_ms = monotonic_milliseconds() - wall
    if wall_ms <= 0 then return -1 as i64 end if
    println(Convert.i64_to_text(wall_ms))
@else
    let cpu_ns = motion_clock_ns(1 as i64) - cpu
    let wall_ns = motion_clock_ns(0 as i64) - wall
    if cpu < 0 or wall < 0 or cpu_ns <= 0 or wall_ns <= 0 then return -1 as i64 end if
    println(Convert.i64_to_text(cpu_ns) + " " + Convert.i64_to_text(wall_ns))
@endif
    return digest
end fn

fn main() -> i32
@ifdef MOTION_VM
    if arg_count() != 1 then return 2 end if
    let pairs = Convert.to_i32(arg(0))
@else
    let pairs = motion_batch_pairs() as i32
@endif
    if pairs < 2 or pairs > 100 or pairs % 2 != 0 then return 2 end if
    let pixels = new_with_value(512 * 288, 0)
    let mask = new_with_value(512 * 288, 0)
    let samples = new_with_value(118 * 72, 0)
    let a = new_with_value(8192, -1)
    let b = new_with_value(8192, -2)
    if landscape::stage(pixels, 37, 0, samples, mask) != 0 then return 3 end if

    # Warm both versions and compare every emitted word outside the timed sections.
    let mut tick = 2
    while tick <= 121 do
        let n = old_scene::motion(a, mask, 37, 0, tick)
        if n <= 0 or n > 8192 or n != landscape::motion(b, mask, 37, 0, tick) then return 4 end if
        for j in range(n)
            if a[j] != b[j] then return 5 end if
        end for
        tick = tick + 1
    end while
    for i in range(pairs)
        let first = batch(a, mask, i % 2 == 0)
        let second = batch(a, mask, i % 2 != 0)
        if first < 0 or first != second then return 6 end if
    end for
    return 0
end fn
