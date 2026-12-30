"""A tiny PNG writer (no third-party modules) for the Velora tools' previews."""
import struct, zlib


def write_png(path, width, height, pixels):
    """pixels: bytearray of width*height*3 RGB bytes."""
    raw = bytearray()
    row = width * 3
    for y in range(height):
        raw.append(0)
        raw += pixels[y * row:(y + 1) * row]
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(png)
