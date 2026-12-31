#!/usr/bin/env python3
"""
speakers.py: who says each sentence of a transcript, from one blended recording.

  python3 engines/interview/speakers.py --setup                                    download the voice model (27 MB), once
  python3 engines/interview/speakers.py <recording> <transcript.json> --count 2    label every sentence A, B…
  python3 engines/interview/speakers.py <transcript.json> --names "Dana,Sam"       name them: A is Dana, B is Sam

A is whoever speaks first, B the next new voice, and so on. The transcript gains:
  speakers   [{ id: "A", name: null }]
  sentences  speaker: "A" on each, and speaker_unsure: true where the voice is not clear, or changes mid-sentence

Each sentence becomes a voiceprint, and the voiceprints are sorted into as many voices as you say there are. It runs on
this computer: nothing is uploaded, and no voiceprint is saved. It tells voices apart; it does not know whose they are,
so listen before you put a name on screen. Needs ffmpeg, numpy, and sherpa-onnx (github.com/k2-fsa/sherpa-onnx, Apache-2.0).
The model is WeSpeaker's ResNet34-LM, trained on VoxCeleb (CC BY 4.0).
"""
import argparse, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(HERE, "..", "..", ".venv", "bin", "python")
SR = 16000
NAME = "wespeaker_en_voxceleb_resnet34_LM.onnx"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/" + NAME   # their spelling
SHA = "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"
MODEL = os.path.expanduser(os.environ.get("SPEAKER_MODEL") or os.path.join("~", ".cache", "sherpa-onnx", NAME))

LONG = 1.0        # seconds: a shorter sentence ("Yeah.") says too little about a voice to sort by, so it is matched afterward
WINDOW = 1.2      # seconds: the pieces a longer sentence is checked in, for a second voice
CLOSE = 0.08      # a sentence nearly as near to another voice as to its own is unsure
CHANGE = 0.05     # a piece this much nearer to another voice means the voice changes in the sentence
ALIKE = 0.75      # two voices this similar may be one person counted twice


def die(msg):
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(1)


try:
    import numpy as np
    import sherpa_onnx
except ImportError as e:
    np = sherpa_onnx = None
    if __name__ == "__main__":
        if os.path.exists(VENV) and not os.environ.get("SPEAKERS_VENV"):      # it may be installed in the kit's own .venv
            os.execve(VENV, [VENV, *sys.argv], {**os.environ, "SPEAKERS_VENV": "1"})
        if not {"--names", "--help", "-h"} & set(sys.argv):
            die(f"{e.name} is not installed: pip3 install sherpa-onnx numpy (engines/interview/README.md, \"Who is speaking\")")
    else:
        import numpy as np


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def center(V, secs, g):
    return unit((V[g] * secs[g, None]).sum(0))


def sort_voices(V, secs, count):
    """Voiceprints and their lengths in seconds in, one center per voice out. The two most similar groups join, over and
    over. A cough or a laugh can stay a group of its own to the end, and then stopping at `count` groups would put two
    people in one. So of every step that has `count` groups of at least two sentences, take the one whose groups sound
    least alike. If there is none, or they sound like one person split in two, take the last `count` groups."""
    groups = [[i] for i in range(len(V))]
    sim = V @ V.T
    np.fill_diagonal(sim, -9)
    best, least = None, ALIKE
    while True:
        real = sorted((g for g in groups if len(g) > 1 and secs[g].sum() >= 2), key=lambda g: -secs[g].sum())[:count]
        if len(real) == count:
            C = np.array([center(V, secs, g) for g in real])
            alike = (C @ C.T)[~np.eye(count, dtype=bool)].max()
            if alike <= least: best, least = C, alike
        if sum(map(bool, groups)) <= count: break
        i, j = np.unravel_index(np.argmax(sim), sim.shape)
        a, b = len(groups[i]), len(groups[j])
        sim[i] = sim[:, i] = (sim[i] * a + sim[j] * b) / (a + b)              # the average over every pair
        sim[j] = sim[:, j] = sim[i, i] = -9
        groups[i], groups[j] = groups[i] + groups[j], []
    return best if best is not None else np.array([center(V, secs, g) for g in groups if g])


def label(sentences, audio, count, embed):
    """Puts `speaker` (and `speaker_unsure`) on each sentence. `embed` turns samples into a voiceprint.
    Returns how alike the two most similar voices are."""
    cut = lambda a, b: audio[int(a * SR):int(b * SR)]
    for s in sentences:
        s.pop("speaker", None); s.pop("speaker_unsure", None)
    heard = [s for s in sentences if len(cut(s["start"], s["end"])) >= 0.2 * SR]
    if len(heard) < count: die(f"{len(heard)} sentences are too few to tell {count} voices apart")
    V = unit(np.array([embed(cut(s["start"], s["end"])) for s in heard]))
    secs = np.array([s["end"] - s["start"] for s in heard])
    long = np.flatnonzero(secs >= LONG)
    if len(long) < 2 * count: long = np.arange(len(heard))
    centers = sort_voices(V[long], secs[long], count)
    near = V @ centers.T
    for s, row in zip(heard, near):
        k = int(row.argmax())
        unsure = row[k] - np.delete(row, k).max() < CLOSE
        t, end = s["start"], min(s["end"], len(audio) / SR)                   # the picture can run on after the sound
        while not unsure and end - s["start"] >= 2 * WINDOW and t + WINDOW <= end + 1e-6:
            piece = centers @ unit(embed(cut(t, t + WINDOW)))
            unsure = np.delete(piece, k).max() - piece[k] > CHANGE
            t += WINDOW / 2
        s["speaker"] = k
        if unsure: s["speaker_unsure"] = True
    order = list(dict.fromkeys(s["speaker"] for s in heard))                  # letters in the order people first speak
    for s in heard: s["speaker"] = chr(65 + order.index(s["speaker"]))
    for s in sentences:
        if "speaker" not in s: s["speaker"], s["speaker_unsure"] = None, True
    pairs = centers @ centers.T
    return float(pairs[~np.eye(count, dtype=bool)].max())


def load(path):
    try:
        with open(path, encoding="utf-8") as f: tr = json.load(f)
    except (OSError, ValueError) as e:
        die(f"could not read {path}: {e}")
    if not isinstance(tr, dict) or not tr.get("sentences"): die(f"{path} is not a transcript with sentences: run npm run transcribe first")
    return tr


def save(path, tr):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f: f.write(json.dumps(tr, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def model_ok():
    if os.environ.get("SPEAKER_MODEL"): return os.path.exists(MODEL)
    if not os.path.exists(MODEL): return False
    with open(MODEL, "rb") as f: return hashlib.sha256(f.read()).hexdigest() == SHA


def setup():
    if model_ok(): return print(f"✓ the voice model is at {MODEL}")
    if os.environ.get("SPEAKER_MODEL"): die(f"SPEAKER_MODEL names {MODEL}, and there is no file there")
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    part = MODEL + ".part"
    if subprocess.run(["curl", "-fL", "--progress-bar", "-o", part, URL]).returncode: die("the voice model did not download")
    with open(part, "rb") as f: good = hashlib.sha256(f.read()).hexdigest() == SHA
    if not good:
        os.remove(part)
        die("the download is not the voice model this kit was tested with, so it was not kept")
    os.replace(part, MODEL)
    print(f"✓ the voice model is at {MODEL}")


def main():
    ap = argparse.ArgumentParser(description="Who says each sentence of a transcript.")
    ap.add_argument("files", nargs="*", help="<recording> <transcript.json>, or only the transcript with --names")
    ap.add_argument("--count", type=int, help="how many people speak, 2 to 8")
    ap.add_argument("--names", help='in the order they first speak: "Dana,Sam"')
    ap.add_argument("--setup", action="store_true", help="download the voice model")
    ap.add_argument("--check", action="store_true", help="is everything installed?")
    a = ap.parse_args()
    if a.setup: return setup()
    if a.check: return None if model_ok() else die("no voice model: python3 engines/interview/speakers.py --setup")
    names = [n.strip() for n in a.names.split(",")] if a.names is not None else None
    if names is not None and not all(names): die('--names has an empty name: write them as "Dana,Sam"')
    if len(a.files) == 1 and names and not a.count:
        path = a.files[0]
        tr = load(path)
        if not tr.get("speakers"): die("this transcript has no speaker labels yet: run it with the recording and --count first")
        if len(names) != len(tr["speakers"]): die(f"{len(names)} names for {len(tr['speakers'])} voices")
    else:
        if len(a.files) != 2 or not a.count: ap.error("give the recording, the transcript, and --count")
        if not 2 <= a.count <= 8: ap.error("--count is 2 to 8")
        if names and len(names) != a.count: ap.error(f"{len(names)} names for {a.count} voices")
        if sherpa_onnx is None: die("sherpa-onnx is not installed: pip3 install sherpa-onnx numpy")
        if not model_ok(): die("no voice model: python3 engines/interview/speakers.py --setup")
        src, path = a.files
        tr = load(path)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        if r.returncode or not r.stdout: die(f"ffmpeg could not read the sound: {r.stderr.decode(errors='replace').strip()}")
        audio = np.frombuffer(r.stdout, np.float32)
        ex = sherpa_onnx.SpeakerEmbeddingExtractor(sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=MODEL, num_threads=2))

        def embed(samples):
            st = ex.create_stream()
            st.accept_waveform(SR, samples)
            st.input_finished()
            return np.array(ex.compute(st))

        print(f"telling {a.count} voices apart in {len(tr['sentences'])} sentences…", flush=True)
        alike = label(tr["sentences"], audio, a.count, embed)
        found = sorted({s["speaker"] for s in tr["sentences"] if s["speaker"]})
        tr["speakers"] = [{"id": k, "name": None} for k in found]
        if len(found) < a.count: print(f"! only {len(found)} voices have a sentence of their own: check --count")
        elif alike > ALIKE: print("! two of the voices sound almost the same. If one person has two letters, run it again with a lower --count")
        if names and len(names) != len(found):
            print("! the names were not added, since the number of voices differs")
            names = None
    if names:
        for s, n in zip(tr["speakers"], names): s["name"] = n
    save(path, tr)
    for s in tr["speakers"]:
        own = [x for x in tr["sentences"] if x.get("speaker") == s["id"]]
        first = next((x for x in own if not x.get("speaker_unsure")), own[0] if own else None)
        print(f"{s['id']}  {s['name'] or '(no name yet)'}: {len(own)} sentences, {sum(x['end'] - x['start'] for x in own):.0f} s"
              + (f". {first['id']}: “{first['text'][:70]}”" if first else ""))
    unsure = [x["id"] for x in tr["sentences"] if x.get("speaker_unsure")]
    if unsure: print(f"? listen to these, the voice is not clear or changes: {', '.join(unsure)}")
    print(f"✓ {path}")


if __name__ == "__main__":
    main()
