module panel

import nil.std.core
import nil.std.game

# The art occupies the left side. One layout drives both the paint and hit tests.
pub struct Layout
    edge: f64
    center: f64
    inset: f64
    top: f64
    step: f64
end struct

pub fn layout(w: f64, h: f64, immersive: bool) -> Layout
    let mut rail = w - h * 16.0 / 9.0
    if rail < 158.0 then rail = 158.0 end if
    if rail > 204.0 then rail = 204.0 end if
    if immersive then rail = 0.0 end if
    let step = if h < 446.0 then h / 446.0 else 1.0 end if
    return Layout { edge: w - rail, center: w - rail / 2.0, inset: rail / 2.0 - 16.0,
                    top: (h - 446.0 * step) / 2.0, step: step }
end fn

# 0 is the view. 1 shuffles, 2/3 pan, 4 resets, 5 plays, 6 toggles cycling.
pub fn hit(box: Layout, x: f64, y: f64) -> i32
    if x < box.edge then return 0 end if
    if x < box.center - box.inset or x > box.center + box.inset then return -1 end if
    let row = (y - box.top) / box.step
    if row >= 128.0 and row <= 182.0 then return 1 end if
    if row >= 187.0 and row <= 237.0 then return 5 end if
    if row >= 240.0 and row <= 287.0 then return 6 end if
    if row >= 322.0 and row <= 376.0 then
        if x < box.center - 4.0 then return 2 end if
        if x > box.center + 4.0 then return 3 end if
    end if
    if row >= 385.0 and row <= 442.0 then return 4 end if
    return -1
end fn

fn button(g: GameWindow, cx: f64, cy: f64, w: f64, h: f64, color: i64)
    let x = cx - w / 2.0
    let y = cy - h / 2.0
    draw_rectangle(g, x + 6.0, y, w - 12.0, h, color)
    draw_rectangle(g, x + 3.0, y + 3.0, 3.0, h - 6.0, color)
    draw_rectangle(g, x + w - 6.0, y + 3.0, 3.0, h - 6.0, color)
    draw_rectangle(g, x, y + 6.0, 3.0, h - 12.0, color)
    draw_rectangle(g, x + w - 3.0, y + 6.0, 3.0, h - 12.0, color)
end fn

fn chevron(g: GameWindow, x: f64, y: f64, direction: f64, color: i64)
    for i in range(4)
        let d = (i as f64) * 2.5
        let left = x + direction * (4.0 - d) - 2.0
        draw_rectangle(g, left, y + d - 1.5, 4.0, 3.0, color)
        draw_rectangle(g, left, y - d - 1.5, 4.0, 3.0, color)
    end for
end fn

fn die(g: GameWindow, x: f64, y: f64, color: i64)
    draw_rectangle(g, x - 7.0, y - 9.0, 14.0, 18.0, 0x272440FF)
    draw_rectangle(g, x - 9.0, y - 7.0, 18.0, 14.0, 0x272440FF)
    for i in range(2)
        for j in range(2)
            draw_rectangle(g, x - 6.0 + 9.0 * (i as f64), y - 6.0 + 9.0 * (j as f64), 3.0, 3.0, color)
        end for
    end for
    draw_rectangle(g, x - 1.5, y - 1.5, 3.0, 3.0, color)
end fn

fn serial(seed: i32) -> text
    let digits = Convert.i32_to_text(seed)
    if seed < 10 then return "000" + digits end if
    if seed < 100 then return "00" + digits end if
    if seed < 1000 then return "0" + digits end if
    return digits
end fn

pub fn draw_panel(g: GameWindow, mark: GamePicture, box: Layout, seed: i32, cam: i32, down: i32, playing: bool, cycle: bool, elapsed: f64)
    let x = box.center
    let top = box.top
    let s = box.step
    let side = box.inset
    let left = x - side
    let right = x + side
    draw_rectangle(g, box.edge, 0.0, (x - box.edge) * 2.0, canvas_height(g), 0x202039FF)
    draw_picture_as(g, mark, x, top + 34.0 * s, 50.0 * s, 50.0 * s, 0.0, 0xFFFFFFFF)
    draw_text_centered(g, "Stillwater", x, top + 58.0 * s, 29.0 * s, 0xFFF1D6FF)
    draw_text(g, "SEED", left, top + 98.0 * s, 18.0 * s, 0xC7BED7FF)
    draw_text_right(g, serial(seed), right, top + 94.0 * s, 23.0 * s, 0xFFBE80FF)

    let gold: i64 = if down == 1 then 0xF09269FF as i64 else 0xFFBC7DFF as i64 end if
    button(g, x, top + 155.0 * s, side * 2.0, 50.0 * s, gold)
    die(g, x - 40.0, top + 155.0 * s, gold)
    draw_text_centered(g, "New scene", x + 13.0, top + 144.5 * s, 21.0 * s, 0x22203AFF)

    let mint: i64 = if down == 5 then 0x51B4A3FF as i64 else 0x70D9C1FF as i64 end if
    let mid = top + 212.0 * s
    button(g, x, mid, side * 2.0, 46.0 * s, mint)
    if playing then
        draw_rectangle(g, x - 38.0 * s, mid - 7.0 * s, 4.0 * s, 14.0 * s, 0x22203AFF)
        draw_rectangle(g, x - 31.0 * s, mid - 7.0 * s, 4.0 * s, 14.0 * s, 0x22203AFF)
        draw_text_centered(g, "Pause", x + 10.0 * s, mid - 10.5 * s, 21.0 * s, 0x22203AFF)
    else
        for i in range(5)
            let d = (i as f64) * 1.6
            draw_rectangle(g, x - 30.0 * s, mid + d * s, (12.0 - d * 1.5) * s, 1.6 * s, 0x22203AFF)
            draw_rectangle(g, x - 30.0 * s, mid - (d + 1.6) * s, (12.0 - d * 1.5) * s, 1.6 * s, 0x22203AFF)
        end for
        draw_text_centered(g, "Play", x + 10.0 * s, mid - 10.5 * s, 21.0 * s, 0x22203AFF)
    end if
    if cycle and elapsed > 0.0 then
        draw_rectangle(g, left + 6.0, mid + 19.0 * s, (2.0 * side - 12.0) * elapsed / 2.5, 3.0 * s, 0x2C796FFF)
    end if
    let track: i64 = if cycle then 0x77BAE9FF as i64 else 0x545078FF as i64 end if
    let switch_y = top + 262.0 * s
    draw_text(g, "Cycle seeds", left, switch_y - 9.0 * s, 17.0 * s, 0xE6E2F3FF)
    button(g, right - 17.0 * s, switch_y, 34.0 * s, 19.0 * s, track)
    let dot = if cycle then right - 10.0 * s else right - 24.0 * s end if
    draw_rectangle(g, dot - 5.0 * s, switch_y - 5.0 * s, 10.0 * s, 10.0 * s, 0xFFF3E0FF)

    draw_text(g, "CAMERA", left, top + 293.0 * s, 18.0 * s, 0xC7BED7FF)
    draw_text_right(g, Convert.i32_to_text(cam), right, top + 290.0 * s, 22.0 * s, 0xFFF1D6FF)
    for i in range(2)
        let direction = if i == 0 then -1.0 else 1.0 end if
        let cx = x + direction * (side / 2.0 + 2.5)
        let tone = if down == i + 2 then 0x615577FF else 0x3B395BFF end if
        button(g, cx, top + 349.0 * s, side - 5.0, 50.0 * s, tone)
        let limit = (i == 0 and cam == -128) or (i == 1 and cam == 128)
        if limit then
            chevron(g, cx, top + 349.0 * s, direction, 0x77738AFF)
        else
            chevron(g, cx, top + 349.0 * s, direction, 0xFFF3E0FF)
        end if
    end for
    draw_rectangle(g, left, top + 391.0 * s, side * 2.0, 1.0, 0x49435FFF)
    if down == 4 then
        draw_text_centered(g, "Reset view", x, top + 407.0 * s, 20.0 * s, 0xFFBE80FF)
    else
        draw_text_centered(g, "Reset view", x, top + 407.0 * s, 20.0 * s, 0xD6D0E6FF)
    end if
end fn
