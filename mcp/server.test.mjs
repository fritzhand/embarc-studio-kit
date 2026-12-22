/* The MCP server's tests: node --test mcp/ (npm test). They run the server on a copy of the kit in a temporary folder,
   so nothing in your projects changes, and they need only Node: no Chrome, ffmpeg, or whisper. Where Chrome or ffmpeg
   is installed, a tool may also return pictures; no test depends on them. */
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { after, before, describe, it } from 'node:test';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import { renderCards } from '../engines/cards/render.mjs';
import { writeProject } from '../engines/motion/motion.mjs';
import { checkCut } from './tools.mjs';
import { createJobs } from './jobs.mjs';
import { ROOT, createServer } from './server.mjs';

const textOf = (r) => r.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n');
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
const SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 10"><rect width="40" height="10" fill="#c2410c"/></svg>';
/** A folder of `files` ({ "path/in/it": contents }) in a new temporary folder. */
const folderOf = (prefix, files) => {
  const dir = mkdtempSync(join(tmpdir(), prefix));
  for (const [f, body] of Object.entries(files)) {
    mkdirSync(join(dir, dirname(f)), { recursive: true });
    writeFileSync(join(dir, f), body);
  }
  return dir;
};

describe('the MCP server', () => {
  let root;
  let client;
  const call = (name, args = {}) => client.callTool({ name, arguments: args });

  before(async () => {
    root = mkdtempSync(join(tmpdir(), 'studio-kit-'));
    for (const p of ['package.json', 'AGENTS.md', 'README.md', 'engines', 'scripts', 'lib', 'brands', 'music/README.md']) cpSync(join(ROOT, p), join(root, p), { recursive: true });
    mkdirSync(join(root, 'projects', 'example'), { recursive: true });
    for (const f of ['cut.json', 'transcript.json', 'vo.json']) cpSync(join(ROOT, 'projects', 'example', f), join(root, 'projects', 'example', f));
    const [clientSide, serverSide] = InMemoryTransport.createLinkedPair();
    await createServer(root).connect(serverSide);
    client = new Client({ name: 'test', version: '0' });
    await client.connect(clientSide);
  });
  after(async () => {
    await client.close();
    rmSync(root, { recursive: true, force: true });
  });

  it('introduces itself with the kit\'s rules', () => {
    assert.equal(client.getServerVersion().name, 'embarc-studio');
    assert.match(client.getInstructions(), /Never invent a fact/);
    assert.match(client.getInstructions(), /exact words/);
    assert.match(client.getInstructions(), /job_status/);
    assert.match(client.getInstructions(), /make_everything[\s\S]*import_media[\s\S]*import_brand[\s\S]*sample_cards/);
  });

  it('lists every tool with a JSON Schema and annotations', async () => {
    const { tools } = await client.listTools();
    const names = tools.map((t) => t.name);
    for (const n of ['get_status', 'create_project', 'import_media', 'import_brand', 'read_file', 'write_file', 'transcribe', 'list_soundbites', 'record_website', 'screenshot', 'sample_cards', 'record_voiceover', 'cut_video', 'run_example', 'job_status']) assert.ok(names.includes(n), n);
    for (const t of tools) assert.equal(t.inputSchema.type, 'object', t.name);
    assert.equal(tools.find((t) => t.name === 'get_status').annotations.readOnlyHint, true);
    assert.equal(tools.find((t) => t.name === 'write_file').annotations.destructiveHint, true);
    assert.deepEqual(tools.find((t) => t.name === 'write_file').inputSchema.required, ['path', 'content']);
  });

  it('offers the workflows as prompts, filled in with their arguments', async () => {
    const { prompts } = await client.listPrompts();
    assert.deepEqual(prompts.map((p) => p.name), ['make_everything', 'founder_video', 'prepare_session', 'storyboard', 'product_video', 'short_clips']);
    assert.equal(prompts[0].title, 'Make everything from my footage');
    const { messages } = await client.getPrompt({ name: 'founder_video', arguments: { project: 'acme', website: 'acme.com' } });
    assert.equal(messages[0].role, 'user');
    assert.match(messages[0].content.text, /project "acme"/);
    assert.match(messages[0].content.text, /Record acme\.com scrolling/);
    assert.match(messages[0].content.text, /Use only my exact words/);
    await assert.rejects(client.getPrompt({ name: 'no_such_prompt', arguments: {} }), /No prompt named/);
  });

  it('makes everything in order: setup, footage, brand, five questions, transcript, a sample to approve, then the rest', async () => {
    const { messages } = await client.getPrompt({ name: 'make_everything', arguments: { footage: '~/Movies/acme-shoot', project: 'acme' } });
    const t = messages[0].content.text;
    const inOrder = (steps) => {
      let at = -1;
      for (const step of steps) {
        const i = t.indexOf(step, at + 1);
        assert.ok(i > at, `"${step}" comes after the step before it`);
        at = i;
      }
    };
    assert.match(t, /It is in ~\/Movies\/acme-shoot\./);
    assert.match(t, /create_project "acme"/);
    assert.match(t, /Use only my exact words/);
    inOrder(['get_status', 'npm run doctor', 'import_media', 'import_brand', 'Ask me before you guess any color', 'Five questions', 'transcribe', 'cut_video', '20 to 40 seconds from my strongest answer', 'sample_cards', 'Make nothing else until I approve', 'Make everything I asked for', 'The long edit', 'fetch_engines', 'share_brand', 'vendor/collateral-builder/AGENTS.md', 'such as Claude Code', 'before I post', 'could not confirm']);
    inOrder(['one at a time, in this order',
      '1. Who is it for: customers, investors, people I want to hire, or partners?',
      '2. What should you make: the long edit, a founder video, short clips, product videos, and posts and one-pagers? Everything is the default.',
      '3. Where will it be posted: LinkedIn, Instagram, TikTok, YouTube, or the website?',
      '4. What should people remember, and do next? One sentence and the ask, for the end card.',
      '5. Is there anything to leave out?']);
    inOrder(['captions, my name and role in the lower third, and the end card']);
    inOrder(['The long edit is the whole conversation in 16:9, in the order it was recorded, with the pauses, false starts, and retakes cut', '"transition": "cut"', 'tighten', 'trim_in and trim_out', 'Nothing in the kit limits how long a cut runs']);
    assert.match(t, /The kit cuts video only in 9:16 and 16:9; 4:5 and 1:1 are for posts/);
    assert.doesNotMatch(t, /\u2014/);
    const bare = (await client.getPrompt({ name: 'make_everything', arguments: {} })).messages[0].content.text;
    assert.match(bare, /Ask me where it is/);
    assert.match(bare, /Ask me for my brand kit/);
  });

  it('serves the guides as resources', async () => {
    const { resources } = await client.listResources();
    assert.ok(resources.some((r) => r.uri === 'studio-kit://guide/AGENTS.md'));
    const { contents } = await client.readResource({ uri: 'studio-kit://guide/engines/interview/QUESTIONS.md' });
    assert.match(contents[0].text, /Who you are|who you are/);
    await assert.rejects(client.readResource({ uri: 'studio-kit://guide/../../etc/passwd' }), /No guide/);
  });

  it('reports the setup and each project with its next step', async () => {
    const r = await call('get_status');
    assert.match(textOf(r), /Setup \(npm run doctor\)/);
    assert.match(textOf(r), /example\/[\s\S]*transcript\.json: 8 sentences/);
    assert.match(textOf(r), /next: /);
  });

  it('starts a project with a blank storyboard, once', async () => {
    const r = await call('create_project', { name: 'acme' });
    assert.ok(!r.isError, textOf(r));
    assert.ok(existsSync(join(root, 'projects', 'acme', 'storyboard.md')));
    assert.ok(existsSync(join(root, 'projects', 'acme', 'cut.json')));
    const again = await call('create_project', { name: 'acme' });
    assert.equal(again.isError, true);
    assert.match(textOf(again), /already exists/);
    assert.equal((await call('create_project', { name: 'Not A Name' })).isError, true);
  });

  it('writes only inside projects/ and brands/, and only text', async () => {
    for (const [path, why] of [['../escape.json', /outside the kit/], ['AGENTS.md', /Only files inside projects/], ['projects/nope/cut.json', /no project "nope"/], ['projects/acme/footage/x.mp4', /Only .json/]]) {
      const r = await call('write_file', { path, content: '{}' });
      assert.equal(r.isError, true, path);
      assert.match(textOf(r), why, path);
    }
    const ok = await call('write_file', { path: 'projects/acme/research.md', content: '# Research\n' });
    assert.ok(!ok.isError, textOf(ok));
    assert.equal(readFileSync(join(root, 'projects', 'acme', 'research.md'), 'utf8'), '# Research\n');
  });

  it('refuses a cut that would break or put an unsourced figure or a false quote on screen, writing nothing', async () => {
    const base = JSON.parse(readFileSync(join(root, 'projects', 'example', 'cut.json'), 'utf8'));
    const tryCut = (segments) => call('write_file', { path: 'projects/example/cut-test.json', content: JSON.stringify({ ...base, segments }) });
    const stat = await tryCut([{ type: 'card', template: 'stat', data: { n: '40%', label: 'faster' } }]);
    assert.match(textOf(stat), /needs data\.source/);
    const quote = await tryCut([{ type: 'card', template: 'quote', data: { text: 'We double revenue every week.' } }]);
    assert.match(textOf(quote), /not in the transcript word for word/);
    const id = await tryCut([{ type: 'clip', src: 'footage/interview.mp4', from: 'S99' }]);
    assert.match(textOf(id), /"S99" is not a sentence/);
    const kind = await tryCut([{ type: 'slide' }]);
    assert.match(textOf(kind), /type is clip, card, or image/);
    const json = await call('write_file', { path: 'projects/example/cut-test.json', content: '{ not json' });
    assert.match(textOf(json), /not valid JSON/);
    assert.ok(!existsSync(join(root, 'projects', 'example', 'cut-test.json')));
    const good = await tryCut([{ type: 'card', template: 'quote', data: { text: 'I watched empty chairs cost our clinic real money every single week.', name: 'Sam Rivera' } }, ...base.segments]);
    assert.ok(!good.isError, textOf(good));
    assert.match(textOf(good), /Render it with cut_video/);
  });

  it('notes a card too short to read, without refusing it', () => {
    const { problems, notes } = checkCut({ segments: [{ type: 'card', template: 'title', dur: 1.5, data: { title: 'Why I built a scheduling app for dental clinics', sub: 'Sam Rivera, founder' } }] }, join(root, 'projects', 'acme', 'cut.json'));
    assert.deepEqual(problems, []);
    assert.match(notes.join(' '), /12 words need about 4\.1 s/);
  });

  it('renders a motion graphic only from a HyperFrames project', async () => {
    mkdirSync(join(root, 'projects', 'acme', 'motion', 'empty'), { recursive: true });
    const r = await call('render_motion', { project: 'acme', composition: 'projects/acme/motion/empty', file: 'chart' });
    assert.equal(r.isError, true);
    assert.match(textOf(r), /has no index\.html/);
    assert.match(textOf(await call('render_motion', { project: 'acme', composition: '../outside', file: 'chart' })), /outside the kit/);
  });

  it('checks a voiceover script', async () => {
    const bad = await call('write_file', { path: 'projects/acme/vo.json', content: JSON.stringify({ steps: [{ id: 'a b', text: '' }] }) });
    assert.equal(bad.isError, true);
    const good = await call('write_file', { path: 'projects/acme/vo.json', content: JSON.stringify({ voice: { engine: 'Kokoro-82M', voice: 'af_heart' }, steps: [{ id: 'intro', text: 'This is the waiting list.' }] }) });
    assert.ok(!good.isError, textOf(good));
  });

  it('reads guides, project files, and folders, and nothing outside the kit', async () => {
    assert.match(textOf(await call('read_file', { path: 'engines/interview/QUESTIONS.md' })), /\?/);
    assert.match(textOf(await call('read_file', { path: 'projects' })), /acme\/[\s\S]*example\//);
    assert.equal((await call('read_file', { path: '../../etc/hosts' })).isError, true);
    assert.equal((await call('read_file', { path: 'projects/acme/missing.md' })).isError, true);
  });

  it('brings a picture into a project, and refuses what the engines cannot read', async () => {
    const src = join(root, '..', `${Date.now()}-logo.png`);
    writeFileSync(src, PNG);
    try {
      const r = await call('import_media', { project: 'acme', source: src, name: 'logo.png' });
      assert.ok(!r.isError, textOf(r));
      assert.ok(existsSync(join(root, 'projects', 'acme', 'assets', 'logo.png')));
      assert.match(textOf(await call('import_media', { project: 'acme', source: src, name: 'logo.png' })), /already exists/);
      const exe = join(root, '..', `${Date.now()}-tool.exe`);
      writeFileSync(exe, 'x');
      assert.match(textOf(await call('import_media', { project: 'acme', source: exe })), /not a video, a sound file, or a picture/);
      rmSync(exe, { force: true });
    } finally {
      rmSync(src, { force: true });
    }
  });

  it('brings in a whole folder of footage, and leaves out and lists what it does not take', async () => {
    const shoot = folderOf('studio-shoot-', { 'cam-a/clip.png': PNG, 'cam-b/clip.png': PNG, 'stills/Photo 1.png': PNG, '.hidden.png': PNG, 'notes.txt': 'notes' });
    symlinkSync(join(ROOT, 'brands', 'example-co', 'assets', 'logo.svg'), join(shoot, 'link-out.png'));
    try {
      const r = await call('import_media', { project: 'acme', source: shoot, wait_seconds: 30 });
      assert.ok(!r.isError, textOf(r));
      assert.match(textOf(r), /Copied 3 of 3 file\(s\)/);
      for (const f of ['cam-a-clip.png', 'cam-b-clip.png', 'Photo-1.png']) assert.ok(existsSync(join(root, 'projects', 'acme', 'assets', f)), f);
      assert.ok(!readdirSync(join(root, 'projects', 'acme', 'assets')).some((f) => f.startsWith('.') || f.includes('link-out')));
      assert.match(textOf(r), /not videos, sound files, or pictures the engines read: notes\.txt/);
      assert.match(textOf(r), /1 hidden file/);
      assert.match(textOf(r), /lead outside the folder, not followed: link-out\.png/);
      assert.ok(r.content.filter((c) => c.type === 'image').length <= 4);
      assert.match(textOf(await call('import_media', { project: 'acme', source: shoot })), /Nothing new to copy[\s\S]*overwrite: true/);
      assert.match(textOf(await call('import_media', { project: 'acme', source: shoot, name: 'x.png' })), /name is for a single file/);
      assert.match(textOf(await call('import_media', { project: 'acme', source: root })), /holds the kit itself/);
      const docs = folderOf('studio-docs-', { 'brief.pdf': '%PDF' });
      assert.match(textOf(await call('import_media', { project: 'acme', source: docs })), /has no video, sound file, or picture[^\n]*brief\.pdf/);
      rmSync(docs, { recursive: true, force: true });
    } finally {
      rmSync(shoot, { recursive: true, force: true });
    }
  });

  it('copies at most 200 files a call, and says how many are left for the next call', async () => {
    const many = folderOf('studio-many-', Object.fromEntries(Array.from({ length: 203 }, (_, i) => [`still-${i}.png`, PNG])));
    try {
      const first = await call('import_media', { project: 'acme', source: many, wait_seconds: 60 });
      assert.match(textOf(first), /Copied 200 of 200/);
      assert.match(textOf(first), /3 more videos, sound files, or pictures the engines read, past the 200 one call copies\. Call import_media with the same folder again/);
      const rest = await call('import_media', { project: 'acme', source: many, wait_seconds: 60 });
      assert.match(textOf(rest), /Copied 3 of 3/);
      assert.equal(readdirSync(join(root, 'projects', 'acme', 'assets')).filter((f) => f.startsWith('still-')).length, 203);
    } finally {
      rmSync(many, { recursive: true, force: true });
    }
  });

  it('brings in a brand kit: logos and fonts only, into a new brand that renders at once', async () => {
    const kit = folderOf('studio-brand-', { 'Logos/Primary/logo.svg': SVG, 'Logos/Secondary/logo.svg': SVG, 'Logo White.png': PNG, 'Fonts/Acme-Bold.woff2': 'wOF2', 'Fonts/OFL.txt': 'license', 'guidelines.pdf': '%PDF', '.hidden.svg': SVG });
    symlinkSync(join(ROOT, 'brands', 'example-co', 'assets', 'logo.svg'), join(kit, 'outside.svg'));
    try {
      const r = await call('import_brand', { brand: 'acme', source: kit });
      assert.ok(!r.isError, textOf(r));
      const b = join(root, 'brands', 'acme');
      assert.equal(readFileSync(join(b, 'brand.css'), 'utf8'), readFileSync(join(root, 'brands', 'example-co', 'brand.css'), 'utf8'));
      assert.ok(existsSync(join(b, 'BRAND.md')));
      for (const f of ['assets/Logos-Primary-logo.svg', 'assets/Logos-Secondary-logo.svg', 'assets/Logo-White.png', 'assets/fonts/Acme-Bold.woff2']) assert.ok(existsSync(join(b, f)), f);
      assert.deepEqual(readdirSync(join(b, 'assets')).sort(), ['Logo-White.png', 'Logos-Primary-logo.svg', 'Logos-Secondary-logo.svg', 'fonts']);
      assert.deepEqual(readdirSync(join(b, 'assets', 'fonts')), ['Acme-Bold.woff2']);
      assert.match(textOf(r), /not logos or fonts: Fonts\/OFL\.txt, guidelines\.pdf/);
      assert.match(textOf(r), /lead outside the folder, not followed: outside\.svg/);
      assert.match(textOf(r), /ask the founder before you guess one/);
      assert.match(textOf(await call('import_brand', { brand: 'acme', source: kit })), /Already there, not replaced/);
      assert.match(textOf(await call('import_brand', { brand: 'example-co', source: kit })), /fictional example/);
      assert.match(textOf(await call('import_brand', { brand: 'acme', source: join(kit, 'guidelines.pdf') })), /not a logo/);
      assert.match(textOf(await call('import_brand', { brand: 'acme', source: root })), /holds the kit itself/);
      assert.match(textOf(await call('import_brand', { brand: 'acme', source: join(kit, 'missing') })), /There is no file or folder/);
      const site = await call('import_brand', { brand: 'site-only' });
      assert.ok(!site.isError, textOf(site));
      assert.ok(existsSync(join(root, 'brands', 'site-only', 'brand.css')));
      assert.match(textOf(site), /screenshot of the founder's website/);
    } finally {
      rmSync(kit, { recursive: true, force: true });
    }
  });

  it('draws card samples only for a brand with a brand.css', async () => {
    assert.match(textOf(await call('sample_cards', { brand: 'nobrand' })), /There is no brand "nobrand"[^\n]*example-co/);
    mkdirSync(join(root, 'brands', 'half'), { recursive: true });
    assert.match(textOf(await call('sample_cards', { brand: 'half' })), /has no brand\.css yet/);
    assert.match(textOf(await call('sample_cards', { brand: '../example-co' })), /not in the right form/);
    const { tools } = await client.listTools();
    assert.deepEqual(tools.find((t) => t.name === 'sample_cards').inputSchema.required, ['brand']);
  });

  it('lists soundbites and card templates', async () => {
    assert.match(textOf(await call('list_soundbites', { project: 'example', find: 'chairs' })), /S5/);
    assert.match(textOf(await call('list_card_templates')), /stat\s+eyebrow/);
  });

  it('checks arguments before a tool runs', async () => {
    const r = await call('screenshot', { project: 'acme', url: 'ftp://example.com', file: 'site' });
    assert.match(textOf(r), /http or https/);
    assert.match(textOf(await call('cut_video', { project: 'acme', format: '4x3' })), /format must be one of/);
    assert.match(textOf(await call('get_status', { colour: 'red' })), /not an argument/);
    assert.match(textOf(await call('job_status', { job_id: 'job-999' })), /There is no job-999/);
  });
});

describe('the motion engine', () => {
  it('writes a HyperFrames project from a card, with the brand and its pictures copied in', () => {
    const dir = mkdtempSync(join(tmpdir(), 'motion-test-'));
    try {
      const photo = join(dir, 'step photo.png');
      writeFileSync(photo, PNG);
      writeProject({ template: 'step', format: '9x16', brand: join(ROOT, 'brands', 'example-co'), dur: 3.5, data: { num: 1, title: 'Send the opening', photo, callouts: [{ x: 50, y: 40, label: 'One tap' }] } }, join(dir, 'p'));
      const html = readFileSync(join(dir, 'p', 'index.html'), 'utf8');
      assert.match(html, /data-composition-id="root"[^>]*data-duration="3.5"/);
      assert.match(html, /<body class="motion /);
      assert.match(html, /href="brand\/brand\.css"/);
      assert.doesNotMatch(html, /file:\/\//);
      assert.ok(existsSync(join(dir, 'p', 'brand', 'brand.css')));
      assert.match(html, /src="media\/[0-9a-f]{8}-step-photo\.png"/);
      assert.throws(() => writeProject({ template: 'caption', format: '9x16', brand: join(ROOT, 'brands', 'example-co'), dur: 2, data: {} }, join(dir, 'q')), /no motion for "caption"/);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe('jobs', () => {
  const jobs = createJobs({ cwd: tmpdir(), env: process.env });
  it('waits for a job, and hands it back still running when the wait runs out', async () => {
    const job = jobs.start({ label: 'sleep', cmd: process.execPath, args: ['-e', 'console.log("start"); setTimeout(() => console.log("end"), 600)'], finish: async () => ({ content: [{ type: 'text', text: 'finished' }] }) });
    await jobs.wait(job, 0.1);
    assert.equal(job.status, 'running');
    await jobs.wait(job, 10);
    assert.equal(job.status, 'done');
    assert.match(job.log, /start[\s\S]*end/);
    assert.equal(job.result.content[0].text, 'finished');
  });
  it('reports a failed command with its output', async () => {
    const job = jobs.start({ label: 'fail', cmd: process.execPath, args: ['-e', 'console.error("broken"); process.exit(3)'] });
    await jobs.wait(job, 10);
    assert.equal(job.status, 'failed');
    assert.equal(job.code, 3);
    assert.match(job.log, /broken/);
  });
  it('does not start the same job twice, and stops one on request', async () => {
    const a = jobs.start({ label: 'long', key: 'k', cmd: process.execPath, args: ['-e', 'setTimeout(() => {}, 30000)'] });
    const b = jobs.start({ label: 'long', key: 'k', cmd: process.execPath, args: ['-e', 'setTimeout(() => {}, 30000)'] });
    assert.equal(a, b);
    assert.ok(jobs.cancel(a));
    await jobs.wait(a, 10);
    assert.equal(a.status, 'cancelled');
  });
});

describe('the card renderer', { skip: process.platform === 'win32' }, () => {
  /* a stand-in Chrome that crashes on its first `crashes` launches, then writes the picture it was asked for */
  const withChrome = async (crashes, run) => {
    const dir = mkdtempSync(join(tmpdir(), 'chrome-')), count = join(dir, 'count'), chrome = join(dir, 'chrome');
    writeFileSync(chrome, `#!/bin/sh
echo x >> "${count}"
[ $(wc -l < "${count}") -le ${crashes} ] && kill -ABRT $$
for a in "$@"; do case "$a" in --screenshot=*) echo png > "\${a#--screenshot=}";; esac; done
`);
    chmodSync(chrome, 0o755);
    const old = process.env.CHROME_PATH;
    process.env.CHROME_PATH = chrome;
    const job = { template: 'title', data: { title: 'Hello' }, format: '9x16', brand: join(ROOT, 'brands', 'example-co'), out: join(dir, 'card.png') };
    try { await run(job, () => readFileSync(count, 'utf8').trim().split('\n').length); } finally {
      if (old === undefined) delete process.env.CHROME_PATH; else process.env.CHROME_PATH = old;
      rmSync(dir, { recursive: true, force: true });
    }
  };
  it('draws the card again when Chrome crashes', () => withChrome(2, async (job, launches) => {
    await renderCards([job]);
    assert.ok(existsSync(job.out));
    assert.equal(launches(), 3);
  }));
  it('does not pass off an older card as the new one', () => withChrome(1, async (job, launches) => {
    writeFileSync(job.out, 'old');
    await renderCards([job]);
    assert.equal(readFileSync(job.out, 'utf8'), 'png\n');
    assert.equal(launches(), 2);
  }));
  it('says so when Chrome cannot start', () => withChrome(0, async (job) => {
    chmodSync(process.env.CHROME_PATH, 0o644);
    await assert.rejects(renderCards([job]), /could not start Chrome/);
  }));
  it('gives up after three crashes, and says why', () => withChrome(99, async (job, launches) => {
    await assert.rejects(renderCards([job]), /Chrome did not write .*card\.png \(SIGABRT\)/);
    assert.equal(launches(), 3);
  }));
});

describe('the voice check', { skip: process.platform === 'win32' }, () => {
  /* voice.mjs with stand-ins for the voice, ffmpeg, ffprobe, and whisper, so the check hears exactly `heard` */
  const check = (say, heard) => {
    const dir = mkdtempSync(join(tmpdir(), 'voice-check-'));
    const tool = (name, body) => { writeFileSync(join(dir, name), `#!/bin/sh\n${body}\n`); chmodSync(join(dir, name), 0o755); };
    tool('say', 'exit 0'); tool('ffmpeg', 'exit 0'); tool('ffprobe', 'echo 1.0'); tool('whisper-cli', `echo "${heard}"`);
    writeFileSync(join(dir, 'model.bin'), '');
    writeFileSync(join(dir, 'vo.json'), JSON.stringify({ voice: { engine: 'Kokoro-82M', voice: 'af_heart', speed: 1 }, steps: [{ id: 'a', text: say }] }));
    try {
      return spawnSync(process.execPath, [join(ROOT, 'engines', 'voice', 'voice.mjs'), join(dir, 'vo.json'), '--engine', 'say'],
        { encoding: 'utf8', env: { ...process.env, PATH: `${dir}:${process.env.PATH}`, WHISPER_MODEL: join(dir, 'model.bin') } });
    } finally { rmSync(dir, { recursive: true, force: true }); }
  };
  it('takes "Company" for "Co.", and leaves "co-founder" alone', () => {
    assert.equal(check("I'm the founder of Example Co.", "I'm the founder of Example Company.").status, 0);
    assert.equal(check("I'm a co-founder.", "I'm a cofounder.").status, 0);
    assert.equal(check("I'm a co-founder.", "I'm a co founder.").status, 0);
  });
  it('still stops on a changed word', () => {
    const r = check('We text the waiting list.', 'We test the whole building.');
    assert.equal(r.status, 1);
    assert.match(r.stderr, /1 take\(s\) differ/);
  });
});

describe('the server over stdio', () => {
  it('starts from the command line and lists its tools, with nothing else on stdout', async () => {
    const client = new Client({ name: 'test', version: '0' });
    await client.connect(new StdioClientTransport({ command: process.execPath, args: [join(ROOT, 'mcp', 'server.mjs')], stderr: 'ignore' }));
    try {
      const { tools } = await client.listTools();
      assert.ok(tools.length >= 15);
    } finally {
      await client.close();
    }
  });
});
