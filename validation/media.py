"""Inspect the original media without decoding or inspecting personal folders."""

from pathlib import Path
from fractions import Fraction
import json
import struct
import subprocess

root = Path(__file__).resolve().parents[1]
views = root / "previews"
for label in ("station", "divide", "bank", "chart", "pointer"):
    blob = (views / (label + ".png")).read_bytes()
    assert blob.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", blob[16:24]) == (1600, 1000)
    j = 8
    while j < len(blob):
        assert blob[j + 4 : j + 8] not in (b"eXIf", b"iTXt", b"tEXt", b"zTXt")
        j += 12 + int.from_bytes(blob[j : j + 4], "big")
    assert j == len(blob)
video = views / "tides.mp4"
cmd = [
    "ffprobe",
    "-loglevel",
    "error",
    "-show_entries",
    "stream=codec_type,codec_name,width,height,duration,r_frame_rate,nb_frames:frame=pts_time",
    "-of",
    "json",
    str(video),
]
data = json.loads(subprocess.check_output(cmd))
(track,) = data["streams"]
assert (track["codec_type"], track["codec_name"]) == ("video", "h264")
assert (track["width"], track["height"]) == (1280, 800)
assert Fraction(track["r_frame_rate"]) == 30 and Fraction(track["duration"]) == 8
assert len(data["frames"]) == int(track["nb_frames"]) == 240
assert max(abs(float(f["pts_time"]) - n / 30) for n, f in enumerate(data["frames"])) < 0.000001
print(
    "Verified five 1600x1000 PNGs, silent 1280x800 H.264, 240 frames at 30 fps, all timestamps."
)
