"""Build the Stillwater launcher mark from a 32 by 32 pixel grid."""
from pathlib import Path
import struct
import zlib

# Stepped sunset, layered peaks and a single boat on the lake.
palette = {k: bytes.fromhex(v) for k, v in zip(
    ".scphmatwdol",
    ("00000000", "FF916BFF", "FFA46FFF", "FFBE80FF", "FFF0ACFF", "C26769FF",
     "874C6AFF", "44375BFF", "F18A64FF", "272944FF", "D95844FF", "FFDC88FF"))}
rows = [
    "................................",
    ".............ssssss.............",
    "..........ssssssssssss..........",
    "........ssssssssssssssss........",
    ".......ssssssssssssssssss.......",
    "......ssssssssssssssssssss......",
    ".....cccccccccccccccccccccc.....",
    "....ccccccccccchhhhhhccccccc....",
    "....cccccccccchhhhhhhhcccccc....",
    "...cccccccccchhhhhhhhhhccmccc...",
    "...ppppmmpppphhhhhhhhhhpmmppp...",
    "..ppppmmmmppphhhhhhhhhhmmmaapp..",
    "..pppmmmaampphhhhhhhhhmmmaaaap..",
    "..ppmmaaammmpphhhhhhhmmmaaaaaa..",
    ".ppmmaaaaaammpphhhhhmmaaaaaaaat.",
    ".pmmaaaaaaaammpppppmmaaaaaatttt.",
    ".tttaaattaaaaammppmmaaaaatttttt.",
    ".ttttatttttaaaaammmaaaatttttttt.",
    ".ttttttttttttaaaataattttttttttt.",
    "..wwwwwwwwwwhhhhhhwwwddddddddd..",
    "..dddddwwwwwwhwwwhdwwwwwwwwddd..",
    "..wwwwwwwwwwohwphhdwwwwwwwwwww..",
    "...wwwddwwwoohwhhhdwwwwwdddww...",
    "...wwwwwwwooohhhhhddwwwwwwwww...",
    "....wwwwwoooohhhhhddwwwwwwww....",
    ".....wwwwdddddddddddddwwwww.....",
    "......wwwwdddddddddddwwwww......",
    ".......dddwwwwllllwwwdddd.......",
    "........dddddddddddddddd........",
    "..........dddddddddddd..........",
    ".............dddddd.............",
    "................................",
]


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def icon():
    assert len(rows) == 32 and all(len(line) == 32 for line in rows)
    raw = b"".join((b"\0" + b"".join(palette[c] * 12 for c in line)) * 12 for line in rows)
    header = struct.pack(">2I5B", 384, 384, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    (Path(__file__).resolve().parents[1] / "mobile/assets/icon.png").write_bytes(icon())
