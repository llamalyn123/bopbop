#!/usr/bin/env python3
"""
make_loops.py  -  turn ambient recordings into seamless, gapless loops.

For every audio file it:
  1. trims leading and trailing silence,
  2. levels the loudness so tracks sit at a similar volume,
  3. blends the end of the track into its beginning with an equal-power
     crossfade, so the last sample flows straight into the first one.

Needs only FFmpeg (ffmpeg + ffprobe on your PATH) and Python 3.8+.

  python make_loops.py  INPUT_DIR  OUTPUT_DIR
  python make_loops.py  INPUT_DIR  OUTPUT_DIR --xfade 4 --thresh -55 --format wav

Options
  --xfade SEC      crossfade length in seconds            (default 3)
  --thresh DB      silence threshold in dB                (default -50)
  --normalize DB   target mean level in dB, 0 to skip     (default -24)
  --max-len SEC    keep only the middle SEC seconds        (default 0 = whole file)
  --mono           mix down to mono
  --rate HZ        resample (e.g. 22050), 0 = keep         (default 0)
  --bitrate K      mp3/ogg bitrate, e.g. 128k              (default 128k)
  --format EXT     mp3, wav, flac or ogg                   (default mp3)

Tip for playing the result: loop the file with your player's native loop
(in the browser: AudioBufferSourceNode.loop = true). Use wav or flac if you
want a guaranteed zero-padding loop point, since mp3 encoders add a few
milliseconds of padding at both ends.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EXTS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aif", ".aiff"}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("FFmpeg failed:\n" + r.stderr[-1000:])
    return r


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "csv=p=0", str(path)]).stdout
    return float(out.strip())


def mean_volume(path):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else None


def process(src, dst, a, tmp):
    th = f"{a.thresh}dB"
    one_side = f"silenceremove=start_periods=1:start_threshold={th}:start_silence=0.05:detection=peak"
    # 1) trim silence at the start, then (by reversing) at the end
    trimmed = tmp / "trimmed.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af",
         f"{one_side},areverse,{one_side},areverse", str(trimmed)])
    total = duration(trimmed)

    # optional: keep only the middle part
    start, length = 0.0, total
    if a.max_len and total > a.max_len:
        start, length = (total - a.max_len) / 2, a.max_len
    x = min(a.xfade, length / 3)
    if x < 0.05:
        sys.exit(f"{src.name}: too short to crossfade after trimming")

    # 2) loudness match (static gain, so the loop point stays clean)
    gain = ""
    if a.normalize:
        mv = mean_volume(trimmed)
        if mv is not None:
            g = max(-12.0, min(12.0, a.normalize - mv))
            gain = f",volume={g:.2f}dB,alimiter=limit=0.89"

    # 3) crossfade the tail into the head:  loop = body + (tail ~ head)
    #    The loop's last sample is the head fully faded in, so it runs straight
    #    into the loop's first sample (which continues right after the head).
    d = length
    parts = {}
    for name, t0, t1 in (("body", start + x, start + d - x),
                         ("tail", start + d - x, start + d),
                         ("head", start, start + x)):
        parts[name] = tmp / (name + ".wav")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(trimmed), "-af",
             f"atrim=start={t0:.6f}:end={t1:.6f},asetpts=PTS-STARTPTS", str(parts[name])])
    xf = tmp / "xf.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(parts["tail"]), "-i", str(parts["head"]),
         "-filter_complex", f"acrossfade=d={x:.6f}:c1=qsin:c2=qsin", str(xf)])
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(parts["body"]), "-i", str(xf),
           "-filter_complex", f"concat=n=2:v=0:a=1{gain}[out]", "-map", "[out]"]
    if a.mono:
        cmd += ["-ac", "1"]
    if a.rate:
        cmd += ["-ar", str(a.rate)]
    if a.format in ("mp3", "ogg"):
        cmd += ["-c:a", "libmp3lame" if a.format == "mp3" else "libvorbis", "-b:a", a.bitrate]
        if a.format == "mp3":
            cmd += ["-joint_stereo", "0"]
    cmd.append(str(dst))
    run(cmd)
    return total, duration(dst)


def main():
    p = argparse.ArgumentParser(description="Trim silence and crossfade audio into seamless loops.")
    p.add_argument("input_dir")
    p.add_argument("output_dir")
    p.add_argument("--xfade", type=float, default=3.0)
    p.add_argument("--thresh", type=float, default=-50.0)
    p.add_argument("--normalize", type=float, default=-24.0)
    p.add_argument("--max-len", dest="max_len", type=float, default=0.0)
    p.add_argument("--mono", action="store_true")
    p.add_argument("--rate", type=int, default=0)
    p.add_argument("--bitrate", default="128k")
    p.add_argument("--format", default="mp3", choices=["mp3", "wav", "flac", "ogg"])
    a = p.parse_args()

    src_dir, out_dir = Path(a.input_dir), Path(a.output_dir)
    files = sorted(f for f in src_dir.rglob("*") if f.suffix.lower() in EXTS and "__MACOSX" not in f.parts)
    if not files:
        sys.exit("No audio files found.")
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(files, 1):
        dst = out_dir / (f.stem[:120] + "_loop." + a.format)
        with tempfile.TemporaryDirectory() as t:
            before, after = process(f, dst, a, Path(t))
        print(f"[{i}/{len(files)}] {f.name[:60]:60s} {before:6.1f}s -> {after:6.1f}s")
    print(f"\nDone. {len(files)} loops written to {out_dir}")


if __name__ == "__main__":
    main()
