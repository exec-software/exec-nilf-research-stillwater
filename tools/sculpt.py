# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Trace Stillwater into binary Hivemind source. All drawing runs in NIL."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, sdk_root

sys.path.insert(0, str(hive_path(sdk_root())))
from hive import (
    all_of,
    all_of_values,
    any_of,
    array,
    branch,
    break_if,
    call,
    cell,
    check,
    choose,
    current,
    fn,
    format_text,
    layout,
    link,
    loop,
    module,
    reload_point,
    reload_run,
    ret,
    show,
    span,
    state,
    test,
    tuple_,
    unit,
    writer,
)

# Named runtime state survives code edits and input-only runs within this VM.
frames = state("frames", "i32", 0)

W, H = 512, 288
GRID_ROWS, GRID_MARGIN, GRID_STEP = 118, 32, 8
# The visit bounds cover the viewport and an off-screen margin on each side.
MAX_SAMPLES = GRID_ROWS * ((W + 2 * GRID_MARGIN + GRID_STEP - 1) // GRID_STEP)


def when(condition):
    return lambda body: branch(condition, body)


# Public functions in contours.hvb are shared by all three languages.
@fn(public=True)
def distance(x):
    return (x < 0).select(-x, x)


def scatter_value(value):
    n = value % 4093
    return (n * (n * 97 + 31) % 104729) % 1000


@fn(public=True)
def scatter(x, y, seed):
    return scatter_value(x * 113 + y * 307 + seed * 83 + 900000)


# waves.ny includes this declaration directly. Its name belongs to waves.
@fn
def phase(x, w):
    return (x + w * 4096) % (w * 2) - w


# The Matrix module uses this centerline for both steps and tree clearance.
@fn
def centerline(depth):
    return 164 + (depth - 43) * 4


def wave(x, w):
    return call("waves::wave", x, w)


@fn
def blend(a, b, n, w):
    def channel(factor):
        # One graph argument serves both input channels and the packed result.
        factor = current()(factor)
        lo, hi = (a // factor) % 256, (b // factor) % 256
        return (lo + (hi - lo) * n // w) * factor

    return channel(65536) + channel(256) + channel(1)


def fill(p, offset, count, color):
    # A clipped row fits completely. A short destination is a renderer error.
    written = call("nil::std::collections::try_fill_range", p, offset, count, color)
    check(written)


def clipped_box(x, y, w, h):
    left = (x < 0).select(0, x)
    end_x, end_y = x + w, y + h
    right = (end_x > W).select(W, end_x)
    bottom = (end_y > H).select(H, end_y)
    first = (y < 0).select(0, y)
    width = right - left
    branch(width <= 0, lambda: ret())
    return left, first, width, bottom


@fn(share_literals=True)
def box(p: "array<i32>", x, y, w, h, c):
    left, first, width, bottom = clipped_box(x, y, w, h)
    branch(bottom <= first, lambda: ret())
    check(call("nil::std::collections::try_fill_rows",
               p, first * W + left, width, bottom - first, W, c))


# The pinned mobile runtime and its Matrix library only know try_fill_range.
# Resolve the same calls to this declaration in the shared landscape module.
@fn(name="box", share_literals=True)
def landscape_box(p: "array<i32>", x, y, w, h, c):
    left, first, width, bottom = clipped_box(x, y, w, h)
    with span(first, bottom, hoist_literals=True) as row:
        fill(p, row * W + left, width, c)


def line(p, x, y, width, color):
    box(p, x, y, width, 1, color)


def sky_and_water(p, seed, *, sky, lake, haze):
    # A lazy choice evaluates only the blend for this band of the sky or lake.
    @span(0, H, hoist_literals=True)
    def background(y):
        color = choose(
            y < 60,
            lambda: blend(sky[0], sky[1], y, 60),
            lambda: choose(
                y < 121,
                lambda: blend(sky[1], sky[2], y - 60, 61),
                lambda: blend(*lake, y - 121, H - 121),
            ),
        )

        fill(p, y * W, W, color)

    @span(0, 34, hoist_literals=True)
    def clouds(i):
        x = call("contours::scatter", i, 4, seed) % 574 - 54
        y = call("contours::scatter", i, 9, seed) % 76 + 5
        width = call("contours::scatter", i, 7, seed) % 66 + 5
        color = blend(*haze, y, 81)
        line(p, x, y, width, color)
        line(p, x + width // 3, y - 1, width // 2, color)


def daylight_disc(p, sun):
    @span(-26, 27, hoist_literals=True)
    def disc(j):
        width = cell(0)

        @loop
        def radius():
            w = width.v
            break_if(w * w + j * j >= 26 * 26)
            width.v = w + 1

        w = width.v
        line(p, sun - w, 70 + j, 2 * w, (j < 8).select(0xFFF4B8, 0xFFDF89))

    line(p, sun - 39, 74, 42, 0xFFBA78)
    line(p, sun + 8, 80, 36, 0xFFB375)


def water_light(p, sun, seed, *, light, dark, reflection):
    @span(0, 1800, hoist_literals=True)
    def ripples(k):
        x = call("contours::scatter", k, 15, seed) % (W + 8) - 8
        y = call("contours::scatter", k, 21, seed) % (H - 121) + 121
        n = call("contours::scatter", k, 41, seed)
        color = choose(
            n < 510,
            lambda: blend(*light, y - 121, H - 121),
            lambda: blend(*dark, y - 121, H - 121),
        )
        line(p, x, y, 1 + n % 13, color)

    @span(0, 240, hoist_literals=True)
    def glints(t):
        y = call("contours::scatter", t, 24, seed) % 155 + 121
        w = (y - 121) // 3 + 16
        x = sun + call("contours::scatter", t, 2, seed) % (w * 2) - w
        line(
            p,
            x,
            y,
            1 + call("contours::scatter", t, 9, seed) % 17,
            blend(*reflection, y - 121, 155),
        )


@fn(share_literals=True)
def atmosphere(p: "array<i32>", sun, seed):
    sky_and_water(p, seed, sky=(0x393161, 0xED7880, 0xFFD580),
                  lake=(0xC58985, 0x193653), haze=(0x98547B, 0xFFB17A))
    daylight_disc(p, sun)
    water_light(p, sun, seed, light=(0xF4AD89, 0x346282),
                dark=(0xAE7585, 0x132D4C), reflection=(0xFFEA98, 0xCE6973))


def stars_and_moon(p, sun, seed):
    # Jitter one star within each cell. Leave a clear circle around the crescent.
    @span(0, 28 * 4, hoist_literals=True)
    def star(i):
        x = i % 28 * 18 + 5 + call("contours::scatter", i, 65, seed) % 17
        y = i // 28 * 17 + 3 + call("contours::scatter", i, 72, seed) % 16
        dx, dy = x - sun, y - 28

        @when(dx * dx + dy * dy > 21 * 21)
        def shine():
            light = call("contours::scatter", i, 81, seed)
            at = y * W + x
            p[at] = (light < 360).select(0xFFF9CC, 0x909DE2)

            @when(light < 95)
            def rays():
                for offset in (-W, W, -1, 1):
                    p[at + offset] = 0x9BB7FF

    # Subtract an offset disc. The unlit portion retains the sky gradient.
    @span(-16, 17, hoist_literals=True)
    def row(y):
        start = (28 + y) * W + sun
        square = y * y
        dy = y + 5
        shadow = dy * dy

        @span(-16, 17)
        def pixel(x):
            radius = x * x + square
            dx = x - 8
            cut = dx * dx + shadow

            @when(all_of_values(radius <= 16 * 16, cut > 16 * 16))
            def crescent():
                p[start + x] = (radius > 15 * 15).select(0xC0D8FF, 0xFFF4C7)


def night_atmosphere():
    """Build a private drop-in atmosphere graph for both scene modules."""
    @fn(name="atmosphere", share_literals=True)
    def night(p: "array<i32>", sun, seed):
        sky_and_water(p, seed, sky=(0x271831, 0x965983, 0xF39FBC),
                      lake=(0x8B6C8A, 0x342623), haze=(0x4D3D6B, 0xD791B2))
        stars_and_moon(p, sun, seed)
        water_light(p, sun, seed, light=(0xAF8AA2, 0x4B486C),
                    dark=(0x62486D, 0x27202F), reflection=(0xFFEFF5, 0x775F9B))

    return bytes(night)


@fn
def bird(p: "array<i32>", x, y):
    line(p, x - 3, y, 2, 0x4B3558)
    line(p, x - 1, y + 1, 2, 0x4B3558)
    line(p, x + 1, y, 2, 0x4B3558)


# Three mountain ranges with different parallax, light and snowfields.
def mountains(p, cam, seed):
    @span(0, W)
    def slice_at(x):
        u = x + cam // 4 + seed % 37
        slope = wave(u + 21, 78)
        peak = 33 + slope * 5 // 6 + wave(u + 16, 23) // 2 + wave(u, 6) // 2
        lit = wave(u + 22, 78) > slope
        box(p, x, peak, 1, 121 - peak, lit.select(0xD37C80, 0xBE6B80))
        box(p, x, peak + wave(u, 17) // 2, 1, wave(u + 35, 13) * 2, lit.select(0xE28A80, 0xB6657D))

        @when(peak < 65)
        def snow():
            box(p, x, peak, 1, (65 - peak) // 2 + wave(u, 9) // 2, 0xFFC197)

        a = x + cam // 2 + seed % 19
        slope = wave(a + 40, 91)
        ridge = (
            51
            + slope * 4 // 7
            + wave(a + 11, 31) // 2
            + wave(a, 12) // 2
            + call("contours::scatter", a, 1, seed) % 3
        )
        bright = wave(a + 41, 91) > slope
        box(p, x, ridge, 1, 121 - ridge, bright.select(0xA65B79, 0x754B73))
        box(p, x, ridge + wave(a, 9) // 2, 1, wave(a + 33, 12) * 2, bright.select(0xC76A74, 0x684871))

        @when(ridge < 82)
        def snowline():
            tall = (82 - ridge) // 2 + wave(a, 11) // 2
            box(p, x, ridge, 1, tall, bright.select(0xFFAC8C, 0xB57A98))

        t = x + cam * 3 // 4 + seed % 31
        y = (
            95
            + wave(t + 101, 79) // 4
            + wave(t + 15, 17) // 3
            - call("contours::scatter", t, 41, seed) % 5
        )
        box(p, x, y, 1, 121 - y, 0x513F67)
        box(p, x, 121, 1, (121 - y) // 3, 0x785276)

    line(p, 0, 120, W, 0xE28D80)
    line(p, 301 - cam // 2, 121, 61, 0xFFD88B)


FLOCK = ((272, 49), (285, 43), (295, 48), (265, 55), (281, 58))


@fn
def ranges(p: "array<i32>", cam, seed):
    mountains(p, cam, seed)
    flock = array(*(tuple_(x, y) for x, y in FLOCK))

    @span(0, flock.method("len"))
    def fly(i):
        x, y = flock[i].unpack(2)
        bird(p, x - cam // 3, y)


@fn
def column(p: "array<i32>", x, y, h, top, light, dark):
    # The top covers row y. The two inner strips change only the bottom
    # edge, so draw their exposed tips instead of repainting each face.
    box(p, x - 4, y + 1, 4, h, dark)
    box(p, x, y + 1, 4, h, light)
    line(p, x - 2, y + h + 1, 2, dark)
    line(p, x, y + h + 1, 2, light)
    line(p, x - 2, y - 2, 4, top)
    box(p, x - 4, y - 1, 8, 2, top)
    line(p, x - 2, y + 1, 4, top)


@fn
def fir(p: "array<i32>", x, y, h, light, dark):
    box(p, x - 1, y - h, 2, h, 0x432C47)

    @span(0, 3)
    def tier(j):
        start = y - h + j * h // 6
        length = h // 3 + j * h // 15

        @span(0, length)
        def needles(i):
            w = 1 + i * 3 // 7 + (i % 4) // 3
            line(p, x - w, start + i, w + 1, dark)
            line(p, x + 1, start + i, w, light)


@fn
def lookout(p: "array<i32>", x, y):
    box(p, x - 26, y - 3, 53, 5, 0x573A4B)
    posts = array(-21, -9, 8, 19)

    @span(0, posts.method("len"))
    def support(i):
        box(p, x + posts[i], y - 15, 3, 16, 0x3A283E)

    @span(0, 13)
    def braces(i):
        box(p, x - 20 + i, y - 14 + i, 3, 1, 0x5E3440)
        box(p, x + 18 - i, y - 14 + i, 3, 1, 0x5E3440)

    box(p, x - 23, y - 37, 46, 23, 0x8A3F3E)
    box(p, x - 23, y - 37, 27, 23, 0x552C43)
    box(p, x - 20, y - 35, 21, 13, 0xFF9D45)
    box(p, x + 6, y - 35, 15, 13, 0xFFD169)
    box(p, x - 19, y - 34, 19, 6, 0xFFDB78)
    box(p, x + 7, y - 34, 13, 6, 0xFFF6AB)
    mullions = array(-15, -7, 11, 16)

    @span(0, mullions.method("len"))
    def window(i):
        box(p, x + mullions[i], y - 35, 2, 13, 0x663344)

    box(p, x - 22, y - 30, 44, 1, 0xAD5040)
    box(p, x + 2, y - 36, 3, 21, 0x542737)
    box(p, x - 28, y - 16, 56, 3, 0x40263C)
    line(p, x - 28, y - 17, 56, 0xFF9B4A)

    @span(-27, 28, 6)
    def railing(dx):
        box(p, x + dx, y - 21, 1, 5, 0x422A42)

    line(p, x - 28, y - 21, 56, 0x4A2B41)
    box(p, x - 18, y - 53, 5, 13, 0x43283C)
    box(p, x - 19, y - 54, 7, 2, 0x30263C)

    @span(0, 14)
    def gable(j):
        line(p, x - 11 - j, y - 52 + j, 24 + 2 * j, 0x42243C)
        line(p, x - 10 - j, y - 53 + j, 21 + 2 * j, 0xCE5034)
        line(p, x + 4 + j, y - 53 + j, 7, 0xFF8245)

    box(p, x - 29, y - 40, 58, 3, 0x37283E)
    line(p, x - 28, y - 41, 56, 0xFFAB56)
    box(p, x - 4, y - 68, 1, 16, 0x352942)
    box(p, x - 3, y - 68, 11, 5, 0xE84438)
    box(p, x + 6, y - 67, 6, 4, 0xFF8850)
    line(p, x - 17, y - 57, 6, 0xF4A381)
    line(p, x - 14, y - 59, 10, 0xEEA080)
    line(p, x - 11, y - 62, 13, 0xEC9C82)
    line(p, x - 5, y - 65, 7, 0xD99086)


def along_path(u, depth):
    return call("erosion::path_distance", u, depth)


def trail(u, depth):
    # Only the rows containing steps need the Matrix path calculation.
    return all_of(depth >= 44, lambda: depth <= 65, lambda: along_path(u, depth) < 6)


# The Ny and Matrix profile supplies the islands. The graph applies the
# lookout terrace and its descending footpath to the same world coordinates.
@fn
def elevation(u, depth, seed):
    def hills():
        h = call("relief::ridges", u, depth, seed)
        dx = call("contours::distance", u - 168)
        dz = call("contours::distance", depth - 43)
        shelf = 15 - dx // 9 - dz // 2
        stepped = all_of_values(shelf > h, shelf < 11).select(shelf, h)
        return all_of_values(dx < 35, dz < 6).select(11, stepped)

    return choose(trail(u, depth), lambda: (67 - depth) // 2, hills)


# Both passes must visit exactly the same samples in exactly the same order.
# Refill every visited slot on each render so live edits take effect immediately.
def grid(cam):
    rows, margin = GRID_ROWS, GRID_MARGIN

    def emit(body):
        @span(0, rows)
        def scan(depth):
            @span(-144 + (depth % 2) * 4, W + 144, GRID_STEP)
            def visit(u):
                x = u - cam
                branch(all_of_values(x > -margin, x < W + margin), lambda: body(x, u, depth))

    return emit


@fn
def reflection(p: "array<i32>", seed, cam, samples: "array<i32>"):
    index = cell(0)

    @grid(cam)
    def reflect(x, u, depth):
        alt = elevation(u, depth, seed)
        samples[index.v] = alt
        index.v = index.v + 1

        # Deeper reflections start below the bottom of the lake.
        @when(all_of_values(depth < 83, alt > 0))
        def silhouette():
            y = 123 + depth * 2
            height = alt * 2 + call("contours::scatter", u, depth, seed) % 7 + 5
            box(p, x - 5, y, 11, height, 0x513D5B)
            line(p, x - 2, y + height, 7, 0x6A4C65)
            line(p, x - 4, y + height + 2, 4, 0x443D5A)


@fn
def terrain(p: "array<i32>", seed, cam, samples: "array<i32>"):
    index = cell(0)

    @grid(cam)
    def land(x, u, depth):
        alt = samples[index.v]
        index.v = index.v + 1
        ground = 123 + depth * 2
        y = ground - alt * 4
        n = call("contours::scatter", u, depth, seed)

        @when(all_of_values(alt > 0, y < H + 35))
        def voxel():
            warm = n % 3 == 0
            dark = warm.select(0x523955, 0x45334F)
            light = warm.select(0xA05B59, 0x8D4E55)
            zone = (alt < 3).select(
                0xED9759, (alt < 7).select(0xC67745, (alt < 13).select(0x936047, 0x616048))
            )
            is_path = trail(u, depth)
            top = is_path.select(0xFFB958, (n % 4 == 0).select(zone + 0x0A0C03, zone))
            column(p, x, y, alt * 4, top, light, dark)
            branch(all_of_values(alt > 2, n % 4 == 1), lambda: line(p, x + 1, y + 2, 3, 0xE38445))
            branch(all_of_values(alt > 3, n % 4 == 2), lambda: line(p, x - 2, y - 1, 3, 0xE8AC5C))

            # Check clearance only where a pine could actually grow.
            grow = all_of_values(n < (alt < 7).select(80, 156), alt >= 3)

            def outside_lookout():
                return any_of(
                    depth < 31,
                    lambda: depth > 73,
                    lambda: call("contours::distance", u - 168) > 44,
                )

            @when(all_of(grow, outside_lookout, lambda: along_path(u, depth) > 12))
            def pine():
                h = 12 + n % 21 + depth // 7
                shadow = (depth < 29).select(0x514365, warm.select(0x183748, 0x212F46))
                needles = (depth < 29).select(0x88526A, warm.select(0x4A7062, 0x40535A))
                fir(p, x, y, h, needles, shadow)

            branch(all_of_values(depth == 43, u == 164), lambda: lookout(p, x, y))

            @when(all_of_values(is_path, depth % 5 == 4))
            def lantern():
                box(p, x + 1, y - 9, 2, 9, 0x543149)
                box(p, x, y - 9, 4, 3, 0xFF9B3F)
                box(p, x + 1, y - 9, 2, 2, 0xFFEFA0)
                line(p, x, y - 10, 4, 0x51314A)

        branch(all_of_values(alt == 0, ground < H), lambda: line(p, x - 2, ground + 3, n % 7 + 5, 0xFEB372))


@fn(defer=True)
def sail(p: "array<i32>", x, y) -> None:
    sail_shape(p, x, y, line, box)


def sail_shape(p, x, y, line, box, flutter=None):
    line(p, x - 20, y + 4, 42, 0xFFB667)
    line(p, x - 10, y + 6, 23, 0xEA835A)
    box(p, x - 14, y, 29, 2, 0x41293C)
    line(p, x - 11, y + 2, 22, 0x34263B)
    box(p, x - 2, y - 28, 1, 28, 0x532C42)

    @span(0, 21)
    def canvas(j):
        line(p, x - 1, y - 25 + j, 1 + j * 2 // 3, 0xFFE19B)
        line(p, x - 4 - j // 2, y - 24 + j, 1 + j // 2, 0xE86444)

    if flutter is None:
        line(p, x - 1, y - 28, 6, 0xF34F38)
    else:
        line(p, x - 1, y - 28, 3, 0xF34F38)
        line(p, x + 2, y - 28 + flutter, 3, 0xF34F38)
    line(p, x - 5, y + 8, 11, 0x914657)
    line(p, x - 2, y + 11, 8, 0xE07857)


# Uncompressed 24-bit, top-left-origin TGA. Width and height are little-endian.
@fn
def tga_header(width, height) -> "array<u8>":
    def octet(value):
        return current()(value).cast("u8")

    zero = octet(0)
    return array(
        zero,
        zero,
        octet(2),
        zero,
        zero,
        zero,
        zero,
        zero,
        zero,
        zero,
        zero,
        zero,
        (width % 256).cast("u8"),
        (width // 256).cast("u8"),
        (height % 256).cast("u8"),
        (height // 256).cast("u8"),
        octet(24),
        octet(32),
    )


def write_tga(p, path, scale, out, *, packed):
    width, height = scale * W, scale * H
    header = tga_header(width, height)

    with span(0, 18) as i:
        out[i] = header[i]

    if packed:
        check(call("nil::std::image::try_pack_bgr24", p, W, H, scale, out, 18))
    else:
        # The author traces this original loop only for profiling and live replay.
        with span(0, height) as y:
            offset = (y // scale) * W
            start = 18 + y * width * 3

            with span(0, width) as x:
                c = p[offset + x // scale]
                i = start + x * 3
                out[i] = (c % 256).cast("u8")
                out[i + 1] = ((c // 256) % 256).cast("u8")
                out[i + 2] = (c // 65536).cast("u8")

    failed = call("nil::std::io::write_bytes_atomic", path, out, True).method("is_error")
    branch(
        failed,
        lambda: show("Could not write image. Check the output directory and file permissions."),
        lambda: show(format_text("Saved ", path)),
    )
    return failed.select(1, 0)


@fn
def save(p: "array<i32>", path: str, scale, out: "array<u8>"):
    return write_tga(p, path, scale, out, packed=True)


def scalar_writer():
    @fn(name="save")
    def reference(p: "array<i32>", path: str, scale, out: "array<u8>"):
        return write_tga(p, path, scale, out, packed=False)

    return bytes(reference)


# Trace the same drawing instructions into both the desktop and phone entry points.
def draw_scene(p, seed, cam, samples):
    atmosphere(p, 336 - cam // 5, seed)
    ranges(p, cam, seed)
    reflection(p, seed, cam, samples)
    sail(p, 329 - cam, 207)
    terrain(p, seed, cam, samples)


@fn(public=True)
def paint(p: "array<i32>", seed, cam, samples: "array<i32>"):
    draw_scene(p, seed, cam, samples)
    return 0


# The native canvas keeps one background texture per landscape. The layer
# above the boat doubles as a visibility mask for the animated strokes.
@fn(public=True)
def stage(p: "array<i32>", seed, cam, samples: "array<i32>", land: "array<i32>"):
    atmosphere(p, 336 - cam // 5, seed)
    mountains(p, cam, seed)
    reflection(p, seed, cam, samples)

    fill(land, 0, W * H, 0)

    terrain(land, seed, cam, samples)

    @span(0, W * H)
    def composite(i):
        @when(land[i] != 0)
        def cover():
            p[i] = land[i]

    return 0


STROKE = layout("i32", "i32", "i32", "rgb")


@fn(share_literals=True)
def stroke(out: "array<i32>", land: "array<i32>", at, x, y, width, color):
    # Split a run wherever it passes behind the foreground. Four i32s
    # describe a visible span. Propagate overflow without partial commands.
    # A negative cursor is sticky. Either sign bit makes the OR negative.
    branch((at | y) < 0, lambda: ret(at))
    branch(y >= H, lambda: ret(at))

    # A point needs one mask read. The bit test clips both edges for a
    # power-of-two canvas. Other widths use the general scan below.
    if W > 0 and (W & (W - 1)) == 0:
        @when(width == 1)
        def point():
            branch((x & (W - 1)) != x, lambda: ret(at))
            rows = writer(out, STROKE, start=at, short_circuit=True)
            branch(land[y * W + x] == 0, lambda: rows.emit(x, y, 1, color))
            ret(rows.used)

    left = (x < 0).select(0, x)
    end = x + width
    right = (end > W).select(W, end)
    branch(left >= right, lambda: ret(at))
    rows = writer(out, STROKE, start=at, short_circuit=True)
    row = y * W
    first_pixel = row + left
    end_pixel = row + right
    cursor = cell(first_pixel)
    one = current()(1)

    # Scan alternating hidden and visible runs. Every probe stays inside
    # the clipped interval. The first visible pixel is already known when
    # the second loop starts, and a hidden pixel ends it without a reread.
    @loop
    def scan():
        @loop
        def skip():
            pixel = cursor.v
            for _ in range(2):
                break_if(land[pixel] == 0)
                pixel = pixel + one
                branch(pixel == end_pixel, lambda: ret(rows.used))
                cursor.v = pixel

        first = cursor.v

        @loop
        def visible():
            pixel = cursor.v
            for _ in range(2):
                pixel = pixel + one
                cursor.v = pixel
                break_if(pixel == end_pixel)
                break_if(land[pixel] != 0)

        stop = cursor.v
        rows.emit(first - row, y, stop - first, color)
        break_if(stop == end_pixel)
        following = stop + one
        break_if(following == end_pixel)
        cursor.v = following

    return rows.used


def color_ramp(first, last, steps):
    # Both endpoints are fixed. Bind only the changing channel slopes
    # outside the fleck loop. Keep signed division in NIL so decreasing
    # channels truncate toward zero, exactly as they do in blend().
    base = current()(first)
    width = current()(steps)
    channels = []
    for scale in (65536, 256, 1):
        delta = (last // scale) % 256 - (first // scale) % 256
        if delta:
            channels.append((current()(delta), current()(scale) if scale != 1 else None))

    def sample(position):
        color = base
        for delta, scale in channels:
            shift = delta * position // width
            color = color + (shift if scale is None else shift * scale)
        return color

    return sample


@fn(public=True, share_literals=True)
def motion(out: "array<i32>", land: "array<i32>", seed, cam, tick):
    # Tick zero exactly reconstructs the original still. All positions
    # depend on elapsed time, so a dropped frame never causes catch-up work.
    count = cell(0)

    def dash(x, y, width, color):
        count.v = stroke(out, land, count.v, x, y, width, color)

    @when(tick > 0)
    def shimmer():
        sun = 336 - cam // 5
        seed_offset = seed * 83 + 900000
        # Bind the three row offsets once per tick, before the water loop.
        origins = {row: seed_offset + row * 307 for row in (52, 32, 11)}
        sunlight = color_ramp(0xF79D6A, 0xFFF2B1, 24)
        water = color_ramp(0xEEA38B, 0x477B9E, 167)

        @span(0, current()(340), hoist_literals=True)
        def fleck(i):
            step_x = i * 113

            def sample(row):
                return scatter_value(step_x + origins[row])

            n = sample(52)
            t = (tick + n) % 48
            # t is already in one complete period of the triangular wave.
            strength = (t < 24).select(t, 48 - t)
            size = strength * (4 + n % 12) // 24

            # At sparkle strength even the shortest fleck is visible.
            # A zero-width fleck needs neither position nor color.
            @when(size > 0)
            def visible():
                y = 124 + sample(32) % 163
                position = sample(11)
                step = t // 4 - 6
                drift = (n % 2 == 0).select(step, -step)
                offset = size // 2

                # Only sunlit flecks need the reflection width and sparkle test.
                def sunlit():
                    half = (y - 121) // 3 + 19
                    x = sun + position % (half * 2) - half + drift
                    dash(x - offset, y, size, sunlight(strength))

                    @when(strength > 20)
                    def crest():
                        @when(n % 5 == 0)
                        def sparkle():
                            dash(x, y - 1, 1, 0xFFF3BC)
                            dash(x, y + 1, 1, 0xFFF3BC)

                def open_water():
                    x = position % (W + 12) - 6 + drift
                    dash(x - offset, y, size, water(y - 121))

                branch(i < 135, sunlit, open_water)

    for i, (x, y) in enumerate(FLOCK):
        # Stagger the wing beats and let each bird clear an edge before wrapping.
        u = (x - cam // 3 + tick // 2 + 8) % (W + 16) - 8
        v = y + wave(tick // 6 + i + 3, 9) - (6 - i)
        wing = (tick == 0).choose(lambda: 0, lambda: wave(tick + i * 3, 8) // 2 - 1)
        # Keep the inner wing feathers connected throughout the upstroke.
        joint = (wing + 1) // 2
        dash(u - 3, v + wing, 1, 0x4B3558)
        dash(u - 2, v + joint, 1, 0x4B3558)
        dash(u - 1, v + 1, 2, 0x4B3558)
        dash(u + 1, v + joint, 1, 0x4B3558)
        dash(u + 2, v + wing, 1, 0x4B3558)

    def strip(_, x, y, width, color):
        dash(x, y, width, color)

    def rectangle(_, x, y, width, height, color):
        @span(y, y + height)
        def rows(row):
            dash(x, row, width, color)

    x = 329 - cam + wave(tick // 6 + 12, 24) - 12
    y = 207 + wave(tick + 12, 24) // 8 - 1
    flutter = (tick == 0).choose(lambda: 0, lambda: wave(tick, 8) // 3 - 1)
    sail_shape(out, x, y, strip, rectangle, flutter)
    return count.v


@fn
def render(p: "array<i32>", path: str, seed, cam, scale, samples: "array<i32>", out: "array<u8>"):
    draw_scene(p, seed, cam, samples)
    return save(p, path, scale, out)


# The VM may be paused inside this loop during an upgrade. Preserve the
# entry graph's IDs and literal bindings across changes to the drawing code.
@fn
def main():
    usage = current()(
        "Usage: terrain [--live] [OUTPUT.tga [seed 0..9999 [camera -128..128 [pixel scale 1..3]]]]"
    )
    argc = call("nil::std::system::arg_count").cast("i32")

    def invalid():
        show(usage)
        ret(64)

    def argument(pos):
        return call("nil::std::system::arg", pos)

    default_path = "artifacts/stillwater.tga"
    first = choose(argc > 0, lambda: argument(0), lambda: default_path)
    live = first == "--live"
    offset = live.select(1, 0)
    branch(argc > 4 + offset, invalid)
    path = choose(
        live, lambda: choose(argc > 1, lambda: argument(1), lambda: default_path), lambda: first
    )

    @when((path == "--help").select(True, path == "-h"))
    def help_text():
        show(usage)
        ret(0)

    @when(path == "--version")
    def version():
        show("Stillwater v1-rc.1")
        show("Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.")
        ret(0)

    # Keep only the path and invocation mode fixed. A cooperative release can
    # replace the numeric arguments without changing the code generation.
    pixels = cell(array(kind="i32"))
    samples = cell(array(kind="i32"))
    # Allocate a size only on first use, even when a client alternates scales.
    outputs = [cell(array(kind="u8")) for _ in range(3)]

    @loop
    def frame_boundary():
        generation = choose(live, reload_point, lambda: 0)
        # Ordinary VM/native runs render once. A zero after a live frame is shutdown.
        break_if((generation == 0).select(frames.v > 0, False))
        count = call("nil::std::system::arg_count").cast("i32")
        branch(count > 4 + offset, invalid)

        def option(pos, default, lo, hi):
            pos = pos + offset
            selected = cell(default)

            @when(count > pos)
            def supplied():
                parsed = call("nil::std::core::Convert::try_to_i32", argument(pos))
                branch(parsed.method("is_error"), invalid)
                value = parsed.method("unwrap")
                branch((value < lo).select(True, value > hi), invalid)
                selected.v = value

            return selected.v

        seed = option(1, 37, 0, 9999)
        cam = option(2, 0, -128, 128)
        scale = option(3, 1, 1, 3)

        @when(frames.v == 0)
        def allocate():
            pixels.v = call("nil::std::collections::new_with_value", W * H, 0)
            samples.v = call("nil::std::collections::new_with_value", MAX_SAMPLES, 0)

        def output_for(index):
            target = outputs[index - 1]

            @when(target.v.method("len").cast("i32") == 0)
            def create():
                size = 18 + 3 * W * H * index * index
                target.v = call("nil::std::collections::new_u8", size, current()(0).cast("u8"))

            return target.v

        output = choose(
            scale == 1,
            lambda: output_for(1),
            lambda: choose(scale == 2, lambda: output_for(2), lambda: output_for(3)),
        )
        status = render(pixels.v, path, seed, cam, scale, samples.v, output)
        branch(status != 0, lambda: ret(status))
        break_if(generation == 0)
        frames.v = frames.v + 1
        show(
            format_text("Stillwater frame ", frames.v, " generation ", generation, " run ", reload_run())
        )

    return 0


@test("Lookout, steps and water share a consistent elevation grid")
def check_elevation():
    check(elevation(164, 43, 37) == 11)
    check(elevation(168, 44, 0) == 11)
    check(elevation(252, 65, 9999) == 1)
    check(elevation(329, 42, 37) <= 0)


@test("Clipped spans update only the visible part of the shared buffer")
def check_clipping():
    p = array(0, 0, 0, kind="i32")
    box(p, -2, -2, 4, 3, 55)
    box(p, W, 0, 8, 1, 99)
    check(p[0] == 55)
    check(p[1] == 55)
    check(p[2] == 0)
    strip = array(*([0] * 12), kind="i32")
    box(strip, -2, 0, 13, 1, 77)
    check(strip[0] == 77)
    check(strip[10] == 77)
    check(strip[11] == 0)
    # Cross the right edge and prove neither the row prefix nor the next
    # row was changed. Empty and fully clipped rectangles leave it alone.
    rows = call("nil::std::collections::new_with_value", 2 * W, 0)
    box(rows, W - 3, 0, 10, 1, 81)
    box(rows, -8, 0, 7, 2, 99)
    box(rows, 0, 0, 0, 1, 99)
    box(rows, 0, -3, W, 2, 99)
    check(rows[W - 4] == 0)
    check(rows[W - 3] == 81)
    check(rows[W - 1] == 81)
    check(rows[W] == 0)
    # Two clipped rows, with a full stride between the two changed spans.
    box(rows, -1, -1, 3, 3, 42)
    box(rows, 0, H, W, 1, 99)
    box(rows, 0, 1, W, 0, 99)
    check(rows[0] == 42)
    check(rows[1] == 42)
    check(rows[2] == 0)
    check(rows[W - 1] == 81)
    check(rows[W] == 42)
    check(rows[W + 1] == 42)
    check(rows[W + 2] == 0)


@test("Palette interpolation preserves channels and both endpoints")
def check_palette():
    check(blend(0x002040, 0x40A0C0, 0, 2) == 0x002040)
    check(blend(0x002040, 0x40A0C0, 1, 2) == 0x206080)
    check(blend(0x002040, 0x40A0C0, 2, 2) == 0x40A0C0)


@test("The 3x TGA header stores both dimensions in little-endian order")
def check_header():
    header = tga_header(3 * W, 3 * H)
    check(header.method("len").cast("i32") == 18)
    check(header[12].cast("i32") == 0)
    check(header[13].cast("i32") == 6)
    check(header[14].cast("i32") == 96)
    check(header[15].cast("i32") == 3)
    check(header[16].cast("i32") == 24)
    check(header[17].cast("i32") == 32)


def drawing(rectangle):
    return (blend, rectangle, atmosphere, bird, ranges, column, fir, lookout, elevation,
            reflection, terrain, sail)


dependencies = (
    link("nil.std.core"), link("nil.std.system"), link("nil.std.collections"),
    link("nil.std.io"), link("contours"), link("waves"), link("erosion"), link("relief"),
)
program = [
    module("stillwater"),
    *dependencies,
    link("nil.std.image.raster"),
    unit(frames, *drawing(box), tga_header, save, render, main, check_elevation, check_clipping,
         check_palette, check_header),
]

sources = {
    "contours.hvb": unit(module("contours"), distance, scatter),
    "fold.hvb": bytes(phase),
    "trail.hvb": bytes(centerline),
    "main.hvb": unit(*program),
    "landscape.hvb": unit(module("landscape"), *dependencies, unit(*drawing(landscape_box), paint, stage, stroke, motion)),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare all generated modules without writing"
    )
    check_only = parser.parse_args().check
    for name, source in sources.items():
        destination = ROOT / "code" / "terrain" / name
        if check_only:
            if not destination.is_file() or source != destination.read_bytes():
                raise SystemExit(f"{name} differs from its generated graphs.")
            print(f"{name} matches all {len(source):,} bytes.")
        elif not destination.is_file() or destination.read_bytes() != source:
            destination.write_bytes(source)
