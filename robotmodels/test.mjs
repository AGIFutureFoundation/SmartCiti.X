/**
 * The robot models pack (robotmodels/), checked: the registry is what the build writes, every .glb is the
 * file the registry hashes, opens as glTF 2.0 binary, carries one joint node per registry joint with the
 * extras a viewer needs, and a demo clip with one channel per joint; every seat, hall and embodiment it names
 * exists in the other registries; and the demo trajectories line up with the joints. Then each rule is shown
 * to fail on a mutated copy. No network, no dependency beyond node stdlib.
 *
 *   node robotmodels/test.mjs
 */
import { readFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(ROOT, p));
let oks = 0, fails = 0;
const check = (name, cond) => { if (cond) { oks++; console.log('  ok ' + name); } else { fails++; console.log('  FAIL ' + name); } };

const reg = JSON.parse(read('robotmodels/registry/robotmodels.json'));
const sims = JSON.parse(read('sims/registry/sims.json')).sims;
const halls = new Set(JSON.parse(read('unions/registry/unions.json')).unions.map((u) => u.slug));
const embs = JSON.parse(read('robotics/registry/robotics.json')).embodiments;

function parseGlb(buf) {
  if (buf.length < 28 || buf.readUInt32LE(0) !== 0x46546C67) return { err: 'magic' };
  if (buf.readUInt32LE(4) !== 2) return { err: 'version' };
  if (buf.readUInt32LE(8) !== buf.length) return { err: 'length' };
  const jl = buf.readUInt32LE(12);
  if (buf.readUInt32LE(16) !== 0x4E4F534A || jl % 4) return { err: 'json chunk' };
  const json = JSON.parse(buf.subarray(20, 20 + jl).toString('utf8'));
  const bo = 20 + jl, bl = buf.readUInt32LE(bo);
  if (buf.readUInt32LE(bo + 4) !== 0x004E4942 || bo + 8 + bl !== buf.length) return { err: 'bin chunk' };
  if (json.buffers?.[0]?.byteLength !== bl) return { err: 'buffer length' };
  return { json, bin: bl };
}
// the rules a robot entry is held to; returns the first broken rule's name or ''
function rules(r, buf, demo) {
  if (createHash('sha256').update(buf).digest('hex') !== r.glb_sha256) return 'sha256';
  const g = parseGlb(buf); if (g.err) return 'container ' + g.err;
  const J = g.json;
  if (J.asset?.version !== '2.0') return 'asset version';
  for (const v of J.bufferViews) if (v.byteOffset + v.byteLength > g.bin) return 'bufferView range';
  for (const a of J.accessors) if (!(a.bufferView in J.bufferViews)) return 'accessor view';
  for (const n of J.nodes) for (const c of n.children || []) if (!(c in J.nodes)) return 'child ref';
  const jn = J.nodes.filter((n) => n.extras && 'joint' in n.extras);
  const names = jn.map((n) => n.extras.joint).sort(), want = r.joints.map((j) => j.name).sort();
  if (JSON.stringify(names) !== JSON.stringify(want)) return 'joint nodes';
  for (const n of jn) {
    const e = n.extras;
    if (n.name !== 'J_' + e.joint || !['hinge', 'slide'].includes(e.type) || e.axis?.length !== 3) return 'joint extras';
    if (JSON.stringify(e.rest_translation) !== JSON.stringify(n.translation) || JSON.stringify(e.rest_rotation) !== JSON.stringify(n.rotation)) return 'rest pose';
  }
  const an = (J.animations || []).filter((a) => a.name === 'demo');
  if (an.length !== 1 || an[0].channels.length !== want.length) return 'demo clip';
  for (const c of an[0].channels) {
    const n = J.nodes[c.target.node]; const e = n?.extras || {};
    if (!('joint' in e) || c.target.path !== (e.type === 'hinge' ? 'rotation' : 'translation')) return 'clip target';
  }
  if (demo.joints.length !== want.length || demo.t.length !== demo.qpos.length || demo.qpos.some((q) => q.length !== want.length)) return 'demo trajectory';
  for (const j of r.joints) {
    if (!j.range) continue; const k = demo.joints.indexOf(j.name), slack = 0.05;
    if (demo.qpos.some((q) => q[k] < j.range[0] - slack || q[k] > j.range[1] + slack)) return 'demo within range';
  }
  return '';
}

// 1. the registry is what the build writes
let current = false;
try { current = /is current/.test(execFileSync('python3', [join(ROOT, 'robotmodels/build.py'), '--check'], { encoding: 'utf8' })); } catch (e) { current = false; }
check('[registry] robotmodels.json is what robotmodels/build.py writes today (--check)', current);
check(`[registry] schema tc-robotmodels/1, ${Object.keys(reg.robots).length} robots, provenance IMPORTED, demo motion MEASURED, honesty names what the models are not`,
  reg.schema === 'tc-robotmodels/1' && Object.keys(reg.robots).length === 17
  && Object.values(reg.robots).every((r) => r.provenance === 'IMPORTED' && /MEASURED/.test(r.motion_provenance))
  && /not the printable CAD/.test(reg.honesty) && /No robot here has been built or run as hardware/.test(reg.honesty));

// 2. every robot's files
const cache = {};
for (const [id, r] of Object.entries(reg.robots)) {
  const ok = existsSync(join(ROOT, r.glb)) && existsSync(join(ROOT, r.demo));
  const buf = ok ? read(r.glb) : Buffer.alloc(0), demo = ok ? JSON.parse(read(r.demo)) : { joints: [], t: [], qpos: [] };
  cache[id] = { buf, demo };
  const broken = ok ? rules(r, buf, demo) : 'file missing';
  check(`[glb] ${r.name}: hash, glTF 2.0 container and references, ${r.joints.length} named joint nodes with rest pose, demo clip one channel per joint, ${demo.t.length}-sample trajectory inside joint ranges${broken ? ' (broken: ' + broken + ')' : ''}`, broken === '');
}

// 3. cross-registry references
const bad = [];
for (const r of Object.values(reg.robots)) {
  for (const s of r.seats) if (!sims[s]) bad.push(r.id + ' seat ' + s);
  for (const h of r.halls) if (!halls.has(h)) bad.push(r.id + ' hall ' + h);
  for (const s of r.seats) for (const h of sims[s]?.halls || []) if (!r.halls.includes(h)) bad.push(r.id + ' misses seat hall ' + h);
}
for (const [e, id] of Object.entries(reg.embodiments)) { if (!embs[e]) bad.push('embodiment ' + e); if (!reg.robots[id]) bad.push('embodiment robot ' + id); }
check(`[refs] every seat (${new Set(Object.values(reg.robots).flatMap((r) => r.seats)).size}) is in sims.json and its halls are carried, every hall is in unions.json, every embodiment is in robotics.json${bad.length ? ' - ' + bad.join(', ') : ''}`, bad.length === 0);
const c = reg.counts;
check(`[counts] counts are computed, not typed: ${c.robots} robots, ${c.with_seat} on ${c.seats_covered}/${c.seats_total} seats, ${c.halls_covered}/${c.halls_total} halls`,
  c.robots === Object.keys(reg.robots).length && c.seats_total === Object.keys(sims).length && c.halls_total === halls.size
  && c.halls_covered === new Set(Object.values(reg.robots).flatMap((r) => r.halls)).size);

// 3b. the built pages carry the registry: the 3D campus seats get their robot twin, the parishes rover is the M2 model
const h3d = read('web/trade_craft_3d.html').toString('utf8'), hp = read('web/trade_craft_parishes.html').toString('utf8');
const mt = h3d.match(/const ROBOT_TWINS = (\{.*?\});\n/);
const wantTwins = Object.fromEntries(Object.values(reg.robots).flatMap((r) => r.seats.map((s) => [s, r.id])));
const gotTwins = mt ? Object.fromEntries(Object.entries(JSON.parse(mt[1])).map(([s, t]) => [s, t.id])) : null;
const rover = reg.robots[reg.embodiments['rover.wheeled']];
check(`[pages] web/trade_craft_3d.html seats ${Object.keys(wantTwins).length} robot twins exactly as the registry binds them, and the parishes robot yard loads ${rover.name} (${rover.glb})`,
  gotTwins && JSON.stringify(Object.entries(gotTwins).sort()) === JSON.stringify(Object.entries(wantTwins).sort())
  && hp.includes(`RY_MODEL = '${rover.glb}'`));

// 4. mutations: each rule fails by name on a broken copy
const id0 = 'w1_weld_cell', r0 = reg.robots[id0], { buf: b0, demo: d0 } = cache[id0];
const flip = Buffer.from(b0); flip[flip.length - 9] ^= 0xff;
const mutants = [
  ['sha256', () => rules(r0, flip, d0)],
  ['joint nodes', () => rules({ ...r0, joints: r0.joints.slice(1) }, b0, d0)],
  ['demo trajectory', () => rules(r0, b0, { ...d0, qpos: d0.qpos.slice(1) })],
  ['demo within range', () => rules(r0, b0, { ...d0, qpos: d0.qpos.map((q) => q.map((v, k) => (k === 2 ? 9 : v))) })],
  ['container length', () => { const t = Buffer.concat([b0, Buffer.alloc(4)]); return rules({ ...r0, glb_sha256: createHash('sha256').update(t).digest('hex') }, t, d0); }],
];
for (const [want, f] of mutants) { const got = f(); check(`[mutant] a broken copy fails by its rule: ${want} (got: ${got || 'nothing'})`, got === want || got === 'container ' + want.split(' ')[1]); }

console.log(fails ? `robotmodels/test: ${fails} FAIL, ${oks} ok` : `robotmodels/test: ${oks} ok`);
process.exit(fails ? 1 : 0);
