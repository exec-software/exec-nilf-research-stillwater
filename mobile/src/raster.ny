module raster

import nil.std.core
import nil.std.io
import nil.std.collections

# Each visible run from landscape::motion is x, y, width, RGB.
pub fn stamp(pixels: array<i32>, strokes: array<i32>, count: i32)
    let mut i = 0
    while i < count do
        let mut at = strokes[i + 1] * 512 + strokes[i]
        let stop = at + strokes[i + 2]
        while at < stop do
            pixels[at] = strokes[i + 3]
            at = at + 1
        end while
        i = i + 4
    end while
end fn

# PNG chunk lengths, chunk checksums and the zlib trailer use network order.
fn be32(data: array<u8>, at: i32, word: i64)
    data[at] = ((word >> 24) & (255 as i64)) as u8
    data[at + 1] = ((word >> 16) & (255 as i64)) as u8
    data[at + 2] = ((word >> 8) & (255 as i64)) as u8
    data[at + 3] = (word & (255 as i64)) as u8
end fn

# The IDAT checksum covers its type and payload. A 2 KiB CRC-32 table
# replaces eight rounds of bit arithmetic per byte of the frame.
fn idat_crc(data: array<u8>, stop: i32) -> i64
    let lut = nil::std::collections::new_with_value<i64>(256, 0 as i64)
    let mut i: i32 = 0
    while i < 256 do
        let mut r = i as i64
        let mut step: i32 = 0
        while step < 8 do
            if (r & (1 as i64)) != 0 then
                r = (r >> 1) ^ (3988292384 as i64)
            else
                r = r >> 1
            end if
            step = step + 1
        end while
        lut[i] = r
        i = i + 1
    end while
    let mut c: i64 = 4294967295 as i64
    i = 37
    while i < stop do
        let index = ((c ^ (data[i] as i64)) & (255 as i64)) as i32
        c = (c >> 8) ^ lut[index]
        i = i + 1
    end while
    return c ^ (4294967295 as i64)
end fn

# A 512 x 288 RGB scanline has 1536 color bytes and one zero filter byte.
# Seven stored DEFLATE blocks fit whole rows (42, 42, 42, 42, 42, 42, 36).
# The caller reuses the same 442754 bytes across renders. No scanline copies.
pub fn write_frame(path: text, pixels: array<i32>, output: array<u8>) -> bool
    if pixels.len() != 512 * 288 or output.len() != 442754 then return false end if

    be32(output, 0, 0x89504E47 as i64)
    be32(output, 4, 0x0D0A1A0A)
    be32(output, 8, 13)
    be32(output, 12, 0x49484452)  # IHDR
    be32(output, 16, 512)
    be32(output, 20, 288)
    be32(output, 24, 0x08020000)  # Eight bits per channel, RGB
    output[28] = 0 as u8
    be32(output, 29, 0x4D5E5C06)  # CRC for the fixed header above
    be32(output, 33, 288 * 1537 + 7 * 5 + 6)
    be32(output, 37, 0x49444154)  # IDAT
    output[41] = 0x78 as u8
    output[42] = 1 as u8

    let mut cursor: i32 = 43
    let mut source: i32 = 0
    let mut a: i32 = 1
    let mut b: i32 = 0
    let mut row: i32 = 0
    while row < 288 do
        let rows = if row + 42 < 288 then 42 else 288 - row end if
        let size = rows * 1537
        let inverse = 65535 - size
        # Stored blocks start on a byte boundary and use little-endian lengths.
        output[cursor] = (if row + rows == 288 then 1 else 0 end if) as u8
        output[cursor + 1] = (size & 255) as u8
        output[cursor + 2] = (size >> 8) as u8
        output[cursor + 3] = (inverse & 255) as u8
        output[cursor + 4] = (inverse >> 8) as u8
        cursor = cursor + 5
        let stop = row + rows
        while row < stop do
            output[cursor] = 0 as u8
            cursor = cursor + 1
            b = b + a
            let end_pixel = source + 512
            while source < end_pixel do
                let rgb = pixels[source]
                let red = (rgb >> 16) & 255
                let green = (rgb >> 8) & 255
                let blue = rgb & 255
                output[cursor] = red as u8
                output[cursor + 1] = green as u8
                output[cursor + 2] = blue as u8
                # Fold all three successive Adler-32 updates into one step.
                b = b + 3 * (a + red) + 2 * green + blue
                a = a + red + green + blue
                source = source + 1
                cursor = cursor + 3
            end while
            # Reducing every row keeps both accumulators within signed i32.
            a = a % 65521
            b = b % 65521
            row = row + 1
        end while
    end while
    be32(output, cursor, ((b as i64) << 16) | (a as i64))
    cursor = cursor + 4
    be32(output, cursor, idat_crc(output, cursor))
    be32(output, cursor + 4, 0)
    be32(output, cursor + 8, 0x49454E44)  # IEND
    be32(output, cursor + 12, 0xAE426082 as i64)
    match nil::std::io::write_bytes(path, output)
        Result.Ok(saved) -> return saved
        Result.Error(_) -> return false
    end match
end fn
