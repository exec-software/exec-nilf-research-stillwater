module stillwater_mobile

import nil.std.core
import nil.std.collections
import nil.std.game
import nil.std.io
import nil.std.system
import landscape
import raster
import panel

fn clamp_camera(value: i32) -> i32
    if value < -128 then return -128 end if
    if value > 128 then return 128 end if
    return value
end fn

# Store just the two inputs. Reconstruct the world on the next launch.
fn recall(path: text) -> i32
    match read_regular_bytes(path, 6)
        Result.Ok(saved) ->
            if saved.len() == 6 and saved[0] == (83 as u8) and saved[1] == (1 as u8) then
                let seed = (saved[2] as i32) + 256 * (saved[3] as i32)
                let view = (saved[4] as i32) + 256 * (saved[5] as i32)
                if seed < 10000 and view <= 256 then return seed * 257 + view end if
            end if
        Result.Error(_) -> return 37 * 257 + 128
    end match
    return 37 * 257 + 128
end fn

fn remember(path: text, seed: i32, cam: i32) -> bool
    let view = cam + 128
    let data: array<u8> = [83 as u8, 1 as u8, (seed % 256) as u8, (seed / 256) as u8, (view % 256) as u8, (view / 256) as u8]
    return write_bytes_atomic(path, data, true).unwrap_or(false)
end fn

fn image(path: text, seed: i32, cam: i32, pixels: array<i32>, samples: array<i32>, output: array<u8>) -> bool
    if landscape::paint(pixels, seed, cam, samples) != 0 then return false end if
    return raster::write_frame(path, pixels, output)
end fn

fn studio(g: GameWindow) -> i32
    let data_dir = get_environment_variable("NIL_DATA_DIRECTORY").unwrap_or(".")
    let settings = combine(data_dir, "view.bin")
    let path = combine(data_dir, "stillwater.png")
    let saved = recall(settings)
    let mut seed = saved / 257
    let mut cam = saved % 257 - 128
    let pixels = new_with_value(512 * 288, 0)
    let samples = new_with_value(118 * 72, 0)
    let output = new_u8(442754, 0 as u8)
    if not image(path, seed, cam, pixels, samples, output) then return 1 end if
    let mut picture = load_pixel_art(g, path).unwrap()
    let mark = load_pixel_art(g, "assets/icon.png").unwrap()
    let mut immersive = false
    let mut pressed: i32 = -1
    let mut owner: i64 = -1
    let mut start_x = 0.0
    let mut start_y = 0.0
    let mut preview = cam
    let mut previous_width = 0.0
    let mut previous_height = 0.0
    let mut warning = false
    while wait_frame(g, 0x202039FF).unwrap()
        let w = canvas_width(g)
        let h = canvas_height(g)
        if previous_width != w or previous_height != h or is_hidden(g) then
            pressed = -1
            preview = cam
            previous_width = w
            previous_height = h
        end if
        let controls = panel::layout(w, h, immersive)
        let before_seed = seed
        let before_camera = cam
        let mut action = -1
        let mut event: i64 = 0
        let count = pointer_event_count(g)
        while event < count
            let kind = pointer_event_kind(g, event)
            let id = pointer_event_id(g, event)
            let x = pointer_event_x(g, event)
            let y = pointer_event_y(g, event)
            if kind == pointer_cancel() then
                pressed = -1
                preview = cam
            else if kind == pointer_press() and pressed < 0 then
                pressed = panel::hit(controls, x, y)
                owner = id
                start_x = x
                start_y = y
            else if pressed >= 0 and id == owner then
                let dx = start_x - x
                let dy = start_y - y
                if pressed == 0 then
                    preview = clamp_camera(cam + ((dx * 512.0 / controls.edge) as i32))
                end if
                if kind == pointer_release() then
                    if pressed == 0 then
                        if dx * dx + dy * dy < 64.0 then
                            immersive = not immersive
                        else
                            cam = preview
                        end if
                    else if panel::hit(controls, x, y) == pressed then
                        action = pressed
                    end if
                    pressed = -1
                end if
            end if
            event = event + 1
        end while
        if was_key_pressed(g, "space") then action = 1 end if
        if was_key_pressed(g, "left") then action = 2 end if
        if was_key_pressed(g, "right") then action = 3 end if
        if action == 1 then
            # Full-period walk through all ten thousand seeds.
            seed = (21 * seed + 3791) % 10000
        else if action == 2 then
            cam = clamp_camera(cam - 24)
        else if action == 3 then
            cam = clamp_camera(cam + 24)
        else if action == 4 then
            seed = 37
            cam = 0
        end if
        if seed != before_seed or cam != before_camera then
            let mut accepted = false
            if image(path, seed, cam, pixels, samples, output) then
                match load_pixel_art(g, path)
                    Result.Ok(next_picture) ->
                        release_picture(picture).unwrap()
                        picture = next_picture
                        accepted = true
                    Result.Error(message) -> println(message)
                end match
            end if
            if accepted then
                warning = not remember(settings, seed, cam)
            else
                seed = before_seed
                cam = before_camera
                warning = true
            end if
        end if
        if pressed != 0 then preview = cam end if
        let box = panel::layout(w, h, immersive)
        let scale = if box.edge * 9.0 > h * 16.0 then box.edge / 512.0 else h / 288.0 end if
        push_clip(g, 0.0, 0.0, box.edge, h)
        draw_picture_as(g, picture, box.edge / 2.0, h / 2.0, 512.0 * scale, 288.0 * scale, 0.0, 0xFFFFFFFF)
        if pressed == 0 and preview != cam then
            let cx = box.edge / 2.0
            draw_rectangle(g, cx - 76.0, h - 28.0, 152.0, 4.0, 0x1F1D38EE)
            draw_rectangle(g, cx - 4.0 + (preview as f64) * 0.56, h - 32.0, 8.0, 12.0, 0xFFDE99FF)
        end if
        if warning then
            draw_rectangle(g, 10.0, 10.0, 170.0, 32.0, 0x202039FF)
            draw_text(g, "Could not save view", 18.0, 16.0, 20.0, 0xFFDC88FF)
        end if
        pop_clip(g)
        if not immersive then panel::draw_panel(g, mark, box, seed, preview, pressed) end if
        let quit = was_key_pressed(g, "escape")
        show_frame(g).unwrap()
        if quit then break end if
    end while
    release_picture(mark).unwrap()
    release_picture(picture).unwrap()
    return 0
end fn

fn main() -> i32
    let game = open_canvas("Stillwater", 1184, 576).unwrap()
    let status = studio(game)
    close_game(game).unwrap()
    return status
end fn
