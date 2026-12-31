# The interview engine

Record the conversation, then turn it into numbered sentences an agent can pick from.

| File | Is |
|---|---|
| [`PREP.md`](./PREP.md) | How the founder prepares in the week before: watch the market, write, practice, memorize |
| [`QUESTIONS.md`](./QUESTIONS.md) | The seeded interview: 18 questions in six parts (who you are, what you build, why, who it is for, why they should care, closing) |
| [`RUN-OF-SHOW.md`](./RUN-OF-SHOW.md) | The 45-minute studio session, minute by minute, and the extra footage worth shooting |
| [`RECORDING.md`](./RECORDING.md) | What we learned recording with several cameras: OBS, sound, lights, questions, and picking clips |
| `transcribe.mjs` | A recording in, `transcript.json` out: every sentence (`S1`, `S2`…) and word, with times |
| `speakers.py` | Who says each sentence, from one blended recording |
| `soundbites.mjs` | The transcript as a numbered list, with `--find` to search it |

```bash
npm run transcribe -- projects/<name>/footage/interview.mp4 projects/<name>/transcript.json --list
npm run soundbites -- projects/<name>/transcript.json --find "customer"
```

## Set up

Transcription runs on your computer with [whisper.cpp](https://github.com/ggml-org/whisper.cpp); nothing is uploaded.

- macOS: `brew install whisper-cpp ffmpeg`
- Then a model: `mkdir -p ~/.cache/whisper && curl -L -o ~/.cache/whisper/ggml-small.en.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin`
- `npm run doctor` checks both.

`--model` (or `WHISPER_MODEL`) points at another model; `ggml-medium.en.bin` hears names better and runs slower.

## How the times are made

Whisper places the start of a sentence well and its end late, sometimes by a second. `transcribe.mjs` snaps each
sentence's start to the end of the silence just before it, and ends the sentence at the last real silence before
the next one starts, measured from the sound itself. A soundbite cut by sentence therefore starts and ends in a
pause. Words move with their sentence, so captions stay in step.

## Who is speaking

Optional, for a recording with two or more people on one sound track. Set it up once:

```bash
pip3 install sherpa-onnx numpy                       # or into the kit's .venv, which is also looked in
npm run speakers -- --setup                          # the voice model, 27 MB
```

Then say how many people talk when you transcribe, or label a transcript you already have, and name the voices:

```bash
npm run transcribe -- <video> <transcript.json> --speakers 2 --list
npm run speakers -- <video> <transcript.json> --count 2
npm run speakers -- <transcript.json> --names "Dana,Sam"
```

A is whoever speaks first, B the next new voice. `npm run soundbites` then shows the speaker on every line, and a `?`
where the voice is not clear or seems to change mid-sentence.

- **It tells voices apart. It does not know whose they are.** Listen to a sentence from each before you name them.
- **Give the right number.** It sorts into as many voices as you say. Everyone needs at least two full sentences.
- **Listen to the `?` sentences, and to any you quote.** A one-word answer, two people talking at once, or two people run
  together in one sentence can carry the wrong name, and not all of them get a `?`.
- It has been tested on computer-made conversations with two and three voices, not yet on a long studio recording.

It runs on your computer with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache-2.0), which still installs on
Intel Macs, and a voice model from [WeSpeaker](https://github.com/wenet-e2e/wespeaker) trained on VoxCeleb (CC BY 4.0).
Nothing is uploaded, and no voiceprint is saved. A voiceprint can count as biometric data where you are, so tell the
people you record.

## Before you transcribe

Check that the lips match the voice ([`../sync/`](../sync/)). The fix moves the picture and leaves the sound alone, so a
transcript made earlier still fits, but there is no point picking soundbites from footage that has to be recorded again.

## What goes wrong, and what to do

- **The end of a sentence goes missing.** Sometimes a sentence is squeezed into too short a time and ends early, which
  cuts off its last words. Listen to the end of every sentence you pick. If there is speech in the gap before the next
  sentence, transcribe that short piece again on its own, or lengthen the clip with `trim_out`.
- **Two people talk at once.** The times are wrong there, and so may the speaker be. Listen to the spot and start the clip with `trim_in`.
- **Names and companies.** Ask each person how their name, title, and company are written before the edit, and correct
  `transcript.json`, since the captions come from it. It writes our own name, Embarc, as "Embark".
- **Time.** The small model took about 45 seconds for each minute recorded on an older Intel iMac. Do not transcribe or
  render on a computer while it is recording.

**It is a machine transcript.** It mishears names, and it can put a word in someone's mouth. Check every name,
figure and quote against the recording before it goes on screen.
