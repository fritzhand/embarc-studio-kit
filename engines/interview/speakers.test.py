#!/usr/bin/env python3
"""Checks the sorting in speakers.py. Needs numpy only: each voice is a tone, and its voiceprint is how much of each tone is heard."""
import json, os, subprocess, sys, tempfile, unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import speakers

SR = speakers.SR
TONES = (200, 330, 510, 790)          # the last one is a noise that is nobody's voice


def embed(x):
    t = np.arange(len(x)) / SR
    return np.array([abs(np.dot(x, np.exp(-2j * np.pi * f * t))) for f in TONES]) + 1e-6


def talk(turns):
    """[(voice or voices, seconds)] as sound and sentences, a short pause after each."""
    sound, sentences, at = [], [], 0.0
    for i, (who, secs) in enumerate(turns):
        who = who if isinstance(who, tuple) else (who,)
        for w in who: sound.append(np.sin(2 * np.pi * TONES[w] * np.arange(int(secs / len(who) * SR)) / SR))
        sentences.append({"id": f"S{i + 1}", "start": at, "end": at + secs, "text": "x"})
        sound.append(np.zeros(int(0.3 * SR)))
        at = sum(map(len, sound)) / SR
    return np.concatenate(sound).astype(np.float32), sentences


class Speakers(unittest.TestCase):
    def label(self, turns, count):
        audio, s = talk(turns)
        speakers.label(s, audio, count, embed)
        return "".join(x["speaker"] or "-" for x in s), [x["id"] for x in s if x.get("speaker_unsure")]

    def test_letters_follow_who_speaks_first(self):
        self.assertEqual(self.label([(1, 2), (0, 3), (0, 2), (1, 2), (0, 0.5)], 2), ("ABBAB", []))
        self.assertEqual(self.label([(2, 2), (0, 3), (1, 2), (2, 2), (0, 2), (1, 2)], 3), ("ABCABC", []))

    def test_a_noise_does_not_take_a_persons_place(self):
        who, _ = self.label([(0, 2), (1, 2), (3, 1.2), (0, 2), (1, 2)], 2)
        self.assertEqual((who[:2], who[3:]), ("AB", "AB"))

    def test_a_change_of_voice_inside_a_sentence_is_unsure(self):
        self.assertEqual(self.label([(0, 3), (1, 3), (0, 3), (1, 3), ((0, 1), 6)], 2)[1], ["S5"])

    def test_a_short_change_of_voice_in_a_long_sentence_is_unsure(self):
        audio, s = talk([(0, 3), (1, 3), (0, 3), (1, 3), (0, 4.8), (1, 1.2)])
        n = int((s[4]["start"] + 4.8) * speakers.SR)                          # close the pause, and make them one sentence
        audio = np.concatenate([audio[:n], audio[n + int(0.3 * speakers.SR):]])
        s[4]["end"] += 1.2
        speakers.label(s[:5], audio, 2, embed)
        self.assertEqual((s[4]["speaker"], s[4].get("speaker_unsure")), ("A", True))

    def test_a_sentence_may_end_after_the_sound_does(self):
        audio, s = talk([(0, 3), (1, 3), (0, 3), (1, 3)])
        s[3]["end"] += 4
        def heard(x):
            self.assertGreater(len(x), 0)
            return embed(x)
        speakers.label(s, audio, 2, heard)
        self.assertEqual("".join(x["speaker"] for x in s), "ABAB")

    def test_a_sentence_too_short_to_hear_has_no_speaker(self):
        self.assertEqual(self.label([(0, 2), (1, 2), (0, 2), (1, 2), (0, 0.1)], 2), ("ABAB-", ["S5"]))

    def test_naming_needs_only_the_transcript(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "t.json")
            run = lambda names: subprocess.run([sys.executable, os.path.join(HERE, "speakers.py"), f, "--names", names], capture_output=True, text=True)
            tr = {"sentences": [{"id": "S1", "start": 0, "end": 1, "text": "Olá.", "speaker": "A"}, {"id": "S2", "start": 1, "end": 2, "text": "Hi.", "speaker": "B", "speaker_unsure": True}]}
            with open(f, "w", encoding="utf-8") as h: json.dump(tr, h)
            self.assertIn("no speaker labels yet", run("Dana,Sam").stderr)
            tr["speakers"] = [{"id": "A", "name": None}, {"id": "B", "name": None}]
            with open(f, "w", encoding="utf-8") as h: json.dump(tr, h)
            self.assertIn("1 names for 2 voices", run("Dana").stderr)
            self.assertEqual(run("Dana, Sam").returncode, 0)
            with open(f, encoding="utf-8") as h: after = json.load(h)
            self.assertEqual([s["name"] for s in after["speakers"]], ["Dana", "Sam"])
            self.assertEqual(after["sentences"], tr["sentences"])
            out = subprocess.run(["node", os.path.join(HERE, "soundbites.mjs"), f], capture_output=True, text=True).stdout
            self.assertRegex(out, r"S1 .* Dana  Olá\.")
            self.assertRegex(out, r"S2 .* Sam\?  Hi\.")


if __name__ == "__main__":
    unittest.main()
