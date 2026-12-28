"""finalcheck.py film.mp4: length, streams, frozen or empty frames, jumps at the joints of the parts, loudness, sound against picture"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt

R = str(Path(__file__).resolve().parent) + "/"
F = sys.argv[1]
JO = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else []


def run(*a):
    return subprocess.run(a, capture_output=True)


p = json.loads(
    run(
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", F
    ).stdout
)
for s in p["streams"]:
    print(
        {
            k: s.get(k)
            for k in (
                "codec_name",
                "profile",
                "width",
                "height",
                "pix_fmt",
                "r_frame_rate",
                "nb_frames",
                "start_time",
                "duration",
                "bit_rate",
                "color_space",
                "color_range",
                "sample_rate",
                "channels",
            )
            if s.get(k)
        }
    )
print(
    "size %.1f MB, %.2f s"
    % (int(p["format"]["size"]) / 1e6, float(p["format"]["duration"]))
)
W, H = 96, 54
raw = run(
    "ffmpeg",
    "-loglevel",
    "error",
    "-i",
    F,
    "-vf",
    f"scale={W}:{H}:flags=area,format=rgb24",
    "-f",
    "rawvideo",
    "-",
).stdout
v = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(float)
d = np.abs(np.diff(v, axis=0)).mean((1, 2, 3))
print(
    "frames",
    len(v),
    "| identical neighbours:",
    int((d < 0.02).sum()),
    "| flat frames:",
    [i for i in range(len(v)) if v[i].std((0, 1)).max() < 1.2][:20],
)
for j in JO:
    if 3 < j < len(d) - 3:
        print(
            f"joint {j} ({j/60:.2f}s) step {d[j-1]:.2f}, neighbours {d[j-3]:.2f} {d[j-2]:.2f} | {d[j]:.2f} {d[j+1]:.2f}",
            end="   ",
        )
print()
w = run(
    "ffmpeg",
    "-loglevel",
    "error",
    "-i",
    F,
    "-f",
    "f32le",
    "-ac",
    "2",
    "-ar",
    "48000",
    "-",
).stdout
a = np.frombuffer(w, np.float32).reshape(-1, 2).astype(float)
m, _ = sf.read(R + "audio/master.wav")
n = min(len(a), len(m))
c = np.fft.irfft(
    np.fft.rfft(a[:n].mean(1), 2 * n) * np.conj(np.fft.rfft(m[:n].mean(1), 2 * n))
)
k = int(np.argmax(c))
k = k - 2 * n if k > n else k
print(
    f"sound in the file: {len(a)/48000:.3f} s, shifted against the master by {k/48:.2f} ms, {pyln.Meter(48000).integrated_loudness(a):.1f} LUFS, true peak {20*np.log10(np.abs(resample_poly(a,4,1,axis=0)).max()):.2f} dB"
)
# picture against sound at the hard hits
low = sosfiltfilt(butter(2, 150, "low", fs=48000, output="sos"), a.mean(1))
e = np.sqrt(np.convolve(low**2, np.ones(480) / 480, "same"))
for e0 in [
    x
    for x in json.load(open(R + "film/cues.json"))
    if x["type"] in ("impact", "slam", "logo", "burst")
]:
    t = e0["t"]
    i = int(t * 60)
    q = d[max(0, i - 9) : i + 10]
    f = max(0, i - 9) + int(np.argmax(q)) + 1
    s = int((t - 0.12) * 48000)
    r = np.diff(e[s : s + int(0.26 * 48000) : 48])
    print(
        f'{e0["type"]:<7} planned {t:.3f}  picture changes most {f/60:.3f}  low sound rises most {t-.12+(int(np.argmax(r))+.5)/1000:.3f}'
    )
