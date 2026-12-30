#!/usr/bin/env python3
"""lipsync.py: does the picture match the sound? Run it on every recording, before transcribing or cutting.

  npm run lipsync -- projects/<name>/footage/interview.mp4             measure one recording, or a finished video
  npm run lipsync -- .../cam2.mp4 .../cam3.mp4                         several cameras of the same recording, measured together
  npm run lipsync -- .../cam2.mp4 .../cam3.mp4 --fix                   measure, then line the picture up with the sound
  npm run lipsync -- .../cam2.mp4 .../cam3.mp4 --fix --also .../cam1.mp4    move the wide shot by the same amount

It reads how far the lips are open in each frame and compares that with how loud the voice is at the same moment. Give
it close-ups, a minute or longer. Cameras that reach the recorder the same way share one delay, so a wide shot, where
faces are too small to read, goes under --also.

--fix moves the picture without re-encoding it. The sound does not move, so transcript times stay right. The file as it
was is kept beside it as <name>-before-sync.mp4.

More than 45 ms is a FAIL. The answer is good to about 30 ms, so also watch someone say a word with a P or a B in it.
Needs ffmpeg, numpy, and a Mac with Apple's command line tools (it uses macOS's face tracking). On another system, set
LIPS_TRACKER to a program that takes <video> <start> <length> and prints "time opening" for each frame.
"""
import argparse, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILT = os.path.expanduser("~/.cache/embarc-studio-kit/lips")
LIPS = os.environ.get("LIPS_TRACKER") or BUILT
LIMIT, WINDOW, CLEAR = 45, 20, 0.15          # ms; seconds; how clear a match must be to count
LAGS = np.arange(-0.4, 0.5, 0.005)


def out(*cmd, raw=False):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        sys.exit(f"✗ {os.path.basename(cmd[0])} got stuck. Close other video work and run this again.")
    if r.returncode:
        sys.exit(f"✗ {os.path.basename(cmd[0])} failed: {r.stderr.decode(errors='replace')[-400:]}")
    return r.stdout if raw else r.stdout.decode()


def curve(job):
    """How well the lips match the voice at each possible delay, for one stretch of one file."""
    f, ss, d = job
    rows = np.array([[float(v) for v in l.split()] for l in out(LIPS, f, str(ss), str(d)).splitlines()])
    if len(rows) < 150:
        return None
    t, v = rows[:, 0], rows[:, 1]
    seen = v >= 0
    if seen.mean() < 0.6:
        return None
    v = np.interp(t, t[seen], v[seen])
    a0 = max(0.0, ss - 1)
    a = np.frombuffer(out("ffmpeg", "-v", "error", "-nostdin", "-ss", str(a0), "-t", str(d + 2), "-i", f, "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "s16le", "-", raw=True), np.int16).astype(float)
    if len(a) < 16000:
        return None
    n, c = 528, np.concatenate([[0], np.cumsum(a * a)])

    def loud(x):
        i = np.clip(((x - a0) * 16000 - n / 2).astype(int), 0, len(a) - n - 1)
        return np.log(np.sqrt((c[i + n] - c[i]) / n) + 30)
    level = lambda x: (x - np.convolve(x, np.ones(31) / 31, "same"))[20:-20]
    V = level(v)
    if V.std() < 1e-9:
        return None
    got = []
    for lag in LAGS:
        A = level(loud(t - lag))
        got.append(np.corrcoef(V, A)[0, 1] if A.std() > 1e-9 else 0.0)
    return np.array(got)


def measure(files):
    """The delay as a line: (ms at the start, ms at the end, length in seconds), or None. A delay can drift during a long
    recording, so one number is not enough."""
    jobs, length = [], 0
    for f in files:
        dur = float(out("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f))
        length = max(length, dur)
        k = max(1, min(8, int(dur // WINDOW)))
        d = min(WINDOW, dur)
        jobs += [(f, round((i + 0.5) * dur / k - d / 2, 2), d) for i in range(k)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(curve, jobs))
    best = lambda c: LAGS[c.argmax()] * 1000
    clear = [c for c in got if c is not None and c.max() >= CLEAR]
    usual = np.median([best(c) for c in clear if c.max() >= np.median([x.max() for x in clear])]) if clear else 0   # trust the clearest half
    good = []
    for (f, ss, d), c in zip(jobs, got):
        ok = c is not None and c.max() >= CLEAR and abs(best(c) - usual) <= 80       # a listener's face gives a stray number
        print(f"  {os.path.basename(f)} at {ss:.0f} s: " + (f"{best(c):+.0f} ms (match {c.max():.2f})" if ok
              else "skipped: no clear match (listening, or no face close enough)"))
        if ok:
            good.append((ss + d / 2, c))
    need = 2 if len(files) > 1 else 3            # one reading of one face can be 100 ms off
    if len(good) < need:
        print(f"  {len(good)} usable readings, and it takes {need} to judge")
        return None
    # the line that fits every stretch's curve best; no slope unless there is enough recording to see one
    slopes = np.arange(-0.15, 0.151, 0.01) if len(good) >= 5 and length > 240 else [0.0]
    mid = length / 2
    score = lambda m, b: sum(np.interp((m + b * (t - mid)) / 1000, LAGS, c) for t, c in good)
    m, b = max(((m, b) for m in range(-300, 401, 5) for b in slopes), key=lambda x: score(*x))
    return m - b * mid, m + b * mid, length


def verdict(r):
    if r is None:
        print("? Could not tell. Watch it yourself before cutting: a clap, or a word with a P or a B in it.")
        return 2
    worst = max(abs(r[0]), abs(r[1]))
    word = lambda ms: f"{abs(ms):.0f} ms {'behind' if ms > 0 else 'ahead'}"
    print(f"{'✓ PASS' if worst <= LIMIT else '✗ FAIL'}: against the sound, the picture is {word(r[0])} at the start and "
          f"{word(r[1])} at the end (limit {LIMIT})")
    return 0 if worst <= LIMIT else 1


def shift(f, r):
    """Move the picture earlier by r[0] ms at the start, changing evenly to r[1] ms at the end. No re-encoding."""
    stem, ext = os.path.splitext(f)
    tmp, keep = f"{stem}.sync{ext}", f"{stem}-before-sync{ext}"
    # an MP4 can only start on a whole frame, and players round a part of one up: go to the nearest frame ourselves
    num, den = out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", f).strip().strip(",").split("/")
    fps = int(num) / int(den)
    start = max(0, round(r[0] / 1000 * fps)) / fps - 0.001 if r[0] > 0 else r[0] / 1000
    out("ffmpeg", "-v", "error", "-nostdin", "-y", "-itsoffset", f"{-start:.4f}", "-itsscale",
        f"{1 - (r[1] - r[0]) / 1000 / r[2]:.8f}", "-i", f, "-i", f, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy",
        "-avoid_negative_ts", "disabled", tmp)
    if not os.path.exists(keep):         # a second fix keeps the first original
        os.rename(f, keep)
    os.replace(tmp, f)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="close-ups of the same recording, or one finished video")
    ap.add_argument("--also", nargs="+", default=[], help="wide shots to move by the same amount, not measured")
    ap.add_argument("--fix", action="store_true", help="line the picture up with the sound")
    o = ap.parse_args()
    for f in o.files + o.also:
        if not os.path.exists(f):
            sys.exit(f"✗ no file {f}")
    if LIPS == BUILT and not os.path.exists(BUILT):
        if sys.platform != "darwin":
            sys.exit("✗ This check uses the Mac's own face tracking. On this computer, check by eye with a clap, or see engines/sync/README.md.")
        os.makedirs(os.path.dirname(BUILT), exist_ok=True)
        print("building the face tracker (once, 1 to 3 minutes)")
        if subprocess.run(["swiftc", "-O", os.path.join(HERE, "lips.swift"), "-o", BUILT]).returncode:
            sys.exit("✗ could not build it. Install Apple's command line tools: xcode-select --install")
    r = measure(o.files)
    code = verdict(r)
    if not o.fix or r is None:
        return code
    if max(abs(r[0]), abs(r[1])) <= 20:
        print("close enough: nothing to fix")
        return code
    for f in o.files + o.also:
        shift(f, r)
    print(f"lined up the picture in {len(o.files + o.also)} file(s); measuring again")
    return verdict(measure(o.files))


if __name__ == "__main__":
    sys.exit(main())
