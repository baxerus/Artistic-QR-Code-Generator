#!/usr/bin/env python3
"""Convert an uncompressed 24-bit BMP to a centered, flat JSON array."""

import argparse
import json
import re
import struct
from pathlib import Path


def parse_size(value):
    match = re.fullmatch(r"([0-9]+)(?:[xX]([0-9]+))?", value)
    if not match:
        raise argparse.ArgumentTypeError("Use N or WIDTHxHEIGHT.")
    width = int(match.group(1))
    height = int(match.group(2) or width)
    if width == 0 or height == 0:
        raise argparse.ArgumentTypeError("Width and height must be greater than zero.")
    return width, height


def read_bmp(filename):
    data = Path(filename).read_bytes()
    if len(data) < 54 or data[:2] != b"BM":
        raise ValueError("Expected an uncompressed 24-bit BMP image.")

    pixel_offset = struct.unpack_from("<I", data, 10)[0]
    header_size = struct.unpack_from("<I", data, 14)[0]
    width, signed_height, planes, bits_per_pixel, compression = struct.unpack_from(
        "<iiHHI", data, 18
    )
    if (
        header_size < 40
        or pixel_offset < 14 + header_size
        or width <= 0
        or signed_height == 0
        or planes != 1
        or bits_per_pixel != 24
        or compression != 0
    ):
        raise ValueError("Expected an uncompressed 24-bit BMP image.")
    height = abs(signed_height)
    stride = (width * 3 + 3) & ~3
    if pixel_offset + stride * height > len(data):
        raise ValueError("The BMP image is truncated.")
    return data, width, height, stride, pixel_offset, signed_height > 0


def image_to_array(filename, input_size, output_size):
    input_width, input_height = input_size
    output_width, output_height = output_size
    if input_width > output_width or input_height > output_height:
        raise ValueError("The input grid does not fit inside the output grid.")

    data, width, height, stride, offset, bottom_up = read_bmp(filename)
    if input_width > width or input_height > height:
        raise ValueError("The input grid exceeds the image dimensions in pixels.")

    result = [0] * (output_width * output_height)
    left = (output_width - input_width) // 2
    top = (output_height - input_height) // 2
    for row in range(input_height):
        y_start = (row * height * 2 + input_height) // (2 * input_height)
        y_end = ((row + 1) * height * 2 + input_height) // (2 * input_height)
        for col in range(input_width):
            x_start = (col * width * 2 + input_width) // (2 * input_width)
            x_end = ((col + 1) * width * 2 + input_width) // (2 * input_width)
            brightness = 0
            for y in range(y_start, y_end):
                image_row = height - 1 - y if bottom_up else y
                start = offset + image_row * stride
                for x in range(x_start, x_end):
                    pos = start + x * 3
                    blue, green, red = data[pos:pos + 3]
                    brightness += 299 * red + 587 * green + 114 * blue
            count = (x_end - x_start) * (y_end - y_start)
            average = (brightness + 500 * count) // (1000 * count)
            result[(top + row) * output_width + left + col] = int(average < 128) * 2
    return result


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Convert an uncompressed 24-bit BMP to a centered black-and-white JSON array.\n\n"
            "BMP conversion tips:\n"
            "  macOS:   sips -s format bmp input.jpg --out output.bmp\n"
            "  Linux:   With ImageMagick 7:\n"
            "           magick input.jpg -alpha off -type TrueColor -compress none BMP3:output.bmp\n"
            "           With ImageMagick 6, use convert instead of magick.\n"
            "  Windows: In Paint, use Save as and select 24-bit Bitmap.\n\n"
            "The BMP must be uncompressed and have no alpha channel."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("image", help="Path to the uncompressed 24-bit BMP image")
    parser.add_argument("input_size", type=parse_size, help="Input grid: N or WIDTHxHEIGHT")
    parser.add_argument("output_size", type=parse_size, help="Output grid: N or WIDTHxHEIGHT")
    args = parser.parse_args()

    try:
        result = image_to_array(args.image, args.input_size, args.output_size)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    width = args.output_size[0]
    print("[")
    for start in range(0, len(result), width):
        row = json.dumps(result[start:start + width])[1:-1]
        comma = "," if start + width < len(result) else ""
        print(f"  {row}{comma}")
    print("]")


if __name__ == "__main__":
    main()
