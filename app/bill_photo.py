"""Check the container and dimensions without unpacking pixels or creating files."""
import zlib

PNG = b"\x89PNG\r\n\x1a\n"


def _dimensions(width, height):
    return 0 < width <= 12000 and 0 < height <= 12000 and width * height <= 40000000


def _number(data):
    return int.from_bytes(data, "big")


def _png(data):
    offset, pixels = 8, False
    while offset + 12 <= len(data):
        size = _number(data[offset:offset + 4])
        kind = data[offset + 4:offset + 8]
        end = offset + 8 + size
        if end + 4 > len(data) or zlib.crc32(data[offset + 4:end]) != _number(data[end:end + 4]):
            return False
        if offset == 8:
            if kind != b"IHDR" or size != 13 or not _dimensions(_number(data[16:20]), _number(data[20:24])):
                return False
        elif kind in (b"IHDR", b"acTL"):
            return False
        if kind == b"IDAT" and size:
            pixels = True
        if kind == b"IEND":
            return pixels and not size and end + 4 == len(data)
        offset = end + 4
    return False


def _jpeg(data):
    offset, frame = 2, False
    while offset + 4 < len(data) and data[offset] == 255:
        marker = data[offset + 1]
        if marker == 255:
            offset += 1
            continue
        size = _number(data[offset + 2:offset + 4])
        end = offset + 2 + size
        if size < 2 or end >= len(data) - 2:
            return False
        if marker in (192, 193, 194):
            frame = size >= 11 and _dimensions(_number(data[offset + 7:offset + 9]),
                                                _number(data[offset + 5:offset + 7]))
        if marker == 218:
            return frame and size >= 8 and data.endswith(b"\xff\xd9")
        offset = end
    return False


def image_type(data):
    if data.startswith(PNG) and _png(data):
        return "image/png"
    if data.startswith(b"\xff\xd8") and _jpeg(data):
        return "image/jpeg"
    return None
