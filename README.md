# Embarc Collective Studio kit

Make your company's videos and posts from one studio session. You prepare, then record a podcast-style
conversation about who you are and what you are building. An AI agent cuts it into a founder video and short clips,
mixes in recordings of your website and app, screenshots, and figures, adds captions, a voiceover, and music, and
makes the posts and one-pagers to go with them, in your brand.

Every engine is open source and runs on your own computer, and your recordings stay there. Your agent reads the
transcripts and contact sheets to do its work, under the terms of the agent you use.

![The example cut, one frame per scene](docs/example-proof.jpg)

The example project, one frame per scene: a fictional founder of a fictional company, cut to 65 seconds from the
storyboard in [`engines/cut/STORYBOARD.md`](engines/cut/STORYBOARD.md). The founder's website scrolls in a browser
frame and the app runs in a phone frame while they talk, between a screenshot, a figure with its source, a how-to
step, and the website with a QR code. Watch it in [9:16](docs/example-9x16.mp4) or [16:9](docs/example-16x9.mp4),
or make it yourself with `npm run example`.

## What is in it

| Engine | What it does |
|---|---|
| **Interview** | How to prepare (watch your market, write, practice, memorize), eighteen seeded questions in six parts, a run of show for the studio, and a transcriber that turns the recording into numbered sentences with times |
| **Cut** | A storyboard template, and the editor. Your agent lists the soundbites by sentence, and the editor splices them with website and app recordings, screenshots, photos, and cards for titles, figures, and quotes, with the product on screen while the founder talks. Stills move slowly, cards land on the beat, captions light up each word as it is spoken, a lower third is drawn in your brand, the music ducks under speech, and the mix is leveled to -14 LUFS, in 9:16 and 16:9 |
| **Sync** | Checks that the picture matches the sound, by comparing the speaker's lips with their voice, and lines them up without re-encoding (needs a Mac) |
| **Screen** | Records your website scrolling, or your app as it runs, on a desktop or a phone, with no screen-recording software. It takes screenshots too. The editor plays them in browser and phone frames between your soundbites and stills |
| **Cards** | Title, figure, quote, how-to step with callouts, your website with a QR code, caption, lower third, and end cards, drawn in your brand |
| **Motion** | Turn on `"motion": true` and the titles, figures, quotes, how-to steps, website and end cards animate, and the lower third slides in over the speaker, drawn from the same brand by [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0) |
| **Voice** | An open-source narrator (Kokoro-82M) for product videos, every take checked against its script |
| **Reel** and **Tour** | A vertical video recorded from your live site, and a narrated Demo button for it, from [history-of-block-printing](https://github.com/fritzhand/history-of-block-printing) |
| **Collateral** | Posts, slides, flyers, and one-pagers in five formats, from the [collateral builder](https://github.com/fritzhand/collateral-builder), sharing the same brand folder |

## Start

1. **Get a copy** and open the folder in Claude Code, Codex, Cursor, or any agent that works on a folder. The agent
   reads [`AGENTS.md`](AGENTS.md) and knows how the kit works.
2. **Install the tools:** Node 22+, ffmpeg, Python 3 with numpy, Google Chrome, and whisper.cpp with a model
   ([`engines/interview/README.md`](engines/interview/README.md)). Kokoro is optional
   ([`engines/voice/README.md`](engines/voice/README.md)). Then `npm install` and `npm run doctor`.
3. **See it work:** `npm run example` (add `-- --engine say` on a Mac without Kokoro).
4. **Add your brand:** a folder in `brands/` ([`brands/README.md`](brands/README.md)).
5. **Prepare** a week ahead ([`engines/interview/PREP.md`](engines/interview/PREP.md)) and start a project:
   `npm run new -- your-company --brand your-brand`.
6. **Record** the seeded interview ([`engines/interview/QUESTIONS.md`](engines/interview/QUESTIONS.md);
   [`RECORDING.md`](engines/interview/RECORDING.md) has what we learned with several cameras), then fill in
   the project's `storyboard.md` ([`engines/cut/STORYBOARD.md`](engines/cut/STORYBOARD.md)).
7. **Ask your agent**, for example:
   > Transcribe projects/your-company/footage/interview.mp4 and record our website, yourcompany.com. Then cut a
   > 60-second founder story in 9:16 from my storyboard. Show the website in a browser frame whenever I describe
   > the product, and the screen recording in footage/ in a phone frame. Use only my exact words and no figures I
   > didn't give you. Show me the contact sheet.

## Use it from Claude Desktop, or any MCP client

The kit is also an [MCP](https://modelcontextprotocol.io) server, so an assistant such as Claude Desktop can run its
engines as tools, with no terminal. Start its `make_everything` prompt: point it at your footage (`import_media` takes
the whole folder) and your brand kit (`import_brand`), and answer five questions. It shows you a sample to approve, a
short clip and your brand on every card (`sample_cards`), and then makes the long edit, a founder video, short clips,
and product videos, looking at each contact sheet as a picture. Posts and one-pagers need a client that can run
commands, such as Claude Code. It refuses a cut that would put a figure with no source, or a quote you did not say, on
screen. Setup, the tools, and the prompts are in [`mcp/README.md`](mcp/README.md). In Claude Code, opening the kit's
folder is enough: its `.mcp.json` names the server.

## What it needs

| Tool | For |
|---|---|
| Node 22+ | the scripts |
| ffmpeg 5.1+ | every video and sound step |
| Python 3 with numpy | the cut engine |
| Google Chrome or Chromium | drawing cards and captions (headless) |
| whisper.cpp and a model | transcripts, and checking voice takes |
| Kokoro-82M (optional) | the open-source voiceover |
| `npm install` (optional) | the MCP server |
| sherpa-onnx and a voice model (optional) | who says each sentence, when several people talk |
| Apple's command line tools (optional, Mac) | the lip sync check |
| HyperFrames (optional) | animated cards; downloads on first use |

## License

MIT for this repo's code ([`LICENSE`](LICENSE)). The voice pipeline's `speak.py` and `voice-script.mjs` come from
history-of-block-printing (CC0). The example brand and its fonts come from the collateral builder (MIT; the fonts
are SIL Open Font License, licenses in `brands/example-co/assets/fonts/`). Music is downloaded, not included; each
track's license is in [`music/README.md`](music/README.md).
