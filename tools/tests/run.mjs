// All play tests, three browsers at a time.   node tools/tests/run.mjs [player camera ...]
import { spawn } from 'node:child_process'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const DIR = path.dirname(fileURLToPath(import.meta.url)), ALL = ['bots', 'camera', 'combat', 'boss', 'flow', 'input', 'player'], verbose = process.argv.includes('-v');
const list = process.argv.slice(2).filter(a => a !== '-v'), queue = (list.length ? list : ALL).slice(), t0 = Date.now(); let failed = 0;
const one = name => new Promise(done => {
  const p = spawn(process.execPath, [path.join(DIR, `${name}.mjs`)], { stdio: ['ignore', 'pipe', 'pipe'] }); let out = '';
  p.stdout.on('data', d => { out += d; }); p.stderr.on('data', d => { out += d; });
  p.on('close', code => { if (code) failed++; const lines = out.trimEnd().split('\n'); const crashed = !/^(PASS|FAIL) /.test(lines.at(-1) ?? '');
    console.log(verbose || crashed ? `== ${name}${crashed ? ' BROKE OFF' : ''}\n${lines.slice(verbose ? 0 : -25).join('\n')}` : [...lines.filter(l => /^\s*FAIL|^\[error/.test(l) && l !== lines.at(-1)), lines.at(-1)].join('\n')); done(); });
});
await Promise.all(Array.from({ length: 3 }, async () => { while (queue.length) await one(queue.shift()); }));
console.log(`${failed ? `${failed} suites failed` : 'all suites passed'}, ${((Date.now() - t0) / 1000).toFixed(0)} s`); process.exit(failed ? 1 : 0);
