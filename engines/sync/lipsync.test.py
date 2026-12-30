#!/usr/bin/env python3
"""Checks lipsync.py and the cut's sound chain against delays we put in ourselves. Needs ffmpeg and numpy, no Mac and no footage.
The test video is a gray square that brightens with the voice, and a stand-in face tracker that reads its brightness."""
import os, re, subprocess, sys, tempfile, unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, SR = 30, 48000
TRACKER = """#!{py}
import subprocess, sys
import numpy as np
f, s, d = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
t = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", f], capture_output=True, text=True).stdout
t = np.array(sorted(float(x.strip(",")) for x in t.split()))
v = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-an", "-fps_mode", "passthrough", "-vf", "scale=1:1", "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True).stdout, np.uint8)
t = t[-len(v):]                     # frames before zero are not shown
for a, b in zip(t, v):
    if s <= a < s + d: print(f"{{a:.4f}} {{b / 255:.5f}}")
"""


def voice(seconds, seed=1):
    """Loudness over time, like speech: syllables of uneven length and strength."""
    rng, env, at = np.random.default_rng(seed), np.zeros(int(seconds * SR)), 0.3
    while at < seconds - 0.6:
        n = int(rng.uniform(0.12, 0.35) * SR)
        i = int(at * SR)
        env[i:i + n] = rng.uniform(0.3, 1) * np.hanning(n)
        at += n / SR + rng.uniform(0.02, 0.4)
    return env


def film(path, seconds, start_ms, end_ms):
    env = voice(seconds)
    sound = env * 0.4 * np.random.default_rng(2).standard_normal(len(env)) * 0.5
    t = np.arange(int(seconds * FPS)) / FPS
    late = (start_ms + (end_ms - start_ms) * t / seconds) / 1000
    lum = np.interp(t - late, np.arange(len(env)) / SR, env)
    wav = path + ".f32"
    sound.astype(np.float32).tofile(wav)
    frames = np.repeat((40 + 180 * lum).astype(np.uint8), 64 * 64).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "64x64", "-r", str(FPS), "-i", "-",
                    "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", wav, "-c:v", "libx264", "-bf", "0", "-pix_fmt", "yuv420p", "-c:a", "aac", path],
                   input=frames, check=True)


class LipSync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.tracker = os.path.join(self.dir.name, "tracker")
        with open(self.tracker, "w") as f:
            f.write(TRACKER.format(py=sys.executable))
        os.chmod(self.tracker, 0o755)

    def tearDown(self):
        self.dir.cleanup()

    def check(self, *args):
        r = subprocess.run([sys.executable, os.path.join(HERE, "lipsync.py"), *args], capture_output=True, text=True,
                           env={**os.environ, "LIPS_TRACKER": self.tracker})
        got = [[int(n) * (1 if w == "behind" else -1) for n, w in re.findall(r"(\d+) ms (behind|ahead)", l)]
               for l in r.stdout.splitlines() if "against the sound" in l]
        return r.returncode, got, r.stdout + r.stderr

    def test_measures_and_fixes_a_steady_delay(self):
        f = os.path.join(self.dir.name, "cam.mp4")
        film(f, 80, 150, 150)
        code, got, text = self.check(f, "--fix")
        self.assertEqual(code, 0, text)
        self.assertAlmostEqual(got[0][0], 150, delta=20, msg=text)
        self.assertAlmostEqual(got[1][0], 0, delta=20, msg=text)
        self.assertTrue(os.path.exists(f[:-4] + "-before-sync.mp4"))

    def test_fixes_a_delay_that_drifts(self):
        f = os.path.join(self.dir.name, "cam.mp4")
        film(f, 260, 180, 120)
        code, got, text = self.check(f, "--fix")
        self.assertEqual(code, 0, text)
        self.assertAlmostEqual(got[0][0], 180, delta=25, msg=text)
        self.assertAlmostEqual(got[0][1], 120, delta=25, msg=text)
        self.assertLessEqual(max(map(abs, got[1])), 25, text)

    def test_passes_a_good_recording_and_leaves_it_alone(self):
        f = os.path.join(self.dir.name, "cam.mp4")
        film(f, 80, 0, 0)
        code, _, text = self.check(f, "--fix")
        self.assertEqual(code, 0, text)
        self.assertFalse(os.path.exists(f[:-4] + "-before-sync.mp4"))

    def test_will_not_judge_from_too_little(self):
        f = os.path.join(self.dir.name, "cam.mp4")
        film(f, 30, 150, 150)
        self.assertEqual(self.check(f)[0], 2)


class CutSound(unittest.TestCase):
    """The filters that clean the voice and limit the mix must not hand the sound on late."""

    def test_no_delay(self):
        with open(os.path.join(HERE, "..", "cut", "cut.py"), encoding="utf-8") as f:
            src = f.read()
        chain = "".join(re.findall(r'"([^"]*)"', re.search(r"^VOICE = \((.*?)\)$", re.sub(r"#.*", "", src), re.S | re.M)[1]))
        limiter = re.search(r'"(alimiter=[^"]*)"', src)[1]
        x = voice(20) * 0.3 * np.random.default_rng(3).standard_normal(20 * SR) + 0.001 * np.random.default_rng(4).standard_normal(20 * SR)
        for name, af in (("voice", chain), ("limiter", limiter)):
            y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"{af},aresample={SR}",
                              "-ac", "1", "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout, np.float32)
            n = min(len(x), len(y))
            c = np.fft.irfft(np.fft.rfft(y[:n], 2 * n) * np.conj(np.fft.rfft(x[:n], 2 * n)))
            lag = int(np.argmax(c))
            lag = (lag - 2 * n if lag > n else lag) / SR * 1000
            self.assertLess(abs(lag), 2, f"{name}: {lag:.1f} ms late")


if __name__ == "__main__":
    unittest.main()
