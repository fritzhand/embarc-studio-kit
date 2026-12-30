# The sync engine

Checks that the picture matches the sound, and lines them up when they do not. Run it on every recording, before you
transcribe or cut.

```bash
npm run lipsync -- projects/<name>/footage/interview.mp4                      # measure one recording
npm run lipsync -- projects/<name>/footage/cam2.mp4 projects/<name>/footage/cam3.mp4 --fix \
  --also projects/<name>/footage/cam1.mp4                                     # two close-ups and a wide shot
```

Give it close-ups of a minute or longer. Several files count as cameras of one recording and are measured together. A
wide shot, where faces are too small to read, goes under `--also` and is moved by the same amount.

| It says | Do |
|---|---|
| `✓ PASS` | Carry on: the picture is within 45 ms of the sound |
| `✗ FAIL` | Run it again with `--fix`. It measures again afterward |
| `? Could not tell` | Check by eye: a clap, or a word with a P or a B in it, where the lips must close |

`--fix` moves the picture to the nearest whole frame and re-encodes nothing. The sound stays where it is, so transcript times stay right. Each file
as it was is kept beside the new one as `<name>-before-sync.mp4`; delete those when you are happy.

## Why bother

A camera's picture can reach the recorder later than the microphone's sound, above all when the camera comes over the
network and the microphone over USB. In our first recordings the picture was about 150 ms behind. People notice that, and
it is easy to miss while you are editing.

- **Fix it at the source too.** OBS can hold the microphone back (Advanced Audio Properties, Sync Offset). Set it to
  the delay you measured, record a test, and measure again. The answer should be close to 0.
- **The delay can drift.** Ours went from about 175 ms to 130 ms over 12 minutes. For a recording longer than four minutes
  with enough clear readings, the tool measures the start and the end and corrects evenly between them.
- **One reading is not enough.** A single 10-second reading of one face can be 100 ms or more off. The tool takes up to
  eight stretches of each file, drops the ones where the person was mostly listening, and will not judge from fewer than
  two that agree (three for a single file).
- **Filters add delay of their own.** ffmpeg's `afftdn` noise reduction hands the sound on 25 ms late, and `alimiter` 5 ms
  late. The cut engine had both, and now takes them back. If you build your own chain, `alimiter` has `latency=1`; for
  `afftdn`, drop the first 25 ms.
- **Measure again after any change** of camera, network, mixer, or OBS version.

## How it works

macOS's face tracking reads how far the lips are open in each frame (`lips.swift`, built once into
`~/.cache/embarc-studio-kit/`). `lipsync.py` compares that with the loudness of the voice, tries every delay from 400 ms
ahead to 500 ms behind in 5 ms steps, and keeps the one where they rise and fall together. The answer is good to about 30 ms.
Everything runs on your computer.

## What it needs

ffmpeg, Python 3 with numpy, and a Mac with Apple's command line tools (`xcode-select --install`). On another system, set
`LIPS_TRACKER` to a program that takes `<video> <start> <length>` in seconds and prints one line per frame: the time, and
how far the lips are open (`-1` when it sees no face).

`npm test` checks the measuring and the fix against delays it puts into a test video itself, with a stand-in for the face
tracker, so it runs on any system.
