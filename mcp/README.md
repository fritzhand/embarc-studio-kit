# The MCP server

The kit's engines as tools for an AI assistant. With the server connected, Claude Desktop, Claude Code, Cursor, or
any [MCP](https://modelcontextprotocol.io) client runs the kit on your computer. Point it at your footage and your
brand kit, answer five questions, and approve a sample; it then makes the long edit, a founder video, short clips,
product videos, and the posts and one-pagers. The videos need no terminal; the posts and one-pagers need a client
that can run commands, such as Claude Code.

The server runs the same scripts as the npm commands, so a tool does exactly what its command does. Your recordings
stay on your computer. Your assistant sees the transcripts, the files it reads, and the pictures the tools return,
under the terms of the assistant you use.

## Set it up

You need the kit's tools installed first (the [README](../README.md#what-it-needs), then `npm run doctor`), Node 22
or later, and `npm install` once in the kit's folder. Then point your client at `mcp/server.mjs`. It works on the kit
it lives in, whatever folder the client starts it from.

- **Claude Code.** Open the kit's folder: its `.mcp.json` names the server, and Claude Code asks to turn it on the
  first time. Or, from anywhere: `claude mcp add embarc-studio -- node /path/to/embarc-studio-kit/mcp/server.mjs`.
- **Claude Desktop.** Settings, Developer, Edit Config, and add the server:

  ```json
  { "mcpServers": { "embarc-studio": { "command": "node", "args": ["/path/to/embarc-studio-kit/mcp/server.mjs"] } } }
  ```

  Claude Desktop does not read your terminal's settings, so if it cannot find `node`, give its full path as
  `command` (`which node` prints it, often `/opt/homebrew/bin/node` on a Mac). Restart Claude Desktop afterward.
- **Cursor, VS Code, and others.** The same command and argument in their MCP settings.
- **Codex.** In `~/.codex/config.toml`:

  ```toml
  [mcp_servers.embarc-studio]
  command = "node"
  args = ["/path/to/embarc-studio-kit/mcp/server.mjs"]
  ```

`npm run mcp -- --list` prints the tools, prompts, and guides without starting the server. `npm test` runs its tests and the lip sync check's.

## The tools

| Tool | What it does |
|---|---|
| `get_status` | Start here. What is installed (the kit's doctor), the projects with what each one has, and the next step for each. |
| `create_project` | Starts `projects/<name>/` with a blank storyboard, a cut to fill in, and a voiceover script (`npm run new`). |
| `import_media` | Copies a file, or a whole folder with its subfolders, from your computer into a project: videos and sound into `footage/`, pictures into `assets/`, 200 files a call. Leaves out and lists hidden files and anything the engines do not read, and shows a frame of the first few. |
| `import_brand` | Copies a brand kit folder into `brands/<name>/`: logos into `assets/`, fonts into `assets/fonts/`, nothing else. A new brand starts from the example brand's `brand.css` and `BRAND.md`, so cards render at once. Shows each logo on light and on dark. |
| `read_file` | Reads a guide, a project's files, or a picture. |
| `write_file` | Writes a cut, a storyboard, a voiceover script, research notes, or a brand's files, inside `projects/` and `brands/` only. |
| `transcribe` | The interview as numbered sentences with times (`npm run transcribe`). With `speakers`, how many people talk, it also says who speaks each one. |
| `list_soundbites` | The sentences, or only those holding some words (`npm run soundbites`). |
| `record_website` | A video of a website scrolling, or of a page as it moves, desktop or phone (`npm run record`), and a frame of it. |
| `screenshot` | A screenshot of a page, desktop or phone (`npm run shoot`), returned as a picture. |
| `list_card_templates` | The card templates and their fields (`npm run cards -- --list`). |
| `sample_cards` | One of each card in a brand, in 9:16 and 16:9 (`npm run cards -- --sample brands/<name>`), returned as two labeled pictures. |
| `record_voiceover` | Speaks each line of a voiceover script and checks each take (`npm run voice`). |
| `cut_video` | Renders a cut in 9:16 or 16:9 with its contact sheet (`npm run cut -- --proof`), returned as a picture. With `"motion": true` in the cut, the cards animate. |
| `run_example` | The whole pipeline on the fictional founder (`npm run example`). |
| `render_motion` | Renders a HyperFrames project the assistant built (a chart, kinetic type) into footage: MP4, or WebM with transparency to lie over the picture. |
| `job_status`, `cancel_job` | Wait for a long job, or stop one. |
| `fetch_music`, `fetch_engines`, `share_brand` | The example soundtrack, the collateral and reel and tour engines, and a brand shared with the collateral builder. |

## The prompts

Step-by-step guides an assistant starts from. In Claude Code they are slash commands, such as
`/mcp__embarc-studio__founder_video acme acme.com`; in Claude Desktop they are under the + button.

| Prompt | What it does |
|---|---|
| `make_everything` | After the shoot: your footage and brand kit in, five questions, a sample to approve, then every piece you asked for. |
| `founder_video` | From the studio recording to the finished founder video: transcribe, storyboard, record the website, cut, and check, in both shapes. |
| `prepare_session` | The week before recording: watch your market, write your answers in your own words, practice, and learn your opening line and your close. |
| `storyboard` | After the first session: what the videos in your market have in common, how yours will differ, and the plan scene by scene. |
| `product_video` | A short narrated video of your website or app. |
| `short_clips` | Clips of 15 to 30 seconds, each one or two soundbites that make sense on their own. |

The kit's guides (the manual, the preparation, the questions, the storyboard, the cut's schema) are also offered as
resources, so you can attach one to a conversation.

## What the server guarantees

- **Files change only where they should.** `write_file` writes text files inside `projects/<name>/` and
  `brands/<name>/`, and nothing else in the kit. `import_media` copies into a project's `footage/` or `assets/`,
  `import_brand` into `brands/<name>/`, and neither replaces a file unless asked. A folder import never follows a
  link out of the folder.
- **A cut is checked before it is saved.** A cut that names a sentence the transcript does not have, a stat card with
  no source, or a quote card whose words are not in the transcript is refused, and nothing is written. `cut_video`
  checks again before it renders.
- **The assistant sees what it made.** Screenshots, a frame of every recording, the logos it brought in, the brand on
  every card, and the contact sheet of every cut come back as pictures, so it can look before it hands anything over.
- **Long jobs do not stall.** A folder of footage, a cut, or a transcript can take minutes, longer than a client waits
  for one tool call. Each long tool waits up to `wait_seconds` (45 by default, or `STUDIO_MCP_WAIT`), then hands back
  a job id while the work carries on, and `job_status` waits for it again. Clients that ask for progress get it as the
  job runs.

What no tool can check, the server's instructions ask of the assistant: never invent a fact, keep a quote word for
word, check names and figures with the founder, and look at every contact sheet.

## A session, start to finish

Once `npm run doctor` passes and the server is connected, start the `make_everything` prompt (in Claude Desktop, under
the + button; in Claude Code, `/mcp__embarc-studio__make_everything`). The assistant:

1. Checks the setup (`get_status`) and walks you through anything missing.
2. Asks where your footage is, starts a project, and brings in the whole folder (`create_project`, `import_media`).
3. Asks for your brand kit, or just your website, and sets up your brand (`import_brand`, `write_file`; with only a
   website, `screenshot` to read the colors). It asks before it guesses a color.
4. Asks five questions, one at a time:
   1. Who is it for: customers, investors, people you want to hire, or partners?
   2. What should it make: the long edit, a founder video, short clips, product videos, and posts and one-pagers?
      Everything is the default.
   3. Where will it be posted: LinkedIn, Instagram, TikTok, YouTube, or the website? That sets the shapes: video in
      9:16 or 16:9, and posts in 4:5 or 1:1.
   4. What should people remember, and do next? One sentence and the ask, for the end card.
   5. Anything to leave out?
5. Transcribes the conversation and checks names and figures with you (`transcribe`, `list_soundbites`).
6. Makes a sample for your approval: one clip of 20 to 40 seconds from your strongest answer, with captions, your
   name and role, and the end card, and your brand on every card (`cut_video`, `sample_cards`). Nothing else is made
   until you say yes.
7. Makes the rest, one piece at a time, and looks at every contact sheet (`write_file`, `cut_video`, `job_status`).
   The long edit is the whole conversation in 16:9, in the order it was recorded, with the pauses, false starts, and
   retakes cut, by the same editor as the other videos. Posts and one-pagers come from the collateral builder
   (`fetch_engines`, `share_brand`).
8. Ends with the checks to make before you post, the path of every file it made, and anything it could not confirm.

For one piece at a time, start from `founder_video`, `short_clips`, or `product_video` instead, and from
`prepare_session` the week before the shoot.
