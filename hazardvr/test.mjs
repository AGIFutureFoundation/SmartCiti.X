/**
 * The dangerous-jobs VR training pack (hazardvr/), checked: the registry is what the build writes; every
 * scenario names a robot the robotmodels pack ships (hash-pinned), joints that robot really has with targets
 * inside their range, halls that exist, hazards a learner can find, and a supervise run a learner can play
 * fairly (events that never overlap, gauges whose reading agrees with the right answer, cues the page draws).
 * The page loads nothing from the network. Then each rule is shown to fail on a mutated copy.
 *
 *   node hazardvr/test.mjs             # static checks, no dependency beyond node stdlib
 *   node hazardvr/test.mjs --browser   # also plays every scenario end to end in headless Chromium (playwright)
 */
import { readFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(ROOT, p));
let oks = 0, fails = 0;
const check = (name, cond, why = '') => { if (cond) { oks++; console.log('  ok ' + name); } else { fails++; console.log('  FAIL ' + name + (why ? '\n     ' + why : '')); } };

const reg = JSON.parse(read('hazardvr/registry/hazardvr.json'));
const models = JSON.parse(read('robotmodels/registry/robotmodels.json')).robots;
const halls = new Set(JSON.parse(read('unions/registry/unions.json')).unions.map((u) => u.slug));
const page = read('hazardvr/play.html').toString('utf8');
const RESP = Number((page.match(/RESP = ([\d.]+)/) || [])[1]);
const CUES = { intruder: null, gauge: null, wind: null, edge: null, car: 'highway', gas: 'tank', crack: 'trench' };

// the rules one scenario is held to; returns the first broken rule's name or ''
function rules(s) {
  const m = models[s.robot]; if (!m) return 'robot';
  if (m.glb !== s.glb || m.glb_sha256 !== s.glb_sha256) return 'glb pin';
  if (!reg.envs.includes(s.env) || !page.includes('ENV.' + s.env + ' = ')) return 'env';
  for (const h of s.halls) if (!halls.has(h)) return 'hall';
  if (s.hazards.length < 3 || new Set(s.hazards.map((h) => h.id)).size !== s.hazards.length) return 'hazards';
  for (const h of s.hazards) if (!h.fact || !h.label || h.at.length !== 3 || !h.at.every(Number.isFinite)) return 'hazard record';
  const kinds = new Set(s.events.map((e) => e.kind)); if (!kinds.has('stop') || !kinds.has('ok') || kinds.size !== 2) return 'event kinds';
  for (let i = 0; i < s.events.length; i++) {
    const e = s.events[i];
    if (!(e.cue in CUES) || (CUES[e.cue] && CUES[e.cue] !== s.env)) return 'cue';
    if (i && e.t - s.events[i - 1].t <= RESP) return 'event overlap';
    if (e.gauge) { const [v, lim, low] = e.gauge; const bad = low ? v < lim : v > lim; if (bad !== (e.kind === 'stop')) return 'gauge verdict'; }
    else if (e.kind === 'ok' || !['intruder', 'car', 'crack'].includes(e.cue)) return 'cue without a reading';
  }
  if (s.events.at(-1).t + RESP >= s.duration) return 'duration';
  const J = Object.fromEntries(m.joints.map((j) => [j.name, j]));
  if (!s.teleop.targets.length) return 'teleop';
  for (const t of s.teleop.targets) {
    const j = J[t.joint]; if (!j || j.type !== t.type) return 'teleop joint';
    const [lo, hi] = j.range || [-3.142, 3.142];
    if (t.target < lo || t.target > hi || t.target !== m.task_pose[t.joint]) return 'teleop target';
    if (!(t.tol > 0 && t.tol < 0.1)) return 'teleop tolerance';
    if (Math.abs(t.target - t.start) <= t.tol) return 'teleop already solved at rest';
    if (t.start !== Math.min(hi, Math.max(lo, 0))) return 'teleop start';
  }
  if (!(s.rate > 0) || !/BLS CFOI 2024/.test(s.rate_source)) return 'rate';
  return '';
}

console.log('hazardvr: registry');
let built = true;
try { execFileSync('python3', [join(ROOT, 'hazardvr/build.py'), '--check'], { stdio: 'pipe' }); } catch { built = false; }
check('the registry on disk is what hazardvr/build.py writes', built);
const S = reg.scenarios;
check('eight scenarios, ranked 1 to 8 in order, one per site kind', S.length === 8 && S.every((s, i) => s.rank === i + 1) && new Set(S.map((s) => s.env)).size === 8);
check('the counts block is recomputed from the scenarios', reg.counts.scenarios === S.length && reg.counts.hazards === S.reduce((a, s) => a + s.hazards.length, 0)
  && reg.counts.events === S.reduce((a, s) => a + s.events.length, 0) && reg.counts.halls === new Set(S.flatMap((s) => s.halls)).size && reg.counts.robots === new Set(S.map((s) => s.robot)).size);
check('the phases are learn, supervise, teleoperate, in that order', JSON.stringify(reg.phases) === '["learn","supervise","teleoperate"]');
check('the honesty line says the scenes are AUTHORED and that finishing certifies nobody', /^AUTHORED/.test(reg.honesty) && /certifies, licenses or qualifies nobody/.test(reg.honesty));
for (const s of S) check(`${s.id}: every rule holds (${s.robot_name}, ${s.hazards.length} hazards, ${s.events.length} events, ${s.teleop.targets.length} joints)`, rules(s) === '', rules(s));
let hashes = true;
for (const s of S) if (!existsSync(join(ROOT, s.glb)) || createHash('sha256').update(read(s.glb)).digest('hex') !== s.glb_sha256) hashes = false;
check('every robot model the scenarios load is on disk with the hash the registry pins', hashes);
const names = new Set(S.map((s) => s.robot)); check('eight different company robots, all from the robotmodels pack', names.size === 8 && [...names].every((n) => n in models));

console.log('hazardvr: page');
check('the page reads its scenarios from the registry, not from a typed copy', page.includes("fetch(ROOT + 'hazardvr/registry/hazardvr.json')") && !S.some((s) => page.includes(s.hazards[0].fact)));
check('the page loads nothing from the network: no http(s) URL anywhere in it', !/https?:\/\//.test(page));
const imp = [...page.matchAll(/"(\.\.\/web\/vendor\/[^"]+)"/g)].map((m) => m[1]);
check('the import map points at the vendored three.js the rest of the bundle ships', imp.length === 2 && existsSync(join(ROOT, 'hazardvr', imp[0])) && existsSync(join(ROOT, 'hazardvr', imp[1], 'gltf/GLTFLoader.js')));
const fonts = [...page.matchAll(/url\((\.\.\/web\/vendor\/fonts\/[^)]+)\)/g)].map((m) => m[1]);
check('every font face it names is a self-hosted file', fonts.length >= 2 && fonts.every((f) => existsSync(join(ROOT, 'hazardvr', f))));
check('it offers a WebXR immersive-vr session and controller input (select, squeeze, thumbsticks)', /requestSession\('immersive-vr'/.test(page) && page.includes("'selectstart'") && page.includes("'squeezestart'") && page.includes('gamepad'));
check('the reaction window is a number the suite reads from the page', RESP > 2 && RESP < 8);
check('every phase has its own panel and button on the page', reg.phases.every((p) => page.includes(`data-act="ph:${p}"`)));
check('an exported episode is labelled a human demonstration in a schematic scene, not a qualification', page.includes("actor: 'HUMAN'") && /not a qualification/.test(page));
check('the episode export is a Copy button: the page starts no download', page.includes("case 'copy'") && !/\bdownload\b/.test(page.replace(/<!--[\s\S]*?-->/g, '')));
const asm = read('.github/assemble_site.sh').toString();
check('the Pages assembly ships the page, its registry and the robot models it loads', asm.includes('cp hazardvr/play.html') && asm.includes('cp hazardvr/registry/hazardvr.json') && asm.includes('cp -r robotmodels/glb'));

console.log('hazardvr: mutants (each must break exactly the rule it targets)');
const clone = (s) => JSON.parse(JSON.stringify(s));
const M = [
  ['robot', (s) => { s.robot = 'x9_ghost'; }],
  ['glb pin', (s) => { s.glb_sha256 = '0'.repeat(64); }],
  ['env', (s) => { s.env = 'moon'; }],
  ['hall', (s) => { s.halls.push('not-a-hall'); }],
  ['hazards', (s) => { s.hazards = s.hazards.slice(0, 2); }],
  ['event kinds', (s) => { s.events = s.events.filter((e) => e.kind === 'stop'); }],
  ['cue', (s) => { s.events[0].cue = 'meteor'; }],
  ['event overlap', (s) => { s.events[1].t = s.events[0].t + 1; }],
  ['gauge verdict', (s) => { const e = s.events.find((e) => e.gauge && e.kind === 'ok'); e.kind = 'stop'; }],
  ['duration', (s) => { s.duration = s.events.at(-1).t + 1; }],
  ['teleop joint', (s) => { s.teleop.targets[0].joint = 'no_such_joint'; }],
  ['teleop target', (s) => { s.teleop.targets[0].target = 99; }],
  ['teleop tolerance', (s) => { s.teleop.targets[0].tol = 0; }],
  ['teleop start', (s) => { s.teleop.targets[0].start = 0.5; }],
  ['teleop already solved at rest', (s) => { const t = s.teleop.targets[0]; t.start = t.target; }],
  ['rate', (s) => { s.rate_source = 'a blog'; }],
];
for (const [rule, mut] of M) { const s = clone(S[0]); mut(s); const got = rules(s); check(`mutant breaks "${rule}"`, got === rule, 'got "' + got + '"'); }

if (process.argv.includes('--browser')) {
  console.log('hazardvr: browser (every scenario played end to end)');
  const { createRequire } = await import('node:module');
  const { chromium } = createRequire(import.meta.url)('playwright');
  const http = await import('node:http');
  const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.woff2': 'font/woff2' };
  const srv = http.createServer((q, r) => { const f = join(ROOT, decodeURIComponent(q.url.split('?')[0])); if (!existsSync(f) || !f.startsWith(ROOT)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': TYPES[f.slice(f.lastIndexOf('.'))] || 'application/octet-stream' }); r.end(readFileSync(f)); }).listen(0);
  const port = srv.address().port;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1100, height: 700 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(`http://localhost:${port}/hazardvr/play.html`);
  await p.waitForFunction(() => window.__hazardvr?.ready, null, { timeout: 30000 });
  check('the board lists every scenario as a card', (await p.locator('.card').count()) === S.length);
  for (const s of S) {
    await p.evaluate((id) => window.__hazardvr.start(id), s.id);
    await p.waitForFunction(() => window.__hazardvr.state.robot, null, { timeout: 30000 });
    await p.evaluate((ids) => ids.forEach((id) => window.__hazardvr.found(id)), s.hazards.map((h) => h.id));
    await p.evaluate(() => window.__hazardvr.incidentNow()); await p.waitForTimeout(300);
    await p.evaluate(() => window.__hazardvr.phase('supervise'));
    for (let i = 0; i < 300; i++) {
      const st = await p.evaluate(() => window.__hazardvr.state.sup); if (st.done) break;
      if (st.active === 'stop') await p.evaluate(() => window.__hazardvr.stopPress());
      await p.evaluate(() => window.__hazardvr.ff(0.5)); await p.waitForTimeout(30);
    }
    const sup = await p.evaluate(() => window.__hazardvr.state.sup);
    await p.evaluate(() => window.__hazardvr.phase('teleoperate')); await p.waitForTimeout(150);
    await p.evaluate(() => window.__hazardvr.solve()); await p.waitForTimeout(600);
    const st = await p.evaluate(() => window.__hazardvr.state);
    check(`${s.id}: hazards found, every stop caught with none unneeded, robot driven onto the task pose`,
      st.found.length === s.hazards.length && sup.done && sup.caught === s.events.filter((e) => e.kind === 'stop').length && sup.falses === 0 && sup.missed === 0 && st.tel.done,
      JSON.stringify({ found: st.found.length, sup, tel: st.tel }));
  }
  check('no script error on the page across all scenarios', errs.length === 0, errs.join(' | '));
  await b.close(); srv.close();
}

console.log(`hazardvr/test: ${oks} ok${fails ? ', ' + fails + ' FAILED' : ''}`);
process.exit(fails ? 1 : 0);
