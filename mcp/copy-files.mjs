/* copy-files.mjs: copies the files import_media found in a folder. It runs as a job (mcp/jobs.mjs), so a folder of
   long recordings can take minutes without stalling the assistant. Each file is copied under a hidden name beside
   where it goes, then renamed, so a copy stopped part way never looks finished. Where the disk supports it (APFS on a
   Mac), the copy is a clone, which takes no extra space.
     node mcp/copy-files.mjs <plan.json>
   The plan, deleted once read: { "overwrite": false, "files": [[from, to, label], ...] }. Prints "+ <n> <label>" for
   each file copied, "= <n> <label>" for one already there, and "! <n> <label>: <why>" for one that failed. */
import { constants, existsSync, mkdirSync, readFileSync, renameSync, rmSync } from 'node:fs';
import { copyFile } from 'node:fs/promises';
import { basename, dirname, join } from 'node:path';

const file = process.argv[2];
const plan = JSON.parse(readFileSync(file, 'utf8'));
rmSync(file, { force: true });

let part = null;
process.on('SIGTERM', () => { if (part) rmSync(part, { force: true }); process.exit(143); });

let n = 0;
for (const [i, [from, to, label]] of plan.files.entries()) {
  if (existsSync(to) && !plan.overwrite) { console.log(`= ${i} ${label}`); continue; }
  part = join(dirname(to), `.${basename(to)}.part`);
  try {
    mkdirSync(dirname(to), { recursive: true });
    await copyFile(from, part, constants.COPYFILE_FICLONE);
    renameSync(part, to);
    n++;
    console.log(`+ ${i} ${label}`);
  } catch (e) {
    rmSync(part, { force: true });
    console.log(`! ${i} ${label}: ${e.message}`);
  }
  part = null;
}
console.log(`✓ ${n} of ${plan.files.length} copied`);
