#!/usr/bin/env python3
"""The 3D environment: every hall's floor plan, standing up.

Renders web/trade_craft_3d.html — a Three.js scene generated from the same
registries as every other surface:

  - the hall's rooms extruded from the interiors geometry (12 grid units
    wide, 3 m per unit) as a dollhouse: floor slab, low partitions, a
    district-hued fascia carrying the hall name;
  - the recovered training stations standing as beacons inside the rooms
    their strands own — click one for its lesson, checklist and gradable
    scenario check;
  - the recovered yard prop layout dressed along the apron in front of the
    building (schematic primitives; the geometry is a functional programme,
    not a building survey, and the page says so);
  - hall selector across all 111 halls grouped by district, deep-linkable
    (?hall=slug&lang=xx), UI in every shipped locale.

Three.js is pinned at 0.160.0 — the same major the recovered yard app used —
vendored into web/vendor/ and loaded as ES modules via import map, so the
page works offline and on any static host with no CDN dependency. Serve the
tree over HTTP (python3 -m http.server) — browsers refuse module imports
from file:// URLs. The page holds no data of its own.
"""
import ast
import json
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _pack_root():
    for cand in (HERE, *HERE.parents):
        if (cand / 'pack').is_dir() and (cand / 'unions').is_dir():
            return cand
    raise RuntimeError('cannot locate the packs from ' + str(HERE))


ROOT = _pack_root()
sys.path.insert(0, str(ROOT / 'web'))
from interiors import build as build_interiors, FIXTURES as ROOM_FIXTURES  # noqa: E402
from staleness import emit  # noqa: E402
from seo import apply_seo  # noqa: E402  head tags only
from mapdata import strand_modules, PIPELINE_JS, HUES, make_codes  # noqa: E402
from groundtruth import GROUND_TRUTH_JS  # noqa: E402
from sitenav import nav_html, labels as nav_labels, NAV_CSS  # noqa: E402
# THEME_CONTRACT v1: a full-screen canvas page takes the theme's panel,
# button, badge and focus styling only - never the hero band
from pagehero import theme  # noqa: E402
# the site-wide Style switcher (5 styles, data-style on <html>): the stored
# choice is applied in the head before first paint, and remembered from the
# nav's radios; both are the nav's own scripts, carried verbatim
from sitenav import STYLE_JS  # noqa: E402
from design_kit import STYLE_HEAD_JS  # noqa: E402
THEME_CSS, _theme_js = theme('canvas')
assert _theme_js == '', 'the canvas theme is CSS only; a script from it would be new behaviour here'

# The shared site header (web/sitenav.py). It is fixed over the top of the
# viewport and folds to one row until hovered or focused, so the canvas keeps
# the whole window - pointer maths, the HUD corners and XR are unchanged.
NAV = nav_html('web/trade_craft_3d.html', nav_labels('en'))

manifest = json.load(open(ROOT / 'pack/manifest.json'))
L = manifest['ledger']
halls_json = json.load(open(ROOT / 'pack/registry/halls.json'))['halls']
districts_reg = json.load(open(ROOT / 'unions/registry/districts.json'))['districts']
campuses_reg = json.load(open(ROOT / 'unions/registry/campuses.json'))['campuses']
finishes_reg = json.load(open(ROOT / 'surfaces/registry/finishes.json'))
geo_reg = json.load(open(ROOT / 'geo/registry/campuses_geo.json'))
avatars_reg = json.load(open(ROOT / 'avatars/registry/avatars.json'))
chapters_reg = json.load(open(ROOT / 'unions/registry/chapters.json'))
sims_reg = json.load(open(ROOT / 'sims/registry/sims.json'))
parcels_reg = json.load(open(ROOT / 'parcels/registry/parcels.json'))
tools_reg = json.load(open(ROOT / 'tools/registry/toolcribs.json'))
stations_reg = json.load(open(ROOT / 'stations/registry/stations.json'))
agents_reg = json.load(open(ROOT / 'agents/registry/advisors.json'))
training_reg = json.load(open(ROOT / 'training/registry/training.json'))
orbis_reg = json.load(open(ROOT / 'orbis/registry/orbis.json'))
schools_reg = json.load(open(ROOT / 'schools/registry/schools.json'))
world_reg = json.load(open(ROOT / 'world/registry/world.json'))
crews_reg = json.load(open(ROOT / 'agents/registry/crews.json'))
labels_reg = json.load(open(ROOT / 'labels/registry/labels.json'))
roadmap_reg = json.load(open(ROOT / 'roadmap/registry/roadmap.json'))
restoration_reg = json.load(open(ROOT / 'restoration/registry/restoration.json'))
guide_reg = json.load(open(ROOT / 'guide/registry/guide.json'))
lessons_reg = json.load(open(ROOT / 'lessons/registry/lessons.json'))
sky_reg = json.load(open(ROOT / 'sky/registry/sky.json'))
terrain_reg = json.load(open(ROOT / 'terrain/registry/terrain.json'))
kit_reg = json.load(open(ROOT / 'kit/registry/kit.json'))
props_reg = json.load(open(ROOT / 'props/registry/props.json'))
respond_reg = json.load(open(ROOT / 'respond/registry/respond.json'))
ei_reg = json.load(open(ROOT / 'ei/registry/ei.json'))
# BUILD BEGIN (wave 16 B2): the facades pack's AUTHORED sign palettes, for the campus hall name boards.
# Read whole and fail closed: a registry without them stops the build by name, never a typed default.
facades_reg = json.load(open(ROOT / 'facades/registry/facades.json'))
FACADE_SIGN_PALETTES = facades_reg['sign_rules']['palettes']
assert FACADE_SIGN_PALETTES and all(len(p) == 2 and all(c.startswith('#') and len(c) == 7 for c in p)
                                    for p in FACADE_SIGN_PALETTES), 'facades sign_rules.palettes: [[ground, ink], ...] of #rrggbb'
# BUILD END
# SCENES BEGIN (wave 17 A): the props registry's DISTRICT fit-out (crib_furniture), offered to each hall's rooms
# by its district and strand. The page-side blocks of this work are marked INTERIOR-KIT (neutral). Read whole
# and fail closed: a piece without a recipe or a layout field, an id the strand props already use, or a district
# row naming an undeclared piece stops the build by name. nearM / eyeMaxM are this kit's own AUTHORED culling
# rule (no ceiling, target or cap is read or moved by them).
_ik_crib = props_reg['crib_furniture']
_ik_props = {p['id'] for p in props_reg['props']}
INTERIOR_KIT = {
    'pieces': [{'id': q['id'], 'material': q['material'], 'merges': q['merges'], 'size_m': q['size_m'],
                'tris': q['recipe']['tris'],
                'parts': [{k: v for k, v in x.items() if k != 'part'} for x in q['recipe']['parts']],
                'layout': {k: q['layout'][k] for k in ('anchor', 'walls', 'base_y_m', 'gap_m',
                                                      'front_clear_m', 'back_reserve_m', 'max_per_room')}}
               for q in _ik_crib['pieces']],
    'byDistrict': {d: v['by_strand'] for d, v in _ik_crib['districts'].items()},
    'nearM': 12, 'eyeMaxM': 6, 'aisleM': 1.5, 'doorM': 1.8, 'midM': 1.2, 'stepM': .25,
}
_ik_ids = {q['id'] for q in INTERIOR_KIT['pieces']}
assert not (_ik_ids & _ik_props), f'interior kit: piece ids collide with strand props: {sorted(_ik_ids & _ik_props)}'
assert all(q['merges'] == 'pooled' for q in INTERIOR_KIT['pieces']), 'interior kit: a district piece asks for a merge mode other than pooled'
_ik_bad = sorted({i for v in INTERIOR_KIT['byDistrict'].values() for ids in v.values() for i in ids} - _ik_ids)
assert not _ik_bad, f'interior kit: district rows name undeclared pieces: {_ik_bad}'
assert set(INTERIOR_KIT['byDistrict']) == set(districts_reg), 'interior kit: the district rows are not the districts of unions/registry'
# SCENES BEGIN (wave 17 B): the building kit outside - roof plant on every hall with a deck, and near-culled street
# detail (door hood, glazing mullions). Page-side blocks are marked EXTERIOR-KIT (neutral). Every figure here is
# this kit's own AUTHORED SCHEMATIC dimension or culling rule; no ceiling, target or cap is read or moved by them.
# The glazing rows restate hallkit's campus-scale glazing (web/hallkit.py) and web/test_scenes.mjs holds them to it.
EXTERIOR_KIT = {
    'nearM': 70, 'eyeMaxM': 30, 'mullionEveryM': 2.4,
    'decks': {'parapet': .15, 'monitor': .27, 'highbay': .27},
    'hvac': {'w': 2.2, 'h': 1.1, 'd': 1.6, 'fanR': .45, 'fanSeg': 8},
    'vent': {'w': .28, 'h': .7, 'capW': .55},
    'hood': {'depth': 1.1, 't': .12, 'over': .4, 'lift': .3, 'tilt': .08},
    'glaze': {'band': {'y': .58, 'h': .12, 'min': .6}, 'ribbon': {'y': .42, 'h': .07, 'min': .4},
              'clerestory': {'y': .86, 'h': .1, 'min': .5}, 'punched': {'y': .55, 'h': 0, 'min': .5}},
}
from hallkit import ROOFS as _EK_ROOFS, GLAZES as _EK_GLAZES  # noqa: E402
assert set(EXTERIOR_KIT['decks']) < set(_EK_ROOFS), 'exterior kit: a deck names a roof hallkit does not build'
assert set(EXTERIOR_KIT['glaze']) == set(_EK_GLAZES), 'exterior kit: the glazing rows are not hallkit\'s glazing types'
EXTERIOR_KIT_JS = r"""/* ------------------------------------------------- the building kit, outside ----
   Three things a hall's outside was missing, each ONE InstancedMesh per
   campus on the page's own shared metal (no new material, no new program):

   ROOF PLANT (drawn from every view). A packaged rooftop unit and a cowl
   vent on every hall whose AUTHORED archetype (web/hallkit.py) has a deck
   to stand them on - parapet, monitor and high-bay roofs - placed clear of
   the archetype's own plant and of its monitor or high bay. Pitched,
   sawtooth and barrel roofs carry none: there is no deck. SCHEMATIC.

   STREET DETAIL (drawn near the eye only). A hood on brackets over the
   front roll-up door, sized from the hall's own door class exactly as
   hallkit sizes the door, and mullions, a sill and a head across the
   glazing hallkit draws on the back wall, at its own height for its own
   glazing type. These read from the ground and not from an orbit, so they
   are DISTANCE-CULLED per building: a building's instances are in the
   mesh only while the eye is within nearM of it and no higher than
   eyeMaxM. The campus views the campus ceilings are scored on, a camera
   hundreds of metres out, draw none of it; the matrices are rewritten only
   when the set of near buildings changes. */
const EK = D.exteriorKit;
let ekTrim = null, ekStat = null;
const _ekEye = new THREE.Vector3(), _ekM = new THREE.Matrix4(), _ekL = new THREE.Matrix4();
const _ekQ = new THREE.Quaternion(), _ekS = new THREE.Vector3(), _ekP = new THREE.Vector3();
const _ekE = new THREE.Euler();
let ekGeo = null;
// the three shapes, built once for the page: unit box (trim), rooftop unit, cowl vent
function ekShapes() {
  if (ekGeo) return ekGeo;
  const unit = new THREE.BoxGeometry(1, 1, 1);
  const body = new THREE.BoxGeometry(EK.hvac.w, EK.hvac.h, EK.hvac.d);
  body.translate(0, EK.hvac.h / 2, 0);
  const fan = new THREE.CylinderGeometry(EK.hvac.fanR, EK.hvac.fanR, .14, EK.hvac.fanSeg, 1, true);
  fan.translate(EK.hvac.w * .2, EK.hvac.h + .07, 0);
  const stem = new THREE.BoxGeometry(EK.vent.w, EK.vent.h, EK.vent.w);
  stem.translate(0, EK.vent.h / 2, 0);
  const cap = new THREE.BoxGeometry(EK.vent.capW, .1, EK.vent.capW);
  cap.translate(0, EK.vent.h + .05, 0);
  const strip = (g) => { g.deleteAttribute('uv'); return g; };
  ekGeo = { unit: strip(unit), hvac: mergeGeometries([body, fan].map(strip)), vent: mergeGeometries([stem, cap].map(strip)) };
  [body, fan, stem, cap].forEach((g) => g.dispose());
  for (const g of Object.values(ekGeo)) g.userData.shared = true;   // page-wide, like the shared materials
  return ekGeo;
}
const ekTris = (g) => g.index.count / 3;
// where a hall's deck plant stands, in the building's own frame (door toward -z); null = no deck
function ekRoofSpots(a, W, Dp, H) {
  const deck = EK.decks[a.roof];
  if (deck === undefined) return null;
  const y = H + deck;
  // clear of the archetype's own plant (x = W*.3, z between -D*.2 and D*.2), its solar rows (x below W*.05,
  // z near +-D*.3), its monitor (|x| under W*.15) and its high bay (x below W*.07)
  return { hvac: a.roof === 'highbay' ? [W * .3, y, -Dp * .38] : [-W * .3, y, 0], vent: [W * .3, y, Dp * .4] };
}
// the street detail of one hall, as unit-box instances in the building's frame
function ekTrimOf(a, W, Dp, H) {
  const s = W / 36, out = [];
  const bar = (w, h, d, x, y, z, rx = 0) => out.push([w, h, d, x, y, z, rx]);
  // the hood over the front roll-up door - hallkit's own door rule at campus scale
  const dw = Math.min(a.door.w * s, W * .3), dh = Math.min(a.door.h * s, H * .8);
  const zf = -Dp / 2 - .42, hd = EK.hood.depth;
  bar(dw + EK.hood.over * 2, EK.hood.t, hd, W * .28, dh + EK.hood.lift, zf - hd / 2, -EK.hood.tilt);
  for (const sx of [-1, 1])
    bar(.08, .08, hd * 1.05, W * .28 + sx * (dw / 2 + EK.hood.over - .1), dh + EK.hood.lift - .25, zf - hd / 2, .5);
  // the back wall's glazing, at hallkit's own height for its own glazing type
  const gl = EK.glaze[a.glaze];
  if (!gl) throw new Error('the exterior kit reads no glazing rule for ' + a.glaze);
  const gy = H * gl.y, gh = Math.max(gl.min, H * gl.h), gw = W * .8, zb = Dp / 2 + .132 + .03;
  const n = Math.max(2, Math.round(gw / EK.mullionEveryM));
  for (let i = 1; i < n; i++) bar(.07, gh, .06, -gw / 2 + i * gw / n, gy, zb);
  bar(gw + .2, .09, .1, 0, gy - gh / 2 - .045, zb + .02);   // sill
  bar(gw + .2, .07, .08, 0, gy + gh / 2 + .035, zb + .01);  // head
  return out;
}
// one campus: the roof families drawn always, the trim near-culled. `boards` is the campus
// dressing's own list of the halls built on this campus (bdCamp.boards), each with its group.
function ekDressCampus(g, boards) {
  const G = ekShapes();
  g.updateWorldMatrix(true, false);
  const inv = new THREE.Matrix4().copy(g.matrixWorld).invert();
  const hv = [], vt = [], trim = [], ranges = [], spots = [];
  let skipped = 0, solidN = 0;
  for (const b of boards) {
    const a = b.h.arch;
    b.bg.updateWorldMatrix(true, false);
    const B = new THREE.Matrix4().multiplyMatrices(inv, b.bg.matrixWorld);   // building -> campus
    const sp = ekRoofSpots(a, b.w, b.d, b.hgt);
    if (sp) {
      hv.push(B.clone().multiply(_ekL.makeTranslation(...sp.hvac)));
      vt.push(B.clone().multiply(_ekL.makeTranslation(...sp.vent)));
    } else skipped++;
    const t0 = trim.length;
    // the building's street detail, then the campus kit's street furniture at its door (one run per building)
    for (const [w, h, d, x, y, z, rx] of [...ekTrimOf(a, b.w, b.d, b.hgt), ...skStreetOf(a, b.w, b.d, b.hgt)]) {
      _ekQ.setFromEuler(_ekE.set(rx, 0, 0));
      trim.push(B.clone().multiply(_ekM.compose(_ekP.set(x, y, z), _ekQ, _ekS.set(w, h, d))));
    }
    ranges.push([t0, trim.length - t0]);
    solidN += skStreetSolids(a, b.w, b.d, B);    // the rack's hoops and the pole stop the walker
    spots.push(new THREE.Vector3(0, 0, 0).applyMatrix4(B));
  }
  const fam = (geo, list, name) => {
    if (!list.length) return null;
    const im = new THREE.InstancedMesh(geo, mat.metal, list.length);
    list.forEach((m, i) => im.setMatrixAt(i, m));
    im.instanceMatrix.needsUpdate = true;
    im.castShadow = false; im.receiveShadow = true; im.name = name;
    im.computeBoundingSphere();
    g.add(im);
    return im;
  };
  const roof = [fam(G.hvac, hv, 'ek-hvac'), fam(G.vent, vt, 'ek-vent')].filter(Boolean);
  ekTrim = null;
  if (trim.length) {
    const im = new THREE.InstancedMesh(G.unit, mat.metal, trim.length);
    im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    const full = new Float32Array(trim.length * 16);
    trim.forEach((m, i) => m.toArray(full, i * 16));
    im.instanceMatrix.array.set(full);
    im.castShadow = false; im.receiveShadow = true; im.name = 'ek-trim';
    im.userData.exteriorKit = { full, ranges, spots, mask: null };
    g.add(im);
    ekTrim = im;
  }
  ekStat = { halls: boards.length, roofPlant: hv.length, vents: vt.length, noDeck: skipped,
             trimInstances: trim.length, streetSolids: solidN, calls: roof.length + (ekTrim ? 1 : 0), roofCalls: roof.length,
             roofTris: hv.length * ekTris(G.hvac) + vt.length * ekTris(G.vent),
             trimTris: trim.length * ekTris(G.unit), nearM: EK.nearM, eyeMaxM: EK.eyeMaxM };
  return ekStat;
}
// which buildings are near the eye (the eye in the campus group's frame)
function ekNear(u, e) {
  let mask = '';
  for (const p of u.spots) mask += e.y <= EK.eyeMaxM && Math.hypot(p.x - e.x, p.z - e.z) <= EK.nearM ? '1' : '0';
  return mask;
}
function ekCull(im, e) {
  const u = im.userData.exteriorKit, mask = ekNear(u, e);
  if (mask === u.mask) return false;
  u.mask = mask;
  const arr = im.instanceMatrix.array;
  let n = 0;
  u.ranges.forEach(([s, c], i) => {
    if (mask[i] === '1') { arr.set(u.full.subarray(s * 16, (s + c) * 16), n * 16); n += c; }
  });
  im.count = n;
  im.instanceMatrix.needsUpdate = true;
  im.boundingSphere = null;                  // recomputed over the instances now drawn
  im.visible = n > 0;
  return true;
}
function ekStep() {
  if (!ekTrim || !ekTrim.parent || view !== 'campus') return;
  ekTrim.parent.updateWorldMatrix(true, false);
  ekCull(ekTrim, ekTrim.parent.worldToLocal(_ekEye.copy(eyePos())));
}
window.__tc3dExterior = () => {
  if (!ekStat) return null;
  const u = ekTrim && ekTrim.userData.exteriorKit;
  return { ...ekStat, nearBuildings: u && u.mask ? [...u.mask].filter((c) => c === '1').length : 0,
           trimDrawn: ekTrim && ekTrim.visible ? ekTrim.count : 0 };
};
"""
# SCENES END
# SCENES BEGIN (wave 17 C): the campus scene kit - plaza trees in planters (drawn always) and street furniture at
# every hall's door (bike rack, wayfinding pole) riding in the building kit's near-culled trim. Page-side blocks are
# marked SCENE-KIT (neutral). AUTHORED SCHEMATIC dimensions and placement rules only; no ceiling is read or moved.
SCENE_KIT = {
    'ringR': 38, 'ringStepDeg': 15, 'clearM': 1.5, 'lampClearM': 4, 'streetEveryM': 18, 'streetMax': 24,
    'tree': {'planterW': 1.4, 'planterH': .5, 'trunkR': .16, 'trunkH': 1.6, 'trunkSeg': 5, 'crownR': 1.7, 'crownSquash': 1.15},
    'rack': {'hoops': 3, 'pitchM': .8, 'h': .8, 'w': .7, 'offM': 1.6},
    'pole': {'h': 2.8, 'bladeW': .9, 'bladeH': .3, 'offM': 6},
}
SCENE_KIT_JS = r"""/* ------------------------------------------------- the campus, dressed ------
   PLAZA AND STREET TREES (drawn from every view). A ring of trees in square
   planters round each campus plaza, between the bench circle and the halls
   - every AUTHORED ringStepDeg on a circle of ringR metres - and a row along
   the side of each lit street and walk the lamps do not stand on, every
   streetEveryM, at most streetMax a campus. A spot is taken only if
   it keeps clear of every road and walk the plan lays, every lot, every
   street lamp and every solid disc the grounds already hold. ONE InstancedMesh per campus:
   planter, trunk and crown are one geometry coloured per vertex on the
   page's shared vertex-colour material. Each tree is SOLID through the
   grounds' own campusSolid(), as the lamps and benches are. SCHEMATIC.

   STREET FURNITURE (drawn near the eye only). Beside every hall's door a
   three-hoop bike rack, and at the walk end a wayfinding pole carrying two
   blades. They are unit-box instances appended to each building's run in
   the building kit's near-culled trim mesh, so they cost no draw call of
   their own and appear and go exactly as that building's other street
   detail does. They are SOLID, as the lamps and benches are: one
   campusSolid() disc per hoop (its own half-width) and one for the pole,
   recorded in the campus frame where the building's lot puts them, so the
   walker goes round them whether or not they are drawn at that moment. */
const SK = D.sceneKit;
let skStat = null, skGeo = null;
function skTreeGeo() {
  if (skGeo) return skGeo;
  const T = SK.tree, col = (g, hex) => {
    const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; }
    g.setAttribute('color', new THREE.BufferAttribute(a, 3));
    g.deleteAttribute('uv');
    return g;
  };
  const box = new THREE.BoxGeometry(T.planterW, T.planterH, T.planterW);
  box.translate(0, T.planterH / 2, 0);
  const trunk = new THREE.CylinderGeometry(T.trunkR * .8, T.trunkR, T.trunkH, T.trunkSeg, 1, true);
  trunk.translate(0, T.planterH + T.trunkH / 2, 0);
  const crown = new THREE.IcosahedronGeometry(T.crownR, 0);
  crown.scale(1, T.crownSquash, 1);
  crown.translate(0, T.planterH + T.trunkH + T.crownR * T.crownSquash * .6, 0);
  const parts = [col(box, mat.block.color), col(trunk, mat.wood.color), col(crown, mat.veg.color)];
  // IcosahedronGeometry is non-indexed and the others indexed: one form before merging
  const flat = parts.map((g) => (g.index ? g.toNonIndexed() : g));
  skGeo = mergeGeometries(flat);
  new Set([...parts, ...flat]).forEach((g) => g.dispose());
  skGeo.userData.shared = true;
  return skGeo;
}
// the plaza ring: spots clear of roads, lots, lamps and the plaza's beacons
function skTreeSpots(roads, rects, lamps, discs, lit = []) {
  const out = [], m = SK.clearM;
  const onRoad = (x, z) => roads.some((r) => Math.abs(x - r.u) < r.w / 2 + m && Math.abs(z - r.v) < r.h / 2 + m);
  const onLot = (x, z) => rects.some((b) => Math.abs(x - b.u) < b.hw + m && Math.abs(z - b.v) < b.hd + m);
  const nearLamp = (x, z) => lamps.some(([a, b]) => Math.hypot(x - a, z - b) < SK.lampClearM);
  const n = Math.round(360 / SK.ringStepDeg);
  for (let i = 0; i < n; i++) {
    const th = (i + .5) / n * Math.PI * 2, x = Math.cos(th) * SK.ringR, z = Math.sin(th) * SK.ringR;
    if (onRoad(x, z) || onLot(x, z) || nearLamp(x, z)) continue;
    if (discs.some((d) => d.r !== undefined && Math.hypot(x - d.u, z - d.v) < d.r + m + SK.tree.planterW / 2)) continue;
    out.push([x, z, th]);
  }
  // the street rows: the side opposite the lamps (which stand at +w/2 + 1.1), just outside the kerb margin
  let k = 0;
  for (const r of lit.filter((q) => q.w >= 5 || q.h >= 5)) {
    const alongZ = r.h >= r.w, len = alongZ ? r.h : r.w, n = Math.floor((len - 8) / SK.streetEveryM) + 1;
    for (let i = 0; i < n && k < SK.streetMax; i++) {
      const t = -len / 2 + 4 + (n === 1 ? (len - 8) / 2 : i * (len - 8) / (n - 1));
      const off = (alongZ ? r.w : r.h) / 2 + m + .1;                 // just clear of its own kerb margin
      const x = alongZ ? r.u - off : r.u + t, z = alongZ ? r.v + t : r.v - off;
      if (Math.hypot(x, z) < SK.ringR + 4) continue;                 // the plaza ring has its own
      if (onRoad(x, z) || onLot(x, z) || nearLamp(x, z)) continue;
      if (discs.some((d) => d.r !== undefined && Math.hypot(x - d.u, z - d.v) < d.r + m + SK.tree.planterW / 2)) continue;
      if (out.some(([a, b]) => Math.hypot(x - a, z - b) < SK.streetEveryM * .6)) continue;
      out.push([x, z, alongZ ? 0 : Math.PI / 2]); k++;
    }
  }
  return out;
}
function skDressCampus(g, roads, rects, lit) {
  const lampsMesh = g.children.find((o) => o.name === 'bd-lamps');
  const lamps = [], M = new THREE.Matrix4(), P = new THREE.Vector3();
  for (let i = 0; lampsMesh && i < lampsMesh.count; i++) { lampsMesh.getMatrixAt(i, M); P.setFromMatrixPosition(M); lamps.push([P.x, P.z]); }
  // and every disc the grounds already hold solid (the yard's mast, stand posts, the lamps and benches)
  const discs = solids.length && solids[0].props ? solids[0].rects.slice() : [];
  const spots = skTreeSpots(roads, rects, lamps, discs, lit);
  let trees = null;
  if (spots.length) {
    const geo = skTreeGeo();
    trees = new THREE.InstancedMesh(geo, ikMat, spots.length);
    const Q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), S = new THREE.Vector3(1, 1, 1);
    spots.forEach(([x, z, th], i) => {
      const k = .85 + .3 * ((i * 7919) % 13) / 12;               // AUTHORED spread of sizes, no randomness
      Q.setFromAxisAngle(Y, th); S.set(k, k, k); M.compose(P.set(x, 0, z), Q, S); trees.setMatrixAt(i, M);
      campusSolid(x, z, SK.tree.planterW * .72);
    });
    trees.instanceMatrix.needsUpdate = true; trees.computeBoundingSphere();
    trees.castShadow = false; trees.receiveShadow = true; trees.name = 'sk-trees';
    g.add(trees);
  }
  skStat = { trees: spots.length, treeTris: spots.length * (trees ? trees.geometry.attributes.position.count / 3 : 0),
             calls: trees ? 1 : 0 };
  return skStat;
}
// a hall's street furniture, as unit-box instances in its own frame (door toward -z), appended to its trim
function skStreetOf(a, W, Dp, H) {
  const out = [], R = SK.rack, P2 = SK.pole;
  const bar = (w, h, d, x, y, z) => out.push([w, h, d, x, y, z, 0]);
  // the rack, on the far side of the entrance from the roll-up door, along the wall
  const rx = -W * .28, rz = -Dp / 2 - R.offM;
  for (let i = 0; i < R.hoops; i++) {
    const x = rx + (i - (R.hoops - 1) / 2) * R.pitchM;
    for (const s of [-1, 1]) bar(.05, R.h, .05, x, R.h / 2, rz + s * R.w / 2);
    bar(.05, .05, R.w + .05, x, R.h, rz);
  }
  // the wayfinding pole, at the walk end in front of the main entrance, off the door line
  const px = W * .12, pz = -Dp / 2 - P2.offM;
  bar(.1, P2.h, .1, px, P2.h / 2, pz);
  bar(P2.bladeW, P2.bladeH, .05, px + P2.bladeW / 2, P2.h - .35, pz);
  bar(.05, P2.bladeH, P2.bladeW, px, P2.h - .35 - P2.bladeH - .12, pz - P2.bladeW / 2);
  return out;
}
// the street furniture's footprint as discs in the campus frame (B: building -> campus), each recorded solid
function skStreetSolids(a, W, Dp, B) {
  const R = SK.rack, out = [], v = new THREE.Vector3();
  const rx = -W * .28, rz = -Dp / 2 - R.offM;
  for (let i = 0; i < R.hoops; i++) out.push([rx + (i - (R.hoops - 1) / 2) * R.pitchM, rz, R.w / 2 + .05]);
  out.push([W * .12, -Dp / 2 - SK.pole.offM, .12]);
  for (const [x, z, r] of out) { v.set(x, 0, z).applyMatrix4(B); campusSolid(v.x, v.z, r); }
  return out.length;
}
window.__tc3dSceneKit = () => (skStat ? { ...skStat } : null);
"""
# SCENES END
INTERIOR_KIT_JS = r"""/* ------------------------------------------------ the district fit-out ----
   props/registry/props.json carries a second catalogue the halls never
   stood: crib_furniture, one piece for the work each district tool is done
   at and one for where that tool lives, 192 pieces over eight districts,
   each priced, each with a layout. It waited on one thing - a hall
   dimension on the furniture lookup - and this is that lookup.

   THE RULE (AUTHORED). After a room's own conditions fixtures and its
   strand furniture have taken their wall, the hall's DISTRICT pieces for
   that room's strand (D.interiorKit.byDistrict[h.district][r.strand], in
   registry order) take what wall run is left, through the very same
   placement loop, clearances and solids - so a piece never stands across a
   doorway, in a bench band or through another piece. A strand the district
   carries no piece for stays as it was. Placement is the loop's; the rule
   that offers the pieces is the only thing written here.

   WHAT IT COSTS. Every district piece of the hall is merged into ONE mesh
   with ONE material (each piece keeps its registry material's colour as a
   vertex colour), so the hall pays one drawable for all of it - priceHall()
   counts it at build. It is DISTANCE-CULLED per room: a room's pieces are
   in the index only while the eye is within nearM of that room's floor and
   no higher than eyeMaxM, so a learner standing or walking in the hall sees
   the fit-out of the rooms around them, and the orbit views the hall
   ceilings are scored on (a camera tens of metres out and up) draw none of
   it. The index is rewritten only when the set of near rooms changes.

   AND WHERE THE WALLS ARE FULL (AUTHORED). The strand furniture fills most
   partitions, so a floor-standing district piece the wall loop could not
   stand is tried once more as an ISLAND on the room's open floor, facing
   the doorway end. A spot is taken only if: an aisle of IK.aisleM stands
   between the piece and every solid already in the hall (partitions,
   benches, props, earlier islands); it keeps out of the room's middle row,
   where the stations, the advisor and the room's own signs stand; and it
   keeps IK.doorM clear in front of every doorway in the room's walls. It
   then registers as solid like any other piece. Spots are tried from the
   back of the room forward and from the middle row outward. */
const IK = D.interiorKit;
const ikMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .8 });
ikMat.userData.shared = true;                 // one for every hall - disposeOf() leaves it
let ikInto = null, ikRooms = [], ikMesh = null, ikStat = null;
const _ikEye = new THREE.Vector3();
function ikReset(sg) {
  ikInto = null; ikRooms = []; ikMesh = null;
  ikStat = { slug: sg, wanted: 0, drawn: 0, tris: 0, byPiece: {}, skipped: [], islands: 0, islandMiss: 0 };
}
// the pieces a room is offered: its hall's district, its own strand - fail closed on either
function ikPieces(h, r, rx, rz, rw, rd) {
  const byS = IK.byDistrict[h.district];
  if (!byS) throw new Error('the interior kit covers no district named ' + h.district);
  const ids = byS[r.strand];
  if (!ids) throw new Error('the interior kit: district ' + h.district + ' has no row for strand ' + r.strand);
  ikRooms.push({ strand: r.strand, x0: rx - rw / 2, x1: rx + rw / 2, z0: rz - rd / 2, z1: rz + rd / 2,
                 parts: [], tris: 0, n: 0, ids: new Set() });
  return ids;
}
// stand one piece: its recipe geometry at the loop's pose, its material's colour per vertex
function ikStand(p, pose) {
  const room = ikRooms[ikRooms.length - 1];
  const g = propGeo(p).clone().applyMatrix4(pose);
  const c = propMat(p.material).color, n = g.attributes.position.count, col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  room.parts.push(g); room.tris += p.tris; room.n++; room.ids.add(p.id);
  ikStat.drawn++; ikStat.tris += p.tris;
  ikStat.byPiece[p.id] = (ikStat.byPiece[p.id] ?? 0) + 1;
}
// the floor pieces the wall loop could not stand, as islands on what floor is open
function ikIslands(h, rx, rz, rw, rd, doors, inset, offered) {
  const room = ikRooms[ikRooms.length - 1];
  const rects = hallSolids.length ? hallSolids[0].rects : [];
  const x0 = rx - rw / 2, x1 = rx + rw / 2, zF = rz - rd / 2, zB = rz + rd / 2;
  const A = IK.aisleM, DOOR = IK.doorM, MID = IK.midM;
  // the doorway approaches, as rectangles reaching DOOR into the room
  const keep = [];
  for (const [c, d] of doors.get('x@' + x0.toFixed(2)) || []) keep.push([x0, x0 + DOOR, c, d]);
  for (const [c, d] of doors.get('x@' + x1.toFixed(2)) || []) keep.push([x1 - DOOR, x1, c, d]);
  for (const [c, d] of doors.get('z@' + zF.toFixed(2)) || []) keep.push([c, d, zF, zF + DOOR]);
  for (const [c, d] of doors.get('z@' + zB.toFixed(2)) || []) keep.push([c, d, zB - DOOR, zB]);
  const pose = new THREE.Matrix4();
  let stood = 0;
  for (const pid of offered) {
    const p = PROP_BY_ID.get(pid);
    if (p.layout.anchor === 'wall-mounted' || room.ids.has(pid)) continue;
    const hw = p.size_m[0] / 2, hd = p.size_m[2] / 2;
    const free = (x, z) => {
      if (x - hw < x0 + inset || x + hw > x1 - inset || z - hd < zF + inset || z + hd > zB - inset) return false;
      if (Math.abs(z - rz) < hd + MID) return false;
      for (const [a, b, c, d] of keep) if (x - hw < b && x + hw > a && z - hd < d && z + hd > c) return false;
      for (const b of rects)
        if (Math.abs(x - b.u) < hw + b.hw + A && Math.abs(z - b.v) < hd + b.hd + A) return false;
      return true;
    };
    let spot = null;
    for (let z = zB - inset - hd; !spot && z >= zF + inset + hd; z -= IK.stepM)
      for (let k = 0; !spot && k * IK.stepM <= rw / 2; k++)
        for (const x of k ? [rx - k * IK.stepM, rx + k * IK.stepM] : [rx])
          if (!spot && free(x, z)) spot = [x, z];
    if (!spot) { ikStat.islandMiss++; continue; }
    pose.makeRotationY(Math.PI).setPosition(spot[0], 0, spot[1]);
    ikStand(p, pose);
    wallRect(spot[0], spot[1], hw, hd);
    ikStat.islands++; stood++;
  }
  return stood;
}
// the loop's own wanted/skipped tallies for district pieces move to this kit's stat, so the
// props pack's figures stay what they were
function ikEnd(had, w0, s0) {
  if (had) {
    ikStat.wanted += propStat.wanted - w0; propStat.wanted = w0;
    const room = ikRooms[ikRooms.length - 1];        // a piece later stood as an island was not skipped
    ikStat.skipped.push(...propStat.skipped.splice(s0).filter((x) => !(room && room.ids.has(x.prop))));
  }
  ikInto = null;
}
// ONE mesh for the hall: room by room, each room's index a contiguous range of it
function ikFlush(g) {
  const geos = [], ranges = [];
  let at = 0;
  for (const rm of ikRooms) {
    if (!rm.parts.length) { ranges.push(null); continue; }
    const m = mergeGeometries(rm.parts);
    rm.parts.forEach((x) => x.dispose()); rm.parts = [];
    ranges.push([at, m.index.count]); at += m.index.count; geos.push(m);
  }
  ikStat.rooms = ikRooms.length;
  ikStat.roomsDressed = geos.length;
  if (!geos.length) return null;
  const all = geos.length === 1 ? geos[0] : mergeGeometries(geos);
  if (geos.length > 1) geos.forEach((x) => x.dispose());
  if (all.index.count / 3 !== ikStat.tris)
    throw new Error('the interior kit built ' + all.index.count / 3 + ' triangles; its pieces count ' + ikStat.tris);
  all.index.setUsage(THREE.DynamicDrawUsage);
  ikMesh = new THREE.Mesh(all, ikMat);
  ikMesh.receiveShadow = true; ikMesh.castShadow = false;
  ikMesh.userData.interiorKit = {
    full: all.index.array.slice(), ranges, mask: null,
    rooms: ikRooms.map(({ strand, x0, x1, z0, z1, tris, n }) => ({ strand, x0, x1, z0, z1, tris, n })) };
  g.add(ikMesh);
  return ikMesh;
}
// which rooms are near the eye - the eye in the mesh's own frame
function ikNear(u, e) {
  let mask = '';
  for (const rm of u.rooms) {
    const dx = Math.max(rm.x0 - e.x, 0, e.x - rm.x1), dz = Math.max(rm.z0 - e.z, 0, e.z - rm.z1);
    mask += rm.n && e.y <= IK.eyeMaxM && Math.hypot(dx, dz) <= IK.nearM ? '1' : '0';
  }
  return mask;
}
// rewrite the index to the near rooms' ranges, only when that set changes
function ikCull(mesh, e) {
  const u = mesh.userData.interiorKit, mask = ikNear(u, e);
  if (mask === u.mask) return false;
  u.mask = mask;
  const idx = mesh.geometry.index;
  let n = 0;
  u.ranges.forEach((rg, i) => {
    if (rg && mask[i] === '1') { idx.array.set(u.full.subarray(rg[0], rg[0] + rg[1]), n); n += rg[1]; }
  });
  idx.needsUpdate = true;
  mesh.geometry.setDrawRange(0, n);
  mesh.visible = n > 0;
  return true;
}
function ikStep() {
  if (!ikMesh || !ikMesh.parent || view !== 'hall') return;
  ikCull(ikMesh, ikMesh.worldToLocal(_ikEye.copy(eyePos())));
}
window.__tc3dInterior = () => {
  if (!ikStat) return null;
  const u = ikMesh && ikMesh.userData.interiorKit;
  let nearTris = 0, nearRooms = 0;
  if (u && u.mask) u.rooms.forEach((rm, i) => { if (u.mask[i] === '1') { nearTris += rm.tris; nearRooms++; } });
  return { slug: ikStat.slug, rooms: ikStat.rooms, roomsDressed: ikStat.roomsDressed, wanted: ikStat.wanted,
           drawn: ikStat.drawn, islands: ikStat.islands, islandMiss: ikStat.islandMiss, tris: ikStat.tris, byPiece: { ...ikStat.byPiece }, skipped: ikStat.skipped.slice(),
           drawables: ikMesh ? 1 : 0, visible: !!(ikMesh && ikMesh.visible), nearRooms, nearTris,
           nearM: IK.nearM, eyeMaxM: IK.eyeMaxM };
};
"""
# SCENES END

def trim(rows, *drop):
    """Ship what is drawn, not what is explained.

    Every registry carries the prose that makes its records checkable by a
    person - what a surface is for, why an animal is in the yard, what a
    sign reads as. None of that is rendered by the page, and a byte
    shipped to every learner should be one they can see, so it is dropped
    on the way in. The registry keeps the whole truth; the wiki prints it.
    """
    if not isinstance(rows, dict):
        return rows
    if rows and all(isinstance(v, dict) for v in rows.values()):
        return {k: {kk: vv for kk, vv in v.items() if kk not in drop}
                for k, v in rows.items()}
    return {k: v for k, v in rows.items() if k not in drop}


yard = json.load(open(ROOT / 'archive/bac_yard_stations.json'))['yard_placements']



def hall_level_states(slug):
    doc = json.load(open(ROOT / f'pack/registry/halls/{slug}.json'))
    c = {'live': 0, 'calibrating': 0, 'schema_ok': 0, 'draft': 0}
    for lv in doc['levels']:
        c[lv['state']] += 1
    return c


census = {h['slug']: hall_level_states(h['slug']) for h in halls_json}
per_level = L['slots_per_level'] * L['variants_per_lesson']
plans = build_interiors(halls_json, lambda i: {
    k: v * per_level for k, v in census[halls_json[i]['slug']].items()})

district_of = {slug: k for k, d in districts_reg.items() for slug in d['halls']}

stations_by_hall = {}
for s in stations_reg['stations']:
    stations_by_hall.setdefault(s['hall'], []).append(s['station_id'])

# Payload dedupe, measured before it was written: labels and purposes are
# one per strand (ROOM_DEFS), room geometry depends only on the envelope
# depth (LAYOUTS), so each hall ships depth + its own fixtures and the
# page inflates rooms at boot. Asserted here, so a plan change that
# breaks the invariant fails the build instead of the page.
ROOM_DEFS, LAY_LIST, LAY_IDX = {}, [], {}
for h in halls_json:
    lay = [{'strand': r['strand'], 'x': r['x'], 'y': r['y'],
            'w': r['w'], 'h': r['h']} for r in plans[h['slug']]['rooms']]
    key = json.dumps(lay, sort_keys=True)
    for i, (k2, _) in enumerate(LAY_LIST):
        if k2 == key:
            LAY_IDX[h['slug']] = i
            break
    else:
        LAY_IDX[h['slug']] = len(LAY_LIST)
        LAY_LIST.append((key, lay))
    for r in plans[h['slug']]['rooms']:
        rd = {'label': r['label'], 'purpose': r['purpose']}
        assert ROOM_DEFS.setdefault(r['strand'], rd) == rd, \
            f"room def diverges for strand {r['strand']}"

# HOW TALL A HALL IS, AND WHY NO TWO TRADES NEED STAND IN THE SAME SHED.
#
# Every one of the 111 halls was 3.2 m to the eaves, which put a rigging
# loft, a hoistway trainer and a climbing tower under the same ceiling as a
# records room - and put that ceiling 2.6 m over the floor, lower than the
# plant the bay is meant to hold. The height is the hall's OWN now:
#
#   * CLEAR_BASE_M is what a training bay wants before anything tall stands
#     in it, and every hall gets it. All 111 are taller than they were.
#   * A trade whose fixtures include something you stand UNDER gets the
#     headroom to stand under it, and takes the tallest one it earned.
#
# The words below are matched against the fixture strings web/interiors.py
# ALREADY derived from each trade's own focus line - one derivation, read
# twice, never restated - and each is asserted to appear in at least one of
# them, so this table cannot ask for headroom over equipment no hall has.
CLEAR_BASE_M = 4.2
HEADROOM_M = {
    'tower': 3.2,        # scaffold tower, rope tower, climb tower
    'hoistway': 3.2,     # a hoistway trainer is a shaft
    'climb': 3.2,        # climb tower, climb trees
    'gantry': 2.6,
    'crane': 2.6,        # a crane simulator cab sits high in the bay
    'nacelle': 2.6,
    'structure': 2.6,    # the EHV structure on the line-worker's floor
    'loft': 2.4,         # the rigging loft over the equipment bay
    'pole yard': 2.4,
    'curtain-wall': 1.8,
    'riser': 1.8,        # a sprinkler riser runs up through the bay
    'shore stack': 1.2,
    'grid rig': 1.2,     # the ceiling grid hangs off it
}
_fixture_text = ' | '.join(fx for _, fx in ROOM_FIXTURES.values()).lower()
for _w in HEADROOM_M:
    assert _w in _fixture_text, (
        f'headroom word {_w!r} names equipment web/interiors.py FIXTURES '
        'never gives any hall')


def clear_height(fixtures):
    """The clear height this hall's own fixtures ask for."""
    extra = 0.0
    for lst in fixtures.values():
        for fx in lst:
            low = fx.lower()
            for w, m in HEADROOM_M.items():
                if w in low and m > extra:
                    extra = m
    return round(CLEAR_BASE_M + extra, 2)


from hallkit import assign_archetypes, HALLKIT_JS  # noqa: E402
from tqkit import tqkit_inline, TQKIT_CSS, TQKIT_HALLS, TQKIT_I18N_KEYS  # noqa: E402  BRIDGE_CONTRACT v1
# the campus site plans (campusplan/, SITES): every hall its own building on
# its own lot at the walkable interior's real scale. Fail closed - no plan,
# no campus.
_cp_path = ROOT / 'campusplan/registry/campusplan.json'
if not _cp_path.exists():
    raise SystemExit('campusplan/registry/campusplan.json missing: run python3 campusplan/build.py')
_cp = json.load(open(_cp_path))
CAMPUSPLAN = {}
for _ck in campuses_reg:
    _p = _cp['campuses'][_ck]
    CAMPUSPLAN[_ck] = {
        'radius_m': _p['site']['radius_m'],
        'lots': [{'hall': l['hall'], 'district': l['district'],
                  'b': {k: l['building'][k] for k in ('x', 'z', 'w_m', 'd_m', 'height_m', 'rot_y', 'aabb', 'door')},
                  'yard': l['yard']} for l in _p['lots']],
        'streets': [{k: r[k] for k in ('x', 'z', 'w', 'd')} for r in _p['streets']],
        'walkways': [{k: r[k] for k in ('x', 'z', 'w', 'd')} for r in _p['walkways']],
        'parking': [{k: r[k] for k in ('x', 'z', 'w', 'd')} for r in _p['parking']],
        'blocks': {dp['key']: dp['block'] for dp in _p['districts_plan']},
        'sims_yard': {k: _p['sims_yard'][k] for k in ('x', 'z')},
    }
    _want = [sg for k in campuses_reg[_ck]['districts'] for sg in districts_reg[k]['halls']]
    assert [l['hall'] for l in CAMPUSPLAN[_ck]['lots']] == _want, f'campusplan lots for {_ck} are not its halls in registry order'
    for _l in CAMPUSPLAN[_ck]['lots']:
        assert _l['b']['w_m'] == 36 and _l['b']['d_m'] == plans[_l['hall']]['envelope']['d'] * 3, (
            f"campusplan footprint for {_l['hall']} is not the walkable interior's own 36 x 3d m")
# TradesQuest field-job stations (web/tqkit.py, BRIDGE_CONTRACT v1): the PRIMARY
# hall of each kind gets one station, drawn inside that hall only. A slug the
# registry does not carry, or a hall claimed by two kinds, stops the build.
TQ_STATIONS = {}
_tq_slugs = {h['slug'] for h in halls_json}
for _kind, _rel in TQKIT_HALLS.items():
    for _sg in _rel['primary']:
        assert _sg in _tq_slugs, f'tqkit: primary hall {_sg!r} for {_kind} is not in pack/registry/halls.json'
        assert _sg not in TQ_STATIONS, f'tqkit: hall {_sg!r} is claimed by {TQ_STATIONS[_sg]} and {_kind}'
        TQ_STATIONS[_sg] = _kind
HALL_ARCH = assign_archetypes({k: c['halls'] for k, c in campuses_reg.items()}, district_of)
_unhoused = sorted({h['slug'] for h in halls_json} - set(HALL_ARCH))
assert not _unhoused, f'halls on no campus get no building archetype: {_unhoused}'

HALLS = [{
    'slug': h['slug'], 'name': h['name'], 'focus': h['focus'],
    'index': h['index'], 'district': district_of[h['slug']],
    'fixtures': {r['strand']: r['fixtures']
                 for r in plans[h['slug']]['rooms'] if r['fixtures']},
    'lay': LAY_IDX[h['slug']],
    'depth': plans[h['slug']]['envelope']['d'],
    # the eaves height this trade's own fixtures ask for - see clear_height
    'clear': clear_height({r['strand']: r['fixtures']
                           for r in plans[h['slug']]['rooms'] if r['fixtures']}),
    'stations': stations_by_hall.get(h['slug'], []),
    # the hall's own AUTHORED building archetype (web/hallkit.py), unique on its campus
    'arch': HALL_ARCH[h['slug']],
} for h in halls_json]

# finishes collapse the same way: 12 distinct maps across 111 halls
FIN_MAPS, FIN_IDX = [], {}
for sl, h in finishes_reg['halls'].items():
    key = json.dumps(h['rooms'], sort_keys=True)
    for i, (k2, m2) in enumerate(FIN_MAPS):
        if k2 == key:
            FIN_IDX[sl] = i
            break
    else:
        FIN_IDX[sl] = len(FIN_MAPS)
        FIN_MAPS.append((key, h['rooms']))

# and the walls collapse on exactly the same principle - one copy of each
# distinct wall map, an index per hall. The two indexes are NOT the same
# index: a wall resolves against every hazard the trade carries and a floor
# against the finish-driving one, so two halls can share a floor map and
# differ in their walls. Deduping them together would quietly make one of
# those two facts a copy of the other.
WALL_MAPS, WALL_IDX = [], {}
for sl, h in finishes_reg['halls'].items():
    key = json.dumps(h['walls'], sort_keys=True)
    for i, (k2, m2) in enumerate(WALL_MAPS):
        if k2 == key:
            WALL_IDX[sl] = i
            break
    else:
        WALL_IDX[sl] = len(WALL_MAPS)
        WALL_MAPS.append((key, h['walls']))

I18N = {}
for f in sorted((ROOT / 'i18n/locales').glob('*.json')):
    c = json.load(open(f))
    s = c['strings']
    I18N[c['locale']] = {
        'language': c['language'], 'dir': c['dir'],
        'strings': {k: s[k] for k in (
            'nav.campus', 'nav.page.campus', 'language.select', 'hall.rooms', 'hall.stations',
            # COURSE BEGIN (wave 16 C3): the label of each lesson chip's supplement link
            'course.c.supp',
            # COURSE END
            'station.checklist', 'station.quiz', 'ui.close',
            'map.layer.modules', 'figures.modules', 'figures.lessons', 'room.finish',
            'figures.halls', 'figures.districts', 'figures.campuses',
            'view.campus', 'view.region', 'ui.walk',
            'hint.campus', 'hint.walk', 'hint.walkRefused', 'geo.note',
            'yard.name', 'yard.seats',
            'sim.start', 'sim.operator', 'sim.results', 'sim.pass', 'sim.retry',
            'sim.sound', 'sim.view', 'sim.choose', 'progress.local',
            # SLOW-NOTICE BEGIN (wave 24): the slow-device notice in the seat HUD
            'sim.slowNotice',
            # SLOW-NOTICE END
            'city.note', 'avatar.title', 'chapters.hall',
            'honesty.taxonomy', 'honesty.content',
            'xr.ended', 'xr.unavailable', 'xr.noNavigatorXr', 'xr.banner',
            'xr.spaceFloor', 'xr.spaceLocal', 'xr.seatYours', 'xr.handsOnSeat',
            'xr.operator', 'xr.operatorDone', 'xr.operatorWatching',
            'xr.perf', 'xr.perfNextSession', 'xr.notWalkable', 'xr.walkableCity',
            'campus3d.questlog', 'campus3d.play', 'campus3d.locked', 'campus3d.open',
            'campus3d.treasure', 'campus3d.egg', 'campus3d.hooks',
            'campus3d.tasks', 'campus3d.tasks.all', 'campus3d.tasks.launch',
            'campus3d.tasks.lessons', 'campus3d.tasks.here', 'campus3d.tasks.showall',
            'campus3d.tasks.none', 'tasks.nolink', 'tasks.via', 'campus3d.siteplan')
            + ('campusplan.parking', 'campusplan.yard') + tuple(TQKIT_I18N_KEYS)},
        'districts': {k: v['name'] for k, v in c['districts'].items()},
        'strands': c['strands'], 'tiers': c['tiers'], 'states': c['states'],
    }

# ----------------------------------------------------------- pattern cover ---
# A finish is drawn by painting its PATTERN onto a canvas and reading a
# normal map off the height field that painting leaves behind. The depth of
# that relief is declared per pattern in the page, and a pattern with no
# declaration silently renders FLAT - a new finish would land looking like
# grey noise and nothing would say so. Two patterns are deliberately
# grain-only (`smooth` has no pattern to paint, `speckle` is the base grain
# itself), so painting is optional; the RELIEF is not.
#
# The page is generated from this file, so the declaration can be read out
# of it here and held to the registry. This is the gate: it is why the
# runtime's `?? 0` can never fire.
_SELF_SRC = pathlib.Path(__file__).read_text()
_relief_src = re.search(r'const PATTERN_RELIEF = \{(.*?)\n\};', _SELF_SRC, re.S)
assert _relief_src, 'PATTERN_RELIEF is no longer declared where the build can read it'
# strip the // comments first: a word followed by a colon inside one is
# prose, not a declaration, and the first version of this read "catalogue"
# out of a comment and failed the build on it
_relief_body = re.sub(r'//[^\n]*', '', _relief_src.group(1))
DECLARED_RELIEF = set(re.findall(r'(\w[\w-]*)\s*:', _relief_body))
_used_patterns = ({f['pattern'] for f in finishes_reg['catalogue'].values()}
                  | {w['pattern'] for w in finishes_reg['wall_catalogue'].values()})
_unlit = sorted(_used_patterns - DECLARED_RELIEF)
assert not _unlit, (
    f'these patterns would render flat - no relief declared: {_unlit}')
_orphan = sorted(DECLARED_RELIEF - _used_patterns)
assert not _orphan, (
    f'relief declared for patterns no finish uses: {_orphan}')

# --------------------------------------------------------------- footfall ---
# What a footstep sounds like. A closed set of STEP FAMILIES, and the two
# things a walker can be standing on - a room's floor pattern and a world
# ground recipe - each declaring which family it steps like. One truth: the
# timbre lives once, per family; nothing here restates a finish or a recipe.
#
# SCHEMATIC, like the rest of the audio in this page: synthesised in the
# browser from filtered noise, never a recording of a real floor.
STEP_FAMILIES = {
    'hard':  {'f': 620,  'q': 1.3, 'dur': .085, 'ring': 0,   'grit': .30,
              'why': 'a hard flat floor gives a short slap and no tail'},
    'grit':  {'f': 1100, 'q': .65, 'dur': .135, 'ring': 0,   'grit': .92,
              'why': 'loose aggregate under a boot carries on after the step'},
    'metal': {'f': 2100, 'q': 3.4, 'dur': .155, 'ring': .62, 'grit': .22,
              'why': 'plate and grating ring, and open grating rings longest'},
    'wood':  {'f': 270,  'q': 1.1, 'dur': .115, 'ring': .14, 'grit': .32,
              'why': 'timber knocks low and hollow'},
    'soft':  {'f': 420,  'q': .5,  'dur': .10,  'ring': 0,   'grit': .55,
              'why': 'ground cover damps the step and returns nothing'},
    'wet':   {'f': 700,  'q': .8,  'dur': .17,  'ring': 0,   'grit': .70,
              'why': 'saturated ground slaps and then sucks at the boot'},
    # The ten campuses now stand on ten real regional surfaces, and calling
    # crushed shell, mill slag and decomposed granite all "grit" would throw
    # away the distinction the world pack just made. Two more families, for
    # the two ways loose ground actually differs from plain aggregate.
    'shard': {'f': 1600, 'q': 1.1, 'dur': .155, 'ring': .22, 'grit': .95,
              'why': 'shell, slag and clinker are brittle and hollow: they '
                     'crack bright under a boot rather than grinding'},
    'dust':  {'f': 620,  'q': .45, 'dur': .095, 'ring': 0,   'grit': .65,
              'why': 'fines and road base take the step and give nothing '
                     'back - the sound of a yard that raises dust'},
}
# every floor PATTERN in the surfaces registry, and every ground RECIPE in
# the world registry, maps to exactly one family - asserted below, so a new
# finish or a new recipe cannot land without someone deciding how it sounds
FLOOR_STEP = {
    'slab': 'hard', 'smooth': 'hard', 'tile': 'hard', 'brick': 'hard',
    # a ground and polished slab, a terrazzo and a shotcrete invert are all
    # hard floors: what differs is the light off them, not the step
    'polish': 'hard', 'terrazzo': 'hard', 'gunite': 'hard', 'trench': 'hard',
    'broom': 'grit', 'speckle': 'grit',
    # a rammed moulding-sand floor takes the boot the way loose ground does
    'flake': 'grit', 'sand': 'grit',
    # a track bed is the one floor in the catalogue that is loose stone
    'ballast': 'shard',
    'checker': 'metal', 'grate': 'metal',
    # tread plate, a slotted cast-iron table, a perforated tile and a
    # sealed plate deck all ring: they are steel underfoot
    'diamond': 'metal', 'tslot': 'metal', 'perf': 'metal', 'plate': 'metal',
    'block': 'wood', 'plank': 'wood',
}
GROUND_STEP = {
    # laid, hard-troweled or rolled: a slab is a slab
    'asphalt': 'hard', 'concrete': 'hard',
    'salt-slab': 'hard', 'hardstand': 'hard',
    # angular stone that grinds under a boot
    'gravel': 'grit', 'levee': 'grit',
    'ballast': 'grit', 'basalt': 'grit', 'limerock': 'grit',
    # brittle and hollow: it cracks rather than grinds
    'shell': 'shard', 'slag': 'shard', 'cinder': 'shard',
    # fines and road base, which give nothing back
    'caliche': 'dust', 'decomposed-granite': 'dust',
    # ground cover
    'grass': 'soft', 'sand': 'soft', 'upland': 'soft', 'marsh': 'soft',
    'prairie': 'soft', 'moss': 'soft',
    'mudflat': 'wet', 'water': 'wet',
}
_pats = {f['pattern'] for f in finishes_reg['catalogue'].values()}
assert not sorted(_pats - set(FLOOR_STEP)), (
    f'floor patterns with no step family: {sorted(_pats - set(FLOOR_STEP))}')
assert not sorted(set(FLOOR_STEP) - _pats), (
    f'step families for patterns no finish uses: {sorted(set(FLOOR_STEP) - _pats)}')
assert sorted(GROUND_STEP) == sorted(world_reg['ground']), (
    'GROUND_STEP must name every world ground recipe and no others')
_used = set(FLOOR_STEP.values()) | set(GROUND_STEP.values())
assert not sorted(_used - set(STEP_FAMILIES)), (
    f'unknown step family: {sorted(_used - set(STEP_FAMILIES))}')
assert not sorted(set(STEP_FAMILIES) - _used), (
    f'step family declared and never reachable: {sorted(set(STEP_FAMILIES) - _used)}')

# ------------------------------------------------------ kit and props ---
# Two packs declare what stands on the OUTSIDE of every hall (kit/) and
# INSIDE every room (props/): recipes of boxes and cylinders, a wall and a
# run to hang each on, a count rule, and a budget read from the scene
# harness. Both registries said in their own honesty blocks that nothing
# they declared had been drawn. The page reads them now - the slices below
# go on the wire, the prose stays in the registries - and draws them in
# kitDress() and placeRoomProps().
#
# The kit's run formulas (how many metres a "frontage" or an "eaves_run"
# is) are the kit builder's own RUNS table. They are READ out of
# kit/build.py rather than restated: the same six lambdas the registry
# budgeted with become the six arrow functions the page places with, so
# the metres cannot drift between the prediction and the drawing.
_kit_build_src = (ROOT / 'kit/build.py').read_text()
_kit_runs_m = re.search(r'\nRUNS = \{(.*?)\n\}', _kit_build_src, re.S)
assert _kit_runs_m, 'kit/build.py no longer declares its RUNS table'
KIT_RUNS = dict(re.findall(r"'([a-z_]+)':\s*lambda w, d: ([\w\s*+()]+),",
                           _kit_runs_m.group(1)))
assert set(KIT_RUNS) == set(kit_reg['vocabulary']['runs']), (
    'kit/build.py RUNS and kit.json vocabulary.runs disagree: '
    f'{sorted(set(KIT_RUNS) ^ set(kit_reg["vocabulary"]["runs"]))}')
for _k, _expr in KIT_RUNS.items():
    assert re.fullmatch(r'[wd\d\s*+()]+', _expr), (
        f'kit run {_k}: {_expr!r} is not plain arithmetic in w and d that '
        'the page can run as written')
KIT_RUNS_JS = ', '.join(f'{k}: (w, d) => {e.strip()}' for k, e in KIT_RUNS.items())

# THE HALL'S DRAW-CALL CEILING IS READ, NOT TYPED.
#
# web/eval_scene.mjs holds the hall view to its measured baseline plus a
# stated headroom, and until now that ceiling lived only in the eval: the
# page drew whatever it drew and found out afterwards, in a browser nobody
# runs on every change. Eleven halls were over it and the suite was green.
#
# So the number travels INTO the page, out of the eval's own source rather
# than typed beside it, and buildHall() prices itself against it while it
# builds. A hall that would draw more than the view is scored on throws
# instead of opening - see priceHall(). One truth, in web/eval_scene.mjs.
_eval_src = (ROOT / 'web/eval_scene.mjs').read_text()
_eb = re.search(r'hall:\s*\{\s*calls:\s*([\d_]+)', _eval_src)
assert _eb, 'web/eval_scene.mjs no longer states a measured hall call baseline'
_eh = re.search(r'const CALL_HEADROOM = ([\d.]+);', _eval_src)
assert _eh, 'web/eval_scene.mjs no longer states its draw-call headroom'
HALL_CALL_BASE = int(_eb.group(1).replace('_', ''))
HALL_CALL_CEILING = round(HALL_CALL_BASE * float(_eh.group(1)))

compliance_reg = json.load(open(ROOT / 'compliance/registry/compliance.json'))
evals_reg = json.load(open(ROOT / 'evals/registry/evals.json'))
venue_reg = json.load(open(ROOT / 'venue/registry/venue.json'))

# ------------------------------------------------ CAMPUS QUEST LAYER ------
# Side quests, treasures and easter eggs in the walkable campus. Play only:
# nothing here enters a completion record (campus3d.play says so on the
# page). Every gate is a lesson id read from lessons/registry/lessons.json,
# every quote is read from the registry it names - compliance placards,
# the curriculum eval's own limit sentence, the measured venue's counts -
# and a missing field is a KeyError here, never a default.
#
# INTEGRATION HOOK (QUEST_CONTRACT v1): quests/registry/quests.json is owned
# by QUESTS. Once it and web/questkit.py exist, every id below must resolve
# in it with the same world, and the page carries quest_js("campus") after
# its main script. Until then the page's own glue (questFind/questCheck in
# QUEST3D_JS) shows finds for the visit and fails closed on every gate.
QUEST_REG_PATH = ROOT / 'quests/registry/quests.json'
QUESTS_WIRED = QUEST_REG_PATH.exists() and (HERE / 'questkit.py').exists()
sys.path.insert(0, str(HERE))
from questkit import quest_js, QUEST_CSS   # noqa: E402 - the quest contract's helper
assert QUESTS_WIRED, ('quest layer: quests/registry/quests.json and web/questkit.py are the quest '
                      'contract this page consumes; one of them is missing')
_qreg = {q['id']: q for q in json.load(open(QUEST_REG_PATH))['quests']}
_label_strand = {d['label']: s for s, d in ROOM_DEFS.items()}
_lay_of = {h['slug']: h['lay'] for h in HALLS}
_lay_strands = [{r['strand'] for r in lay} for _, lay in LAY_LIST]
# side quests are CONSUMED from the registry exactly as QUESTS wrote them:
# a hall quest stands in the room its `place` names, a seat quest at the
# yard seat its `place` names; the gate is the registry's own `requires`
_q_hall, _q_seat = {}, {}
for _q in _qreg.values():
    if _q['kind'] != 'side':
        continue
    if _q['world'].startswith('hall:'):
        _sg = _q['world'][5:]
        _st = _label_strand[_q['place']]
        assert _st in _lay_strands[_lay_of[_sg]], (
            f'quest layer: {_q["id"]} stands in {_q["place"]}, a room hall {_sg} does not lay out')
        _q_hall[_sg] = {'id': _q['id'], 'lessons': _q['requires']['lessons'],
                        'strand': _st, 'title': _q['title'], 'unlock': _q['unlock_text']}
    elif _q['world'] == 'campus' and _q['id'].startswith('side-seat-'):
        assert _q['place'] in sims_reg['sims'], f'quest layer: {_q["id"]} names no sim seat'
        _q_seat[_q['place']] = {'id': _q['id'], 'lessons': _q['requires']['lessons'],
                                'title': _q['title'], 'unlock': _q['unlock_text']}
assert _q_hall and _q_seat, 'quest layer: the registry carries no hall or seat side quests'
_q_treasure = {}
for _sg in sorted(_q_hall):
    # the treasure sits in a room whose PPE placard the compliance ledger
    # records as hung - a hazard room first - and reads that placard back
    _strands = _lay_strands[_lay_of[_sg]]
    _rooms = compliance_reg['halls'][_sg]['rooms']
    _hung = [s for s in _rooms if _rooms[s]['placard']['hung'] and s in _strands]
    assert _hung, f'quest layer: compliance records no hung placard in a laid-out room of {_sg}'
    _pick = sorted(_hung, key=lambda s: (not _rooms[s]['hazard_room'], s))[0]
    _q_treasure[_sg] = {'id': f'treasure-placard-{_sg}', 'strand': _pick,
                        'items': _rooms[_pick]['placard']['items'],
                        'hazard_room': _rooms[_pick]['hazard_room'],
                        'src': f'compliance/registry/compliance.json halls.{_sg}.rooms.{_pick}.placard.items'}
# campus greens: one treasure per campus, each quoting one module verbatim
_GREEN_QUOTES = [
    {'mod': 'evals', 'src': 'evals/registry/evals.json limit.sentence (quoted from '
     + evals_reg['limit']['quoted_from'] + ')', 'text': evals_reg['limit']['sentence']},
    {'mod': 'venue', 'src': 'venue/registry/venue.json counts, source.tier, honesty.a_box_is_not_a_room',
     'text': (f"contents_meshes {venue_reg['counts']['contents_meshes']} · "
              f"contents_clusters {venue_reg['counts']['contents_clusters']} · "
              f"floor_plates {venue_reg['counts']['floor_plates']} · tier {venue_reg['source']['tier']} — "
              + venue_reg['honesty']['a_box_is_not_a_room'].split('. ')[0] + '.')},
    {'mod': 'compliance', 'src': 'compliance/registry/compliance.json honesty.is_not',
     'text': 'The compliance ledger is not ' + ', not '.join(compliance_reg['honesty']['is_not']) + '.'},
]
_q_green = {k: {'id': f'treasure-green-{k}', **_GREEN_QUOTES[i % len(_GREEN_QUOTES)]}
            for i, k in enumerate(sorted(campuses_reg))}
# the secret room sits behind the back partition of the first hall on the
# flagship that has a lesson - chosen by rule, not by hand
_egg_hall = next(sg for sg in campuses_reg['treasure-island']['halls'] if sg in _q_hall)
QUEST3D = {
    'hall': _q_hall, 'treasure': _q_treasure, 'seat': _q_seat, 'green': _q_green,
    'eggs': {
        'konami': 'egg-konami-sky',             # the konami code: a meteor shower across the sky
        'partition': 'egg-secret-partition',    # a gem behind a hall's back partition
        'advisor': 'egg-advisor-hidden-line',   # the same advisor greeted three times running
        'placard': 'egg-brand-placard-clicks',  # the academy's name plate clicked seven times
        'night': 'egg-night-owl',               # the hour set to night inside a hall
        'typed': 'egg-typed-solidarity',        # the word solidarity typed in the scene
    },
    'eggHall': _egg_hall,
    'advisorLine': ('AUTHORED easter-egg line, not advice: "You came back three times. '
                    'On a real job that is called asking again, and it is always allowed."'),
    'placardClicks': 7,
    'typedWord': 'solidarity',
}
QUEST3D_IDS = ([v['id'] for v in _q_hall.values()] + [v['id'] for v in _q_treasure.values()]
               + [v['id'] for v in _q_seat.values()] + [v['id'] for v in _q_green.values()]
               + list(QUEST3D['eggs'].values()))
assert len(QUEST3D_IDS) == len(set(QUEST3D_IDS)), 'quest layer: duplicate quest ids'
assert all(re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', q) for q in QUEST3D_IDS), (
    'quest layer: a quest id is not kebab-case')
# Treasures and eggs are this page's own finds. Each one QUESTS has put in
# the registry is live (the engine records it); one not yet registered is
# PENDING - it still stands and still opens its panel, but no call reaches
# the engine with an id it would refuse. A registered id must agree on its
# world and kind; the pending list is printed at build time, never hidden.
_want_world = {v['id']: f'hall:{sg}' for sg, v in _q_treasure.items()}
_want_world.update({v['id']: 'campus' for v in _q_green.values()})
_want_world.update({v: 'campus' for v in QUEST3D['eggs'].values()})
for _id, _w in _want_world.items():
    if _id in _qreg:
        assert _qreg[_id]['world'] == _w, f'quest layer: {_id} is {_qreg[_id]["world"]} in the registry, {_w} here'
        assert _qreg[_id]['kind'] in ('treasure', 'egg'), f'quest layer: {_id} is not findable in the registry'
QUEST3D['pending'] = sorted(i for i in _want_world if i not in _qreg)

# --------------------------------------------------- simulated tasks -------
# TASK_CONTRACT v1: tasks/registry/tasks.json is the one list of simulated
# tasks the app can launch. The 3D page renders the current campus's share:
# a gem in the quest pool over every place that has tasks, and a Tasks panel
# (kind filter, launch links, linked lessons). Every count is the length of
# a list read out of the registry, and the per-campus totals are held to the
# registry's own `counts.by_campus` here, so the page cannot drift from it.
TASKS_REG_PATH = ROOT / 'tasks/registry/tasks.json'
assert TASKS_REG_PATH.exists(), 'task layer: tasks/registry/tasks.json (TASK_CONTRACT v1) is missing'
_treg = json.load(open(TASKS_REG_PATH))
_resto_reg = json.load(open(ROOT / 'restoration/registry/restoration.json'))
_resto_campus = {s_['id']: s_['campus'] for s_ in _resto_reg['sites']}
_TASK_PLACE_KINDS = ('hall', 'campus', 'restoration-site', 'wilds-site')


def _task_href(h):
    # repo-root-relative in the registry; this page lives in web/
    if h is None:
        return None
    assert not h.startswith(('/', 'http:', 'https:')), f'task layer: launch href {h} is not repo-relative'
    return h[4:] if h.startswith('web/') else '../' + h


TASK3D = {'practice': _treg['honesty']['practice'],
          'requires': _treg['honesty']['requires'],
          'kinds': sorted(_treg['kinds']),
          # every campus the page can open has a list, empty when the
          # registry puts nothing there - so the page never guesses one
          'campuses': {ck: [] for ck in campuses_reg}}
for _t in _treg['tasks']:
    _pl = _t['place']
    _ck = _pl['campus']
    if _pl['kind'] == 'space':
        assert _ck is None, f'task layer: space task {_t["id"]} names a campus'
        continue                       # a space belongs to no campus this page draws
    assert _pl['kind'] in _TASK_PLACE_KINDS, f'task layer: {_t["id"]} stands at a {_pl["kind"]}, which this page does not place'
    assert _ck in campuses_reg, f'task layer: {_t["id"]} names campus {_ck}, which this page cannot open'
    assert _t['kind'] in _treg['kinds'], f'task layer: {_t["id"]} is of undeclared kind {_t["kind"]}'
    if _pl['kind'] == 'hall':
        assert _pl['id'] in campuses_reg[_ck]['halls'], f'task layer: hall {_pl["id"]} is not on campus {_ck}'
    elif _pl['kind'] == 'campus':
        assert _pl['id'] == _ck, f'task layer: campus task {_t["id"]} names {_pl["id"]} but campus {_ck}'
    elif _pl['kind'] == 'restoration-site':
        assert _resto_campus[_pl['id']] == _ck, f'task layer: restoration site {_pl["id"]} is not on campus {_ck}'
    for _lid in _t['requires']:
        assert _lid in lessons_reg['lessons'], f'task layer: {_t["id"]} links lesson {_lid}, which the lessons registry lacks'
    _ln = _t['launch']
    _row = {'id': _t['id'], 'title': _t['title'], 'kind': _t['kind'],
            'place': {'kind': _pl['kind'], 'id': _pl['id']},
            'href': _task_href(_ln['href']), 'requires': _t['requires'],
            'provenance': _t['provenance'], 'source': _t['source']}
    if _ln['href'] is None:
        _row['why'] = _ln['why']
    else:
        _row['lands'] = _ln['lands']
    # a seat that opens at a hall on ANOTHER campus says so on the card
    # (tasks/registry launch.via) - the learner is never moved silently
    if 'via' in _ln:
        _v = _ln['via']
        assert _v['campus'] != _ck, f'task layer: {_t["id"]} via names its own campus {_ck}'
        _row['via'] = {'hall': _v['hall'], 'campus': _v['campus'],
                       'hall_name': _v['hall_name'], 'campus_name': _v['campus_name']}
    TASK3D['campuses'][_ck].append(_row)
for _ck, _rows in TASK3D['campuses'].items():
    if not _rows:
        assert _ck not in _treg['counts']['by_campus'], f'task layer: the registry counts tasks on {_ck} but none were read'
        continue
    assert len(_rows) == _treg['counts']['by_campus'][_ck], (
        f'task layer: {len(_rows)} tasks read for {_ck}, the registry counts {_treg["counts"]["by_campus"][_ck]}')
assert sum(len(v) for v in TASK3D['campuses'].values()) + _treg['counts']['by_place_kind']['space'] == _treg['counts']['tasks'], (
    'task layer: tasks read do not add up to the registry total')
# the kind and "lands" labels are the tasks pack's own catalog keys
# (tasks.kind.<kind>, tasks.lands.<lands>), taken for exactly the values
# the registry uses - a value with no key in a locale stops the build
_task_keys = ([f'tasks.kind.{k}' for k in TASK3D['kinds']]
              + sorted({f'tasks.lands.{r["lands"]}' for v in TASK3D['campuses'].values()
                        for r in v if 'lands' in r}))
for _f in sorted((ROOT / 'i18n/locales').glob('*.json')):
    _c = json.load(open(_f))
    for _k in _task_keys:
        assert _k in _c['strings'], f'task layer: locale {_c["locale"]} has no {_k}'
        I18N[_c['locale']]['strings'][_k] = _c['strings'][_k]
# the pool holds every gem one view can stand: seat markers + the green
# treasure + one task gem per place + the sixteen meteors. Checked here,
# because questWrite() silently stops at QCAP and a cut gem would be a
# place whose tasks cannot be clicked.
QCAP3D = 128
_task_places = max(len({(r['place']['kind'], r['place']['id']) for r in v
                        if r['place']['kind'] != 'wilds-site'})
                   for v in TASK3D['campuses'].values())
assert len(_q_seat) + 1 + _task_places + 16 <= QCAP3D, (
    f'task layer: {len(_q_seat)} seats + 1 green + {_task_places} task places + 16 meteors overflow the pool of {QCAP3D}')

# CUSTOM-SPACE-WALK BEGIN (wave 22): the custom spaces (spaces/registry), drawn on request by ?space=<id>&hall=<slug>.
# Read whole and fail closed: a hall the page does not lay out, a prop or furniture id the page's prop table
# does not hold, or a space whose walk block lacks a serving hall stops the build by name. The page draws only
# what the registry declares; placement (centred in the room) is AUTHORED and stated on the page.
_sp_reg = json.load(open(ROOT / 'spaces/registry/spaces.json'))
_sp_slugs = {h['slug'] for h in HALLS}
_sp_props = {p['id'] for p in props_reg['props']} | {q['id'] for q in INTERIOR_KIT['pieces']}
SPACES_3D = {'param': _sp_reg['walk_param'], 'floorY': 0.41, 'spaces': {}}
for _s in _sp_reg['spaces']:
    _where = f"spaces/registry/spaces.json#{_s['id']}"
    assert [w['hall'] for w in _s['walk']['halls']] == [u['slug'] for u in _s['unions']], f'{_where}: walk halls are not its unions'
    for _w in _s['walk']['halls']:
        assert _w['hall'] in _sp_slugs, f"{_where}: hall {_w['hall']} is not a hall this page lays out"
        assert _w['reachable'] is True, f"{_where}: {_w['hall']} is not reachable"
    for _it in _s['items']:
        if _it['kind'] in ('prop', 'furniture'):
            assert _it['id'] in _sp_props, f"{_where}: {_it['kind']} {_it['id']} is not in the page's prop table"
    SPACES_3D['spaces'][_s['id']] = {
        'id': _s['id'], 'title': _s['title'], 'purpose': _s['purpose'], 'strand': _s['strand'],
        'w': _s['footprint_m']['w'], 'd': _s['footprint_m']['d'], 'floor': _s['floor']['color'],
        'halls': [w['hall'] for w in _s['walk']['halls']],
        'orient': {w['hall']: w['orient'] for w in _s['walk']['halls']},
        'route': {w['hall']: w['route'] for w in _s['walk']['halls']},
        'ppe': _s['ppe']['required'],
        'items': [{'k': i['kind'], 'id': i['id'], 'name': i['name'], 'x': i['x'], 'y': i['y'], 'r': i['rotation'],
                   'fp': ([i['footprint']['w'], i['footprint']['d']] if i['footprint'] else None)} for i in _s['items']],
    }
SPACES_JS = r"""/* CUSTOM-SPACE-WALK: the custom training spaces, drawn into the room of their strand.
   A space is an AUTHORED declaration (spaces/authored), composed only from this bundle's own assets and fitted
   to the room web/interiors.py lays out for its strand in every serving hall. ?space=<id>&hall=<slug> opens the
   hall and draws the space in that room, in place of the room's stock props. A prop or a piece of furniture is
   drawn from its registry recipe through the page's own prop path (pooled or instanced, solid where the registry
   gives a footprint); a seat, station, crib or sign has no footprint or recipe in its registry, so it stands as a
   marker pad and a post, and is NOT solid. The footprint is centred in the room; no dimension is a measurement
   of a real venue. */
const SP3 = D.spaces3d;
let spStat = null, spPool = null, spFloorMat = null;
const SP_PAD = { seat: ['steel', 1.2], station: ['post', 1.4], crib: ['wood', 1.0], sign: ['paint', 1.8] };
const spaceWanted = (hallSlug, strand) =>
  (spaceActive && spaceActive.hall === hallSlug && SP3.spaces[spaceActive.id].strand === strand)
    ? SP3.spaces[spaceActive.id] : null;
function spaceReset() { spStat = null; spPool = new Map(); }
/* A declared item may stand in a doorway (the declaration knows nothing of where the plan cuts its doors), and a
   solid there would seal the rooms behind it. The doorway lanes of the room - each opening, a body width wider each
   side and two metres deep - are found from the same cuts the partitions were drawn around, and a piece whose
   footprint reaches one is drawn all the same but is not solid. Counted, and said on the panel. */
function spaceLanes(doors, rx, rz, rw, rd) {
  const x0 = rx - rw / 2, x1 = rx + rw / 2, zF = rz - rd / 2, zB = rz + rd / 2, L = 2.0, M = BODY_R + .1;
  const out = [];
  for (const [c, d] of doors.get('x@' + x0.toFixed(2)) || []) if (d > zF && c < zB) out.push([x0, x0 + L, Math.max(c - M, zF), Math.min(d + M, zB)]);
  for (const [c, d] of doors.get('x@' + x1.toFixed(2)) || []) if (d > zF && c < zB) out.push([x1 - L, x1, Math.max(c - M, zF), Math.min(d + M, zB)]);
  for (const [c, d] of doors.get('z@' + zF.toFixed(2)) || []) if (d > x0 && c < x1) out.push([Math.max(c - M, x0), Math.min(d + M, x1), zF, zF + L]);
  for (const [c, d] of doors.get('z@' + zB.toFixed(2)) || []) if (d > x0 && c < x1) out.push([Math.max(c - M, x0), Math.min(d + M, x1), zB - L, zB]);
  return out;
}
function spaceStand(h, r, sp, rx, rz, rw, rd, doors) {
  const lanes = spaceLanes(doors, rx, rz, rw, rd);
  const turned = sp.orient[h.slug] === 'transposed';
  const dw = turned ? sp.d : sp.w, dd = turned ? sp.w : sp.d;
  const x0 = rx - dw / 2, z0 = rz - dd / 2, y0 = SP3.floorY;
  spStat = { id: sp.id, hall: h.slug, strand: r.strand, label: r.label, turned,
             room: { x0: rx - rw / 2, x1: rx + rw / 2, z0: rz - rd / 2, z1: rz + rd / 2, rx, rz },
             footprint: { x0, x1: x0 + dw, z0, z1: z0 + dd },
             drawn: { prop: 0, furniture: 0 }, markers: 0, solids: 0, ghosts: 0, lanes: lanes.length, tris: 0 };
  // the space's own floor finish, one thin slab over the room's floor: unmarked, so it is freed with the hall
  spFloorMat = new THREE.MeshStandardMaterial({ color: new THREE.Color(sp.floor), roughness: .85 });
  const slab = new THREE.Mesh(boxGeo(dw, .03, dd), spFloorMat);
  slab.position.set(rx, y0 - .015, rz); slab.receiveShadow = true; slab.name = 'space-floor-' + sp.id;
  hallGroup.add(slab);
  const pose = new THREE.Matrix4();
  for (const it of sp.items) {
    const hx = x0 + (turned ? it.y : it.x), hz = z0 + (turned ? it.x : it.y);
    const deg = (it.r + (turned ? 90 : 0)) % 360;
    if (it.k === 'prop' || it.k === 'furniture') {
      const p = PROP_BY_ID.get(it.id);
      if (!p) throw new Error('space ' + sp.id + ' places ' + it.id + ', which the prop table does not hold');
      pose.makeRotationY(deg * Math.PI / 180).setPosition(hx, 0, hz);   // a recipe carries its own base_y_m
      if (p.merges === 'pooled')
        (propPool.get(propMat(p.material)) ?? propPool.set(propMat(p.material), []).get(propMat(p.material)))
          .push(propGeo(p).clone().applyMatrix4(pose));
      else if (p.merges === 'instanced')
        (propInst.get(p.id) ?? propInst.set(p.id, []).get(p.id)).push(pose.clone());
      else throw new Error('space prop ' + p.id + ' asks to merge as ' + p.merges);
      spStat.drawn[it.k]++; spStat.tris += p.tris;
      if (it.fp) {
        const fw = (turned ? it.fp[1] : it.fp[0]) / 2, fd = (turned ? it.fp[0] : it.fp[1]) / 2;
        if (lanes.some(([xa, xb, za, zb]) => hx + fw > xa && hx - fw < xb && hz + fd > za && hz - fd < zb)) spStat.ghosts++;
        else { wallRect(hx, hz, fw, fd); spStat.solids++; }
      }
    } else {
      const [mname, ph] = SP_PAD[it.k];
      const m2 = mat[mname];
      const pad = new THREE.BoxGeometry(1, .03, 1).translate(hx, y0 + .015, hz);
      const post = new THREE.BoxGeometry(.12, ph, .12).translate(hx, y0 + ph / 2, hz);
      (spPool.get(m2) ?? spPool.set(m2, []).get(m2)).push(pad, post);
      spStat.markers++;
    }
  }
  const lb = label(sp.title, 'AUTHORED space', .3, { kind: 'route' });
  lb.position.set(rx, 2.7, rz); hallGroup.add(lb);
}
function spaceFlush(g) {
  if (spPool && spPool.size) flushParts(spPool, g);
  spPool = null;
  spacePanel();
}
// the panel: what this space is, where it stands, how a walker gets there, and what it is not
function spacePanel() {
  let el = document.getElementById('spacePanel');
  const sp = spStat && SP3.spaces[spStat.id];
  if (!sp) { if (el) el.style.display = 'none'; return; }
  if (!el) {
    el = document.createElement('div'); el.id = 'spacePanel';
    el.setAttribute('role', 'region'); el.setAttribute('aria-label', 'Custom training space');
    Object.assign(el.style, { position: 'fixed', right: '16px', top: '168px', maxWidth: 'min(320px, calc(100vw - 32px))', maxHeight: 'calc(100vh - 190px)', overflowY: 'auto',
      zIndex: 20, padding: '10px 12px', borderRadius: '8px', background: 'rgba(12,17,19,.88)', color: '#E8EDEC',
      font: '12px/1.45 system-ui, sans-serif', border: '1px solid rgba(232,237,236,.25)' });
    document.body.appendChild(el);
  }
  el.style.display = '';
  el.textContent = '';
  const add = (tag, text, css) => { const n2 = document.createElement(tag); n2.textContent = text; if (css) n2.style.cssText = css; el.appendChild(n2); return n2; };
  add('div', 'AUTHORED space · ' + sp.title, 'font-weight:700;font-size:13px');
  add('div', sp.purpose, 'margin:4px 0');
  const via = sp.route[spStat.hall].map((s2) => D.i18n[loc].strands[s2] ?? s2).join(' → ');
  add('div', 'Stands in the ' + spStat.label + ' of ' + hallRec.name + '. From the open front: ' + via + '.');
  add('div', spStat.drawn.prop + ' props and ' + spStat.drawn.furniture + ' furniture pieces drawn from their recipes; '
    + spStat.markers + ' seats, stations, cribs and signs stand as marker pads (not solid).', 'margin-top:4px');
  if (spStat.ghosts) add('div', spStat.ghosts + ' of them stand in a doorway lane and are not solid, so the rooms behind them stay reachable.', 'margin-top:4px');
  add('div', 'PPE (derived): ' + sp.ppe.join(', ') + '.', 'margin-top:4px');
  add('div', 'A declared proposal, not a measured venue.', 'margin-top:4px;opacity:.8');
  const a = add('a', 'All custom spaces', 'display:inline-block;margin-top:6px;color:#8fd4dc');
  a.href = 'trade_craft_spaces.html';
}
function spaceFocus() {
  if (!spStat || view !== 'hall') return;
  const R = spStat.room;
  controls.target.set(R.rx, 1, R.rz);
  camera.position.set(R.rx, 13, R.z0 - 9);
  controls.update();
}
window.__tc3dSpace = () => spStat && {
  id: spStat.id, hall: spStat.hall, strand: spStat.strand, label: spStat.label, turned: spStat.turned,
  drawn: { ...spStat.drawn }, markers: spStat.markers, solids: spStat.solids, ghosts: spStat.ghosts, lanes: spStat.lanes, tris: spStat.tris,
  room: { ...spStat.room }, footprint: { ...spStat.footprint },
  walkerRoom: curRoom ? curRoom.strand : null, route: SP3.spaces[spStat.id].route[spStat.hall].slice() };
// a harness (and the spaces page's own links, by URL) can open any declared space in any hall that serves it
window.__tc3dSpaceLoad = (id, hall) => {
  const sp = Object.hasOwn(SP3.spaces, id) ? SP3.spaces[id] : null;
  if (!sp || !sp.halls.includes(hall)) throw new Error('no space ' + id + ' in hall ' + hall);
  spaceActive = { id, hall };
  showHall(hall);
  spaceFocus();
  return window.__tc3dSpace();
};
/* A walker, not a teleport: from the spot walkSpawn() gives (outside the open front) to the middle of the space's
   room, by a route found over the hall's real solids (the ones walkStep pushes the body out of, space items
   included), driven through walkStep itself. Reports every room entered, in order, and whether the walker stands
   in the space's room at the end. */
window.__tc3dSpaceWalk = (maxSeconds = 240, cell = .4) => {
  if (view !== 'hall' || !spStat || !hallSolids.length) return { skipped: 'no space in a hall' };
  const DEP = hallRec.depth * U, W = 12 * U, rects = hallSolids[0].rects;
  let margin = .15;       // the route keeps this far clear of what walkStep would push against; narrowed only if no cell of the room is reached
  const blocked = (x, z) => rects.some((b) => Math.abs(x - b.u) < b.hw + BODY_R + margin && Math.abs(z - b.v) < b.hd + BODY_R + margin);
  const nx = Math.floor(W / cell), nz = Math.floor((DEP + 30) / cell), z00 = -DEP / 2 - 28;
  const cellAt = (i, j) => [-W / 2 + (i + .5) * cell, z00 + (j + .5) * cell];
  const idx = (x, z) => [Math.floor((x + W / 2) / cell), Math.floor((z - z00) / cell)];
  const [sx, sz] = walkSpawn();
  const R = spStat.room;
  const goal = [R.rx, R.rz];
  // flood from where the walker stands, over every free cell, then take the reached cell of the room nearest its middle
  const [si, sj] = idx(sx, sz);
  let prev, q, best = null;
  for (const mg of [.15, .05, 0]) {
  margin = mg;
  prev = new Int32Array(nx * nz).fill(-2); prev[sj * nx + si] = -1;
  q = [sj * nx + si];
  for (let h2 = 0; h2 < q.length; h2++) {
    const k = q[h2], i = k % nx, j = (k - i) / nx;
    for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const i2 = i + di, j2 = j + dj;
      if (i2 < 0 || j2 < 0 || i2 >= nx || j2 >= nz) continue;
      const k2 = j2 * nx + i2;
      if (prev[k2] !== -2) continue;
      const [x, z] = cellAt(i2, j2);
      if (blocked(x, z)) continue;
      prev[k2] = k; q.push(k2);
    }
  }
  best = null;
  for (const k of q) {
    const [x, z] = cellAt(k % nx, (k - k % nx) / nx);
    if (x < R.x0 + .5 || x > R.x1 - .5 || z < R.z0 + .5 || z > R.z1 - .5) continue;
    const d2 = (x - goal[0]) ** 2 + (z - goal[1]) ** 2;
    if (!best || d2 < best[0]) best = [d2, k % nx, (k - k % nx) / nx];
  }
  if (best) break;
  }
  if (!best) return { reached: false, why: 'no cell of the room is reachable over the solids', rooms: [], flooded: q.length, margin };
  const [, gi, gj] = best;
  const cells = [];
  for (let k = gj * nx + gi; k >= 0; k = prev[k]) cells.push(k);
  cells.reverse();
  // way-points: every cell of the route (a chord across a corner could meet a jamb)
  const pts = cells.map((k) => cellAt(k % nx, (k - k % nx) / nx));
  const p0 = xrRig.position.clone(), r0 = xrRig.rotation.y;
  const wasKeys = { ...keys }, wasF = wkF, wasS = wkS, wasRoom = curRoom;
  const wasSilent = wkSilent; wkSilent = true;
  xrRig.position.set(sx, EYE_H, sz); camera.rotation.set(0, 0, 0); xrRig.updateMatrixWorld(true);
  wkF = wkS = 0;
  for (const k of Object.keys(keys)) delete keys[k];
  keys.KeyW = true;
  const dt = 1 / 60, cap = Math.round(maxSeconds / dt), rooms = [];
  let steps = 0, breaches = 0, wp = 0;
  while (wp < pts.length && steps < cap) {
    const dx = pts[wp][0] - xrRig.position.x, dz = pts[wp][1] - xrRig.position.z;
    if (Math.hypot(dx, dz) < .25) { wp++; continue; }
    xrRig.rotation.y = Math.atan2(-dx, -dz);
    xrRig.updateMatrixWorld(true);
    walkStep(dt); steps++;
    const x = xrRig.position.x, z = xrRig.position.z;
    for (const b of rects) if (Math.abs(x - b.u) < b.hw && Math.abs(z - b.v) < b.hd) { breaches++; break; }
    const cr = curRoom ? curRoom.strand : null;
    if (cr && rooms[rooms.length - 1] !== cr) rooms.push(cr);
  }
  const end = curRoom ? curRoom.strand : null;
  const out = { reached: end === spStat.strand && wp >= pts.length, end, rooms, steps, breaches, waypoints: pts.length, at: wp, margin,
                seconds: +(steps * dt).toFixed(1), x: +xrRig.position.x.toFixed(2), z: +xrRig.position.z.toFixed(2) };
  for (const k of Object.keys(keys)) delete keys[k];
  Object.assign(keys, wasKeys);
  xrRig.position.copy(p0); xrRig.rotation.y = r0; wkF = wasF; wkS = wasS; wkSilent = wasSilent; curRoom = wasRoom;
  return out;
};
"""
# CUSTOM-SPACE-WALK END
DATA = json.dumps({
    'quest3d': QUEST3D,
    'tasks3d': TASK3D,
    'districts': {k: {'name': d['name'], 'halls': d['halls'], 'hue': HUES[k]}
                  for k, d in districts_reg.items()},
    'campuses': campuses_reg,
    'campusplan': CAMPUSPLAN,
    'tqStations': TQ_STATIONS,
    'geo': {'campuses': {k: {'lat': v['lat'], 'lng': v['lng']}
                         for k, v in geo_reg['campuses'].items()},
            'routes': geo_reg['routes_km'],
            'anchors': {k: [{'name': a['name'], 'km': a['km'],
                             'bearing_deg': a['bearing_deg']} for a in lst]
                        for k, lst in geo_reg['anchors'].items()},
            # city-layer placements: true east/north km offsets from the
            # campus point, equirectangular at the campus latitude
            'cityPois': {
                ck: [{'name': a['name'],
                      'e': round((a['lng'] - geo_reg['campuses'][ck]['lng'])
                                 * 111.32 * math.cos(math.radians(
                                     geo_reg['campuses'][ck]['lat'])), 2),
                      'n': round((a['lat'] - geo_reg['campuses'][ck]['lat'])
                                 * 110.574, 2),
                      'km': a['km'], 'bearing': a['bearing_deg'],
                      'lat': a['lat'], 'lng': a['lng'],
                      'src': a['source'], 'prov': a['provenance'],
                      'blurb': a.get('blurb', ''),
                      'bp': a.get('blurb_provenance', '')}
                     for a in geo_reg['anchors'][ck]]
                for ck in geo_reg.get('city', {})}},
    'finMaps': [m for _, m in FIN_MAPS],
    'finIdx': FIN_IDX,
    'roomDefs': ROOM_DEFS,
    'layouts': [lay for _, lay in LAY_LIST],
    'finCat': finishes_reg['catalogue'],
    'step': {'fam': STEP_FAMILIES, 'floor': FLOOR_STEP, 'ground': GROUND_STEP},
    'wallCat': finishes_reg['wall_catalogue'],
    'wallMaps': [m for _, m in WALL_MAPS],
    'wallIdx': WALL_IDX,
    'baseCond': finishes_reg['base_conditions'],
    'condOver': {sl: {st: c for st, c in h['conditions'].items()
                      if c['hazards']}
                 for sl, h in finishes_reg['halls'].items()
                 if any(c['hazards'] for c in h['conditions'].values())},
    'halls': HALLS,
    'stations': {s['station_id']: {k: s[k] for k in (
        'station_id', 'name', 'hall', 'room', 'strand', 'tier',
        'lesson', 'checklist', 'doctrine', 'quiz')}
        for s in stations_reg['stations']},
    'yard': yard,
    # the ceiling the page prices itself against, read out of the eval that
    # scores it rather than restated here - see HALL_CALL_CEILING above
    'budget': {'hall_draw_calls': HALL_CALL_CEILING,
               'hall_calls_measured': HALL_CALL_BASE,
               'from': 'web/eval_scene.mjs'},
    'sims': {'sims': sims_reg['sims'], 'bindings': sims_reg['hall_bindings'],
             'honesty': sims_reg['honesty']['status'],
             'walkHonesty': sims_reg['honesty']['walkaround'],
             # the scripted reference operator: its closed level set and
             # its one SCRIPTED honesty line - each seat's own operator
             # metadata (guarantees, procedure) and shared yard layout
             # already travel inside sims_reg['sims'] above
             'operatorLevels': sims_reg['operator_levels'],
             'operatorHonesty': sims_reg['honesty']['operator']},
    'imagery': parcels_reg['imagery'],
    'recHonesty': parcels_reg['honesty'],
    # only what the page actually renders: the endpoint, the query template, and the one line of scope text the lookup button shows
    'elevation': trim(parcels_reg['elevation'], 'name', 'authority',
                      'licence', 'cite', 'cite_file', 'provenance',
                      'verified_from_build', 'verification_note',
                      'traps_guarded', 'id'),
    'tools': {'cribs': tools_reg['cribs'], 'drills': tools_reg['drills'],
              'drill': tools_reg['drill'],
              'honesty': tools_reg['honesty']['status']},
    # characters and apes travel as deltas against the locker defaults
    # (the registry keeps the full truth; the page inflates at boot)
    'avatars': {'sections': avatars_reg['sections'],
                'defaults': avatars_reg['defaults'],
                'characters': [
                    {**{k: c[k] for k in ('id', 'name', 'emoji', 'blurb')},
                     'd': {k: v for k, v in c['cfg'].items()
                           if avatars_reg['defaults'].get(k) != v}}
                    for c in avatars_reg['characters']],
                'tradeapes': {
                    **avatars_reg['tradeapes'],
                    'apes': [
                        {'hall': a['hall'], 'code': a['code'],
                         'district': a['district'], 'hue': a['hue'],
                         'd': {k: v for k, v in a['cfg'].items()
                               if k != 'crew'
                               and avatars_reg['defaults'].get(k) != v}}
                        for a in avatars_reg['tradeapes']['apes']]},
                'emotes': avatars_reg['emotes'],
                'guarantee': avatars_reg['guarantee']},
    'chapters': {'of': {slug: c['home']
                        for slug, c in chapters_reg['chapters'].items()},
                 'regions': {k: v['abbr']
                             for k, v in chapters_reg['regions'].items()},
                 'hosted': chapters_reg['hosted'],
                 'honesty': chapters_reg['honesty']['chapters']},
    'strandmods': strand_modules(),
    # the advisors who stand in the rooms: their look, where each one stands,
    # and the fixed list of questions each can answer. A `read` topic carries
    # only a binding - the page resolves it against the record that already
    # holds the fact, so nothing here is a second copy of one
    # the sky, the weather it is seen under, the ground it stands on and
    # the animals moving through it - every texture a recipe, never a file.
    # The page carries only what it RENDERS; the prose that explains each
    # record stays in the registry and reaches people through the wiki,
    # because a byte shipped to every learner should be one they can see
    'world': {'sky': trim(world_reg['sky'], 'note', 'placement', 'projection'),
              'weather': world_reg['weather'],
              'ground': trim(world_reg['ground'], 'where', 'name', 'why'),
              'fauna': trim(world_reg['fauna'], 'why', 'name', 'glyph'),
              'atmos': trim(world_reg['atmos'], 'character', 'ground_why'),
              # what each campus is BUILT of - facade pattern, envelope and
              # trim colours, roofline. `why` is prose for the reader and
              # stays out of the wire, like `character` above it.
              'fabric': trim(world_reg['fabric'], 'why')},
    # every sign in the world: its shape, its palette, its type and how it
    # reacts to being looked at - again, only the parts that are drawn
    'labels': {'shapes': trim(labels_reg['shapes'], 'draws', 'reads_as'),
               'palette': labels_reg['palette'],
               'type': trim(labels_reg['type'], 'note'),
               'kinds': trim(labels_reg['kinds'], 'what', 'provenance'),
               'focus': trim(labels_reg['focus'], 'contract', 'focus_rule'),
               # what yields to what when two signs cover each other. The
               # page needs the order and the two thresholds to DRAW the
               # rule; the paragraphs that argue for it are not rendered by
               # anything, so they stay in labels/registry/labels.json
               # where a reader checks them, exactly like `what` and
               # `reads_as` on the lines above
               'declutter': trim(labels_reg['declutter'],
                                 'rule', 'honest', 'measured')},
    # the training-data recorder: only what the page needs to build the
    # UI and the export envelope - the essays stay in the registry, read
    # from the wiki, exactly like the world and label packs
    'training': {'storage': training_reg['storage'],
                 # the page READS its sample interval and cap from here -
                 # the one declared pair, never a second hand-typed one
                 'trace': {'toggle_key': training_reg['trace']['toggle_key'],
                           'sample_hz': training_reg['trace']['sample_hz'],
                           'max_samples': training_reg['trace']['max_samples']},
                 # wave 20: the walk/placard dwell and what those episodes do and do not prove
                 'step_episodes': {'placard': {'dwell_ms': training_reg['step_episodes']['placard']['dwell_ms']},
                                   'proves': training_reg['step_episodes']['proves'],
                                   'does_not_prove': training_reg['step_episodes']['does_not_prove']},
                 'export_format': trim(training_reg['export_format'],
                     'consumer', 'not_a_demo_file', 'no_agent_trained'),
                 'kinds': trim(training_reg['episode_kinds'],
                     'granularity', 'what'),
                 # the lines actually shown in the records panel;
                 # device-local reuses the existing progress.local i18n
                 # string, and the rest stays registry+wiki only
                 'honesty': {k: training_reg['honesty'][k]
                             for k in ('schematic', 'not_scored',
                                       'orbis_pairing')}},
    # the Orbis prompt contract: text-only, built locally from the union
    # registry already shipped above - no key, no fetch, no second copy
    # of a hall's name or focus. See orbis/build.py for the full contract
    # this trims down to what the page's prompt builder actually needs.
    'orbis': {'model': orbis_reg['model']['id'],
              'template': orbis_reg['prompt_template'],
              'honesty': {k: orbis_reg['honesty'][k]
                          for k in ('synthetic_not_real', 'no_network_here',
                                    'every_module_covered')},
              # this panel only ever builds text - see D.orbis.runners for
              # the two real, separately-installed apps that actually
              # generate a clip. Deliberately just a path and a model id:
              # the full run command names REACTOR_API_KEY by NAME (an
              # instruction, not a value) for an operator's own terminal,
              # and this shipped page never names a key at all, anywhere -
              # each runner's own README carries that instruction instead
              'runners': [{'path': r['path'], 'model': r['model']}
                          for r in orbis_reg['runners']]},
    # the schools pack: the flipped-classroom model, grade bands and
    # proposed-district records this bundle already computes for the
    # wiki - trimmed to what the Schools panel actually renders, same
    # honesty text, no fact re-authored here
    'schools': {'stages': schools_reg['model']['stages'],
                'loop': schools_reg['model']['loop'],
                'bands': schools_reg['bands'],
                'districts': schools_reg['districts'],
                'units': schools_reg['units'],
                'honesty': {k: schools_reg['honesty'][k]
                            for k in ('districts', 'certification')}},
    'crews': {'crews': crews_reg['crews'], 'honesty': crews_reg['honesty'],
              'standing': crews_reg['standing']},
    # the day-night sky: fourteen phases with the sun's own elevation and
    # azimuth solved for this campus's latitude, the colours that go with
    # each, and how the six weather states already in world/ dress them.
    # The phases carry pointers into world/ rather than copies of it.
    # the real ground: Natural Earth's own coastline, rivers and lakes
    # around each campus in local metres, and the land/water mask derived
    # from them. The anchor is NOT shipped - geo/ already says where every
    # campus is, and a second copy of a coordinate is a second chance to
    # be wrong about it.
    'terrain': {
        'honesty': terrain_reg['honesty'],
        'counts': terrain_reg['counts'],
        'licence': terrain_reg['licence'],
        'source': terrain_reg['source'],
        'campuses': {k: {'local': v['local'], 'mask': v['mask'],
                         'facts': v['facts']}
                     for k, v in terrain_reg['campuses'].items()},
    },
    'sky': {k: sky_reg[k] for k in
            ('honesty', 'counts', 'site', 'phases', 'weather_sky',
             'layers', 'stars', 'compose_order')},
    # the campus kit: eighteen pieces that hang on the outside of every
    # hall - their shape budget, size and material, which wall and run
    # each family attaches to, how many per hall, and the budget the
    # registry predicted so the __tc3dKit probe can say whether it held
    'kit': {
        'pieces': {k: {kk: v[kk] for kk in
                       ('family', 'tri_budget', 'size_m', 'material', 'merges')}
                   for k, v in kit_reg['pieces'].items()},
        'placement': trim(kit_reg['placement'], 'why'),
        'counts_rules': kit_reg['counts_rules'],
        'budget': {
            'draw_call_ceiling': kit_reg['budget']['draw_call_ceiling'],
            'triangle_ceiling': kit_reg['budget']['triangle_ceiling'],
            'campuses': {k: {kk: v[kk] for kk in
                             ('pieces', 'triangles', 'draw_calls', 'by_family')}
                         for k, v in kit_reg['budget']['campuses'].items()}},
    },
    # the room props: twenty-nine recipes, which strand each stands in
    # (derived by the registry from the room's own purpose line), the
    # PPE rule that stands a safety fixture in a room, and the layout
    # each prop declares. Part names are prose and stay behind.
    'props': {
        'props': [{'id': p['id'], 'family': p['family'],
                   'material': p['material'], 'merges': p['merges'],
                   'size_m': p['size_m'], 'tris': p['recipe']['tris'],
                   'parts': [{k: v for k, v in q.items() if k != 'part'}
                             for q in p['recipe']['parts']],
                   'layout': {k: p['layout'][k] for k in
                              ('anchor', 'walls', 'base_y_m', 'gap_m',
                               'front_clear_m', 'back_reserve_m',
                               'max_per_room')},
                   'derive': {k: v for k, v in p['derive'].items()
                              if k in ('from', 'ppe_any')}}
                  for p in props_reg['props']],
        'by_strand': {s: [m['prop'] for m in v['props']]
                      for s, v in props_reg['by_strand'].items()},
        'budget': {'self_imposed': {k: props_reg['budget']['self_imposed'][k]
                                    for k in ('calls_per_hall', 'tris_per_hall')},
                   'per_hall': props_reg['budget']['per_hall']},
    },
    # BUILD BEGIN (wave 16 B2): colour pairs only - no lot, no business name crosses into this page
    'facadeSigns': {'contract': facades_reg['contract'], 'palettes': FACADE_SIGN_PALETTES},
    # BUILD END
    # the helper guide: ten places, six fixed questions each, the control
    # schemes (the seat rows read from sims/, never copied), the voice
    # policy with its two off-by-default switches, and the declared hand
    # gestures. Embedded whole - every field here is rendered by the guide
    # panel, so trimming it would only mean deciding twice which parts the
    # panel shows.
    'guide': {k: guide_reg[k] for k in
              ('honesty', 'counts', 'ask_set', 'places', 'controls',
               'voice', 'hands', 'page_contract')},
    # the lessons pack, whole. Its own page_contract.data clause asks for
    # the document as the registry holds it - indexed by lesson id, with no
    # per-lesson preprocessing here and no field added at boot - the same
    # way `guide` above and `crews` below arrive. Nothing in it is a second
    # copy of a name this page already owns: the hall roster reads a
    # lesson's title out of this record and its room label out of
    # D.roomDefs, which is where every room in the building is labelled
    # from, so the registry's own `room_label` is never the thing drawn.
    'lessons': lessons_reg,
    'advisors': {'who': agents_reg['advisors'],
                 'honesty': agents_reg['honesty'],
                 'walk': geo_reg['walk']},
    # the network roadmap: whatever candidate metros remain, trimmed to
    # what the region board's own markers need - bearing and distance
    # already computed from the flagship campus in roadmap/build.py, not
    # derived twice. Built campuses need no trim here; D.campuses already
    # IS them. With Detroit's promotion, CANDIDATES is empty, so this
    # dict renders nothing - the ten-campus target is fully met.
    'roadmap': {'target': roadmap_reg['target'],
                'candidates': {k: {'name': c['name'], 'city': c['city'],
                                   'region': c['region'],
                                   'districts': c['districts'], 'why': c['why'],
                                   'km_from_flagship': c['km_from_flagship'],
                                   'bearing_from_flagship_deg':
                                       c['bearing_from_flagship_deg']}
                               for k, c in roadmap_reg['candidates'].items()},
                'honesty': {k: roadmap_reg['honesty'][k]
                            for k in ('not_a_claim_of_content',
                                      'provenance_tiers')}},
    # Bay Restoration: real, independently-run sites and the real skills
    # in this bundle's own graph their field work draws on - see
    # restoration/build.py. Nothing here is a SmartCiti.X program.
    # A pinned, campus-grouped site also carries its true east/north km
    # offset from that campus point - the exact formula D.geo.cityPois
    # already uses - so the walkable city layer can place a real marker
    # at it; nothing here re-derives or upgrades the site's own AUTHORED
    # coordinate, it is only re-projected onto the same in-world scale.
    # `walkable` gates this the same as `pin`/`campus` already did: a site
    # with walkable=False (Hunters Point, an actively litigated federal
    # Superfund site, and Former Naval Station Treasure Island, a Navy
    # BRAC cleanup with unresolved radiological criteria - the island the
    # Treasure Island campus scene itself sits on; see restoration/
    # build.py) never gets the e/n offset
    # below, so it can never be placed as a walkable-city marker or
    # entered via startRestorationWalk() - it still reaches the map
    # through its own real pin (the geomap) and the flat panel list
    # (openRestoration), just never the walkable ground scene.
    'restoration': {'sites': [
        {**s, **({'e': round((s['lng'] - geo_reg['campuses'][s['campus']]['lng'])
                              * 111.32 * math.cos(math.radians(
                                  geo_reg['campuses'][s['campus']]['lat'])), 2),
                  'n': round((s['lat'] - geo_reg['campuses'][s['campus']]['lat'])
                             * 110.574, 2)}
           if s.get('pin') and s.get('campus') and s.get('walkable') is True else {})}
        for s in restoration_reg['sites']],
                    'tracks': restoration_reg['tracks'],
                    'honesty': restoration_reg['honesty']},
    # the first-responder and disaster-relief scaffold: five services and
    # their role tiers, the competency domains, the scenario frames, and
    # the cross-links that tie a frame to trade halls this bundle already
    # builds. Every tier, competency and frame travels with its own
    # `needs_practitioner_review` flag and its null `signed_off_by`,
    # because the panel prints those beside the content rather than in a
    # footnote: 0 of 117 signed off is the fact this pack is most at risk
    # of being read as though it were not true.
    #
    # `trade_ppe_in_that_hall` is deliberately dropped on the way in. The
    # surfaces registry already reaches this page as D.condOver/D.baseCond
    # and a hall's PPE has one home here; a second copy is a second chance
    # to disagree with it. The honesty line that says PPE does not transfer
    # ships instead, which is the part a reader needs.
    'respond': {
        'counts': respond_reg['counts'],
        'services': {k: {'name': s['name'], 'scope': s['scope'],
                         'standards_bodies': s['standards_bodies'],
                         'tiers': s['tiers'],
                         'kinds': s['representation']['kinds'],
                         'acronyms': s['representation']['real_acronyms'],
                         'endorsement': s['representation']['endorsement'],
                         'endorsementNote':
                             s['representation']['endorsement_note']}
                     for k, s in respond_reg['services'].items()},
        'competencies': respond_reg['competencies'],
        'frames': respond_reg['scenario_frames'],
        'authorities': respond_reg['authorities'],
        'crossLinks': trim(respond_reg['hall_cross_links'],
                           'trade_ppe_in_that_hall'),
        'debrief': respond_reg['debrief_structure'],
        'gaps': respond_reg['gaps'],
        'unexercised': respond_reg['competencies_unexercised'],
        'noHallContact': respond_reg['frames_without_hall_contact'],
        'hallsUntouched': respond_reg['halls_untouched'],
        'honesty': respond_reg['honesty'],
    },
    # the emotional-intelligence layer, surfaced where it acts: on the nine
    # advisors. A binding says which response set an advisor carries, which
    # states it is out of scope for, which red lines bind it and which
    # debrief moves it may make; the panel renders `does` beside `does_not`,
    # the stop condition, and the rung the response hands to. The ladder
    # names resource TYPES and no contact detail of any kind - a guard below
    # re-runs the pack's own banned patterns over exactly what ships here,
    # because trimming for the wire is the moment a number could get in.
    'ei': {
        'counts': ei_reg['counts'],
        'contract': ei_reg['contract'],
        'bindings': {b['agent']: {k: b[k] for k in (
            'scope_note', 'responses', 'universal_responses',
            'states_out_of_scope', 'red_lines', 'debrief_moves')}
            for b in ei_reg['agent_bindings']},
        'responses': {r['id']: r for r in ei_reg['responses']},
        'states': {st['id']: st for st in ei_reg['states']},
        'ladder': ei_reg['handoff_ladder'],
        'redLines': {r['id']: r for r in ei_reg['red_lines']},
        'moves': {m['id']: m for m in ei_reg['debrief_moves']},
        'signals': {sg['id']: sg for sg in ei_reg['signals']},
        'gaps': ei_reg['gaps'],
        'honesty': ei_reg['honesty'],
    },
    # SCENES BEGIN (wave 17 A): the district fit-out pieces and their per-district rows
    'interiorKit': INTERIOR_KIT,
    'exteriorKit': EXTERIOR_KIT,
    'sceneKit': SCENE_KIT,
    # SCENES END
    # CUSTOM-SPACE-WALK BEGIN
    'spaces3d': SPACES_3D,
    # CUSTOM-SPACE-WALK END
    'i18n': I18N,
}, ensure_ascii=False, separators=(',', ':'))

# --------------------------------------------- what the EI layer may say ---
# ei/build.py refuses a telephone number, an emergency or crisis line, a
# dialling instruction, a web or email address and a named support
# organisation anywhere in its payload: a wrong number in a crisis is worse
# than no number, and neither that build nor this one has a network with
# which to check one. This page is a SECOND publisher of those records, and
# a trim is exactly the edit that could let one through - so the same
# refusal runs again over the bytes that actually ship. The patterns are
# read from ei/build.py rather than retyped, because a guard that drifts
# from the one it mirrors is worse than no guard.
_EI_BAN_SRC = (ROOT / 'ei/build.py').read_text()
_EI_BAN_BODY = _EI_BAN_SRC[_EI_BAN_SRC.index('\nBANNED = ['):]
_EI_BAN_BODY = _EI_BAN_BODY[:_EI_BAN_BODY.index('\n]\n') + 3]
EI_BANNED = ast.literal_eval(_EI_BAN_BODY.split('=', 1)[1].strip())
EI_BAN_MIRRORED = 5              # what this page was written against
if len(EI_BANNED) != EI_BAN_MIRRORED:
    raise SystemExit('build_3d: ei/build.py declares %d banned patterns and '
                     'this page mirrors %d - the two have drifted apart, so '
                     'read that list again before shipping either'
                     % (len(EI_BANNED), EI_BAN_MIRRORED))


def _ei_strings(node, path):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _ei_strings(v, path + '.' + k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _ei_strings(v, '%s[%d]' % (path, i))
    elif isinstance(node, str):
        yield path, node


for _path, _s in _ei_strings(json.loads(DATA)['ei'], 'D.ei'):
    for _pat, _what in EI_BANNED:
        _m = re.search(_pat, _s)
        if _m:
            raise SystemExit(
                'build_3d: %s ships %s (%r) to the page. The EI layer names '
                'types of resource and never an instance of one; this is the '
                'trim that let it through.' % (_path, _what, _m.group(0)))

SIM_JS = """/* ------------------------------------------------------- simulators ----- */
// Schematic physics for practising control discipline; the graders are
// deterministic - every rubric axis is computed from measured state.
let sim = null, curSimId = null, simView = null, curScenario = null;
let simRider = null;
let waBeacons = [], waDone = new Set(), waTotal = 0;
// the scripted reference operator's live run (null while a human has the
// seat) and the headless flag the sweep raises so the frame loop never
// steps a seat the sweep is stepping at a fixed dt - see OPERATORS below
let opRun = null, opHeadless = false;

/* Sound is synthesized in-page (WebAudio) - the registry says so and no
   recording is shipped. The context is created on the sim-start click, the
   one place a user gesture is guaranteed. */
let ac = null, master = null, engine = null, beeper = null, audioOn = true;
function acEnsure() {
  if (!ac) {
    ac = new (window.AudioContext || window.webkitAudioContext)();
    master = ac.createGain();
    master.gain.value = audioOn ? .9 : 0;
    master.connect(ac.destination);
  }
  if (ac.state === 'suspended') ac.resume();
}
function engineStart(kind) {
  if (kind === 'arc') {
    // the welding arc: looped noise through a highpass - silent until struck
    const src = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
    src.buffer = noiseBuf(1.3); src.loop = true;
    f.type = 'highpass'; f.frequency.value = 1500;
    g.gain.value = 0;
    src.connect(f); f.connect(g); g.connect(master); src.start();
    engine = { osc: src, g, kind };
    return;
  }
  const osc = ac.createOscillator(), g = ac.createGain(), f = ac.createBiquadFilter();
  // electric: the boom lift's hydraulic pump whine - a higher, cleaner tone
  osc.type = kind === 'diesel' ? 'sawtooth' : kind === 'electric' ? 'sine' : 'triangle';
  osc.frequency.value = kind === 'diesel' ? 42 : kind === 'electric' ? 160 : 95;
  f.type = 'lowpass'; f.frequency.value = kind === 'diesel' ? 320 : kind === 'electric' ? 1400 : 900;
  g.gain.value = 0;
  osc.connect(f); f.connect(g); g.connect(master); osc.start();
  engine = { osc, g, kind };
}
function engineSet(load) {  // 0..1 - throttle / hoist activity / arc heat
  if (!engine) return;
  if (engine.kind === 'arc') {
    engine.g.gain.setTargetAtTime(load * .17, ac.currentTime, .03);
    return;
  }
  const base = engine.kind === 'diesel' ? 42 : engine.kind === 'electric' ? 160 : 95;
  engine.osc.frequency.setTargetAtTime(base * (1 + load * 1.6), ac.currentTime, .08);
  engine.g.gain.setTargetAtTime(.05 + load * .13, ac.currentTime, .1);
}
/* AUDIO-GESTURE BEGIN (wave 24): a browser starts no audio before the page has had a gesture. A seat opened by a
   ?sim= deep link has had none, so its sound waits for the first pointer or key press instead of making a context
   the browser refuses and logs about. Opened from a click, the sound starts at once, as before. */
let seatSoundWait = null;
function seatSound(def) {
  const go = () => {
    if (seatSoundWait !== go || !sim || D.sims.sims[curSimId] !== def) return;
    seatSoundWait = null;
    acEnsure(); engineStart(def.audio.engine === 'diesel' ? 'diesel'
      : def.audio.engine === 'arc' ? 'arc'
      : def.audio.engine === 'electric-hydraulic' ? 'electric' : 'hoist');
    if (def.audio.alerts.includes('reverse-beeper')) beeperEnsure();
  };
  seatSoundWait = go;
  const ua = navigator.userActivation;
  if (!ua || ua.hasBeenActive) go();
  else for (const ev of ['pointerdown', 'keydown']) addEventListener(ev, go, { once: true, capture: true });
}
/* AUDIO-GESTURE END */
function engineStop() {
  seatSoundWait = null;
  if (engine) { engine.osc.stop(); engine = null; }
  if (beeper) { beeper.o.stop(); beeper = null; }
}
function beeperEnsure() {
  if (beeper) return;
  const o = ac.createOscillator(), g = ac.createGain();
  o.type = 'square'; o.frequency.value = 950; g.gain.value = 0;
  o.connect(g); g.connect(master); o.start();
  beeper = { o, g };
}
function beeperSet(on) {  // the pulsing reverse beeper, gated per frame
  if (!beeper) return;
  const t = ac.currentTime;
  beeper.g.gain.setTargetAtTime(
    on && Math.floor(t * 2.5) % 2 === 0 ? .05 : 0, t, .012);
}
function blip(f0, f1, dur, type = 'sine', vol = .14) {
  if (!ac) return;
  const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime;
  o.type = type; o.frequency.setValueAtTime(f0, t);
  if (f1) o.frequency.exponentialRampToValueAtTime(f1, t + dur);
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(.001, t + dur);
  o.connect(g); g.connect(master); o.start(t); o.stop(t + dur + .02);
}
function thud() {  // filtered noise burst: a cone clipped, a stack struck
  if (!ac) return;
  const n = Math.floor(ac.sampleRate * .12), buf = ac.createBuffer(1, n, ac.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n);
  const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
  s.buffer = buf; f.type = 'lowpass'; f.frequency.value = 220; g.gain.value = .5;
  s.connect(f); f.connect(g); g.connect(master); s.start();
}
function chime(good) {
  (good ? [660, 880, 1320] : [440, 330]).forEach((f, i) =>
    setTimeout(() => blip(f, null, .3, 'triangle', .12), i * 120));
}

/* Haptics, where the platform offers them: gamepad rumble and the vibration
   API. Both are best-effort - absence is silent, never an error. */
function buzz(ms, mag = .6) {
  try { navigator.vibrate?.(ms); } catch (e) { /* unsupported */ }
  try {
    for (const gp of navigator.getGamepads?.() ?? []) {
      gp?.vibrationActuator?.playEffect?.('dual-rumble',
        { duration: ms, strongMagnitude: mag, weakMagnitude: mag * .6 });
    }
  } catch (e) { /* unsupported */ }
  // in a headset: the XR input sources' own actuators (WebXR Gamepads
  // Module), both hands - absent on a platform without them, never an error
  try {
    for (const src of renderer.xr.getSession()?.inputSources ?? [])
      src.gamepad?.hapticActuators?.[0]?.pulse?.(mag, ms);
  } catch (e) { /* unsupported */ }
}

/* The dash is data-driven: the sims registry declares every gauge (id,
   label, unit, warn threshold), and each sim only supplies live values. */
const dashCells = new Map();        // gauge id -> { cell, gv, txt, warn }
function initDash(def) {
  const el = document.getElementById('dash');
  el.innerHTML = def.dash.map((g) =>
    `<div class="g" id="g-${g.id}"><span class="gv">\\u2013</span>` +
    `<span class="gl">${g.label}${g.unit ? ' ' + g.unit : ''}</span></div>`).join('');
  el.style.display = 'flex';
  dashCells.clear();
  for (const g of def.dash) {
    const cell = document.getElementById('g-' + g.id);
    dashCells.set(g.id, { cell, gv: cell.querySelector('.gv'), txt: null, warn: null });
  }
}
// one formatter for a gauge value, read by the DOM dash and the XR wrist
// panel alike, so the two never show a different number for the same gauge
function gaugeText(x) {
  const v = typeof x === 'object' ? x.v : x;
  return typeof x === 'object' && x.txt !== undefined ? x.txt
    : Math.abs(v) >= 100 ? String(Math.round(v)) : (Math.round(v * 10) / 10).toFixed(1);
}
// written only on change: every gauge used to be rewritten every frame
// (6-7 DOM mutations per frame in every seat) whether or not it moved
function setDash(def, vals) {
  for (const g of def.dash) {
    const c = dashCells.get(g.id);
    const x = vals[g.id];
    if (!c || x === undefined) continue;
    const v = typeof x === 'object' ? x.v : x;
    const txt = gaugeText(x);
    if (txt !== c.txt) { c.gv.textContent = txt; c.txt = txt; }
    const warn = g.warn_at !== undefined && v >= g.warn_at;
    if (warn !== c.warn) { c.cell.classList.toggle('warn', warn); c.warn = warn; }
  }
}

function setSimView(mode) {
  simView = mode;
  document.getElementById('camBtn').textContent =
    '\\u25a6 ' + t('sim.view') + ': ' + mode;
  controls.enabled = mode === 'orbit';
  if (mode === 'orbit') {
    // a sim may declare its own orbit frame (a bench sits closer than a tower)
    const oc = sim?.orbitCam;
    camera.position.set(...(oc?.pos ?? [36, 28, 42]));
    controls.target.set(...(oc?.tgt ?? [0, 11, 0]));
    controls.update();
    // in a headset the orbit frame is a viewpoint: the rig stands where the
    // orbit camera would, facing the target, and the head is free
    if (xrLive()) xrOrbitPlace(oc?.pos ?? [36, 28, 42], oc?.tgt ?? [0, 11, 0]);
  }
}

/* A seat is a POSE, not a camera write. Every operator view (cab, driver,
   visor, deck, signal, chart, wand, spray, basket, pendant) hands its eye
   position and the point it looks at here, once per frame. On a desktop
   this is exactly the camera.position + lookAt it always was. Presenting
   in a headset, the pose lands on the XR rig instead - the rig stands
   where the eye would (floor-relative, so the headset's own height is
   added back, not doubled) and turns to face the look point - and the
   camera is never written, because the headset owns it. */
const _seatP = new THREE.Vector3();
function seatPose(px, py, pz, lx, ly, lz, lerp = 0) {
  if (!renderer.xr.isPresenting) {
    if (lerp) camera.position.lerp(_seatP.set(px, py, pz), lerp);
    else camera.position.set(px, py, pz);
    camera.lookAt(lx, ly, lz);
    return;
  }
  // the head's height above the rig floor is the headset's own reading
  // (about 1.6 m in a local-floor space, near 0 in a plain local one)
  _seatP.set(px, py - camera.position.y, pz);
  if (lerp) xrRig.position.lerp(_seatP, lerp); else xrRig.position.copy(_seatP);
  xrRig.rotation.set(0, Math.atan2(-(lx - px), -(lz - pz)), 0);
}
function xrOrbitPlace(pos, tgt) {
  // xrHeadY, not camera.position.y: the orbit controls have just written
  // their own frame into the camera, and the headset overwrites it next frame
  xrRig.position.set(pos[0], pos[1] - xrHeadY, pos[2]);
  xrRig.rotation.set(0, Math.atan2(-(tgt[0] - pos[0]), -(tgt[2] - pos[2])), 0);
}

// the Operator's mesh is a child of sim.group, so disposeOf(sim.group)
// below frees it - this just drops the now-dangling advisorMeshes entry
// so proximity/rendering never touches a mesh no longer in the scene
function clearOperatorAdvisor() {
  /* Everything parented to sim.group goes when the seat does - the
     Operator and now every crew role - so this only drops the dangling
     advisorMeshes entries. A crew role's key carries a colon; an advisor's
     never does, which is what tells the two apart without a second list. */
  advisorMeshes = advisorMeshes.filter((m) => {
    const k = m.userData.advisor;
    return k !== 'operator' && !String(k).includes(':');
  });
  if (nearAdvisor === 'operator' || String(nearAdvisor).includes(':'))
    nearAdvisor = null;
}

function teardownSim() {
  if (!sim) return;
  clearOperatorAdvisor();
  // the scripted operator leaves with the seat: drop its run and lift
  // every key it was holding, so nothing it pressed leaks into walk mode
  opRun = null;
  for (const kk of OP_KEYS) keys[kk] = false;
  xrPadRelease();
  document.getElementById('opCtl').style.display = 'none';
  scene.remove(sim.group);
  disposeOf(sim.group);
  sim = null; simView = null; curScenario = null; simRider = null;
  waBeacons = []; waDone = new Set(); waTotal = 0;
  controls.enabled = true;
  engineStop();
  const dash = document.getElementById('dash');
  dash.style.display = 'none'; dash.innerHTML = '';
  document.getElementById('camBtn').style.display = 'none';
  document.getElementById('sndBtn').style.display = 'none';
  document.getElementById('opBtn').style.display = 'none';
  xrHudClear();
}

function exitSim() { teardownSim(); showHall(slug); }

function startSim(simId, scenarioId) {
  // a walker in a headset hands the rig to the seat; a desktop walker unlocks
  if (xrWalk) { xrWalk = false; walkActive = false; }
  else walkLeave();
  if (sim) teardownSim();
  if (curRestoSite) teardownRestoWalk();
  simTicks = []; traceClock = 0;
  curSimId = simId; view = 'sim';
  renderHallLessons();
  if (hallGroup) hallGroup.visible = false;
  if (campusGroup) campusGroup.visible = false;
  if (regionGroup) regionGroup.visible = false;
  ground.visible = true;
  applyAtmos(campusKey);
  scene.fog.near = 90 * fogMul; scene.fog.far = 260 * fogMul;
  document.getElementById('mm').style.display = 'none';
  document.getElementById('glbBtn').style.display = 'none';
  document.getElementById('glbInBtn').style.display = 'none';
  const def = D.sims.sims[simId];
  // the campus you train at picks the regional scenario; the rubric never
  // varies. A scenario id names one outright - the scripted operator's
  // sweep and a retry of the same yard use that
  const sc = def.scenarios?.find((s) => s.id === scenarioId)
    ?? def.scenarios?.find((s) => s.campus === campusKey)
    ?? def.scenarios?.[0] ?? null;
  curScenario = sc;
  const P = sc?.params ?? {};
  sim = simId === 'crane-lift' ? craneSim(P)
    : simId === 'excavator-trench' ? excavatorSim(P)
    : simId === 'weld-bead' ? weldSim(P)
    : simId === 'scaffold-bay' ? scaffoldSim(P)
    : simId === 'rigging-signals' ? riggingSim(P)
    : simId === 'load-chart' ? loadChartSim(P)
    : simId === 'pressure-washer' ? pressureWasherSim(P)
    : simId === 'airless-sprayer' ? paintSprayerSim(P)
    : simId === 'boom-lift' ? boomLiftSim(P)
    : simId === 'overhead-crane' ? overheadCraneSim(P) : forkliftSim(P);
  scene.add(sim.group);
  // your avatar takes the seat the sim declares - the learner is IN the yard
  if (sim.mount) {
    cfgInit();
    simRider = buildAvatarMesh(avatarCfg);
    simRider.scale.multiplyScalar(.92);
    simRider.position.set(...sim.mount.pos);
    simRider.rotation.y = sim.mount.yaw;
    if (sim.mount.seated) {
      const { arms } = simRider.userData;
      arms.armL.rotation.x = arms.armR.rotation.x = -1.05;
    }
    if (sim.mount.armUp) {
      // the signalperson: one hand high where the operator can read it
      simRider.userData.arms.armR.rotation.x = -2.7;
    }
    sim.mount.parent.add(simRider);
  }
  // the pre-shift walkaround: five clipboards ringing the machine. A
  // habit-builder, not a gate - the registry says so: nothing is locked
  // behind them and marking them changes no score.
  waBeacons = []; waDone = new Set(); waTotal = 0;
  if (def.walkaround) {
    waTotal = def.walkaround.length;
    const wb = new THREE.Box3().setFromObject(sim.group);
    const wr = Math.min(16, Math.max(7,
      Math.max(wb.max.x - wb.min.x, wb.max.z - wb.min.z) / 2 + 3));
    const wcx = (wb.min.x + wb.max.x) / 2, wcz = (wb.min.z + wb.max.z) / 2;
    def.walkaround.forEach((w, i) => {
      const ang = i * Math.PI * 2 / waTotal + .35;
      const px = wcx + Math.cos(ang) * wr, pz = wcz + Math.sin(ang) * wr;
      box(.06, 1.05, .06, mat.part, px, .55, pz, sim.group);
      const clip = box(.36, .46, .05, mat.paint, px, 1.25, pz, sim.group);
      clip.lookAt(wcx, 1.25, wcz);
      clip.userData.wapt = i;
      waBeacons.push(clip);
    });
    // the Operator: a live advisor standing in THIS seat's own yard, not a
    // hall room - a step outside the walkaround ring so it never overlaps
    // a clipboard or the machine itself. See agents/build.py for why its
    // topics bind to curSimId rather than the hall's first bound seat.
    const oAng = -1.9, oRad = wr + 3.2;
    placeAdvisor('operator', sim.group,
      wcx + Math.cos(oAng) * oRad, wcz + Math.sin(oAng) * oRad, null);
    /* And this seat's CREW, if it has one. The Operator answers for the
       machine; a crew is the several people a real job needs standing
       around it, each with the one thing it stops the work for. They post
       where the crews pack says - a bearing and a radius off the yard's
       own origin - and are walked up to on foot like any other figure,
       so they ride the same proximity and detail-swap path. */
    spawnCrew(simId, sim.group, wcx, wcz);
  }
  const ob = document.getElementById('opBtn');
  ob.style.display = '';
  ob.textContent = '\U0001f477 ' + t('sim.operator');
  // the scripted reference operator's own control: pick a level, watch it
  // drive this seat at real time (see OPERATORS) - not offered headless,
  // where there is nobody to watch
  if (!opHeadless) {
    const lv = document.getElementById('opLvl');
    lv.innerHTML = Object.keys(D.sims.operatorLevels).map((l) =>
      `<option value="${l}">${l}</option>`).join('');
    document.getElementById('opCtl').style.display = '';
  }
  // a seat used to hide the headset buttons because its cab view wrote the
  // camera every frame; a seat now writes a POSE (seatPose) that lands on
  // the XR rig while presenting, so every seat is operable in-session
  controls.autoRotate = false;
  setSimView(def.view_modes[0]);
  /* AUDIO-GESTURE BEGIN */ seatSound(def); /* AUDIO-GESTURE END */
  initDash(def);
  document.getElementById('hname').textContent =
    def.name + ' \\u2014 ' + D.halls.find(x => x.slug === slug).name;
  document.getElementById('hfocus').textContent =
    (sc ? sc.name + ' \\u2014 ' + sc.brief + ' ' : '') + def.task;
  document.getElementById('hint').textContent =
    def.controls.map(c => c.keys + ' ' + c.action).join(' \\u00b7 ') + ' \\u00b7 Esc';
  document.getElementById('simBtn').style.display = 'none';
  document.getElementById('walkBtn').style.display = 'none';
  document.getElementById('avaBtn').style.display = 'none';
  wheelShow(false);
  if (avatarGroup) avatarGroup.visible = false;
  document.getElementById('camBtn').style.display = '';
  const sb = document.getElementById('sndBtn');
  sb.style.display = '';
  sb.textContent = '\\u266a ' + t('sim.sound') + (audioOn ? '' : ' \\u2717');
}

document.getElementById('camBtn').addEventListener('click', () => {
  if (!sim) return;
  const modes = D.sims.sims[curSimId].view_modes;
  setSimView(modes[(modes.indexOf(simView) + 1) % modes.length]);
});
document.getElementById('sndBtn').addEventListener('click', () => {
  audioOn = !audioOn;
  if (master) master.gain.value = audioOn ? .9 : 0;
  document.getElementById('sndBtn').textContent =
    '\\u266a ' + t('sim.sound') + (audioOn ? '' : ' \\u2717');
});
document.getElementById('opBtn').addEventListener('click', () => {
  if (sim) openAdvisor('operator');
});
// watch the scripted reference operator drive this seat, at real time, at
// the chosen level: the same seat and yard restarted with the operator in
// it - its run records as a SCRIPTED episode, never as the learner's own
document.getElementById('opRefBtn').addEventListener('click', () => {
  if (!sim) return;
  const id = curSimId, sc = curScenario?.id, level = document.getElementById('opLvl').value;
  startSim(id, sc);
  opAttach(level, 1, false);
});

function simResults(simId, rows, passed) {
  const def = D.sims.sims[simId];
  const i = D.i18n[loc];
  if (!opRun?.sweep) { chime(passed); buzz(passed ? 180 : 90, .5); }
  // the run lands in the device-local record, naming who drove the seat
  recordEpisode({ kind: 'sim', campus: curScenario?.campus ?? campusKey, hall: slug, sim: simId,
    scenario: curScenario?.id ?? null,
    actor: opRun ? 'scripted-reference' : 'human',
    ...(opRun ? { operator: { level: opRun.level, seed: opRun.seed, scenario: opRun.scenario,
      steps: opRun.step, dt: opRun.fixedDt } } : {}),
    controls: def.controls.map((c) => c.action),
    outcome: traceOn && simTicks.length
      ? { passed, rows, trace: simTicks }
      : { passed, rows } });
  const rec = prog.sims[simId] ?? {};
  if (!opRun) {
    // a human run: runs, passes, best time. A scripted reference run is
    // its own record (the episode above) and never the learner's - no
    // progress credit, no best time, and a headless sweep shows no panel
    rec.runs = (rec.runs ?? 0) + 1;
    if (passed) {
      rec.passed = true;
      const tv = parseFloat(rows.find((r) => r.axis === 'time')?.value);
      if (isFinite(tv)) rec.best = Math.min(rec.best ?? Infinity, tv);
    }
    prog.sims[simId] = rec; saveProg(); renderChrome();
  } else {
    opRun.result = { passed, rows };
    if (opRun.sweep) return;
  }
  const recLine = rec.passed && isFinite(rec.best)
    ? `<p style="color:var(--muted);font-size:12.5px">\\u2713 ${rec.runs}\\u00d7 \\u00b7 best ${rec.best.toFixed(1)} s</p>`
    : '';
  const opChip = opRun
    ? `<span class="chip">\U0001f916 scripted reference \\u00b7 ${opRun.level} \\u00b7 not your record</span>`
    : '';
  document.getElementById('pbody').innerHTML = `
    <h2>${def.name}</h2>
    <span class="chip" style="${passed ? 'border-color:var(--good);color:var(--good)' : 'border-color:var(--crit);color:var(--crit)'}">
      ${passed ? t('sim.pass') : t('sim.retry')}</span>${opChip}
    <h3>${t('sim.results')}</h3>
    <table style="width:100%;border-collapse:collapse;font-size:13.5px"><tbody>
      ${rows.map(r => `<tr><td>${r.axis}</td>
        <td style="text-align:end;font-family:'IBM Plex Mono',monospace">${r.value}</td>
        <td style="text-align:end">${r.ok === null ? '' : r.ok ? '\\u2713' : '\\u2717'}</td></tr>`).join('')}
    </tbody></table>
    ${recLine}
    <p style="color:var(--muted);font-size:12px;margin-top:12px">${D.sims.honesty} ${t('progress.local')}</p>
    <p><button class="barbtn" id="simRetry">\\u21bb ${t('sim.retry')}</button>
       <button class="barbtn" id="simExit">${t('ui.close')}</button></p>
    <style>#pbody td{border-top:1px solid var(--rule);padding:6px 8px;color:var(--muted)}</style>`;
  document.body.classList.add('open');
}

/* ------------------------------------------------ a lever is not a switch --
   Four of the machine seats drove their axes as ON/OFF velocity: press A
   and the jib slews at full rate that instant, release and it stops dead.
   The forklift was the one seat that already did it properly - it carries
   an acceleration and lerps its steering - so this is the other four
   catching up with the precedent already in this file.

   `drive` moves a normalised command level (-1..1) toward what the operator
   is asking for, at a spool-up rate when it is building and a spool-down
   rate when it is coming off. That is what makes a lift feel like a lift:
   you cannot stop a slew on a mark, so you come off the lever early, and a
   load that is already swinging punishes you for not having.

   SCHEMATIC, like the rest of the physics here: this is the SHAPE of a
   hydraulic drive - build, hold, coast - not any machine's real response
   curve, and the sims registry's honesty line still governs.  */
const SPOOL = { up: 3.2, down: 4.0 };     // per second, toward the commanded level
function drive(cur, want, dt, sp = SPOOL) {
  const rate = (want === 0 || want * cur < 0) ? sp.down : sp.up;
  const step = rate * dt;
  return cur + Math.max(-step, Math.min(step, want - cur));
}
const axis = (neg, pos) => (pos ? 1 : 0) - (neg ? 1 : 0);
/* A machine with something in its hand is slower than an empty one: a
   loaded hoist is line pull, not free fall, and a full bucket is weight on
   the same pump. One factor, applied to the axis that actually carries the
   load, so the operator feels the pick change the machine. SCHEMATIC. */
const LOADED = .62;

/* A fenced training yard, so a sim reads as a place on the campus rather
   than a void: perimeter fence, corner light masts, painted apron border. */
function simYard(g, hw, hd, cx = 0, cz = 0, simId = curSimId) {
  const fence = new THREE.MeshStandardMaterial({ color: 0x5a6468, roughness: .6 });
  const lamp = new THREE.MeshStandardMaterial({
    color: 0xfff2cf, emissive: 0xffdf9a, emissiveIntensity: .9 });

  /* The yard's own floor. Until now a sim yard was a fence and four masts
     standing on the page's global ground plane, so the welder, the
     excavator and the pressure washer all worked on the same nothing. Each
     seat declares what it stands on in the sims registry, by an id from the
     surfaces catalogue - one truth, in the pack that owns it - and it is
     laid here with the same relief every hall floor got. */
  const yard = D.sims.sims[simId]?.yard;
  if (yard) {
    const fin = D.finCat[yard.surface];
    const fmat = finishMat(fin, hw * 2 / U * 2, hd * 2 / U * 2);
    const floor = new THREE.Mesh(boxGeo(hw * 2, .12, hd * 2), fmat);
    floor.position.set(cx, -.06, cz); floor.receiveShadow = true;
    floor.userData.yardSurface = yard.surface;
    g.add(floor);
  }
  for (let x = -hw; x <= hw; x += 6) {
    box(.14, 1.9, .14, fence, cx + x, .95, cz - hd, g);
    box(.14, 1.9, .14, fence, cx + x, .95, cz + hd, g);
  }
  for (let z = -hd + 6; z <= hd - 6; z += 6) {
    box(.14, 1.9, .14, fence, cx - hw, .95, cz + z, g);
    box(.14, 1.9, .14, fence, cx + hw, .95, cz + z, g);
  }
  box(hw * 2, .08, .06, fence, cx, 1.55, cz - hd, g, false);
  box(hw * 2, .08, .06, fence, cx, 1.55, cz + hd, g, false);
  box(.06, .08, hd * 2, fence, cx - hw, 1.55, cz, g, false);
  box(.06, .08, hd * 2, fence, cx + hw, 1.55, cz, g, false);
  box(hw * 2, .04, .5, mat.paint, cx, .03, cz - hd + 1.2, g, false);
  box(hw * 2, .04, .5, mat.paint, cx, .03, cz + hd - 1.2, g, false);
  for (const [sx, sz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
    const mx = cx + sx * (hw - 1.4), mz = cz + sz * (hd - 1.4);
    box(.3, 9, .3, mat.metal, mx, 4.5, mz, g);
    box(1.5, .35, .55, lamp, mx, 9.15, mz, g, false);
    // The mast head was an emissive box: a bright object that lit nothing,
    // so a yard at dusk was a yard with four glowing rectangles in the dark.
    // It carries a real light now, reaching its own quarter of the yard, on
    // the same quality-ladder budget the room lights ride.
    // reach the far side of the yard, not a quarter of it: four masts at a
    // corner each have to overlap in the middle or the middle is where the
    // work happens in the dark
    const ml = new THREE.PointLight(0xffe9c8, lampCd(2.6, 8.7, 1.35),
      Math.hypot(hw, hd) * 2.2, 1.35);
    ml.position.set(mx, 8.7, mz);
    ml.visible = qLevel !== 'low';
    g.add(ml); roomLights.push(ml);
  }

  /* The yard's own working light.
     A seat is entered from a hall, so it inherits that campus's sky - and
     every campus here is authored at dusk or under a marine layer. Measured
     on a running seat, 95% of the frame sat below 54/255: the machine, the
     yard surface and the gauges were all in the dark, which is not what a
     yard a crew is working in looks like at any hour.
     A yard therefore carries its own hemisphere, sized to it, sky-coloured
     from the campus's own atmosphere so the place still reads as that place.
     It is a FIXTURE, like the masts: it goes in the group, rides the quality
     ladder and is freed with the seat. */
  const atmY = D.world.atmos?.[campusKey];
  const yardHemi = new THREE.HemisphereLight(
    atmY?.hemi?.sky ?? 0xaec2cb, 0x2a2622, 1.45);
  yardHemi.position.set(cx, 12, cz);
  yardHemi.visible = qLevel !== 'low';
  g.add(yardHemi); roomLights.push(yardHemi);
}

/* --------------------------------------------------- tower crane lift ---- */
function craneSim(P = {}) {
  const sh = P.stack_h ?? 1, drift = P.drift ?? 0;
  const g = new THREE.Group();
  simYard(g, 33, 30);
  const MAST_H = 24, JIB = 28;
  box(1.4, MAST_H, 1.4, mat.metal, 0, MAST_H / 2, 0, g);
  const slewG = new THREE.Group(); slewG.position.y = MAST_H; g.add(slewG);
  box(JIB, .9, 1.1, mat.post, JIB / 2 - 3, .8, 0, slewG);
  box(7, .9, 1.1, mat.metal, -6.5, .8, 0, slewG);
  box(2.2, 2.2, 2.2, mat.part, -8.5, -.4, 0, slewG);   // counterweight
  box(1.8, 1.8, 1.8, mat.win, 1.6, -1, 1.4, slewG);    // cab
  const trolley = box(1.2, .6, 1.2, mat.steel, 10, .1, 0, slewG);
  const cableMat = new THREE.LineBasicMaterial({ color: 0xd8dde0 });
  const cableGeo = new THREE.BufferGeometry().setFromPoints(
    [new THREE.Vector3(), new THREE.Vector3()]);
  g.add(new THREE.Line(cableGeo, cableMat));
  const hook = new THREE.Mesh(new THREE.OctahedronGeometry(.45), mat.post);
  hook.castShadow = true; g.add(hook);
  // the supply pad and target ring sit where the registry's layout says -
  // the one truth this sim and its scripted operator both read
  const LAY = D.sims.sims['crane-lift'].layout;
  const load = box(2.4, 1.6, 2.4, mat.brick, LAY.supply[0], .8, LAY.supply[1], g);
  // pads and obstacles
  const supply = box(4, .2, 4, mat.slab, LAY.supply[0], .1, LAY.supply[1], g, false);
  const target = new THREE.Mesh(new THREE.RingGeometry(1.6, 2.6, 32),
    new THREE.MeshBasicMaterial({ color: 0x5CB584, side: THREE.DoubleSide }));
  target.rotation.x = -Math.PI / 2;
  target.position.set(LAY.target[0], .12, LAY.target[1]); g.add(target);
  const stacks = [box(5, 6 * sh, 3, mat.wall, 2, 3 * sh, -12, g),
                  box(4, 8 * sh, 3, mat.wall, -3, 4 * sh, 4, g)];
  const st = { slew: .6, r: 14.5, h: 6, vslew: 0, attached: false, done: false,
               cS: 0, cT: 0, cH: 0,   // commanded lever levels, spooled
               loadV: new THREE.Vector2(), swingPeak: 0, swingNow: 0, strikes: 0,
               inStrike: false, t0: null, act: 0, chirped: false };
  // start the hook over open ground
  // update() runs every frame and passes its own scratch vector so the
  // hot path allocates nothing; action() fires rarely (a keypress), so it
  // keeps the simple allocate-a-fresh-one default
  const _hp = new THREE.Vector3(), _tp = new THREE.Vector3();
  function hookPos(out = new THREE.Vector3()) {
    return out.set(Math.cos(st.slew) * st.r, st.h, Math.sin(st.slew) * st.r);
  }
  function finish() {
    st.done = true;
    const d = Math.hypot(load.position.x - target.position.x,
                         load.position.z - target.position.z);
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'placement', value: d.toFixed(2) + ' m', ok: d <= 1.2 },
      { axis: 'swing', value: st.swingPeak.toFixed(2) + ' m', ok: st.swingPeak <= 2.0 },
      { axis: 'strikes', value: String(st.strikes), ok: st.strikes === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('crane-lift', rows, d <= 1.2 && st.swingPeak <= 2 && st.strikes === 0);
  }
  return {
    group: g, orbit: true,
    mount: { parent: g, pos: [4.4, 0, 2.6], yaw: -.6 },
    action() {
      if (st.done) return;
      const hp = hookPos();
      if (!st.attached) {
        const d = Math.hypot(hp.x - load.position.x, hp.z - load.position.z);
        if (d < 1.6 && hp.y < 4.5) {
          st.attached = true; st.t0 = performance.now();
          st.loadV.set(0, 0);
        }
      } else { st.attached = false; load.position.y = .8; finish(); }
    },
    update(dt) {
      if (st.done) return;
      const sr = 0.55, tr = 6, hr = 5 * (st.attached ? LOADED : 1);
      // slew, trolley and hoist all spool up and coast down: the jib does
      // not start or stop on the key, and the load knows it - and the hoist
      // is slower on the pick than it is on the empty hook
      st.cS = drive(st.cS, axis(keys.KeyA, keys.KeyD), dt);
      st.cT = drive(st.cT, axis(keys.KeyS, keys.KeyW), dt);
      st.cH = drive(st.cH, axis(keys.KeyE, keys.KeyQ), dt);
      st.slew += sr * st.cS * dt;
      st.r = Math.max(4, Math.min(26, st.r + tr * st.cT * dt));
      st.h = Math.max(1.2, Math.min(22, st.h + hr * st.cH * dt));
      const moving = Math.abs(st.cS) * .4 + Math.abs(st.cT) * .3 + Math.abs(st.cH) * .5;
      st.act += (Math.min(1, moving) - st.act) * Math.min(1, 5 * dt);
      engineSet(st.act);
      slewG.rotation.y = -st.slew;
      trolley.position.x = st.r;
      const hp = hookPos(_hp);
      if (st.attached) {
        // pendulum: the load chases the hook in the plan, and it shows;
        // a scenario's river breeze is a constant, deterministic lean
        st.loadV.x += drift * 1.5 * dt;
        const k = 4.5, damp = 1.6;
        const ax = (hp.x - load.position.x) * k - st.loadV.x * damp;
        const az = (hp.z - load.position.z) * k - st.loadV.y * damp;
        st.loadV.x += ax * dt; st.loadV.y += az * dt;
        load.position.x += st.loadV.x * dt;
        load.position.z += st.loadV.y * dt;
        load.position.y = Math.max(.8, hp.y - 2.2);
        const swing = Math.hypot(hp.x - load.position.x, hp.z - load.position.z);
        st.swingNow = swing;
        st.swingPeak = Math.max(st.swingPeak, swing);
        if (swing > 1.6 && !st.chirped) { st.chirped = true; blip(600, 1200, .25); }
        if (swing < 1.2) st.chirped = false;
        // strikes against the stacks
        let hit = false;
        for (const b of stacks) {
          const bb = b.geometry.parameters;
          if (Math.abs(load.position.x - b.position.x) < bb.width / 2 + 1.2
            && Math.abs(load.position.z - b.position.z) < bb.depth / 2 + 1.2
            && load.position.y - .8 < b.position.y + bb.height / 2) hit = true;
        }
        if (hit && !st.inStrike) { st.strikes++; st.inStrike = true; thud(); buzz(140); }
        if (!hit) st.inStrike = false;
      } else st.swingNow = 0;
      if (st.attached) {
        hook.position.set(load.position.x, load.position.y + 1.6, load.position.z);
      } else {
        hook.position.copy(hp);
        hook.position.y = Math.max(1.4, hp.y - 1);
      }
      const pts = cableGeo.attributes.position.array;
      const tp = _tp.set(Math.cos(st.slew) * st.r, MAST_H, Math.sin(st.slew) * st.r);
      pts[0] = tp.x; pts[1] = tp.y; pts[2] = tp.z;
      pts[3] = hook.position.x; pts[4] = hook.position.y; pts[5] = hook.position.z;
      cableGeo.attributes.position.needsUpdate = true;
      if (simView === 'cab') {
        // the operator's cab hangs BELOW the jib (sight to the hook must
        // clear it - the hook always rides directly under the jib line)
        const eye = slewG.localToWorld(new THREE.Vector3(3.8, -.6, 1.4));
        // aim between the hook and the horizon so the yard stays in frame
        seatPose(eye.x, eye.y, eye.z, hook.position.x, hook.position.y + 8, hook.position.z);
      }
    },
    gauges: () => ({
      slew: ((st.slew * 180 / Math.PI) % 360 + 360) % 360,
      radius: st.r,
      hook: st.h,
      swing: st.swingNow,
      strikes: { v: st.strikes, txt: String(st.strikes) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ------------------------------------------------ excavator trench cut --- */
/* The excavator's dress: what makes the boxes read as the machine. The
   undercarriage gets its drive sprocket, front idler, bottom rollers and a
   grouser on every shoe; the house a slew ring, a framed cab with roof work
   lights, an exhaust stack and chevron striping on the counterweight; the
   boom, stick and bucket their hydraulic cylinders (barrel and chrome rod),
   the pins at every joint and teeth on the lip. Every piece rides the group
   that moves it - undercarriage, slewing house, boom, stick - and each
   group's pieces pool into one mesh per material through partCollector()
   and flushParts(), so the dress costs a handful of draw calls, not one
   per bolt. Built from shared materials only; nothing here is raycast. */
function excavatorDetail(g, hg, boomG, stickG, L1, L2) {
  const pools = [g, hg, boomG, stickG].map(() => new Map());
  const [U, H, Bm, St] = pools.map(partCollector);
  const cyl = (r, h, m, x, y, z, grp, axis, seg = 12) => {
    const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, seg), m);
    if (axis === 'x') c.rotation.z = Math.PI / 2;
    if (axis === 'z') c.rotation.x = Math.PI / 2;
    c.position.set(x, y, z); grp.add(c); return c;
  };
  const piece = (w, h, d, m, x, y, z, grp, rz = 0) => {
    const b = new THREE.Mesh(boxGeo(w, h, d), m);
    b.position.set(x, y, z); b.rotation.z = rz; grp.add(b); return b;
  };
  // undercarriage: tracks are 1.1 wide, .7 tall, 4.2 long, at x = +-.95
  for (const sx of [-.95, .95]) {
    cyl(.36, 1.14, mat.metal, sx, .36, -1.78, U, 'x', 14);        // drive sprocket
    cyl(.34, 1.14, mat.metal, sx, .36, 1.8, U, 'x', 14);          // front idler
    for (let i = 0; i < 5; i++) cyl(.13, 1.16, mat.metal, sx, .16, -1.2 + i * .6, U, 'x', 10);
    for (let i = 0; i < 12; i++) piece(1.14, .05, .09, mat.part, sx, .725, -1.9 + i * .345, U);
    piece(.06, .22, 3.1, mat.post, sx + Math.sign(sx) * .56, .42, 0, U);   // track-frame rail
  }
  piece(.8, .3, 2.2, mat.part, 0, .55, 0, U);                     // car body between the tracks
  cyl(.95, .1, mat.metal, 0, .75, -.3, U, 'y', 20);               // slew ring
  // house (hg): house box 2.2 x 1.3 x 2.6 at y .75; cab .9 cube at (.8, 1.6, .4)
  const cx = .8, cz = .4, cy = 1.6;
  piece(.98, .06, .98, mat.post, cx, cy + .53, cz, H);            // cab roof
  for (const dx of [-.47, .47]) for (const dz of [-.47, .47])
    piece(.06, 1.02, .06, mat.post, cx + dx, cy, cz + dz, H);     // cab pillars
  piece(.94, .05, .94, mat.post, cx, cy - .47, cz, H);            // cab sill
  for (const dx of [-.25, .25]) piece(.14, .09, .06, mat.paint, cx + dx, cy + .6, cz + .44, H);  // work lights
  cyl(.06, .55, mat.metal, -.6, 1.62, -1.1, H, 'y', 10);          // exhaust stack
  for (let i = 0; i < 4; i++)                                     // counterweight chevrons
    piece(.1, .62, .02, mat.post, -.51 + i * .34, .8, -2.11, H, .6);
  piece(2.24, .06, 2.64, mat.part, 0, 1.43, -.3, H);              // house roof edge
  // boom (boomG, along +x): barrel under, rod out toward the stick; a
  // second cylinder on top drives the stick
  cyl(.1, 2.2, mat.part, 1.4, -.36, 0, Bm, 'x');
  cyl(.055, 1.3, mat.paint, 3.15, -.36, 0, Bm, 'x');
  cyl(.085, 1.6, mat.part, 2.9, .38, 0, Bm, 'x');
  cyl(.05, 1.1, mat.paint, 4.2, .38, 0, Bm, 'x');
  cyl(.1, .6, mat.metal, 0, 0, 0, Bm, 'z');                        // boom foot pin
  cyl(.1, .56, mat.metal, L1, 0, 0, Bm, 'z');                      // boom-stick pin
  // stick (stickG): bucket cylinder along the top, pins, bucket teeth
  cyl(.075, 1.8, mat.part, 1.4, .27, 0, St, 'x');
  cyl(.045, 1.1, mat.paint, 2.75, .27, 0, St, 'x');
  cyl(.09, 1.02, mat.metal, L2, 0, 0, St, 'z');                    // stick-bucket pin
  for (let i = 0; i < 4; i++) piece(.16, .09, .1, mat.metal, L2 + .5, -.62, -.33 + i * .22, St);
  [g, hg, boomG, stickG].forEach((grp, i) => flushParts(pools[i], grp));
}
function excavatorSim(P = {}) {
  const g = new THREE.Group();
  simYard(g, 26, 20);
  // the machine: tracks fixed, house slews, boom+stick reach by 2-link IK
  const L1 = 5, L2 = 4.2, PIV_Y = 1.9;
  box(1.1, .7, 4.2, mat.part, -.95, .35, 0, g);
  box(1.1, .7, 4.2, mat.part, .95, .35, 0, g);
  const hg = new THREE.Group(); hg.position.y = .7; g.add(hg);
  box(2.2, 1.3, 2.6, mat.post, 0, .75, -.3, hg);        // house
  box(1.4, 1, 1, mat.part, 0, .8, -1.6, hg);            // counterweight
  box(.9, 1, .9, mat.win, .8, 1.6, .4, hg);             // cab
  const boomG = new THREE.Group();
  boomG.position.set(0, PIV_Y - .7, .2); hg.add(boomG);
  box(L1, .5, .4, mat.metal, L1 / 2, 0, 0, boomG);
  const stickG = new THREE.Group();
  stickG.position.set(L1, 0, 0); boomG.add(stickG);
  box(L2, .32, .3, mat.metal, L2 / 2, 0, 0, stickG);
  const bucket = box(.9, .7, .95, mat.part, L2, -.3, 0, stickG);
  const spoilInBucket = box(.7, .4, .75, mat.wood, L2, .15, 0, stickG, false);
  spoilInBucket.visible = false;
  excavatorDetail(g, hg, boomG, stickG, L1, L2);
  // the trench: cells and flagged utilities come from the regional scenario;
  // the trench line, cell pitch, spoil zone and bite are the registry's
  // layout - read here and by the scripted operator, typed nowhere twice
  const LAY = D.sims.sims['excavator-trench'].layout;
  const SPEC = P.cells ?? [{ d: 1.5 }, { d: 1.5 }, { d: .5, util: true }, { d: 1.5 }];
  const CZ = LAY.trench_z, span = SPEC.length - 1;
  const cells = SPEC.map((c, i) => {
    const cx = (i - span / 2) * LAY.pitch;
    const m = new THREE.Mesh(boxGeo(1.8, .1, 1.8),
      new THREE.MeshStandardMaterial({ color: 0x53575a, roughness: .95 }));
    m.position.set(cx, .05, CZ); m.receiveShadow = true; g.add(m);
    return { x: cx, z: CZ, target: c.d, d: 0, util: !!c.util, struck: false, mesh: m };
  });
  const markW = SPEC.length * 2 + 1.2;
  box(markW, .04, .28, mat.paint, 0, .11, CZ - 1.1, g, false);  // trench edge marks
  box(markW, .04, .28, mat.paint, 0, .11, CZ + 1.1, g, false);
  // utility flagging: locate posts + a painted crossing stripe per flagged cell
  const flagMat = new THREE.MeshStandardMaterial({
    color: 0xf2c744, emissive: 0x6b5410, roughness: .5 });
  for (const c of cells.filter((x) => x.util)) {
    box(.1, 1.1, .1, flagMat, c.x - 1.1, .55, c.z, g);
    box(.1, 1.1, .1, flagMat, c.x + 1.1, .55, c.z, g);
    box(.3, .04, 2.4, flagMat, c.x, .12, c.z, g, false);
  }
  // spoil zone and its growing pile
  const PAD = { x: LAY.spoil[0], z: LAY.spoil[1] };
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 1.9, .08, 28),
    new THREE.MeshBasicMaterial({ color: 0x8a6a42, transparent: true, opacity: .4 }));
  pad.position.set(PAD.x, .05, PAD.z); g.add(pad);
  const pile = new THREE.Mesh(new THREE.ConeGeometry(1.3, 1.1, 16), mat.wood);
  pile.position.set(PAD.x, .1, PAD.z); pile.scale.setScalar(.01);
  pile.castShadow = true; g.add(pile);
  const st = { slew: .35, r: 5.5, bh: 1.4, act: 0, carrying: false, done: false,
               cS: 0, cR: 0, cB: 0,   // commanded lever levels, spooled
               strikes: 0, spoilIn: 0, spoilOut: 0, t0: null };
  const tipPos = () => new THREE.Vector3(
    Math.cos(st.slew) * st.r, st.bh, Math.sin(st.slew) * st.r);
  function cellShade(c) {
    const over = c.d > c.target + .01;
    const shade = Math.min(1, c.d / c.target);
    c.mesh.material.color.setHSL(over ? .02 : .58, over ? .45 : .2,
      .33 - .2 * shade);
  }
  function finish() {
    st.done = true;
    const atGrade = cells.filter((c) => Math.abs(c.d - c.target) < .01).length;
    const dumps = st.spoilIn + st.spoilOut;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'grade', value: atGrade + '/' + cells.length, ok: atGrade === cells.length },
      { axis: 'utility', value: String(st.strikes), ok: st.strikes === 0 },
      { axis: 'spoil', value: st.spoilIn + '/' + dumps, ok: st.spoilOut === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('excavator-trench', rows,
      atGrade === cells.length && st.strikes === 0 && st.spoilOut === 0);
  }
  return {
    group: g, orbit: true,
    mount: { parent: g, pos: [3.2, 0, 3.4], yaw: -.7 },
    action() {
      if (st.done) return;
      const tip = tipPos();
      if (!st.carrying) {
        const cell = cells.find((c) =>
          Math.hypot(tip.x - c.x, tip.z - c.z) < 1.1);
        if (cell && tip.y < .6 && cell.d < 2.5) {
          if (!st.t0) st.t0 = performance.now();
          cell.d += LAY.bite; st.carrying = true; spoilInBucket.visible = true;
          cellShade(cell);
          blip(180, 90, .18, 'sawtooth', .18);      // bite
          if (cell.util && cell.d > cell.target + .01 && !cell.struck) {
            cell.struck = true; st.strikes++;
            blip(980, 490, .6, 'square', .2);        // utility alarm
            buzz(320, .9);
          }
        }
      } else {
        st.carrying = false; spoilInBucket.visible = false;
        if (Math.hypot(tip.x - PAD.x, tip.z - PAD.z) < 1.9) st.spoilIn++;
        else st.spoilOut++;
        thud(); buzz(70, .3);
        pile.scale.setScalar(Math.min(1.6, .2 + st.spoilIn * .16));
        if (cells.every((c) => c.d >= c.target)) finish();
      }
    },
    update(dt) {
      if (st.done) return;
      const f = st.carrying ? LOADED : 1;
      const sr = .5, rr = 3.4 * f, hr = 2.6 * f;
      // house slew, stick and boom on the same spooling drive: a full
      // bucket does not start or stop where the lever does - and it swings
      // the boom out slower than an empty one does
      st.cS = drive(st.cS, axis(keys.KeyA, keys.KeyD), dt);
      st.cR = drive(st.cR, axis(keys.KeyS, keys.KeyW), dt);
      st.cB = drive(st.cB, axis(keys.KeyE, keys.KeyQ), dt);
      st.slew += sr * st.cS * dt;
      st.r = Math.max(2.6, Math.min(L1 + L2 - .6, st.r + rr * st.cR * dt));
      st.bh = Math.max(-2.4, Math.min(3.2, st.bh + hr * st.cB * dt));
      const moving = Math.abs(st.cS) * .4 + Math.abs(st.cR) * .4 + Math.abs(st.cB) * .5;
      st.act += (Math.min(1, moving) - st.act) * Math.min(1, 5 * dt);
      engineSet(.15 + st.act * .85);
      hg.rotation.y = -st.slew;
      // 2-link IK in the boom plane: reach r out, bucket height bh
      const py = PIV_Y;
      const dx = st.r, dy = st.bh - py;
      const d = Math.min(L1 + L2 - .05, Math.max(1.4, Math.hypot(dx, dy)));
      const base = Math.atan2(dy, dx);
      const cosA = Math.min(1, Math.max(-1,
        (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)));
      const cosB = Math.min(1, Math.max(-1,
        (L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2)));
      boomG.rotation.z = base + Math.acos(cosA);
      stickG.rotation.z = -(Math.PI - Math.acos(cosB));
      if (simView === 'cab') {
        const eye = hg.localToWorld(new THREE.Vector3(.8, 2.5, 1));
        const tip = tipPos();
        seatPose(eye.x, eye.y, eye.z, tip.x, Math.min(tip.y, .8), tip.z);
      }
    },
    gauges: () => ({
      slew: ((st.slew * 180 / Math.PI) % 360 + 360) % 360,
      reach: st.r,
      depth: st.bh,
      grade: { v: 0, txt: cells.filter((c) => Math.abs(c.d - c.target) < .01).length + '/' + cells.length },
      spoil: { v: st.spoilOut, txt: st.spoilIn + '/' + (st.spoilIn + st.spoilOut) },
      utility: { v: st.strikes, txt: String(st.strikes) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* --------------------------------------------------- forklift yard run --- */
function forkliftSim(P = {}) {
  const nGates = P.gates ?? 4, dockW = P.dock_w ?? 2.2;
  // the course geometry is the registry's layout - gate line, cone offset,
  // dock and start - read here and by the scripted operator that threads it
  const LAY = D.sims.sims['forklift-run'].layout, GL = LAY.gates;
  const laneEnd = -(GL.z0 - GL.pitch * nGates);   // the pallet waits one pitch past the last gate
  const yardHD = (laneEnd + 26) / 2;
  const g = new THREE.Group();
  simYard(g, 32, yardHD, 0, 16 - yardHD);
  const fl = new THREE.Group(); g.add(fl);
  box(1.6, 1.1, 2.6, mat.post, 0, .8, 0, fl);
  box(1.2, .9, 1.2, mat.win, 0, 1.75, -.3, fl);
  box(.15, 2.4, .15, mat.metal, -.55, 1.2, 1.4, fl);
  box(.15, 2.4, .15, mat.metal, .55, 1.2, 1.4, fl);
  const forks = new THREE.Group(); fl.add(forks);
  box(.18, .1, 1.5, mat.metal, -.4, .18, 2.2, forks);
  box(.18, .1, 1.5, mat.metal, .4, .18, 2.2, forks);
  for (const [wx, wz] of [[-.8, .9], [.8, .9], [-.8, -.9], [.8, -.9]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(.4, .4, .3, 14), mat.part);
    w.rotation.z = Math.PI / 2; w.position.set(wx, .4, wz);
    w.castShadow = true; fl.add(w);
  }
  // course: cone gates, pallet, dock — the gate count is the scenario's
  const GATES = Array.from({ length: nGates }, (_, i) =>
    [GL.side[i % GL.side.length] * GL.x, GL.z0 - GL.pitch * i, 0]);
  const cones = [], gates = [];
  GATES.forEach(([gx, gz], gi) => {
    const pair = [];
    for (const off of [-GL.cone_offset, GL.cone_offset]) {
      const c = new THREE.Mesh(new THREE.ConeGeometry(.32, .8, 12), mat.cone);
      c.position.set(gx + off, .4, gz); c.castShadow = true;
      g.add(c); cones.push(c); pair.push(c);
    }
    gates.push({ x: gx, z: gz, taken: false, pair });
  });
  const pallet = new THREE.Group(); g.add(pallet);
  box(1.2, .14, 1.2, mat.wood, 0, .07, 0, pallet);
  box(1, .7, 1, mat.brick, 0, .52, 0, pallet);
  pallet.position.set(0, 0, -laneEnd);
  const dock = new THREE.Mesh(new THREE.PlaneGeometry(dockW * 2 + .6, dockW * 2 + .6),
    new THREE.MeshBasicMaterial({ color: 0x41C4D4, transparent: true, opacity: .28 }));
  dock.rotation.x = -Math.PI / 2;
  dock.position.set(LAY.dock[0], .06, LAY.dock[1]); g.add(dock);
  const st = { v: 0, steer: 0, phi: Math.PI, carrying: false, done: false,
               hits: 0, t0: null, placed: false };
  fl.position.set(LAY.start[0], 0, LAY.start[1]); fl.rotation.y = st.phi;
  function finish(docked) {
    st.done = true;
    const taken = gates.filter(x => x.taken).length;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'gates', value: taken + '/' + gates.length, ok: taken === gates.length },
      { axis: 'cones', value: String(st.hits), ok: st.hits === 0 },
      { axis: 'docking', value: docked ? 'in the bay' : 'missed', ok: docked },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('forklift-run', rows,
      taken === gates.length && st.hits === 0 && docked);
  }
  return {
    group: g, orbit: false,
    mount: { parent: fl, pos: [0, .58, -.34], yaw: 0, seated: true },
    action() {
      if (st.done) return;
      const dir = new THREE.Vector3(Math.sin(st.phi), 0, Math.cos(st.phi));
      const tip = fl.position.clone().addScaledVector(dir, 2.4);
      if (!st.carrying) {
        if (Math.abs(st.v) < 1
          && tip.distanceTo(pallet.position) < 1.7) st.carrying = true;
      } else {
        st.carrying = false;
        pallet.position.set(tip.x, 0, tip.z);
        const inDock = Math.abs(pallet.position.x - dock.position.x) < dockW
          && Math.abs(pallet.position.z - dock.position.z) < dockW;
        finish(inDock);
      }
    },
    update(dt) {
      if (st.done) return;
      const acc = 5.5, drag = 1.6, vmax = 6;
      if (keys.KeyW || keys.ArrowUp) st.v += acc * dt;
      else if (keys.KeyS || keys.ArrowDown) st.v -= acc * dt;
      else st.v -= st.v * drag * dt;
      st.v = Math.max(-vmax / 2, Math.min(vmax, st.v));
      const target = (keys.KeyA || keys.ArrowLeft) ? .55
        : (keys.KeyD || keys.ArrowRight) ? -.55 : 0;
      st.steer += (target - st.steer) * Math.min(1, 8 * dt);
      if (Math.abs(st.v) > .05) {
        if (!st.t0) st.t0 = performance.now();
        st.phi += st.v / 2.2 * Math.tan(st.steer) * dt;
      }
      engineSet(Math.abs(st.v) / vmax);
      beeperSet(st.v < -.3);
      const dir = new THREE.Vector3(Math.sin(st.phi), 0, Math.cos(st.phi));
      fl.position.addScaledVector(dir, st.v * dt);
      fl.position.x = Math.max(-30, Math.min(30, fl.position.x));
      fl.position.z = Math.max(-(laneEnd + 8), Math.min(14, fl.position.z));
      fl.rotation.y = st.phi;
      if (st.carrying)
        pallet.position.copy(fl.position.clone().addScaledVector(dir, 2.4).setY(.35));
      // cones and gates
      for (const c of cones) {
        if (!c.userData.hit && c.position.distanceTo(fl.position) < 1.3) {
          c.userData.hit = true; c.rotation.z = 1.2; st.hits++;
          thud(); buzz(140);
        }
      }
      for (let gi = 0; gi < gates.length; gi++) {
        const gt = gates[gi];
        if (!gt.taken && (gi === 0 || gates[gi - 1].taken)
          && Math.hypot(fl.position.x - gt.x, fl.position.z - gt.z) < 2.4) {
          gt.taken = true;
          gt.pair.forEach((c) => { c.material = mat.steel; });
          blip(880, 1320, .18); buzz(60, .3);
        }
      }
      if (simView === 'driver') {
        // the seat: eye height over the chassis, sight line past the mast
        const eye = fl.position.clone().addScaledVector(dir, .5).setY(2.25);
        const at = eye.clone().addScaledVector(dir, 10).setY(1.7);
        seatPose(eye.x, eye.y, eye.z, at.x, at.y, at.z);
      } else {
        const camTo = fl.position.clone().addScaledVector(dir, -8.5).setY(5.2);
        const at = fl.position.clone().addScaledVector(dir, 4).setY(1.2);
        seatPose(camTo.x, camTo.y, camTo.z, at.x, at.y, at.z, Math.min(1, 5 * dt));
      }
    },
    gauges: () => ({
      speed: Math.abs(st.v) * 3.6,
      steer: st.steer * 180 / Math.PI,
      heading: ((st.phi * 180 / Math.PI) % 360 + 360) % 360,
      x: fl.position.x,
      z: fl.position.z,
      load: { v: st.carrying ? 1 : 0, txt: st.carrying ? '\\u25a0' : '\\u2013' },
      gates: { v: 0, txt: gates.filter(x => x.taken).length + '/' + gates.length },
      cones: { v: st.hits, txt: String(st.hits) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ------------------------------------------------------ weld bead run ---- */
function weldSim(P = {}) {
  const SEGS = P.segs ?? 10, BAND = P.band ?? [2, 5];
  const SEG_W = .45, FUSE = .42, BURN = 1.5, TRAVEL = .5;
  const seamL = SEGS * SEG_W, x0 = -seamL / 2;
  const g = new THREE.Group();
  simYard(g, 16, 12);
  // the bench: two plates meeting at the marked seam, welding screens behind
  const topY = 1.02;
  box(seamL + 1.6, .1, 2.2, mat.steel, 0, topY - .05, 0, g);
  for (const lx of [-seamL / 2 - .5, seamL / 2 + .5])
    for (const lz of [-.8, .8]) box(.14, .95, .14, mat.part, lx, .48, lz, g);
  box(seamL + 1.2, .05, .9, mat.metal, 0, topY + .02, -.6, g);   // plates
  box(seamL + 1.2, .05, .9, mat.metal, 0, topY + .02, .6, g);
  box(seamL, .02, .1, mat.paint, 0, topY + .05, 0, g, false);    // seam mark
  for (const sx of [-seamL / 2 - 2.2, seamL / 2 + 2.2]) {        // screens
    const scr = new THREE.Mesh(boxGeo(.08, 1.9, 3.2),
      new THREE.MeshStandardMaterial({ color: 0x5a3021, roughness: .7,
        transparent: true, opacity: .85 }));
    scr.position.set(sx, 1.3, 0); g.add(scr);
  }
  // the seam, segment by segment: dark until fused, amber in band,
  // pale out of band, a scorched hole where it burned through
  const segs = Array.from({ length: SEGS }, (_, i) => {
    const m = new THREE.Mesh(boxGeo(SEG_W - .04, .05, .16),
      new THREE.MeshStandardMaterial({ color: 0x22282b, roughness: .8 }));
    m.position.set(x0 + (i + .5) * SEG_W, topY + .06, 0); g.add(m);
    return { x: x0 + (i + .5) * SEG_W, heat: 0, good: 0,
             fused: false, burned: false, inBand: null, mesh: m };
  });
  // the torch, and the arc that lives under it
  const torch = new THREE.Group(); g.add(torch);
  const noz = new THREE.Mesh(new THREE.CylinderGeometry(.05, .08, .5, 10), mat.part);
  noz.rotation.z = .5; noz.position.y = .3; torch.add(noz);
  box(.07, .3, .07, mat.post, .22, .62, 0, torch, false);
  const arcGlow = new THREE.Mesh(new THREE.SphereGeometry(.09, 10, 10),
    new THREE.MeshStandardMaterial({ color: 0xffffff,
      emissive: 0xbfe8ff, emissiveIntensity: 2.4 }));
  arcGlow.visible = false; torch.add(arcGlow);
  const st = { x: x0 - .3, gap: 3.5, arc: false, done: false,
               burns: 0, t0: null };
  const segAt = () => {
    const i = Math.floor((st.x - x0) / SEG_W);
    return i >= 0 && i < SEGS ? segs[i] : null;
  };
  const inBand = () => st.gap >= BAND[0] && st.gap <= BAND[1];
  /* Arc length IS heat input. A long arc spreads the heat and loses it to
     the air, so the seam is slow to fuse - lack of fusion is the classic
     long-arc defect. A tight one concentrates it and burns through sooner.
     Inside the band the bead runs at rate, which is why the band is the
     thing being taught: it was scored before this and now it is also felt.
     SCHEMATIC - the shape of the relationship, not a heat-input formula. */
  const ARC_HEAT = .12;                      // per mm of arc off the band's middle
  const heatRate = () => {
    const mid = (BAND[0] + BAND[1]) / 2;
    return Math.max(.45, Math.min(1.35, 1 + (mid - st.gap) * ARC_HEAT));
  };
  function paint(s) {
    s.mesh.material.color.setHex(
      s.burned ? 0x0c0e0f : s.inBand ? 0xE8A33D : 0xb9c2c6);
    if (s.burned) s.mesh.scale.y = .4;
  }
  function bandPct() {
    const fused = segs.filter((s) => s.fused);
    return fused.length
      ? Math.round(100 * fused.filter((s) => s.inBand).length / fused.length) : 0;
  }
  function finish() {
    st.done = true; st.arc = false; arcGlow.visible = false; engineSet(0);
    const fused = segs.filter((s) => s.fused).length;
    const pct = bandPct();
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'fusion', value: fused + '/' + SEGS, ok: fused === SEGS },
      { axis: 'band', value: pct + '%', ok: pct >= 90 },
      { axis: 'burns', value: String(st.burns), ok: st.burns === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('weld-bead', rows, fused === SEGS && pct >= 90 && st.burns === 0);
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [5.5, 4.5, 8], tgt: [0, 1, 0] },
    mount: { parent: g, pos: [-1.4, 0, 1.7], yaw: Math.PI },
    action() {
      if (st.done) return;
      if (!st.arc) {
        if (st.gap <= 6) {
          st.arc = true;
          if (!st.t0) st.t0 = performance.now();
          blip(1400, 2600, .12, 'square', .08);           // strike
        }
      } else { st.arc = false; blip(900, 300, .1, 'square', .05); }
    },
    update(dt) {
      if (st.done) return;
      if (keys.KeyW) st.x = Math.min(x0 + seamL + .4, st.x + TRAVEL * dt);
      if (keys.KeyS) st.x = Math.max(x0 - .4, st.x - TRAVEL * dt);
      if (keys.KeyQ) st.gap = Math.min(7.5, st.gap + 4 * dt);
      if (keys.KeyE) st.gap = Math.max(.5, st.gap - 4 * dt);
      if (st.arc && st.gap > 6.2) {                       // too long: the arc pops out
        st.arc = false; blip(2200, 400, .2, 'square', .1);
      }
      const s = st.arc ? segAt() : null;
      if (s && !s.burned) {
        // both the heat and the in-band credit are weighted the same way, so
        // the band score reads as the share of HEAT laid down in the band
        const hr = heatRate() * dt;
        s.heat += hr;
        if (inBand()) s.good += hr;
        if (!s.fused && s.heat >= FUSE) {
          s.fused = true; s.inBand = s.good / s.heat >= .75; paint(s);
          if (segs.every((x) => x.fused || x.burned)) return finish();
        }
        if (s.heat >= BURN) {                             // lingered: burn-through
          s.burned = true; s.fused = false; s.inBand = null; st.burns++;
          paint(s); blip(240, 60, .5, 'sawtooth', .22); buzz(300, .9);
          if (segs.every((x) => x.fused || x.burned)) return finish();
        }
      }
      torch.position.set(st.x, topY + .12 + st.gap * .022, 0);
      arcGlow.visible = st.arc;
      if (st.arc) arcGlow.scale.setScalar(.8 + .5 * Math.abs(Math.sin(performance.now() / 37)));
      arcGlow.position.y = -.02 - st.gap * .02;
      engineSet(st.arc ? .55 + .25 * Math.random() : 0);  // crackle drive (audio only)
      if (simView === 'visor')
        seatPose(st.x - .7, topY + 1.15, 1.45, st.x + .2, topY + .05, 0);
    },
    gauges: () => {
      const s = segAt();
      return {
        gap: st.gap,
        heat: Math.min(100, ((s && !s.burned ? s.heat : 0) / BURN) * 100),
        seam: { v: 0, txt: segs.filter((x) => x.fused).length + '/' + SEGS },
        band: { v: 0, txt: bandPct() + '%' },
        burns: { v: st.burns, txt: String(st.burns) },
        time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
      };
    },
  };
}

/* --------------------------------------------------- scaffold bay build --- */
function scaffoldSim(P = {}) {
  const PLANKS = P.planks ?? 3, RAILS = P.rails ?? 2;
  const g = new THREE.Group();
  simYard(g, 13, 10);
  const railMat = new THREE.MeshStandardMaterial({ color: 0xd8a13a, roughness: .5 });
  const alu = new THREE.MeshStandardMaterial({ color: 0xa8b4b8,
    roughness: .45, metalness: .5 });
  const mk = (geo, m, x, y, z) => {
    const mesh = new THREE.Mesh(geo, m);
    mesh.position.set(x, y, z); mesh.castShadow = true;
    mesh.visible = false; g.add(mesh);
    return mesh;
  };
  // the bay's parts, all prebuilt and hidden - placing a part reveals it.
  // STAGE LAW: sills, frames, braces, planks, then rails, and the rack
  // refuses anything out of order.
  const parts = [];
  for (const [sx, sz] of [[-1.6, -.75], [-1.6, .75], [1.6, -.75], [1.6, .75]])
    parts.push({ stage: 0,
      mesh: mk(boxGeo(.5, .1, .5), mat.wood, sx, .1, sz) });
  for (const fx of [-1.6, 1.6]) {
    const fg = new THREE.Group(); fg.position.set(fx, 0, 0);
    fg.visible = false; g.add(fg);
    for (const pz of [-.75, .75]) {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, 2.3, 8), alu);
      post.position.set(0, 1.3, pz); post.castShadow = true; fg.add(post);
    }
    for (const ry of [.6, 2]) {
      const rung = new THREE.Mesh(new THREE.CylinderGeometry(.04, .04, 1.5, 8), alu);
      rung.rotation.x = Math.PI / 2; rung.position.set(0, ry, 0); fg.add(rung);
    }
    parts.push({ stage: 1, mesh: fg });
  }
  for (const bz of [-.8, .8]) {
    const br = new THREE.Mesh(new THREE.CylinderGeometry(.035, .035, 3.7, 8), alu);
    br.rotation.z = Math.PI / 2 - .55; br.position.set(0, 1.3, bz);
    br.castShadow = true; br.visible = false; g.add(br);
    parts.push({ stage: 2, mesh: br });
  }
  for (let i = 0; i < PLANKS; i++) {
    const pz = -((PLANKS - 1) / 2) * .55 + i * .55;
    parts.push({ stage: 3,
      mesh: mk(boxGeo(3.4, .08, .5), mat.wood, 0, 2.14, pz) });
  }
  for (let i = 0; i < RAILS; i++) {
    const side = i % 2 ? .85 : -.85, ry = 2.65 + Math.floor(i / 2) * .4;
    parts.push({ stage: 4,
      mesh: mk(boxGeo(3.4, .07, .07), railMat, 0, ry, side) });
  }
  const STAGES = ['sills', 'frames', 'braces', 'planks', 'rails'];
  // the ghost previews where the selected rack's next part will land
  const ghost = new THREE.Mesh(boxGeo(1, 1, 1),
    new THREE.MeshBasicMaterial({ color: 0x41C4D4, transparent: true,
      opacity: .28, depthWrite: false }));
  ghost.visible = false; g.add(ghost);
  const gBox = new THREE.Box3(), gSize = new THREE.Vector3(), gMid = new THREE.Vector3();
  let gLast = null;   // the ghost target never moves once placed - recompute its box only when it changes, not every frame
  const st = { rack: 0, faults: 0, t0: null, done: false, la: false, ld: false, lr: false };
  const nextOf = (stage) => parts.find((p) => p.stage === stage && !p.mesh.visible);
  const legal = () => { for (let i = 0; i < 5; i++) if (nextOf(i)) return i; return -1; };
  function finish() {
    st.done = true; ghost.visible = false;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'sequence', value: String(st.faults), ok: st.faults === 0 },
      // a bay is complete when it is complete: finish() fires on the last
      // part, so this could never be anything but true. It is informational
      // now, and `sequence` is the gate that already enforces the rails-last
      // law this claimed to. An ungraded axis reports null, not a green tick.
      { axis: 'complete', value: parts.length + '/' + parts.length, ok: null },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('scaffold-bay', rows, st.faults === 0);
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [6, 4.5, 8.5], tgt: [0, 1.6, 0] },
    mount: { parent: g, pos: [2.4, 0, 1.8], yaw: -2.4 },
    action() {
      if (st.done) return;
      const lg = legal();
      if (lg < 0) return;
      if (st.rack !== lg) {                       // out of order: refused
        st.faults++;
        blip(150, 75, .32, 'square', .18); buzz(220, .8);
        return;
      }
      const p = nextOf(lg);
      p.mesh.visible = true;
      if (!st.t0) st.t0 = performance.now();
      blip(1250, 720, .07, 'triangle', .1);       // lock click
      if (!parts.some((x) => !x.mesh.visible)) finish();
    },
    update(dt) {
      if (st.done) return;
      // rack selection steps on the key edge, not the hold
      if (keys.KeyA && !st.la) st.rack = (st.rack + 4) % 5;
      if (keys.KeyD && !st.ld) st.rack = (st.rack + 1) % 5;
      if (keys.KeyR && !st.lr && legal() >= 0) st.rack = legal();
      st.la = !!keys.KeyA; st.ld = !!keys.KeyD; st.lr = !!keys.KeyR;
      engineSet(.06);
      const nx = nextOf(st.rack);
      if (nx) {
        if (nx !== gLast) {
          gLast = nx;
          gBox.setFromObject(nx.mesh);
          gBox.getSize(gSize); gBox.getCenter(gMid);
          ghost.position.copy(gMid);
          ghost.scale.set(Math.max(.12, gSize.x), Math.max(.12, gSize.y),
            Math.max(.12, gSize.z));
        }
        ghost.visible = true;
      } else { gLast = null; ghost.visible = false; }
      if (simView === 'deck') seatPose(2.7, 3.05, 0, -1.6, 2.1, 0);
    },
    gauges: () => ({
      rack: { v: 0, txt: STAGES[st.rack] },
      stage: { v: 0, txt: legal() < 0 ? '\\u2013' : STAGES[legal()] },
      placed: { v: 0, txt: parts.filter((p) => p.mesh.visible).length + '/' + parts.length },
      faults: { v: st.faults, txt: String(st.faults) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ------------------------------------------------- rigging signal call --- */
function riggingSim(P = {}) {
  const SEQ = P.seq ?? ['up', 'swing-r', 'out', 'down', 'stop'];
  const g = new THREE.Group();
  simYard(g, 18, 14);
  // a yard derrick: mast, slewing boom, trolley line, hook and load -
  // it moves ONLY on a correct call from the signalperson
  const MAST = 9;
  box(.8, MAST, .8, mat.metal, -4, MAST / 2, -3, g);
  const slewG = new THREE.Group(); slewG.position.set(-4, MAST, -3); g.add(slewG);
  box(10, .5, .6, mat.post, 5, 0, 0, slewG);
  box(3, .5, .6, mat.metal, -1.5, 0, 0, slewG);
  const cableGeo = new THREE.BufferGeometry().setFromPoints(
    [new THREE.Vector3(), new THREE.Vector3()]);
  g.add(new THREE.Line(cableGeo, new THREE.LineBasicMaterial({ color: 0xd8dde0 })));
  const load = box(1.6, 1.2, 1.6, mat.brick, 0, .6, 0, g);
  // the signal pad, painted where the operator can see the hands
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, .08, 24),
    new THREE.MeshBasicMaterial({ color: 0xE8A33D, transparent: true, opacity: .35 }));
  pad.position.set(4.5, .06, 6.2); g.add(pad);
  const st = { i: 0, wrong: 0, t0: null, done: false, given: '\\u2013',
               slew: .55, r: 5.5, h: 3.2, latch: {},
               tgt: null };
  const hookPos = () => {
    const tip = slewG.localToWorld(new THREE.Vector3(st.r, 0, 0));
    return new THREE.Vector3(tip.x, st.h, tip.z);
  };
  function finish() {
    st.done = true;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'calls', value: st.i + '/' + SEQ.length, ok: st.i === SEQ.length },
      { axis: 'wrong', value: String(st.wrong), ok: st.wrong === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('rigging-signals', rows, st.i === SEQ.length && st.wrong === 0);
  }
  function give(sig) {
    if (st.done || st.tgt) return;         // the crane is still moving: hold
    st.given = sig;
    /* A stop ends the lift from ANYWHERE. This used to sit inside the
       correct-signal branch, which meant a finished card had by definition
       signed every call - so the `calls` gate could not fail, on a seat
       whose whole lesson is that a signalperson may stop the work at any
       moment. Stopping early now ends the run with the unsigned calls
       counted against it, which is what the gate was always for. */
    if (sig === 'stop') { if (sig === SEQ[st.i]) st.i++; return finish(); }
    if (sig === SEQ[st.i]) {
      if (!st.t0) st.t0 = performance.now();
      blip(1450, 1900, .1, 'sine', .12);   // the whistle: call acknowledged
      setTimeout(() => blip(1450, 1900, .1, 'sine', .12), 140);
      st.i++;
      st.tgt = {
        'up': { h: st.h + 2.4 }, 'down': { h: Math.max(1.2, st.h - 2.4) },
        'swing-l': { slew: st.slew - .55 }, 'swing-r': { slew: st.slew + .55 },
        'out': { r: Math.min(9, st.r + 2.2) }, 'in': { r: Math.max(2.5, st.r - 2.2) },
      }[sig];
    } else {                               // out of turn: the crane holds
      st.wrong++;
      blip(220, 110, .35, 'square', .16); buzz(200, .7);
    }
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [12, 9, 15], tgt: [0, 4, 0] },
    mount: { parent: g, pos: [4.5, .1, 6.2], yaw: -2.55, armUp: true },
    action() { give('stop'); },
    update(dt) {
      if (!st.done) {
        const SIGS = { KeyQ: 'up', KeyE: 'down', KeyA: 'swing-l',
                       KeyD: 'swing-r', KeyW: 'out', KeyS: 'in' };
        for (const [k, sig] of Object.entries(SIGS)) {
          if (keys[k] && !st.latch[k]) give(sig);
          st.latch[k] = !!keys[k];
        }
        if (st.tgt) {                      // one smooth move per call
          let close = true;
          for (const [prop, want] of Object.entries(st.tgt)) {
            st[prop] += (want - st[prop]) * Math.min(1, 3.2 * dt);
            if (Math.abs(want - st[prop]) > .04) close = false;
          }
          if (close) { Object.assign(st, st.tgt); st.tgt = null; }
        }
        engineSet(st.tgt ? .6 : .12);
      }
      slewG.rotation.y = -st.slew;
      const hp = hookPos();
      load.position.set(hp.x, Math.max(.6, hp.y - 1.4), hp.z);
      const pts = cableGeo.attributes.position.array;
      const tip = slewG.localToWorld(new THREE.Vector3(st.r, 0, 0));
      pts[0] = tip.x; pts[1] = tip.y; pts[2] = tip.z;
      pts[3] = load.position.x; pts[4] = load.position.y + .6; pts[5] = load.position.z;
      cableGeo.attributes.position.needsUpdate = true;
      if (simView === 'signal') {
        // the signalperson's eye: on the pad, watching the load
        seatPose(4.5, 1.75, 7.1, load.position.x, load.position.y + 1, load.position.z);
      }
    },
    gauges: () => ({
      step: { v: 0, txt: st.i + '/' + SEQ.length },
      called: { v: 0, txt: st.done ? '\\u2013' : (SEQ[st.i] ?? '\\u2013') },
      given: { v: 0, txt: st.given },
      wrong: { v: st.wrong, txt: String(st.wrong) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ------------------------------------------------- load chart judgment --- */
function loadChartSim(P = {}) {
  const CHART = D.sims.sims['load-chart'].chart;
  const cap = Object.fromEntries(CHART);
  const PICKS = P.picks ?? [{ w: 3, r: 4 }, { w: 4.8, r: 6 }, { w: 4.1, r: 8 }];
  const g = new THREE.Group();
  simYard(g, 18, 14);
  // the crane whose chart it is: mast and a fixed boom over the pick line
  const MAST = 9;
  box(.8, MAST, .8, mat.metal, -6, MAST / 2, -4, g);
  box(14, .5, .6, mat.post, 1, MAST, -4, g);
  // the pick line: a painted tick at every chart radius
  for (const [r] of CHART) {
    box(.18, .04, 1.2, mat.paint, -6 + r, .06, -4, g, false);
  }
  // the chart board - one honest number per radius, drawn as data
  const cc = document.createElement('canvas'); cc.width = 256; cc.height = 320;
  const cx2 = cc.getContext('2d');
  const ctex = new THREE.CanvasTexture(cc);
  function drawChart(hi) {
    cx2.fillStyle = '#0C1113'; cx2.fillRect(0, 0, 256, 320);
    cx2.strokeStyle = '#E8A33D'; cx2.lineWidth = 6; cx2.strokeRect(3, 3, 250, 314);
    cx2.fillStyle = '#E8EDEC'; cx2.font = '700 30px "Barlow Condensed", sans-serif';
    cx2.fillText('LOAD CHART', 42, 44);
    cx2.font = '26px "IBM Plex Mono", monospace';
    CHART.forEach(([r, t2], i) => {
      const y = 92 + i * 44;
      if (i === hi) { cx2.fillStyle = 'rgba(232,163,61,.28)'; cx2.fillRect(10, y - 30, 236, 40); }
      cx2.fillStyle = i === hi ? '#E8A33D' : '#93A3A6';
      cx2.fillText(String(r).padStart(2) + ' m', 26, y);
      cx2.fillStyle = '#E8EDEC';
      cx2.fillText(t2.toFixed(1) + ' t', 140, y);
    });
    ctex.needsUpdate = true;
  }
  drawChart(-1);
  const board = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 3.25),
    new THREE.MeshBasicMaterial({ map: ctex }));
  board.position.set(4, 2.1, 3); board.rotation.y = -.5; g.add(board);
  box(.14, 2.2, .14, mat.part, 3.2, 1.1, 3.4, g);
  box(.14, 2.2, .14, mat.part, 4.8, 1.1, 2.6, g);
  // `respawn` is sim time, not a wall-clock timer, so the next pick lands
  // the same number of steps after a judgment under any drive - the frame
  // loop or the scripted operator's fixed-step sweep
  const st = { i: 0, errs: 0, over: 0, t0: null, done: false, hi: -1,
               lq: false, le: false, lx: false, respawn: 0 };
  let loadMesh = null, loadLab = null;
  const anims = [];
  function spawn() {
    if (st.done) return;
    if (st.i >= PICKS.length) return finish();
    const p = PICKS[st.i];
    const s2 = .7 + p.w * .13;
    loadMesh = box(s2, s2 * .8, s2, mat.brick, -6 + p.r, s2 * .4, -4, g);
    loadLab = label(p.w.toFixed(1) + ' t', p.r + ' m radius', .55,
      { kind: 'readout' });
    loadLab.position.set(-6 + p.r, s2 * .8 + 1.2, -4); g.add(loadLab);
  }
  spawn();
  function finish() {
    st.done = true;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'judgments', value: (PICKS.length - st.errs) + '/' + PICKS.length,
        ok: st.errs === 0 },
      { axis: 'overloads', value: String(st.over), ok: st.over === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('load-chart', rows, st.errs === 0);
  }
  function judge(accept) {
    if (st.done || !loadMesh) return;
    const p = PICKS[st.i];
    const legal = p.w <= cap[p.r];
    if (!st.t0) st.t0 = performance.now();
    const m = loadMesh, lb = loadLab;
    loadMesh = null; loadLab = null;
    if (accept === legal) {
      if (accept) { blip(1100, 1500, .12, 'triangle', .12); anims.push({ m, lb, up: true }); }
      else { blip(700, 500, .15, 'triangle', .1); anims.push({ m, lb, up: false }); }
    } else {
      st.errs++;
      anims.push({ m, lb, up: false });
      if (accept) {                          // an overweight pick accepted
        st.over++;
        blip(240, 90, .6, 'sawtooth', .22); buzz(320, .9);
      } else { blip(300, 200, .3, 'square', .12); buzz(120, .4); }
    }
    st.i++;
    st.respawn = .65;
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [10, 7, 13], tgt: [0, 2.5, 0] },
    mount: { parent: g, pos: [2.4, 0, 4.6], yaw: 2.5 },
    action() { judge(true); },
    update(dt) {
      if (!st.done) {
        if (st.respawn > 0) {
          st.respawn -= dt;
          if (st.respawn <= 0) { st.respawn = 0; spawn(); }
        }
        if (keys.KeyX && !st.lx) judge(false);
        st.lx = !!keys.KeyX;
        if (keys.KeyQ && !st.lq) { st.hi = (st.hi + CHART.length) % CHART.length; drawChart(st.hi); }
        if (keys.KeyE && !st.le) { st.hi = (st.hi + 1) % CHART.length; drawChart(st.hi); }
        st.lq = !!keys.KeyQ; st.le = !!keys.KeyE;
        engineSet(anims.some((a) => a.up) ? .5 : .1);
      }
      for (let i = anims.length - 1; i >= 0; i--) {
        const a = anims[i];
        if (a.up) a.m.position.y += 2.6 * dt;
        else a.m.position.z -= 2.6 * dt;
        a.lb.position.copy(a.m.position).y += 1.4;
        if (a.m.position.y > 6.5 || a.m.position.z < -9) {
          // freed here, at removal, rather than waiting on a teardown that
          // may be minutes away if this run keeps going: disposeOf() drops
          // the sign from labelSet and releases its (shared) texture
          g.remove(a.m); g.remove(a.lb);
          disposeOf(a.lb);
          anims.splice(i, 1);
        }
      }
      if (simView === 'chart')
        seatPose(2.7, 2.15, 4.9, board.position.x, board.position.y, board.position.z);
    },
    gauges: () => {
      const p = PICKS[Math.min(st.i, PICKS.length - 1)];
      return {
        pick: { v: 0, txt: Math.min(st.i, PICKS.length) + '/' + PICKS.length },
        load: p.w,
        radius: p.r,
        chart: cap[p.r],
        errors: { v: st.errs, txt: String(st.errs) },
        time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
      };
    },
  };
}

/* ----------------------------------------- pressure washer surface clean --- */
function pressureWasherSim(P = {}) {
  // the cell size and standoff window are the registry's layout - read
  // here and by the scripted operator that sweeps the same grid
  const LAY = D.sims.sims['pressure-washer'].layout;
  const COLS = P.cols ?? 6, ROWS = P.rows ?? 4, CELL = LAY.cell;
  const panelW = COLS * CELL, panelH = ROWS * CELL, x0 = -panelW / 2;
  const g = new THREE.Group();
  simYard(g, 14, 11);
  // the fouled test panel, upright and facing the yard
  box(panelW + .3, panelH + .3, .1, mat.metal, 0, panelH / 2 + .4, -.06, g);
  const FOUL = 0x5b4a30, CLEAN = 0xaeb8ba, SCORCH = 0x241c14;
  const cells = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const cx = x0 + (c + .5) * CELL, cy = (r + .5) * CELL + .4;
    const m = new THREE.Mesh(boxGeo(CELL - .05, CELL - .05, .05),
      new THREE.MeshStandardMaterial({ color: FOUL, roughness: .95 }));
    m.position.set(cx, cy, .01); g.add(m);
    cells.push({ expose: 0, bad: 0, clean: false, damaged: false, mesh: m });
  }
  // the containment berm - not shown until deployed, a habit the run checks
  const berm = box(panelW + 1, .28, .5, mat.paint, 0, .14, 1.3, g, false);
  berm.visible = false;
  // the wand: a hand tool standing off the panel along Z
  const wand = new THREE.Group(); g.add(wand);
  box(.1, .1, .5, mat.part, 0, 0, .2, wand, false);
  box(.08, .08, .28, mat.metal, 0, 0, -.14, wand, false);
  const jet = new THREE.Mesh(new THREE.SphereGeometry(.09, 10, 10),
    new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0x9fd8ff,
      emissiveIntensity: 2.2 }));
  jet.position.set(0, 0, -.3); jet.visible = false; wand.add(jet);
  const EFF_MAX = LAY.standoff.effective_max, DAMAGE_GAP = LAY.standoff.damage_under;
  const CLEAN_DWELL = .55, DAMAGE_DWELL = .9;
  const st = { u: 0, v: panelH / 2, gap: 1.0, spray: false, done: false,
               damage: 0, containSet: false, containOk: null, t0: null, lc: false };
  const cellAt = () => {
    const c = Math.floor((st.u - x0) / CELL), r = Math.floor(st.v / CELL);
    return c >= 0 && c < COLS && r >= 0 && r < ROWS ? cells[r * COLS + c] : null;
  };
  function paint(c) {
    c.mesh.material.color.setHex(c.damaged ? SCORCH : c.clean ? CLEAN : FOUL);
    if (c.damaged) c.mesh.scale.z = .3;
  }
  function finish() {
    st.done = true; st.spray = false; jet.visible = false; engineSet(0);
    const cleaned = cells.filter((c) => c.clean).length;
    const pct = Math.round(100 * cleaned / cells.length);
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'coverage', value: pct + '%', ok: pct >= 95 },
      { axis: 'damage', value: String(st.damage), ok: st.damage === 0 },
      { axis: 'containment', value: st.containOk ? 'set before spray' : 'set late or never',
        ok: !!st.containOk },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('pressure-washer', rows,
      pct >= 95 && st.damage === 0 && !!st.containOk);
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [5, 4, 7.5], tgt: [0, panelH / 2, 0] },
    mount: { parent: g, pos: [-panelW / 2 - 1.4, 0, 1.4], yaw: -.5 },
    action() {
      if (st.done) return;
      st.spray = !st.spray;
      if (st.spray) {
        if (st.containOk === null) st.containOk = st.containSet;
        if (!st.t0) st.t0 = performance.now();
        blip(220, 340, .14, 'sawtooth', .06);
      } else blip(340, 180, .1, 'sawtooth', .05);
    },
    update(dt) {
      if (st.done) return;
      const SPD = .95;
      if (keys.KeyA) st.u = Math.max(x0, st.u - SPD * dt);
      if (keys.KeyD) st.u = Math.min(x0 + panelW, st.u + SPD * dt);
      if (keys.KeyW) st.v = Math.min(panelH, st.v + SPD * dt);
      if (keys.KeyS) st.v = Math.max(0, st.v - SPD * dt);
      if (keys.KeyQ) st.gap = Math.min(3.2, st.gap + 2.2 * dt);
      if (keys.KeyE) st.gap = Math.max(.2, st.gap - 2.2 * dt);
      if (keys.KeyC && !st.lc) {
        st.containSet = !st.containSet; berm.visible = st.containSet;
        blip(st.containSet ? 500 : 300, st.containSet ? 800 : 200, .12, 'triangle', .1);
      }
      st.lc = !!keys.KeyC;
      const cell = st.spray ? cellAt() : null;
      if (cell && !cell.damaged) {
        if (st.gap <= EFF_MAX) {
          cell.expose += dt;
          if (!cell.clean && cell.expose >= CLEAN_DWELL) { cell.clean = true; paint(cell); }
        }
        if (st.gap <= DAMAGE_GAP) {
          cell.bad += dt;
          if (cell.bad >= DAMAGE_DWELL) {
            cell.damaged = true; cell.clean = false; st.damage++; paint(cell);
            blip(240, 60, .5, 'sawtooth', .22); buzz(300, .9);
          }
        }
        if (cells.every((c) => c.clean || c.damaged)) return finish();
      }
      engineSet(st.spray ? .6 : .1);
      wand.position.set(st.u, st.v + .4, st.gap);
      jet.visible = st.spray;
      if (jet.visible) jet.scale.setScalar(.8 + .4 * Math.abs(Math.sin(performance.now() / 45)));
      if (simView === 'wand')
        seatPose(st.u - .3, st.v + .55, st.gap + .5, st.u, st.v + .4, -.06);
    },
    gauges: () => ({
      u: st.u,
      v: st.v,
      gap: st.gap,
      coverage: { v: 0, txt: Math.round(100 * cells.filter((c) => c.clean).length / cells.length) + '%' },
      damage: { v: st.damage, txt: String(st.damage) },
      containment: { v: 0, txt: st.containSet ? '\\u2713' : '\\u2013' },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* --------------------------------------------- airless paint sprayer finish --- */
function paintSprayerSim(P = {}) {
  // cell size, masked margin and standoff window: the registry's layout,
  // shared with the scripted operator exactly as the washer bench's is
  const LAY = D.sims.sims['airless-sprayer'].layout;
  const COLS = P.cols ?? 6, ROWS = P.rows ?? 4, CELL = LAY.cell;
  const panelW = COLS * CELL, panelH = ROWS * CELL, x0 = -panelW / 2, MASK = LAY.mask;
  const g = new THREE.Group();
  simYard(g, 14, 11);
  // the wall, oversized so a masked boundary sits inside its own face
  box(panelW + MASK * 2 + .3, panelH + MASK * 2 + .3, .1, mat.wall,
    0, panelH / 2 + .4, -.06, g);
  // masking tape traced exactly at the paintable boundary
  box(panelW + .06, .04, .04, mat.paint, 0, .4, .02, g, false);
  box(panelW + .06, .04, .04, mat.paint, 0, panelH + .4, .02, g, false);
  box(.04, panelH + .06, .04, mat.paint, x0, panelH / 2 + .4, .02, g, false);
  box(.04, panelH + .06, .04, mat.paint, x0 + panelW, panelH / 2 + .4, .02, g, false);
  const BASE = 0x8a8f8f, COAT = 0xE8A33D, RUN = 0x7a4a12;
  const cells = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const cx = x0 + (c + .5) * CELL, cy = (r + .5) * CELL + .4;
    const m = new THREE.Mesh(boxGeo(CELL - .05, CELL - .05, .05),
      new THREE.MeshStandardMaterial({ color: BASE, roughness: .85 }));
    m.position.set(cx, cy, .01); g.add(m);
    cells.push({ expose: 0, bad: 0, coated: false, run: false, mesh: m });
  }
  // the gun: a hand tool standing off the wall along Z
  const gun = new THREE.Group(); g.add(gun);
  box(.1, .1, .5, mat.part, 0, 0, .2, gun, false);
  box(.08, .08, .28, mat.metal, 0, 0, -.14, gun, false);
  const jet = new THREE.Mesh(new THREE.SphereGeometry(.09, 10, 10),
    new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xE8A33D,
      emissiveIntensity: 2 }));
  jet.position.set(0, 0, -.3); jet.visible = false; gun.add(jet);
  const EFF_MAX = LAY.standoff.effective_max, RUN_GAP = LAY.standoff.damage_under;
  const COAT_DWELL = .5, RUN_DWELL = .9;
  const st = { u: 0, v: panelH / 2, gap: 1.0, spray: false, done: false,
               runs: 0, overspray: 0, inOver: false, t0: null };
  const cellAt = () => {
    const c = Math.floor((st.u - x0) / CELL), r = Math.floor(st.v / CELL);
    return c >= 0 && c < COLS && r >= 0 && r < ROWS ? cells[r * COLS + c] : null;
  };
  function paint(c) {
    c.mesh.material.color.setHex(c.run ? RUN : c.coated ? COAT : BASE);
  }
  function finish() {
    st.done = true; st.spray = false; jet.visible = false; engineSet(0);
    const coated = cells.filter((c) => c.coated && !c.run).length;
    const pct = Math.round(100 * coated / cells.length);
    const holidays = cells.length - coated;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'coverage', value: pct + '%', ok: pct >= 95 },
      { axis: 'runs', value: String(st.runs), ok: st.runs === 0 },
      { axis: 'holidays', value: String(holidays), ok: holidays === 0 },
      { axis: 'overspray', value: String(st.overspray), ok: st.overspray === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('airless-sprayer', rows,
      pct >= 95 && st.runs === 0 && holidays === 0 && st.overspray === 0);
  }
  return {
    group: g, orbit: true,
    orbitCam: { pos: [5, 4, 7.5], tgt: [0, panelH / 2, 0] },
    mount: { parent: g, pos: [-panelW / 2 - 1.4, 0, 1.4], yaw: -.5 },
    action() {
      if (st.done) return;
      st.spray = !st.spray;
      if (st.spray) {
        if (!st.t0) st.t0 = performance.now();
        blip(260, 420, .12, 'sawtooth', .07);
      } else blip(340, 180, .1, 'sawtooth', .05);
    },
    update(dt) {
      if (st.done) return;
      const SPD = .95;
      if (keys.KeyA) st.u = Math.max(x0 - MASK - .3, st.u - SPD * dt);
      if (keys.KeyD) st.u = Math.min(x0 + panelW + MASK + .3, st.u + SPD * dt);
      if (keys.KeyW) st.v = Math.min(panelH + MASK, st.v + SPD * dt);
      if (keys.KeyS) st.v = Math.max(-MASK, st.v - SPD * dt);
      if (keys.KeyQ) st.gap = Math.min(3.2, st.gap + 2.2 * dt);
      if (keys.KeyE) st.gap = Math.max(.2, st.gap - 2.2 * dt);
      const outMask = st.u < x0 - .02 || st.u > x0 + panelW + .02
        || st.v < .02 || st.v > panelH - .02;
      if (st.spray && outMask && !st.inOver) {
        st.inOver = true; st.overspray++;
        blip(180, 90, .3, 'square', .16); buzz(180, .6);
      }
      if (!st.spray || !outMask) st.inOver = false;
      const cell = st.spray && !outMask ? cellAt() : null;
      if (cell && !cell.run) {
        if (st.gap <= EFF_MAX) {
          cell.expose += dt;
          if (!cell.coated && cell.expose >= COAT_DWELL) { cell.coated = true; paint(cell); }
        }
        if (st.gap <= RUN_GAP) {
          cell.bad += dt;
          if (cell.bad >= RUN_DWELL) {
            // a run is a defect, not coverage: this used to mark the cell
            // coated as well, so the terminator (every cell coated) made
            // 100% coverage and zero holidays the only reachable score.
            // The washer bench already had this right - damaged is not clean
            cell.run = true; st.runs++; paint(cell);
            blip(200, 70, .4, 'sawtooth', .18); buzz(260, .7);
          }
        }
        if (cells.every((c) => c.coated || c.run)) return finish();
      }
      engineSet(st.spray ? .6 : .1);
      gun.position.set(st.u, st.v + .4, st.gap);
      jet.visible = st.spray;
      if (jet.visible) jet.scale.setScalar(.8 + .4 * Math.abs(Math.sin(performance.now() / 45)));
      if (simView === 'spray')
        seatPose(st.u - .3, st.v + .55, st.gap + .5, st.u, st.v + .4, -.06);
    },
    gauges: () => ({
      u: st.u,
      v: st.v,
      gap: st.gap,
      coverage: { v: 0, txt: Math.round(100 * cells.filter((c) => c.coated && !c.run).length / cells.length) + '%' },
      runs: { v: st.runs, txt: String(st.runs) },
      holidays: { v: 0, txt: String(cells.filter((c) => !c.coated || c.run).length) },
      overspray: { v: st.overspray, txt: String(st.overspray) },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ------------------------------------------ scripted reference operator
   Every seat can be driven by a scripted reference operator: one policy
   per sim, a deterministic function of the seat's own gauges() readout
   (the same numbers the dash shows - nothing the sim keeps private), the
   scenario's params, the seat's declared layout and a level, plus a small
   per-run scratch memory (which procedure step it is on) and a fixed-seed
   generator the degraded levels draw their slips from. No model, no
   network, no Math.random anywhere below. Each policy is written as a
   switch over the procedure step ids the sims registry declares for that
   seat, in that order, so the Operator advisor's `seat.procedure` answer
   IS this code's outline. At `optimal` it passes every pass-gated axis on
   every regional scenario - opSweep() below is how the build proves it.
   Its runs are SCRIPTED episodes (D.sims.operatorHonesty): the operator's
   own record, never the learner's. Inputs land in the same `keys` object
   a keyboard fills and the same sim.action() Space calls, so the seat
   cannot tell the two apart - which is the point. */
/* ---------------------------------------------------- boom lift basket ----
   An aerial work platform: a turret on a chassis on the level pad, a
   two-stage boom, a railed basket. Schematic kinematics - swing, boom
   elevation, extension - with one honest envelope: outreach x platform
   load against the rated moment the registry's layout declares. The
   overhead line, where a scenario has one, is an exclusion cylinder the
   basket must never enter. Tie-off and stabilizers are latched facts:
   set before the basket first leaves the ground, or late. */
function boomLiftSim(P = {}) {
  const LAY = D.sims.sims['boom-lift'].layout;
  const PTS = P.points ?? [[-3.5, 7, 7], [0, 7, 7], [3.5, 7, 7]];
  const LINE = P.line ?? null;
  const g = new THREE.Group();
  simYard(g, 22, 18);
  const PIV = LAY.pivot_y, L0 = LAY.boom_min, L1 = LAY.boom_max, EXT = L1 - L0;
  const EL_MAX = LAY.elev_max_deg * Math.PI / 180;
  const MAX_OUT = LAY.rated_moment / LAY.load_kg;
  // the pad, the chassis and its wheels, four stabilizer feet (down = set)
  box(6.4, .12, 4.4, mat.slab, 0, .06, 0, g, false);
  box(2.6, .9, 1.7, mat.post, 0, .75, 0, g);
  for (const [wx, wz] of [[-1.05, .95], [1.05, .95], [-1.05, -.95], [1.05, -.95]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(.42, .42, .32, 14), mat.part);
    w.rotation.x = Math.PI / 2; w.position.set(wx, .42, wz); w.castShadow = true; g.add(w);
  }
  const feet = [[-2.1, 1.5], [2.1, 1.5], [-2.1, -1.5], [2.1, -1.5]].map(([fx, fz]) => {
    box(1.3, .14, .14, mat.metal, fx / 2, 1.0, fz, g);            // the outrigger arm
    const leg = box(.14, .9, .14, mat.metal, fx, 1.05, fz, g);     // the leg: drops when set
    box(.5, .08, .5, mat.part, fx, .12, fz, g, false);
    return leg;
  });
  const turret = new THREE.Group(); turret.position.y = PIV; g.add(turret);
  box(1.6, .7, 1.5, mat.part, 0, -.3, 0, turret);
  const boomG = new THREE.Group(); turret.add(boomG);
  box(L0, .44, .44, mat.metal, L0 / 2, 0, 0, boomG);
  const stage = box(EXT, .32, .32, mat.metal, L0 - EXT / 2, 0, 0, boomG);
  const basketG = new THREE.Group(); boomG.add(basketG);   // counter-rotates: hangs level
  box(1.8, .1, .9, mat.part, 0, -.55, 0, basketG);
  for (const [bx, bz] of [[-.85, -.4], [.85, -.4], [-.85, .4], [.85, .4]])
    box(.05, 1.1, .05, mat.post, bx, 0, bz, basketG, false);
  box(1.8, .05, .05, mat.post, 0, .5, -.4, basketG, false);
  box(1.8, .05, .05, mat.post, 0, .5, .4, basketG, false);
  box(.05, .05, .9, mat.post, -.85, .5, 0, basketG, false);
  box(.05, .05, .9, mat.post, .85, .5, 0, basketG, false);
  const anchor = box(.12, .12, .12, mat.steel, 0, .35, 0, basketG, false);
  // the work: a wall bay behind the points, one marker per point, in order
  const wz = Math.max(...PTS.map((p) => p[2])) + .9;
  box(18, 13, .6, mat.wall, 0, 6.5, wz, g);
  const markMat = () => new THREE.MeshStandardMaterial({
    color: 0xE8A33D, emissive: 0x7a4d08, roughness: .5 });
  const marks = PTS.map(([px, py, pz], i) => {
    const m = box(.5, .5, .12, markMat(), px, py, wz - .36, g, false);
    m.userData.i = i; return m;
  });
  // the overhead line and its exclusion zone, drawn as what they are
  let zone = null;
  if (LINE) {
    for (const px of [-14, 14]) box(.3, LINE.y + .4, .3, mat.metal, px, (LINE.y + .4) / 2, LINE.z, g);
    const wire = new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, 28, 8), mat.part);
    wire.rotation.z = Math.PI / 2; wire.position.set(0, LINE.y, LINE.z); g.add(wire);
    zone = new THREE.Mesh(new THREE.CylinderGeometry(LINE.r, LINE.r, 28, 20, 1, true),
      new THREE.MeshBasicMaterial({ color: 0xE07C68, transparent: true, opacity: .16,
        side: THREE.DoubleSide, depthWrite: false }));
    zone.rotation.z = Math.PI / 2; zone.position.set(0, LINE.y, LINE.z); g.add(zone);
  }
  const st = { sw: 0, el: 0, ext: 0, stab: false, tied: false, lifted: false,
               cS: 0, cE: 0, cQ: 0,   // commanded lever levels, spooled
               stabLate: false, tieLate: false, exceed: 0, inExceed: false,
               strikes: 0, inZone: false, next: 0, done: false, t0: null, act: 0 };
  const _bp = new THREE.Vector3();
  const boomLen = () => L0 + st.ext;
  function basketPos(out = new THREE.Vector3()) {
    const L = boomLen(), h = Math.cos(st.el) * L;
    return out.set(Math.cos(st.sw) * h, PIV + Math.sin(st.el) * L, Math.sin(st.sw) * h);
  }
  const outreach = () => Math.cos(st.el) * boomLen();
  const momentPct = () => outreach() * LAY.load_kg / LAY.rated_moment * 100;
  function finish() {
    st.done = true;
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const tieOk = st.tied && !st.tieLate, stabOk = st.stab && !st.stabLate;
    const rows = [
      { axis: 'reach', value: st.next + '/' + PTS.length, ok: st.next === PTS.length },
      { axis: 'envelope', value: String(st.exceed), ok: st.exceed === 0 },
      { axis: 'tie-off', value: tieOk ? 'clipped first' : st.tied ? 'clipped late' : 'never clipped', ok: tieOk },
      { axis: 'slope', value: stabOk ? 'set first' : st.stab ? 'set late' : 'never set', ok: stabOk },
      { axis: 'strikes', value: String(st.strikes), ok: st.strikes === 0 },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('boom-lift', rows,
      st.next === PTS.length && st.exceed === 0 && tieOk && stabOk && st.strikes === 0);
  }
  return {
    group: g, orbit: true, orbitCam: { pos: [22, 14, 24], tgt: [0, 5, 3] },
    mount: { parent: basketG, pos: [0, -.5, 0], yaw: -Math.PI / 2 },
    action() {
      if (st.done) return;
      const bp = basketPos();
      if (!st.lifted && !st.tied) {
        // on the ground: the harness clips to the basket anchor
        st.tied = true; st.t0 = performance.now();
        anchor.material = mat.post; blip(700, 1050, .12, 'triangle', .12);
        return;
      }
      const p = PTS[st.next];
      if (p && bp.distanceTo(_bp.set(p[0], p[1], p[2])) <= LAY.point_tol) {
        marks[st.next].material = mat.steel; st.next++;
        blip(880, 1320, .18); buzz(60, .3);
      }
    },
    update(dt) {
      if (st.done) return;
      const sr = .5, er = 1.6, qr = .45;
      st.cS = drive(st.cS, axis(keys.KeyA, keys.KeyD), dt);
      st.sw += sr * st.cS * dt;
      // the limit alarm: at the envelope the boom will not extend further
      // the boom will not extend past the rated moment however hard the
      // lever is held, and the drive still has to spool down off it
      st.cE = drive(st.cE, axis(keys.KeyS, keys.KeyW && momentPct() < 100), dt);
      st.cQ = drive(st.cQ, axis(keys.KeyE, keys.KeyQ), dt);
      st.ext = Math.max(0, Math.min(EXT, st.ext + er * st.cE * dt));
      st.el = Math.max(0, Math.min(EL_MAX, st.el + qr * st.cQ * dt));
      if (keys.KeyC && !st.lc && !st.lifted && !st.stab) {
        st.stab = true; for (const f of feet) f.position.y = .55;
        blip(320, 200, .25, 'square', .1);
      }
      st.lc = !!keys.KeyC;
      // the engine note follows the drive, not the lever: it is still
      // spooling down after the operator has let go
      const moving = Math.abs(st.cS) * .4 + Math.abs(st.cE) * .4 + Math.abs(st.cQ) * .5;
      st.act += (Math.min(1, moving) - st.act) * Math.min(1, 5 * dt);
      engineSet(.1 + st.act * .9);
      const bp = basketPos(_bp);
      if (!st.lifted && bp.y > LAY.stow_h) {
        // the basket leaves the ground: the two latched facts are read now
        st.lifted = true; st.tieLate = !st.tied; st.stabLate = !st.stab;
        if (!st.t0) st.t0 = performance.now();
      }
      const m = momentPct();
      if (m > 100 && !st.inExceed) {
        st.exceed++; st.inExceed = true; blip(1100, 500, .5, 'square', .18); buzz(220, .8);
      }
      if (m < 96) st.inExceed = false;
      if (LINE) {
        const d = Math.hypot(bp.y - LINE.y, bp.z - LINE.z);
        if (d < LINE.r && !st.inZone) {
          st.strikes++; st.inZone = true; zone.material.opacity = .4;
          blip(980, 490, .6, 'square', .2); buzz(320, .9);
        }
        if (d > LINE.r + .3 && st.inZone) { st.inZone = false; zone.material.opacity = .16; }
      }
      turret.rotation.y = -st.sw;
      boomG.rotation.z = st.el;
      stage.position.x = L0 - EXT / 2 + st.ext;
      basketG.position.x = boomLen();
      basketG.rotation.z = -st.el;
      /* Stowing ends the run whether or not every point was reached. The
         first clause made a stowed basket one that had by definition
         finished its work, so the `reach` gate could not fail - on the axis
         that exists to catch exactly that. */
      if (st.lifted && bp.y <= LAY.stow_h) finish();
      if (simView === 'basket') {
        // standing in the basket, facing out along the boom toward the work
        seatPose(bp.x, bp.y + .6, bp.z,
          bp.x + Math.cos(st.sw) * 4, bp.y + .4, bp.z + Math.sin(st.sw) * 4);
      }
    },
    gauges: () => ({
      height: basketPos(_bp).y,
      outreach: outreach(),
      swing: ((st.sw * 180 / Math.PI) % 360 + 360) % 360,
      elev: st.el * 180 / Math.PI,
      moment: momentPct(),
      tieoff: { v: st.tied ? 1 : 0, txt: st.tied ? '\\u25a0' : '\\u2013' },
      stab: { v: st.stab ? 1 : 0, txt: st.stab ? '\\u25a0' : '\\u2013' },
      points: { v: st.next, txt: st.next + '/' + PTS.length },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

/* ---------------------------------------------------- overhead crane -----
   A bridge crane in a shop bay: runway beams on columns, a bridge that
   travels x, a trolley that traverses z, a hoist. The load is a pendulum
   under the hook exactly as the tower crane's is; the bay's pedestrian
   aisle and the scenario's workstation are painted rectangles a loaded
   pass over counts against, and every obstacle under the route has a
   height the load has to clear. */
function overheadCraneSim(P = {}) {
  const LAY = D.sims.sims['overhead-crane'].layout;
  const [BX, BZ] = LAY.bay;
  const PICK = P.pickup ?? [-8, -5], TGT = P.target ?? [6, 6];
  const OBS = P.obstacles ?? [], WS = P.workstation ?? null, AISLE = LAY.aisle;
  const g = new THREE.Group();
  const RAIL_Y = 8.2;
  /* The one seat that is INDOORS, so it draws its own bay rather than
     calling simYard's fenced outdoor yard - but it gets the same two things
     the yards just got: the floor its registry entry declares (a marked
     shop-bay slab, which is the route this seat travels) and high-bay
     lights that actually light it rather than four bright rectangles. */
  const yard = D.sims.sims['overhead-crane'].yard;
  const bayMat = finishMat(D.finCat[yard.surface],
    (BX * 2 + 6) / U * 2, (BZ * 2 + 6) / U * 2);
  const bay = new THREE.Mesh(boxGeo(BX * 2 + 6, .1, BZ * 2 + 6), bayMat);
  bay.position.set(0, .05, 0); bay.receiveShadow = true;
  bay.userData.yardSurface = yard.surface; g.add(bay);
  for (const [lx, lz] of [[-BX * .55, -BZ * .55], [BX * .55, -BZ * .55],
                          [-BX * .55, BZ * .55], [BX * .55, BZ * .55]]) {
    box(1.2, .25, .5, new THREE.MeshStandardMaterial({
      color: 0xfff2cf, emissive: 0xffdf9a, emissiveIntensity: .9 }),
      lx, RAIL_Y + 1.9, lz, g, false);
    const hb = new THREE.PointLight(0xffe9c8, lampCd(2.4, RAIL_Y + 1.6, 1.35),
      Math.hypot(BX, BZ) * 2.4, 1.35);
    hb.position.set(lx, RAIL_Y + 1.6, lz);
    hb.visible = qLevel !== 'low';
    g.add(hb); roomLights.push(hb);
  }
  // and the shop's own ambient, for the same reason the outdoor yards have
  // one: a bay lit only by a campus sun at dusk is a bay nobody can work in
  const bayHemi = new THREE.HemisphereLight(0xc8d2d6, 0x2a2622, 1.3);
  bayHemi.position.set(0, RAIL_Y, 0);
  bayHemi.visible = qLevel !== 'low';
  g.add(bayHemi); roomLights.push(bayHemi);
  for (let x = -BX - 2; x <= BX + 2; x += 6) for (const z of [-BZ - 1.4, BZ + 1.4])
    box(.5, RAIL_Y, .5, mat.metal, x, RAIL_Y / 2, z, g);
  for (const z of [-BZ - 1.4, BZ + 1.4]) box(BX * 2 + 6, .5, .45, mat.metal, 0, RAIL_Y + .25, z, g);
  const bridge = new THREE.Group(); g.add(bridge);
  box(.55, .8, BZ * 2 + 3.4, mat.post, 0, RAIL_Y + .9, 0, bridge);
  const trolley = box(1.0, .55, 1.0, mat.steel, 0, RAIL_Y + .3, 0, bridge);
  const ropeMat = new THREE.LineBasicMaterial({ color: 0xd8dde0 });
  const ropeGeo = new THREE.BufferGeometry().setFromPoints(
    [new THREE.Vector3(), new THREE.Vector3()]);
  g.add(new THREE.Line(ropeGeo, ropeMat));
  const hook = new THREE.Mesh(new THREE.OctahedronGeometry(.35), mat.post);
  hook.castShadow = true; g.add(hook);
  // the floor as the route sees it: aisle, workstation, obstacles, target
  const zoneMat = (c, o) => new THREE.MeshBasicMaterial({
    color: c, transparent: true, opacity: o, depthWrite: false });
  const rect = (r, y, m) => {
    const p = new THREE.Mesh(new THREE.PlaneGeometry(r.x[1] - r.x[0], r.z[1] - r.z[0]), m);
    p.rotation.x = -Math.PI / 2;
    p.position.set((r.x[0] + r.x[1]) / 2, y, (r.z[0] + r.z[1]) / 2); g.add(p); return p;
  };
  rect(AISLE, .12, zoneMat(0xE8A33D, .22));
  box(AISLE.x[1] - AISLE.x[0], .03, .18, mat.paint, (AISLE.x[0] + AISLE.x[1]) / 2, .13, AISLE.z[0], g, false);
  box(AISLE.x[1] - AISLE.x[0], .03, .18, mat.paint, (AISLE.x[0] + AISLE.x[1]) / 2, .13, AISLE.z[1], g, false);
  if (WS) {
    rect(WS, .12, zoneMat(0xE07C68, .2));
    box(WS.x[1] - WS.x[0] - 1, .9, 1.1, mat.wood, (WS.x[0] + WS.x[1]) / 2, .5, (WS.z[0] + WS.z[1]) / 2, g);
  }
  const obs = OBS.map((o) => box(o.w, o.h, o.d, mat.wall, o.x, o.h / 2, o.z, g));
  box(2.4, .12, 2.4, mat.slab, PICK[0], .12, PICK[1], g, false);
  rect({ x: [TGT[0] - 1.1, TGT[0] + 1.1], z: [TGT[1] - 1.1, TGT[1] + 1.1] }, .13, zoneMat(0x5CB584, .3));
  const load = box(1.6, 1.2, 1.6, mat.brick, PICK[0], .78, PICK[1], g);
  const st = { bx: PICK[0] - 4, tz: PICK[1] + 3, h: 5, attached: false, done: false,
               cX: 0, cZ: 0, cH: 0,   // commanded lever levels, spooled
               loadV: new THREE.Vector2(), swayPeak: 0, swayNow: 0, incursions: 0,
               inZone: false, limits: 0, atLimit: false, lowCarry: false, t0: null,
               act: 0, rumble: false };
  const inRect = (x, z, r) => x >= r.x[0] && x <= r.x[1] && z >= r.z[0] && z <= r.z[1];
  const loadPct = (P.load_t ?? 3) / (LAY.capacity_t ?? 5) * 100;
  function finish() {
    st.done = true;
    const d = Math.hypot(load.position.x - TGT[0], load.position.z - TGT[1]);
    const time = st.t0 ? ((performance.now() - st.t0) / 1000) : 0;
    const rows = [
      { axis: 'placement', value: d.toFixed(2) + ' m', ok: d <= .5 },
      { axis: 'sway', value: st.swayPeak.toFixed(2) + ' m', ok: st.swayPeak <= .6 },
      { axis: 'path', value: String(st.incursions), ok: st.incursions === 0 },
      { axis: 'limits', value: String(st.limits), ok: st.limits === 0 },
      { axis: 'clear', value: st.lowCarry ? 'carried low' : 'clear', ok: !st.lowCarry },
      { axis: 'time', value: time.toFixed(1) + ' s', ok: null },
    ];
    simResults('overhead-crane', rows,
      d <= .5 && st.swayPeak <= .6 && st.incursions === 0 && st.limits === 0 && !st.lowCarry);
  }
  return {
    group: g, orbit: true, orbitCam: { pos: [20, 16, 24], tgt: [0, 3, 0] },
    mount: { parent: g, pos: [PICK[0] + 2.2, 0, PICK[1] + 1.4], yaw: -2.2 },
    action() {
      if (st.done) return;
      if (!st.attached) {
        const d = Math.hypot(st.bx - load.position.x, st.tz - load.position.z);
        if (d < 1.0 && st.h < 2.4) {
          st.attached = true; st.t0 = performance.now(); st.loadV.set(0, 0);
          blip(500, 760, .12, 'triangle', .12);
        }
      } else { st.attached = false; load.position.y = .78; finish(); }
    },
    update(dt) {
      if (st.done) return;
      const br = 1.3, tr = 1.0, hr = .9;
      // bridge and trolley are big masses on rails: they build and they
      // coast, and the sway axis is scored on exactly that
      st.cX = drive(st.cX, axis(keys.KeyA, keys.KeyD), dt);
      st.cZ = drive(st.cZ, axis(keys.KeyS, keys.KeyW), dt);
      const bridging = Math.abs(st.cX) > .02;
      st.bx = Math.max(-BX, Math.min(BX, st.bx + br * st.cX * dt));
      st.tz = Math.max(-BZ, Math.min(BZ, st.tz + tr * st.cZ * dt));
      // the hoist spools like the rest of the machine - and the upper limit
      // switch cuts the HOIST-UP command, which is the whole point of one:
      // the block still reaches the switch and still trips it, and then the
      // circuit is open until the operator lowers away
      st.cH = drive(st.cH, axis(keys.KeyE, keys.KeyQ && st.h < LAY.hook_max - 1e-6), dt);
      st.h = Math.max(st.attached ? LAY.hang : LAY.hook_min,
                      Math.min(LAY.hook_max, st.h + hr * st.cH * dt));
      // two-block: hoisting into the upper limit switch
      if (st.h >= LAY.hook_max - 1e-6 && !st.atLimit) {
        st.atLimit = true; st.limits++; blip(1100, 500, .5, 'square', .18); buzz(220, .8);
      }
      if (st.h < LAY.hook_max - .5) st.atLimit = false;
      if (bridging && !st.rumble) blip(70, 55, .35, 'sawtooth', .16);   // the bridge rumble
      st.rumble = !!bridging;
      // the motor note follows the drives, not the buttons: a pendant let go
      // is a machine still coasting
      const moving = Math.abs(st.cX) * .5 + Math.abs(st.cZ) * .3 + Math.abs(st.cH) * .5;
      st.act += (Math.min(1, moving) - st.act) * Math.min(1, 5 * dt);
      engineSet(st.act);
      bridge.position.x = st.bx;
      trolley.position.z = st.tz;
      if (st.attached) {
        const k = 5, damp = 1.4;
        const ax = (st.bx - load.position.x) * k - st.loadV.x * damp;
        const az = (st.tz - load.position.z) * k - st.loadV.y * damp;
        st.loadV.x += ax * dt; st.loadV.y += az * dt;
        load.position.x += st.loadV.x * dt;
        load.position.z += st.loadV.y * dt;
        // the load's centre hangs (hang - .6) under the hook: its underside
        // sits `hang` below it, the number the registry's carry height is
        // judged against
        load.position.y = Math.max(.78, st.h - (LAY.hang - .6));
        const sway = Math.hypot(st.bx - load.position.x, st.tz - load.position.z);
        st.swayNow = sway; st.swayPeak = Math.max(st.swayPeak, sway);
        const lx = load.position.x, lz = load.position.z, bottom = load.position.y - .6;
        // the route: never over the aisle or the workstation while loaded
        const over = inRect(lx, lz, AISLE) || (WS && inRect(lx, lz, WS));
        if (over && !st.inZone) {
          st.incursions++; st.inZone = true; blip(700, 300, .4, 'square', .16); buzz(200, .7);
        }
        if (!over) st.inZone = false;
        // and above every obstacle it crosses, by the declared clearance
        for (const o of obs) {
          const p = o.geometry.parameters;
          if (Math.abs(lx - o.position.x) < p.width / 2 + .8
            && Math.abs(lz - o.position.z) < p.depth / 2 + .8
            && bottom < p.height + LAY.clearance && !st.lowCarry) {
            st.lowCarry = true; thud(); buzz(140);
          }
        }
        hook.position.set(lx, load.position.y + .95, lz);
      } else {
        st.swayNow = 0;
        hook.position.set(st.bx, st.h, st.tz);
      }
      const pts = ropeGeo.attributes.position.array;
      pts[0] = st.bx; pts[1] = RAIL_Y; pts[2] = st.tz;
      pts[3] = hook.position.x; pts[4] = hook.position.y; pts[5] = hook.position.z;
      ropeGeo.attributes.position.needsUpdate = true;
      if (simView === 'pendant') {
        // the pendant operator walks the floor beside the load, watching it
        const fx = hook.position.x, fz = hook.position.z;
        seatPose(fx + 2.4, 1.7, fz + 1.8, fx, Math.min(hook.position.y, 2.2), fz,
          Math.min(1, 6 * dt));
      }
    },
    gauges: () => ({
      bridge: st.bx,
      trolley: st.tz,
      hook: st.h,
      sway: st.swayNow,
      load: { v: st.attached ? loadPct : 0, txt: st.attached ? loadPct.toFixed(0) : '\\u2013' },
      time: { v: 0, txt: st.t0 ? ((performance.now() - st.t0) / 1000).toFixed(0) : '\\u2013' },
    }),
  };
}

const OP_KEYS = ['KeyW', 'KeyS', 'KeyA', 'KeyD', 'KeyQ', 'KeyE', 'KeyR', 'KeyX', 'KeyC'];
const OP_DASH = '\\u2013';
function opRng(handle) {              // FNV-1a of the run handle seeds an LCG
  let h = 2166136261;
  for (let i = 0; i < handle.length; i++) {
    h ^= handle.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0;
  }
  let s = h || 1;
  return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
}
const wrapDeg = (d) => ((d + 180) % 360 + 360) % 360 - 180;
// hold a key toward a target reading; true once inside the tolerance
function seek(k, cur, want, tol, minus, plus) {
  if (Math.abs(want - cur) <= tol) return true;
  k[want > cur ? plus : minus] = true;
  return false;
}
// a novice's slip: with probability L.slip per step, one wrong key held too
function slip(k, c) {
  if (c.L.slip && c.rng() < c.L.slip) k[OP_KEYS[Math.floor(c.rng() * 6)]] = true;
}
// a novice's wandering setpoint: every so often, a new seeded offset
function wander(c, key, span, low, high) {
  const m = c.m;
  if (c.step >= (m[key + 'At'] ?? 0)) {
    m[key + 'At'] = c.step + low + Math.floor(c.rng() * (high - low));
    m[key] = -span + c.rng() * span * 1.4;
  }
  return m[key] ?? 0;
}

const OPERATORS = {
  'crane-lift': {
    levels: { optimal: { carry: 20, gate: [.5, .9], settle: .3, tol: .5 },
              novice: { carry: 8, gate: [1.2, 1.9], settle: .8, tol: .8, slip: .05 },
              hurried: { carry: 20, gate: [1e9, 1e9], settle: 1e9, tol: .9 } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m, lay = c.def.layout;
      const slew = g.slew * Math.PI / 180, r = g.radius;
      const hx = Math.cos(slew) * r, hz = Math.sin(slew) * r;
      // the swing gate, with hysteresis: move while the swing gauge is
      // low, hold everything while it is high - the whole discipline
      if (g.swing > L.gate[1]) m.hold = true; else if (g.swing < L.gate[0]) m.hold = false;
      // slew toward a bearing; the tolerance is tangential at the radius
      // the hook will finally be at, so a small angle stays small there
      const slewTo = (x, z, atR) => {
        const da = wrapDeg((Math.atan2(z, x) - slew) * 180 / Math.PI);
        if (Math.abs(da) * Math.PI / 180 * atR <= L.tol) return true;
        if (!m.hold) k[da > 0 ? 'KeyD' : 'KeyA'] = true;
        return false;
      };
      const trolleyTo = (want) => m.hold ? false : seek(k, r, want, .3, 'KeyS', 'KeyW');
      let act = false;
      const [sx, sz] = lay.supply, [tx, tz] = lay.target;
      switch (c.id) {
        case 'reach': {
          const a = slewTo(sx, sz, Math.hypot(sx, sz)), b = trolleyTo(Math.hypot(sx, sz));
          const h = seek(k, g.hook, 4, .3, 'KeyE', 'KeyQ');
          if (a && b && h) c.next();
          break;
        }
        case 'hook': act = true; c.next(); break;
        case 'hoist':
          if (g.time.txt === OP_DASH) c.goto('reach');          // the hook missed
          else if (seek(k, g.hook, L.carry, .3, 'KeyE', 'KeyQ')) c.next();
          break;
        case 'pull-in': if (trolleyTo(7)) c.next(); break;
        case 'slew': if (slewTo(tx, tz, Math.hypot(tx, tz))) c.next(); break;
        case 'trolley': {
          const a = slewTo(tx, tz, Math.hypot(tx, tz)), b = trolleyTo(Math.hypot(tx, tz));
          if (a && b) c.next();
          break;
        }
        case 'settle': if (g.swing <= L.settle) c.next(); break;
        case 'lower': if (seek(k, g.hook, 3, .25, 'KeyE', 'KeyQ')) c.next(); break;
        case 'release':
          if (Math.hypot(hx - tx, hz - tz) > L.tol * 2) c.goto('trolley');
          else if (g.swing <= L.settle) { act = true; c.next(); }
          break;
      }
      slip(k, c);
      return { keys: k, act };
    },
  },
  'excavator-trench': {
    levels: { optimal: { tol: .45, dumpTol: .6 },
              novice: { tol: .45, dumpTol: .6, slip: .04, extra: .35 },
              hurried: { tol: .6, dumpTol: 2.4 } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m, lay = c.def.layout, cells = c.P.cells ?? [];
      if (!m.dug) {
        m.dug = cells.map(() => 0);
        // the count per cell is the marked depth over the bite - a novice
        // mis-counts one bite extra on some cells (seeded)
        m.need = cells.map((x) => Math.round(x.d / lay.bite)
          + (L.extra && c.rng() < L.extra ? 1 : 0));
      }
      const slew = g.slew * Math.PI / 180, r = g.reach;
      const tx = Math.cos(slew) * r, tz = Math.sin(slew) * r;
      const go = (x, z, tol) => {
        const da = wrapDeg((Math.atan2(z, x) - slew) * 180 / Math.PI), wr = Math.hypot(x, z);
        const okA = Math.abs(da) * Math.PI / 180 * wr <= tol, okR = Math.abs(wr - r) <= tol;
        if (!okA) k[da > 0 ? 'KeyD' : 'KeyA'] = true;
        if (!okR) k[wr > r ? 'KeyW' : 'KeyS'] = true;
        return okA && okR && Math.hypot(tx - x, tz - z) <= tol * 1.5;
      };
      let act = false;
      const i = m.dug.findIndex((d, j) => d < m.need[j]);
      switch (c.id) {
        case 'cell': {
          if (i < 0) break;                       // the last dump finishes the run
          const x = (i - (cells.length - 1) / 2) * lay.pitch;
          const a = go(x, lay.trench_z, L.tol), b = seek(k, g.depth, .3, .2, 'KeyE', 'KeyQ');
          if (a && b) c.next();
          break;
        }
        case 'dig': act = true; m.dug[i]++; c.next(); break;
        case 'carry': {
          const a = go(lay.spoil[0], lay.spoil[1], L.dumpTol);
          const b = seek(k, g.depth, 1.2, .3, 'KeyE', 'KeyQ');
          if (a && b) c.next();
          break;
        }
        case 'dump': act = true; c.goto('cell'); break;
      }
      slip(k, c);
      return { keys: k, act };
    },
  },
  'forklift-run': {
    levels: { optimal: { v: 3.2, vTurn: 1.5, lane: true, exit: 1.5, aim: 1, dockFrac: .55 },
              novice: { v: 3.2, vTurn: 1.5, lane: true, exit: 1.5, aim: 1, dockFrac: .55, slip: .05 },
              hurried: { v: 6, vTurn: 6, lane: false, exit: 0, aim: 0, dockFrac: 1.6 } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m, lay = c.def.layout, G = lay.gates;
      const n = c.P.gates ?? 4, w = c.P.dock_w ?? 2.2;
      const gateAt = (i) => [G.side[i % G.side.length] * G.x, G.z0 - i * G.pitch];
      const palletZ = G.z0 - n * G.pitch;
      // the clear return lane: outside every cone row, past the dock
      const laneX = lay.dock[0] + 2.5;
      const hd = g.heading * Math.PI / 180, dx = Math.sin(hd), dz = Math.cos(hd);
      const x = g.x, z = g.z, v = g.speed / 3.6;
      const tipX = x + 2.4 * dx, tipZ = z + 2.4 * dz;
      const bearing = (px, pz) =>          // + is left, which is KeyA
        Math.atan2(dz * (px - x) - dx * (pz - z), dx * (px - x) + dz * (pz - z));
      const range = (px, pz) => Math.hypot(px - x, pz - z);
      const steerTo = (px, pz, vWant) => {
        const b = bearing(px, pz);
        if (b > .04) k.KeyA = true; else if (b < -.04) k.KeyD = true;
        const want = Math.abs(b) > .45 ? Math.min(vWant, L.vTurn) : vWant;
        if (v < want - .15) k.KeyW = true;
        else if (v > want + .4 && v > 1) k.KeyS = true;
      };
      // a gate counts as taken 2.4 m before its centre, while the truck is
      // still crossing the cone line on its approach diagonal. Between
      // gates the next one is a full pitch down and across, a gentle turn
      // that clears the cones; the pallet is not - it sits on the centre
      // line, so the turn for it starts right at the last gate's inner
      // cone. So after the LAST take the truck first drives on through an
      // exit point past the centre on that same diagonal, then turns
      const taken = parseInt(g.gates.txt, 10);
      if (taken !== m.taken) {
        m.taken = taken;
        if (taken === n && L.exit) {
          const [gx, gz] = gateAt(taken - 1);
          const [px, pz] = taken > 1 ? gateAt(taken - 2) : lay.start;
          const len = Math.hypot(gx - px, gz - pz);
          m.exit = [gx + (gx - px) / len * L.exit, gz + (gz - pz) / len * L.exit];
        }
      }
      if (m.exit && (range(...m.exit) < 1.2
          || dx * (m.exit[0] - x) + dz * (m.exit[1] - z) < 0)) m.exit = null;   // reached or passed
      // pursuit of a gate's exact centre cuts the corner toward the inner
      // cone (the one facing the gate before); the aim point sits a little
      // outward of centre so the truck crosses the line nearer the centre
      const aimAt = (i) => {
        const [gx, gz] = gateAt(i), px = i > 0 ? gateAt(i - 1)[0] : lay.start[0];
        return [gx + Math.sign(gx - px) * (L.aim ?? 0), gz];
      };
      let act = false;
      switch (c.id) {
        case 'gates':
          if (taken >= n) c.next();
          else if (m.exit) steerTo(...m.exit, L.v);
          else steerTo(...aimAt(taken), L.v);
          break;
        case 'approach': {
          const d = range(0, palletZ) - 2.4;
          if (Math.hypot(tipX, tipZ - palletZ) < 1.3 && v < .9) c.next();
          else if (m.exit) steerTo(...m.exit, L.v);
          else steerTo(0, palletZ, Math.max(.4, Math.min(L.v, d * .8)));
          break;
        }
        case 'lift':
          if (g.load.v === 1) { m.wp = 0; c.next(); }
          else if (v < 1) act = true;
          else k.KeyS = true;
          break;
        case 'return': {
          if (!L.lane) { c.next(); break; }
          const wps = [[laneX, palletZ], [laneX, lay.dock[1] - 12]];
          if (m.wp >= wps.length) { c.next(); break; }
          if (range(...wps[m.wp]) < 2.5) m.wp++; else steerTo(...wps[m.wp], L.v);
          break;
        }
        case 'dock': {
          const [ox, oz] = lay.dock;
          if (Math.abs(tipX - ox) < w * L.dockFrac && Math.abs(tipZ - oz) < w * L.dockFrac) {
            act = true; c.next();
          } else steerTo(ox, oz, Math.max(.5, Math.min(L.v, (range(ox, oz) - 2.4) * .8)));
          break;
        }
      }
      slip(k, c);
      return { keys: k, act };
    },
  },
  'weld-bead': {
    levels: { optimal: { duty: 1 }, novice: { duty: 1, wander: .9 }, hurried: { duty: .4 } },
    step(g, c) {
      const k = {}, L = c.L, band = c.P.band ?? [2, 5];
      let want = (band[0] + band[1]) / 2, act = false;
      // a novice's gap wanders around the band - and drifts back late,
      // only once it is clear of it, never so far the arc pops out
      if (L.wander) {
        want += wander(c, 'gapOff', L.wander, 30, 90);
        want = Math.max(band[0] - .4, Math.min(band[1] + .4, want));
      }
      switch (c.id) {
        case 'gap': if (seek(k, g.gap, want, .12, 'KeyE', 'KeyQ')) c.next(); break;
        case 'strike': act = true; c.next(); break;
        case 'travel':
          if (g.time.txt === OP_DASH) { c.goto('strike'); break; }   // the arc did not take
          seek(k, g.gap, want, .12, 'KeyE', 'KeyQ');
          // travel without pausing - a hurried hand stutters, and lingers
          if (L.duty >= 1 || c.step % 10 < L.duty * 10) k.KeyW = true;
          break;
      }
      return { keys: k, act };
    },
  },
  'scaffold-bay': {
    levels: { optimal: {}, novice: { slip: .12 }, hurried: { blind: true } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m;
      if (g.stage.txt === OP_DASH) return { keys: k, act: false };     // the bay is built
      if (L.blind) {          // never reads the stage: steps the rack and places regardless
        if (c.step % 2) k.KeyD = true;
        return { keys: k, act: c.step % 3 === 0 };
      }
      if (m.blind > 0) { m.blind--; return { keys: k, act: true }; }
      switch (c.id) {
        case 'rack':
          if (g.rack.txt === g.stage.txt) c.next();
          else if (c.step % 2 === 0) k.KeyR = true;        // edge-triggered: press, release
          break;
        case 'place':
          if (L.slip && c.rng() < L.slip) { k.KeyD = true; m.blind = 1; break; }   // a slip: wrong rack, placed anyway
          if (g.rack.txt !== g.stage.txt) { c.goto('rack'); break; }
          return { keys: k, act: true };
      }
      return { keys: k, act: false };
    },
  },
  'rigging-signals': {
    levels: { optimal: {}, novice: { slip: .15 }, hurried: { guess: true } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m;
      const KEY = { up: 'KeyQ', down: 'KeyE', 'swing-l': 'KeyA', 'swing-r': 'KeyD',
                    out: 'KeyW', in: 'KeyS' };
      if (g.called.txt === OP_DASH) return { keys: k, act: false };    // the card is done
      switch (c.id) {
        case 'read': {
          m.sig = g.called.txt;
          const opts = Object.keys(KEY);
          if (L.guess) m.sig = [...opts, 'stop'][m.g = ((m.g ?? -1) + 1) % 7];  // never reads the card
          else if (L.slip && c.rng() < L.slip) m.sig = opts[Math.floor(c.rng() * opts.length)];
          c.next();
          break;
        }
        case 'give':            // one press, then a release frame: the seat latches on the edge
          c.goto('read');
          if (m.sig === 'stop') return { keys: k, act: true };
          k[KEY[m.sig]] = true;
          break;
      }
      return { keys: k, act: false };
    },
  },
  'load-chart': {
    levels: { optimal: {}, novice: { slip: .2 }, hurried: { acceptAll: true } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m;
      switch (c.id) {
        case 'read':            // the chart line at this radius is the seat's own gauge
          m.accept = L.acceptAll ? true : g.load <= g.chart;
          if (L.slip && c.rng() < L.slip) m.accept = !m.accept;
          c.next();
          break;
        case 'judge':
          c.goto('read');
          if (m.accept) return { keys: k, act: true };
          k.KeyX = true;
          break;
      }
      return { keys: k, act: false };
    },
  },
  'pressure-washer': {
    levels: { optimal: { dwell: .7, contain: true },
              novice: { dwell: 1.0, contain: true, wander: .7, slip: .03 },
              hurried: { dwell: 1.0, contain: false, off: -.6 } },
    step(g, c) { return opBench(g, c, 'containment'); },
  },
  'airless-sprayer': {
    levels: { optimal: { dwell: .6 },
              novice: { dwell: 1.0, wander: .7, slip: .03 },
              hurried: { dwell: 1.0, off: -.6, over: .5 } },
    step(g, c) { return opBench(g, c, null); },
  },
  'boom-lift': {
    // transit: go up to the transit elevation before going out, and come
    // back up before coming in - the arc a basket sweeps at that angle
    // clears a low overhead line and a fully extended boom still sits
    // inside the envelope. A hurried hand aims straight at the point and
    // extends along the line of sight; a novice does that on some points
    // (seeded), and slips keys
    levels: { optimal: { stab: true, tie: true, transit: true, tol: .5 },
              novice: { stab: true, tie: true, transit: true, tol: .6, slip: .04, direct: .5 },
              hurried: { stab: false, tie: false, transit: false, tol: .7 } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m, lay = c.def.layout, pts = c.P.points ?? [];
      const n = parseInt(g.points.txt, 10), N = pts.length;
      const el = g.elev * Math.PI / 180, len = g.outreach / Math.max(.05, Math.cos(el));
      const solve = (p) => {
        const d = Math.hypot(p[0], p[2]), dy = p[1] - lay.pivot_y;
        return { bearing: Math.atan2(p[2], p[0]) * 180 / Math.PI,
                 len: Math.hypot(d, dy), el: Math.atan2(dy, d) * 180 / Math.PI };
      };
      const seekEl = (want, tol) => seek(k, g.elev, want, tol, 'KeyE', 'KeyQ');
      const seekLen = (want, tol) => seek(k, len, want, tol, 'KeyS', 'KeyW');
      const seekSw = (want, tol) => {
        const da = wrapDeg(want - g.swing);
        if (Math.abs(da) <= tol) return true;
        k[da > 0 ? 'KeyD' : 'KeyA'] = true;
        return false;
      };
      // this point's own transit: the declared angle, or - a hurried or
      // slipping hand - straight at the point
      if (m.pt !== n) {
        m.pt = n;
        m.direct = !L.transit || (L.direct ? c.rng() < L.direct : false);
      }
      const p = pts[n], s = p ? solve(p) : null;
      const transit = m.direct && s ? s.el : lay.transit_elev_deg;
      let act = false;
      switch (c.id) {
        case 'level':
          if (g.height <= lay.stow_h + .01) c.next();
          break;
        case 'stabilizers':
          if (!L.stab || g.stab.txt !== OP_DASH) c.next();
          else if (c.step % 2 === 0) k.KeyC = true;              // edge-triggered
          break;
        case 'tie-off':
          if (!L.tie || g.tieoff.txt !== OP_DASH) c.next();
          else act = true;
          break;
        case 'raise':
          if (seekEl(transit, 1.5)) { if (n >= N) c.goto('stow'); else c.next(); }
          break;
        case 'swing':
          seekEl(transit, 1.5);
          if (seekSw(s.bearing, 1.0)) c.next();
          break;
        case 'extend':
          seekEl(transit, 1.5); seekSw(s.bearing, 1.0);
          if (seekLen(s.len, .15)) c.next();
          break;
        case 'settle': {
          const a = seekSw(s.bearing, .8), b = seekLen(s.len, .12), e = seekEl(s.el, .6);
          const bx = g.outreach * Math.cos(g.swing * Math.PI / 180);
          const bz = g.outreach * Math.sin(g.swing * Math.PI / 180);
          if (a && b && e && Math.hypot(bx - p[0], g.height - p[1], bz - p[2]) <= lay.point_tol * L.tol)
            c.next();
          break;
        }
        case 'work':
          // do the task; the next step reads the points gauge - a miss
          // simply runs raise/swing/extend/settle again for the same point
          act = true; c.goto('raise');
          break;
        case 'stow': {
          // retract at transit, swing parallel to the line (bearing 0), lower
          if (!seekLen(lay.boom_min, .15)) { seekEl(lay.transit_elev_deg, 1.5); break; }
          if (!seekSw(0, 1.5)) { seekEl(lay.transit_elev_deg, 1.5); break; }
          seekEl(0, .8);
          break;
        }
      }
      slip(k, c);
      return { keys: k, act };
    },
  },
  'overhead-crane': {
    levels: { optimal: { carry: null, gate: [.12, .3], settle: .1, tol: .12, diag: false },
              novice: { carry: null, gate: [.12, .3], settle: .1, tol: .18, diag: false, slip: .05, low: .5 },
              hurried: { carry: 'limit', gate: [1e9, 1e9], settle: 1e9, tol: .3, diag: true } },
    step(g, c) {
      const k = {}, L = c.L, m = c.m, lay = c.def.layout;
      const [px, pz] = c.P.pickup ?? [-8, -5], [tx, tz] = c.P.target ?? [6, 6];
      // the sway gate, with hysteresis, exactly the tower crane's
      if (g.sway > L.gate[1]) m.hold = true; else if (g.sway < L.gate[0]) m.hold = false;
      const bridgeTo = (x) => m.hold ? false : seek(k, g.bridge, x, L.tol, 'KeyA', 'KeyD');
      const trolleyTo = (z) => m.hold ? false : seek(k, g.trolley, z, L.tol, 'KeyS', 'KeyW');
      // the carry height: the declared one; a novice on some yards carries
      // low (seeded); a hurried hand hoists into the upper limit
      if (m.carry === undefined)
        m.carry = L.carry === 'limit' ? lay.hook_max + 1
          : (L.low && c.rng() < L.low) ? lay.carry_h - 1.2 : lay.carry_h;
      let act = false;
      switch (c.id) {
        case 'reach': {
          const a = seek(k, g.bridge, px, .1, 'KeyA', 'KeyD'), b = seek(k, g.trolley, pz, .1, 'KeyS', 'KeyW');
          const h = seek(k, g.hook, 2.2, .12, 'KeyE', 'KeyQ');
          if (a && b && h) c.next();
          break;
        }
        case 'hook': act = true; c.next(); break;
        case 'hoist':
          if (g.time.txt === OP_DASH) c.goto('reach');          // the hook missed
          // a hurried hand hoists until the limit switch stops it
          else if (seek(k, g.hook, m.carry, .1, 'KeyE', 'KeyQ')
            || (L.carry === 'limit' && g.hook >= lay.hook_max - .01)) c.next();
          break;
        case 'bridge':
          if (L.diag) trolleyTo(tz);
          if (bridgeTo(tx)) c.next();
          break;
        case 'trolley':
          bridgeTo(tx);
          if (trolleyTo(tz)) c.next();
          break;
        case 'settle': if (g.sway <= L.settle) c.next(); break;
        case 'lower': if (seek(k, g.hook, 2.2, .1, 'KeyE', 'KeyQ')) c.next(); break;
        case 'release':
          if (Math.hypot(g.bridge - tx, g.trolley - tz) > L.tol * 2) c.goto('bridge');
          else if (g.sway <= L.settle) { act = true; c.next(); }
          break;
      }
      slip(k, c);
      return { keys: k, act };
    },
  },
};
// the two hand-tool benches share one raster policy: contain (the washer),
// set the standoff to the middle of the effective window, pull the
// trigger, then sweep the grid row by row with a dwell just past the
// clean/coat time. A novice's standoff wanders; a hurried hand skips the
// berm, crowds the surface and (spraying) overshoots the mask at row ends
function opBench(g, c, containGauge) {
  const k = {}, L = c.L, m = c.m, lay = c.def.layout;
  const cols = c.P.cols ?? 6, rows = c.P.rows ?? 4, cell = lay.cell;
  const x0 = -cols * cell / 2, so = lay.standoff;
  let want = (so.damage_under + so.effective_max) / 2 + (L.off ?? 0);
  if (L.wander) want += wander(c, 'gapOff', L.wander, 60, 180);
  let act = false;
  switch (c.id) {
    case 'contain':
      if (!containGauge || !L.contain || g[containGauge].txt !== OP_DASH) c.next();
      else if (c.step % 2 === 0) k.KeyC = true;              // edge-triggered
      break;
    case 'standoff': if (seek(k, g.gap, want, .08, 'KeyE', 'KeyQ')) c.next(); break;
    case 'spray': act = true; m.i = 0; m.t = 0; c.next(); break;
    case 'raster': {
      seek(k, g.gap, want, .08, 'KeyE', 'KeyQ');             // hold the standoff all sweep
      if (m.i >= cols * rows) break;
      const r = Math.floor(m.i / cols), ci = r % 2 ? cols - 1 - m.i % cols : m.i % cols;
      let ux = x0 + (ci + .5) * cell;
      if (L.over && (ci === 0 || ci === cols - 1)) ux += (ci === 0 ? -1 : 1) * L.over;
      const a = seek(k, g.u, ux, .05, 'KeyA', 'KeyD');
      const b = seek(k, g.v, (r + .5) * cell, .05, 'KeyS', 'KeyW');
      if (a && b) { m.t += c.dt; if (m.t >= L.dwell) { m.i++; m.t = 0; } }
      break;
    }
  }
  slip(k, c);
  return { keys: k, act };
}

/* the driver: attach a policy to the running seat, step it once per
   physics step, run a seat headlessly to completion at a fixed dt, and
   sweep seats x scenarios x levels x seeds through simResults() exactly
   as a human run goes - one integration point, downstream of the score */
function opAttach(level, seed, sweep, fixedDt = null) {
  const def = D.sims.sims[curSimId], op = OPERATORS[curSimId];
  if (!op || !def.operator.levels.includes(level))
    throw new Error('no scripted reference operator for ' + curSimId + ' at ' + level);
  const scenario = curScenario?.id ?? null, proc = def.operator.procedure;
  opRun = { sim: curSimId, level, seed, scenario, sweep, def, fixedDt,
    P: curScenario?.params ?? {}, L: op.levels[level], m: { phase: 0 },
    step: 0, dt: fixedDt ?? 1 / 60, result: null,
    rng: opRng(curSimId + ':' + scenario + ':' + level + ':' + seed),
    next() { this.m.phase++; },
    goto(pid) { this.m.phase = proc.findIndex((p) => p.id === pid); },
    get id() { return proc[this.m.phase]?.id ?? null; } };
}
function opStep(dt) {
  if (!opRun || !sim || opRun.result) return;
  opRun.dt = dt;
  const out = OPERATORS[opRun.sim].step(sim.gauges(), opRun) ?? {};
  for (const kk of OP_KEYS) keys[kk] = !!(out.keys && out.keys[kk]);
  if (out.act) sim.action?.();
  opRun.step++;
  if (!opRun.sweep && opRun.step % 12 === 1) {
    const p = opRun.def.operator.procedure[opRun.m.phase];
    document.getElementById('hint').textContent = '\U0001f916 scripted reference \\u00b7 '
      + opRun.level + ' \\u00b7 ' + (p ? 'step ' + (opRun.m.phase + 1) + '/'
        + opRun.def.operator.procedure.length + ': ' + p.step : 'done')
      + ' \\u00b7 Esc';
  }
}
function opRunHeadless(simId, scenarioId, level, seed, dt, maxSec, every = 0) {
  const def = D.sims.sims[simId];
  if (!def) throw new Error('no such seat: ' + simId);
  if (!def.halls.includes(slug)) showHall(def.halls[0]);   // a seat is entered from its hall
  opHeadless = true;
  try {
    startSim(simId, scenarioId);
    opAttach(level, seed, true, dt);
    const max = Math.ceil(maxSec / dt), samples = [];
    let n = 0;
    while (!opRun.result && n < max) {
      // `every` > 0 samples the gauges every N steps for a harness to read
      if (every && n % every === 0) samples.push({ step: n, phase: opRun.id, g: sim.gauges() });
      opStep(dt); sim.update(dt); traceStep(dt); n++;
    }
    const r = opRun.result;
    return { sim: simId, scenario: curScenario?.id ?? null, level, seed, steps: n, dt,
      passed: r ? r.passed : null, timedOut: !r,
      axes: r ? Object.fromEntries(r.rows.map((x) => [x.axis, x.value])) : null,
      ok: r ? Object.fromEntries(r.rows.filter((x) => x.ok !== null)
        .map((x) => [x.axis, x.ok])) : null,
      ...(every ? { samples } : {}) };
  } finally {
    opRun = null; teardownSim(); opHeadless = false;
  }
}
// where a headless run was launched from, and the way back: a run tears the
// launching view down for its seat, so the view is marked before and
// restored after - by a single run and by the sweep through the SAME two
// calls, never left reading 'sim' with no seat in it
function opViewMark() { return { view, slug, campusKey }; }
function opViewRestore(before) {
  if (before.view === 'campus') showCampus(before.campusKey);
  else if (before.view === 'region') showRegion();
  else showHall(before.slug);
}
async function opSweep(o = {}) {
  const sims = o.sims ?? Object.keys(OPERATORS);
  const levels = o.levels ?? Object.keys(D.sims.operatorLevels);
  const seeds = o.seeds ?? [1], dt = o.dt ?? 1 / 60, maxSec = o.maxSec ?? 400;
  const before = opViewMark(), rows = [];
  for (const id of sims) {
    const scs = (D.sims.sims[id].scenarios ?? [null])
      .filter((s) => !o.scenarios || o.scenarios.includes(s?.id));
    for (const sc of scs) for (const level of levels) for (const seed of seeds) {
      rows.push(opRunHeadless(id, sc?.id, level, seed, dt, maxSec));
      await new Promise((res) => setTimeout(res, 0));   // let the page breathe between runs
    }
  }
  opViewRestore(before);   // back to where the sweep was launched from
  return { recorded: trainingOn, rows };
}"""

# ROBOT-TWIN (company robot line): a seat whose machine work a company robot automates gets that robot's model
# standing beside the yard, its demo clip (MEASURED from a MuJoCo rollout) looping. Seat -> robot is read from
# robotmodels/registry/robotmodels.json, fail closed; the model is display only and never touches the rubric,
# the operator, the keys or the recorder.
_RT_REG = json.loads((ROOT / 'robotmodels/registry/robotmodels.json').read_text())
ROBOT_TWINS = {}
for _r in _RT_REG['robots'].values():
    for _seat in _r['seats']:
        if _seat in ROBOT_TWINS:
            raise SystemExit(f'build_3d: ROBOT-TWIN seat {_seat} bound to two robots')
        if not (ROOT / _r['glb']).exists():
            raise SystemExit(f'build_3d: ROBOT-TWIN model {_r["glb"]} missing')
        ROBOT_TWINS[_seat] = {'id': _r['id'], 'name': _r['name'], 'glb': _r['glb'], 'provenance': _r['provenance']}
_RT_JS = """/* ROBOT-TWIN BEGIN: the company robot for this seat, beside the yard, display only */
const ROBOT_TWINS = """ + json.dumps(ROBOT_TWINS, sort_keys=True) + """;
let robotTwin = null, robotTwinMixer = null, robotTwinSeq = 0;
function robotTwinClear() {
  robotTwinSeq++;
  if (robotTwin) { scene.remove(robotTwin); robotTwin = null; robotTwinMixer = null; }
  const el = document.getElementById('robotTwinTag'); if (el) el.remove();
}
async function robotTwinMount(simId) {
  robotTwinClear();
  const t = ROBOT_TWINS[simId]; if (!t || !sim) return;
  const seq = robotTwinSeq, grp = sim.group;
  try {
    const { GLTFLoader } = await import('three/addons/gltf/GLTFLoader.js');
    const g = await new Promise((res, rej) => new GLTFLoader().load('../' + t.glb, res, undefined, rej));
    if (seq !== robotTwinSeq || !sim || sim.group !== grp) return;   /* the learner left the seat meanwhile */
    const o = g.scene, box = new THREE.Box3().setFromObject(grp);
    o.name = 'robot-twin:' + t.id; o.userData.robotTwin = t.id;
    o.position.set(box.max.x + 3, 0, (box.min.z + box.max.z) / 2); o.rotation.y = Math.PI;   /* faces the yard */
    const clip = g.animations.find((a) => a.name === 'demo');
    if (clip) { robotTwinMixer = new THREE.AnimationMixer(o); robotTwinMixer.clipAction(clip).play(); }
    scene.add(o); robotTwin = o;
    const tag = document.createElement('div'); tag.id = 'robotTwinTag';
    tag.textContent = 'Robot twin: ' + t.name + ' (company robot model, demo motion from a physics sim)';
    tag.style.cssText = 'position:fixed;right:12px;bottom:84px;z-index:30;font:12px/1.3 system-ui,sans-serif;padding:6px 9px;border-radius:7px;background:rgba(20,24,30,.85);color:#fff';
    document.body.appendChild(tag);
    let last = performance.now();
    const step = () => { if (o !== robotTwin) return; const now = performance.now(); robotTwinMixer && robotTwinMixer.update(Math.min(0.1, (now - last) / 1000)); last = now; requestAnimationFrame(step); };
    requestAnimationFrame(step);
  } catch (e) { /* the seat runs exactly as before without its twin */ }
}
window.__robotTwin = { map: ROBOT_TWINS, current: () => (robotTwin ? robotTwin.userData.robotTwin : null) };
/* ROBOT-TWIN END */
"""
_a1, _a2 = 'function teardownSim() {\n  if (!sim) return;\n', '  scene.add(sim.group);\n'
if SIM_JS.count(_a1) != 1 or SIM_JS.count(_a2) != 1:
    raise SystemExit('build_3d: ROBOT-TWIN anchors must occur exactly once in SIM_JS')
SIM_JS = SIM_JS.replace(_a1, _RT_JS + _a1 + '  robotTwinClear();\n', 1).replace(_a2, _a2 + '  robotTwinMount(simId);\n', 1)

AVATAR_JS = """/* --------------------------------------------- avatar + mobile layer ---- */
// The locker is data (avatars registry): sections, options, emotes. The
// avatar is COSMETIC ONLY - the registry guarantee, asserted by its suite:
// nothing here is read by any grader.
// declared up with the renderer, which reads it before this point in the
// emitted page - see the note beside renderer.setPixelRatio
let avatarGroup = null, avatarMesh = null, walkAvatar = null;
let avatarCfg = null, lastEmote = null;
let emo = null;                       // {move, t} while an emote plays
let wheelSection = 0;                 // index into sections; length = emotes tab
let crewDistrict = null;              // the crew wheel's first level

function cfgInit() {
  const base = { ...D.avatars.defaults };
  const saved = prog.avatar;
  if (saved && typeof saved === 'object') {
    for (const s of D.avatars.sections) {
      if (s.options.some((o) => o.id === saved[s.id])) base[s.id] = saved[s.id];
    }
  }
  avatarCfg = base;
}

function optOf(sectionId) {
  const s = D.avatars.sections.find((x) => x.id === sectionId);
  return s.options.find((o) => o.id === avatarCfg[sectionId]) ?? s.options[0];
}

/* The humanoid: capsule body, real facial features, hair by style, the
   full wardrobe, and the crew mark - the hall's three-letter code on a
   shield in its district hue - stamped on vest, shirt and headwear.
   Parts are named for the emote moves: shoulders pivot, the hat lifts,
   the whole body spins or hops. The marks are the Academy's own insignia
   (the registry says so); no real union's logo is drawn. */
const crewTexCache = {};
function crewMarkTex(crewId) {
  if (crewTexCache[crewId]) return crewTexCache[crewId];
  const o = D.avatars.sections.find((s) => s.kind === 'crew')
    .options.find((x) => x.id === crewId);
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g2 = c.getContext('2d');
  g2.clearRect(0, 0, 128, 128);
  const hue = o?.hue ?? 40;
  // the shield
  g2.beginPath();
  g2.moveTo(14, 18); g2.lineTo(114, 18); g2.lineTo(114, 72);
  g2.quadraticCurveTo(114, 104, 64, 122);
  g2.quadraticCurveTo(14, 104, 14, 72); g2.closePath();
  g2.fillStyle = `hsl(${hue},52%,36%)`; g2.fill();
  g2.lineWidth = 6; g2.strokeStyle = `hsl(${hue},60%,68%)`; g2.stroke();
  g2.fillStyle = '#f2f4f2';
  g2.font = '700 44px "Barlow Condensed", system-ui, sans-serif';
  g2.textAlign = 'center'; g2.textBaseline = 'middle';
  g2.fillText(o?.glyph ?? '', 64, 62);
  g2.font = '600 15px "IBM Plex Sans", sans-serif';
  g2.fillText('TCA', 64, 96);
  const tex = new THREE.CanvasTexture(c);
  crewTexCache[crewId] = tex;
  return tex;
}
function markPlane(w, h, crewId) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
    new THREE.MeshBasicMaterial({ map: crewMarkTex(crewId), transparent: true }));
  return m;
}

function capsule(r, len, m, x, y, z, parent) {
  const c = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 4, 10), m);
  c.position.set(x, y, z); c.castShadow = true; parent.add(c);
  return c;
}
function sphere(r, m, x, y, z, parent, sx = 1, sy = 1, sz = 1) {
  const o = new THREE.Mesh(new THREE.SphereGeometry(r, 18, 14), m);
  o.position.set(x, y, z); o.scale.set(sx, sy, sz);
  o.castShadow = true; parent.add(o);
  return o;
}

/* A worker's hand, as ONE mesh: a flattened palm (palms face the body, so
   it is thin in x), the four fingers as one mitt below it, a thumb forward
   and down, and - gloved - a gauntlet cuff up over the wrist. It replaces
   the ball the hand used to be one for one, same material, so a figure
   costs no extra draw call for having hands. */
function handMesh(r, m, gloved, parent) {
  const parts = [];
  const palm = new THREE.SphereGeometry(r, 12, 8);
  palm.scale(.58, 1.05, .85); parts.push(palm);
  const mitt = new THREE.CapsuleGeometry(r * .5, r * .75, 3, 8);
  mitt.scale(.62, 1, 1.35); mitt.translate(0, -r * 1.2, 0); parts.push(mitt);
  const thumb = new THREE.CapsuleGeometry(r * .24, r * .62, 3, 6);
  thumb.rotateX(.55); thumb.translate(0, -r * .35, r * .78); parts.push(thumb);
  if (gloved) {
    const cuff = new THREE.CylinderGeometry(r * .92, r * .8, r * 1.1, 10);
    cuff.translate(0, r * 1.05, 0); parts.push(cuff);
  }
  // every part has uv (SphereGeometry, CapsuleGeometry, CylinderGeometry)
  const geo = mergeGeometries(parts);
  parts.forEach((ge) => ge.dispose());
  if (!geo) throw new Error('a hand: its parts did not merge');
  const o = new THREE.Mesh(geo, m);
  o.position.set(0, -.02, 0); o.castShadow = true; parent.add(o);
  return o;
}

function buildAvatarMesh(cfg) {
  const g = new THREE.Group();
  const M = (hex, rough = .8) => new THREE.MeshStandardMaterial({
    color: hex, roughness: rough });
  const skin = M(optOf('skin').value, .65);
  const hairM = M(optOf('haircolor').value, .85);
  const eyeM = M(optOf('eyes').value, .3);
  const topM = M(optOf('topcolor').value, .85);
  const pantsM = M(optOf('pantscolor').value, .9);
  const hatM = M(optOf('headcolor').value, .5);
  const hiviz = new THREE.MeshStandardMaterial({
    color: 0xd9c22e, emissive: 0x4a4208, roughness: .6 });
  const reflect = new THREE.MeshStandardMaterial({
    color: 0xe8ecec, emissive: 0x555b5b, roughness: .35 });
  const dark = M('#26262a', .85);
  const shoeHex = { 'steel-toe-brown': '#6a4a2a', 'steel-toe-black': '#26262a',
    'steel-toe-tan': '#a5793f', 'comp-toe-grey': '#6c7276', logger: '#4a3320',
    wellington: '#2e4d3a', hiker: '#7a5a34', 'rubber-yellow': '#d9c22e',
    'rubber-green': '#3c6b45', 'sneaker-white': '#e6e6e2',
    'sneaker-black': '#26262a', 'sneaker-red': '#a03a34',
    'sneaker-blue': '#2f4d8a', 'high-top': '#33363a', 'slip-on': '#5d4127',
    lineman: '#3a2a1c',
    // boots rated for something beyond the toe: a metatarsal guard, an
    // electrical-hazard sole, a puncture-resistant plate, an insulated pac
    'met-guard': '#2b2b30', 'eh-rated': '#4a3a2c',
    'puncture-sole': '#3a3f44', 'insulated-pac': '#23303a',
  }[cfg.shoes] ?? '#6a4a2a';
  const shoeM = M(shoeHex, .7);
  const crewId = cfg.crew;

  // costume recipes: a themed re-dress plus a few props; the everyday
  // locker stays stored untouched underneath (costume 'none')
  let CS = {
    krewe: { top: '#5a2d82', pants: '#2f6b45', hat: '#c9a227', noVest: true },
    foundry: { top: '#9aa1a6', pants: '#7d848a', hat: '#b9bcbe',
      metal: true, noVest: true },
    diver: { top: '#274a52', pants: '#274a52', hat: '#8a6a2a', noVest: true },
    'vintage-33': { top: '#8a7f6a', pants: '#5b5244', hat: '#4a4238',
      noVest: true },
    'storm-rider': { top: '#2e4d3a', pants: '#2e4d3a', hat: '#d9c22e' },
    'gold-journey': { top: '#c9a227', pants: '#8a6a1e', hat: '#c9a227',
      metal: true, noVest: true },
    hazmat: { top: '#e3dc9a', pants: '#e3dc9a', hat: '#e3dc9a', noVest: true },
    'arc-guard': { top: '#6c7276', pants: '#6c7276', hat: '#33363a',
      noVest: true },
    tunnel: { top: '#e8722a', pants: '#e8722a', hat: '#d9c22e' },
    parade: { top: '#e6e6e2', pants: '#e6e6e2', hat: '#2c3e5a', noVest: true },
    'night-reflective': { top: '#33363a', pants: '#33363a', hat: '#33363a' },
    mascot: { top: '#2f4d8a', pants: '#d9c22e', hat: '#e8722a' },
    frost: { top: '#bcd4e6', pants: '#9cb8cc', hat: '#e6eef4', noVest: true },
    gala: { top: '#1d1f24', pants: '#1d1f24', hat: '#1d1f24', noVest: true },
    'ape-mascot': { top: '#3a2f28', pants: '#3a2f28', hat: '#3a2f28' },
    'pelican-mascot': { top: '#e8e6de', pants: '#e8e6de', hat: '#e8e6de' },
    'bear-mascot': { top: '#5d4127', pants: '#5d4127', hat: '#5d4127' },
    'gator-mascot': { top: '#3c6b45', pants: '#3c6b45', hat: '#3c6b45' },
    'ox-mascot': { top: '#6b5341', pants: '#6b5341', hat: '#6b5341' },
  }[cfg.costume];
  // an animal mascot costume swaps the whole head for an original
  // Academy animal; its fur takes the topcolor pick, so the TradeApes
  // (and any dressed mascot) vary coat by coat
  const ANIMAL = /-mascot$/.test(cfg.costume) ? cfg.costume : null;
  if (ANIMAL) CS = { ...CS, top: optOf('topcolor').value,
    pants: optOf('topcolor').value };
  // the ape is a TRUE ape, proportioned to the measured reference in the
  // registry (span ~ height, deep hunch): long arms, wide shoulders,
  // heavy haunches, low-poly flat shading
  const APE = ANIMAL === 'ape-mascot';
  const APR = D.avatars.tradeapes.ape_reference;
  const APE_ARM = 1.12, APE_SHX = 1.06;
  if (CS) {
    topM.color.set(CS.top); pantsM.color.set(CS.pants); hatM.color.set(CS.hat);
    if (CS.metal) { topM.metalness = .55; topM.roughness = .35; }
  } else {
    if (cfg.pants === 'painter-white') pantsM.color.set('#e6e6e2');
    if (cfg.top === 'hi-vis-tee') { topM.color.set('#d9c22e'); topM.emissive.set('#4a4208'); }
    if (cfg.top === 'rain-shell') topM.roughness = .3;
  }
  const vestOn = cfg.vest !== 'none' && !CS?.noVest;

  const shorts = cfg.pants === 'shorts';
  const coveralls = cfg.top === 'coveralls';
  const legM = coveralls ? topM : pantsM;

  // legs: thigh + calf capsules, then footwear with real silhouettes -
  // shafts on the boots, soles and laces on the sneakers
  const SHAFT = { wellington: .3, 'rubber-yellow': .3, 'rubber-green': .3,
    lineman: .24, logger: .2, 'high-top': .15, hiker: .13 }[cfg.shoes] ?? 0;
  const SOLED = /sneaker|high-top|hiker/.test(cfg.shoes);
  const LACED = /sneaker|high-top|hiker|steel|comp|logger|lineman/.test(cfg.shoes);
  /* ---------------------------------------------------- the skeleton ---
     A real VRM / Unity humanoid bone hierarchy (vrm-c/UniVRM, MIT): every
     bone below is an actual transform node, nested as the spec nests them,
     and the geometry hangs off the bone it belongs to. That buys three
     things at once - elbows and knees that bend, a walk cycle that reads
     as walking, and an export a Unity Humanoid or VRM importer maps whole
     instead of in part. Rest-pose world heights are unchanged, so every
     capsule sits exactly where it always did. */
  const bone = (name, parent, x, y, z) => {
    const b = new THREE.Group();
    b.name = name; b.position.set(x, y, z); parent.add(b);
    return b;
  };
  const hips = bone('hips', g, 0, .95, 0);
  const spine = bone('spine', hips, 0, .15, 0);          // world 1.10
  const chest = bone('chest', spine, 0, .25, 0);         // world 1.35
  const neck = bone('neck', chest, 0, .22, 0);           // world 1.57
  const bones = { hips, spine, chest, neck };   // head joins below
  for (const [side, sx] of [['left', -1], ['right', 1]]) {
    const up = bone(side + 'UpperLeg', hips, sx * .13, -.13, 0);   // world .82
    const lo = bone(side + 'LowerLeg', up, 0, -.40, 0);            // world .42
    const ft = bone(side + 'Foot', lo, 0, -.32, 0);                // world .10
    bones[side + 'UpperLeg'] = up;
    bones[side + 'LowerLeg'] = lo;
    bones[side + 'Foot'] = ft;
    capsule(.095, .3, legM, 0, 0, 0, up);
    capsule(.08, .26, shorts ? skin : legM, 0, 0, 0, lo);
    if (SHAFT) box(.155, SHAFT, .18, shoeM, 0, .03 + SHAFT / 2, -.01, ft);
    const b = box(.17, .13, .3, shoeM, 0, 0, .03, ft);
    sphere(.085, shoeM, 0, -.01, .17, ft, 1, .8, 1);
    if (SOLED) box(.18, .035, .33, M('#e6e6e2', .6), 0, -.072, .03, ft, false);
    if (LACED) box(.1, .022, .07, dark, 0, .058, .1, ft, false);
    b.castShadow = true;
    // trouser details ride the bone whose limb they belong to
    if (cfg.pants === 'cargo') box(.05, .13, .16, pantsM, sx * .055, -.02, 0, up, false);
    if (cfg.pants === 'hi-vis') box(.16, .05, .21, reflect, 0, .08, 0, lo, false);
    if (cfg.pants === 'fr-pants') box(.165, .04, .21, M('#33363a', .8), 0, -.10, 0, lo, false);
    if (cfg.extras === 'knee-pads') box(.14, .12, .1, dark, 0, .18, .09, lo, false);
  }
  if (cfg.pants === 'carpenter')
    box(.03, .15, .05, pantsM, .215, .88, .02, g, false);   // the hammer loop
  // hips and torso
  box(.4, .16, .26, coveralls ? topM : pantsM, 0, 1.0, 0, g);
  capsule(.2, .38, topM, 0, 1.32, 0, g);
  if (APE) {
    const furB = new THREE.MeshStandardMaterial({
      color: CS.top, roughness: .95, flatShading: true });
    capsule(.235, .28, furB, 0, 1.28, .04, g);           // barrel chest
    sphere(.19, furB, 0, 1.02, .05, g, 1, .85, 1);       // the belly
    for (const sx of [-1, 1])
      sphere(.135, furB, sx * .17, .78, .02, g, 1, 1.1, 1);  // haunches
    // span/height ratio, recorded for the harness to hold against the
    // registry's measured reference
    g.userData.apeSpanRatio =
      (2 * .3 * APE_SHX + 2 * .64 * APE_ARM + .12) / 1.93;
  }
  if (cfg.top === 'flannel' || cfg.top === 'work-shirt') {
    box(.05, .5, .27, M('#2a2523', .9), 0, 1.32, 0, g);   // placket line
  }
  if (cfg.top === 'hoodie') {
    const hood = new THREE.Mesh(new THREE.TorusGeometry(.14, .05, 8, 14), topM);
    hood.position.set(0, 1.56, -.1); hood.rotation.x = .5; g.add(hood);
  }
  if (cfg.top === 'polo') box(.23, .05, .27, topM, 0, 1.545, 0, g, false);
  if (cfg.top === 'henley')
    for (const yy of [1.46, 1.4, 1.34])
      sphere(.012, M('#d9d4c8', .5), .02, yy, .21, g);
  if (cfg.top === 'denim-jacket') {
    for (const sx of [-1, 1])
      box(.02, .42, .265, M('#3a4a5c', .9), sx * .1, 1.32, 0, g, false);
    box(.42, .06, .27, M('#3a4a5c', .9), 0, 1.1, 0, g, false);
  }
  if (cfg.top === 'chore-coat') box(.43, .16, .3, topM, 0, 1.04, 0, g);
  if (cfg.top === 'sweatshirt') box(.41, .05, .28, topM, 0, 1.11, 0, g, false);
  if (cfg.top === 'thermal')
    for (const yy of [1.24, 1.36])
      box(.415, .02, .27, M('#00000022', .9), 0, yy, 0, g, false);
  if (cfg.pants === 'bib-overalls') {
    box(.26, .3, .04, pantsM, 0, 1.38, .2, g);
    for (const sx of [-1, 1]) box(.05, .3, .03, pantsM, sx * .1, 1.55, .16, g);
  }
  // outerwear shell, worn under the vest, over everything else
  const OUTER = !CS && {
    parka: { c: '#4a5a64', hood: 1, long: 1 },
    'rain-slicker': { c: '#d9c22e', sheen: 1, hood: 1, long: 1 },
    'welding-jacket': { c: '#7a5a34' }, bomber: { c: '#2e4d3a' },
    duster: { c: '#5d4127', long: 2 },
    windbreaker: { c: '#2f4d8a', sheen: 1 },
    'lined-flannel': { c: '#a03a34' },
    'hi-vis-parka': { c: '#e8722a', viz: 1, hood: 1 },
    softshell: { c: '#33363a' }, 'chore-canvas': { c: '#a5793f', long: 1 },
    puffer: { c: '#2c3e5a', puff: 1 }, anorak: { c: '#3c6b45', hood: 1 },
    varsity: { c: '#2c3e5a' }, trench: { c: '#8a7f6a', long: 2 },
    // the graded and conditioned coats: arc-rated and chem-splash are the
    // two a hall issues for a hazard rather than for the weather, and the
    // heated liner and insulated coverall are the cold end of the rack
    'arc-rated-coat': { c: '#1f3d58', long: 1 },
    'heated-liner': { c: '#3a3f44', puff: 1 },
    'chem-splash-coat': { c: '#d8dde0', sheen: 1, hood: 1, long: 1 },
    'cape-sleeves': { c: '#5b6166' },
    'insulated-coverall': { c: '#3c4a54', puff: 1, long: 2 },
  }[cfg.outer];
  if (OUTER) {
    const om = M(OUTER.c, OUTER.sheen ? .3 : .85);
    capsule(.225, .34, om, 0, 1.31, 0, g);
    for (const sx of [-1, 1]) capsule(.088, .16, om, sx * .3, 1.4, 0, g);
    if (OUTER.long) box(.43, .1 + .08 * OUTER.long, .31, om, 0, 1.0, 0, g);
    if (OUTER.hood) {
      const hd = new THREE.Mesh(new THREE.TorusGeometry(.15, .055, 8, 14), om);
      hd.position.set(0, 1.6, -.11); hd.rotation.x = .5; g.add(hd);
    }
    if (OUTER.puff)
      for (const yy of [1.2, 1.33, 1.46]) {
        const ring = new THREE.Mesh(new THREE.TorusGeometry(.215, .05, 8, 16), om);
        ring.rotation.x = Math.PI / 2; ring.position.y = yy; g.add(ring);
      }
    if (OUTER.viz) box(.5, .05, .52, reflect, 0, 1.26, 0, g, false);
    if (cfg.outer === 'varsity')
      for (const sx of [-1, 1]) capsule(.09, .14, M('#e6e6e2', .8), sx * .3, 1.38, 0, g);
  }
  // the shirt mark
  // the crew mark rides the chest BONE, so it moves with the torso
  const crewMark = markPlane(.14, .16, crewId);
  crewMark.position.set(.1, .05, .215); chest.add(crewMark);

  // vest over it
  if (vestOn) {
    const vm = ['hi-vis-2', 'hi-vis-3', 'mesh'].includes(cfg.vest) ? hiviz
      : cfg.vest === 'fire-resist' ? M('#a03a34', .7)
      : cfg.vest === 'life-vest' ? M('#e8722a', .6)
      : cfg.vest === 'tool-vest' ? M('#5d4127', .85)
      : M('#4a5a64', .8);
    box(.46, .42, .05, vm, 0, 1.34, .2, g);
    box(.46, .42, .05, vm, 0, 1.34, -.2, g);
    for (const sx of [-1, 1]) box(.1, .06, .44, vm, sx * .17, 1.56, 0, g);
    if (cfg.vest !== 'tool-vest') {
      box(.46, .05, .055, reflect, 0, 1.24, .2, g, false);
      box(.46, .05, .055, reflect, 0, 1.24, -.2, g, false);
      if (cfg.vest === 'hi-vis-3' || cfg.vest === 'surveyor')
        for (const sx of [-1, 1])
          box(.06, .4, .055, reflect, sx * .12, 1.34, .2, g, false);
    }
    const back = markPlane(.2, .24, crewId);
    back.position.set(0, 1.36, -.228); back.rotation.y = Math.PI; g.add(back);
  }
  // tool belt
  if (cfg.tools !== 'none') {
    box(.44, .09, .3, dark, 0, .95, 0, g);
    // how many pouches the belt carries: five trades worked a career
    // without a belt of their own until the locker grew one
    const n = { basic: 1, framing: 3, electric: 2, plumber: 2, mason: 2,
      welder: 2, surveyor: 1, drywall: 2, hvac: 2, glazier: 1, roofer: 3,
      concrete: 2, rigger: 3, finisher: 2,
      lineman: 3, 'sheet-metal': 2, painter: 2, millwright: 3,
      'low-voltage': 2 }[cfg.tools] ?? 1;
    for (let i = 0; i < n; i++)
      box(.11, .16, .07, M('#5d4127', .9), -.16 + i * .16, .84, .18, g);
  }

  // arms on shoulder pivots
  // a garment with sleeves draws sleeves: an FR shirt, a Class-3 long
  // sleeve, a sun hoodie and a smock are all long-sleeved, and drawing
  // them bare-armed would contradict the very reason each is worn
  const sleeves = ['long-sleeve', 'flannel', 'hoodie', 'sweatshirt',
    'denim-jacket', 'chore-coat', 'coveralls', 'thermal', 'rain-shell',
    'fleece', 'work-shirt',
    'fr-shirt', 'hi-vis-long-sleeve', 'sun-hoodie', 'smock'].includes(cfg.top);
  const tank = cfg.top === 'tank';
  const arms = {};
  const handM = cfg.extras === 'gloves' ? M('#e8722a', .7)
    : ANIMAL ? M(CS.top, .95)
    : cfg.costume === 'parade' || cfg.costume === 'mascot' ? M('#e6e6e2', .6)
    : skin;
  if (APE) handM.flatShading = true;
  for (const [nm, side, sx] of [['armL', 'left', -1], ['armR', 'right', 1]]) {
    // the arm chain hangs off the chest, so a shrug carries the whole arm
    const p = bone(side + 'UpperArm', chest, sx * .3, .17, 0);     // world 1.52
    const lo = bone(side + 'LowerArm', p, 0, -.28, 0);             // world 1.24
    const hd = bone(side + 'Hand', lo, 0, -.28, 0);                // world 0.96
    bones[side + 'UpperArm'] = p;
    bones[side + 'LowerArm'] = lo;
    bones[side + 'Hand'] = hd;
    capsule(.07, .2, tank ? skin : topM, 0, -.14, 0, p);
    capsule(.06, .18, sleeves ? topM : skin, 0, -.14, 0, lo);
    // a paw stays a paw; a person's hand is palm, fingers and thumb
    if (APE || ANIMAL || cfg.costume === 'mascot')
      sphere(APE ? .082 : cfg.costume === 'mascot' ? .085 : .06, handM, 0, -.02, 0, hd);
    else handMesh(.06, handM, cfg.extras === 'gloves', hd);
    if (cfg.extras === 'elbow-pads') box(.1, .1, .09, dark, 0, -.02, .05, lo, false);
    if (cfg.costume === 'night-reflective' || cfg.costume === 'tunnel')
      box(.15, .035, .15, reflect, 0, .04, 0, lo, false);
    if (APE) { p.scale.y = APE_ARM; p.position.x *= APE_SHX; }
    arms[nm] = p;
    arms[nm + 'Lo'] = lo;
  }

  // neck + head with the face
  capsule(.06, .06, skin, 0, 1.6, 0, g);
  const head = bone('head', neck, 0, .21, 0);        // world 1.78
  bones.head = head;
  if (ANIMAL) {
    const fur = M(CS.top, .95);
    const eyePair = (ex, ey, ez, r = .018) => {
      for (const sx of [-1, 1]) {
        sphere(r * 1.7, M('#f2f2ee', .4), sx * ex, ey, ez, head, 1, 1, .55);
        sphere(r, eyeM, sx * ex, ey, ez + .02, head);
      }
    };
    if (ANIMAL === 'ape-mascot') {
      fur.flatShading = true;
      const face = new THREE.MeshStandardMaterial({
        color: '#c9a180', roughness: .7, flatShading: true });
      const lid = M('#a5794f', .75);
      sphere(.165, fur, 0, .015, -.01, head, 1, 1.05, 1);
      sphere(.115, face, 0, -.005, .085, head, 1, 1.04, .6);
      sphere(.08, face, 0, -.075, .115, head, 1.3, .8, .95);
      box(.06, .016, .02, M('#241f1c', .6), 0, -.1, .185, head, false);
      for (const sx of [-1, 1]) {
        sphere(.013, M('#241f1c', .5), sx * .022, -.052, .18, head);
        sphere(.052, fur, sx * .175, .02, -.02, head, .5, 1, .9);
        sphere(.03, face, sx * .175, .02, .01, head, .35, .7, .6);
        // the layered eye: lid band, sclera, iris, pupil
        sphere(.03, lid, sx * .052, .052, .112, head, 1.1, .55, .55);
      }
      box(.135, .03, .032, fur, 0, .082, .112, head, false);
      eyePair(.052, .033, .118);
      for (const sx of [-1, 1])
        sphere(.008, M('#0a0a0c', .3), sx * .052, .033, .152, head);
      head.scale.setScalar(1.12);
      head.position.y -= .06; head.position.z += .07;
    } else if (ANIMAL === 'pelican-mascot') {
      sphere(.15, fur, 0, .02, -.01, head, 1, 1.05, 1);
      const beak = M('#e08a2a', .55);
      box(.07, .025, .26, beak, 0, -.02, .22, head, false);
      box(.06, .02, .22, beak, 0, -.05, .2, head, false);
      sphere(.05, M('#e8b25a', .6), 0, -.085, .16, head, 1, 1.1, .9);
      eyePair(.055, .05, .11, .015);
    } else if (ANIMAL === 'bear-mascot') {
      sphere(.155, fur, 0, .01, 0, head, 1, 1, 1);
      const muz = M('#c9a180', .7);
      sphere(.07, muz, 0, -.045, .12, head, 1.1, .85, .9);
      sphere(.026, M('#241f1c', .4), 0, -.02, .19, head);
      for (const sx of [-1, 1]) sphere(.05, fur, sx * .11, .13, -.01, head);
      eyePair(.055, .04, .12);
    } else if (ANIMAL === 'gator-mascot') {
      sphere(.15, fur, 0, .02, -.02, head, 1, .9, 1);
      box(.13, .045, .22, fur, 0, -.03, .18, head);
      box(.12, .03, .2, M('#5b8a5f', .8), 0, -.065, .17, head, false);
      box(.11, .012, .18, M('#e6e6e2', .6), 0, -.048, .18, head, false);
      for (const sx of [-1, 1]) sphere(.035, fur, sx * .06, .1, .04, head);
      eyePair(.06, .095, .06, .016);
    } else if (ANIMAL === 'ox-mascot') {
      sphere(.155, fur, 0, .01, 0, head, 1.05, 1, 1);
      const muz = M('#cbb8a2', .7);
      sphere(.085, muz, 0, -.06, .11, head, 1.15, .8, .9);
      for (const sx of [-1, 1]) {
        sphere(.014, M('#241f1c', .5), sx * .03, -.06, .185, head);
        const horn = new THREE.Mesh(new THREE.ConeGeometry(.025, .12, 8),
          M('#e3d9c2', .5));
        horn.position.set(sx * .13, .14, 0);
        horn.rotation.z = sx * -.7; head.add(horn);
        sphere(.04, fur, sx * .15, .04, -.02, head, .5, .8, .9);
      }
      eyePair(.06, .04, .12);
    }
  } else {
  sphere(.145, skin, 0, 0, 0, head, 1, 1.08, 1);
  for (const sx of [-1, 1]) {
    sphere(.032, M('#f2f2ee', .4), sx * .052, .02, .118, head, 1, 1, .5);
    sphere(.016, eyeM, sx * .052, .02, .138, head);
    box(.05, .012, .02, hairM, sx * .052, .065, .125, head, false);
  }
  sphere(.028, skin, 0, -.01, .145, head, .8, 1.1, .9);           // nose
  box(.05, .012, .015, M('#8a5a4a', .6), 0, -.062, .132, head, false); // mouth
  for (const sx of [-1, 1]) sphere(.03, skin, sx * .14, 0, 0, head, .5, 1, .8);
  }

  // facial hair, from the hair colour
  const fh = ANIMAL ? 'none' : cfg.facialhair;
  if (fh !== 'none') {
    const fhM = new THREE.MeshStandardMaterial({
      color: optOf('haircolor').value, roughness: .95,
      transparent: fh === 'stubble', opacity: fh === 'stubble' ? .35 : 1 });
    const mo = () => box(.085, .02, .03, fhM, 0, -.035, .132, head, false);
    if (['light-mustache', 'mustache', 'handlebar', 'walrus'].includes(fh)) mo();
    if (fh === 'handlebar') for (const sx of [-1, 1])
      box(.02, .04, .025, fhM, sx * .05, -.05, .128, head, false);
    if (fh === 'walrus') box(.1, .035, .035, fhM, 0, -.05, .13, head, false);
    if (['goatee', 'circle-beard', 'soul-patch'].includes(fh))
      box(.05, .05, .03, fhM, 0, -.105, .11, head, false);
    if (fh === 'circle-beard') mo();
    if (['stubble', 'short-beard', 'full-beard', 'long-beard',
         'garibaldi'].includes(fh))
      sphere(.148, fhM, 0, -.045, 0, head, .95, .8, .95);
    if (['full-beard', 'long-beard', 'garibaldi'].includes(fh)) mo();
    if (fh === 'long-beard') capsule(.05, .1, fhM, 0, -.2, .06, head);
    if (fh === 'garibaldi') sphere(.09, fhM, 0, -.15, .05, head, 1, .9, .8);
    // the four the locker grew that the chain never drew: a van dyke is a
    // moustache with a detached chin, a chevron is a heavy one and nothing
    // else, a braided beard is a full one with the braids hanging off it,
    // and a beard net is containment rather than a cut
    if (fh === 'van-dyke') { mo();
      box(.05, .07, .03, fhM, 0, -.115, .11, head, false); }
    if (fh === 'chevron') { mo();
      box(.11, .03, .03, fhM, 0, -.055, .128, head, false); }
    if (fh === 'braided-beard') { sphere(.148, fhM, 0, -.045, 0, head, .95, .8, .95); mo();
      for (const sx of [-1, 1]) capsule(.024, .1, fhM, sx * .045, -.19, .07, head); }
    if (fh === 'beard-net') sphere(.156, M('#cfd6d8', .55), 0, -.045, 0, head, .95, .82, .95);
    if (['chin-strap', 'mutton-chops'].includes(fh)) {
      for (const sx of [-1, 1])
        box(.03, .1, .06, fhM, sx * .125, -.04, .04, head, false);
      if (fh === 'chin-strap') box(.08, .03, .03, fhM, 0, -.125, .09, head, false);
    }
  }

  // hair, unless a full hat hides it anyway
  const hs = ANIMAL ? 'bald' : cfg.hair;
  if (hs !== 'bald') {
    const shell = (sy, y) => sphere(.152, hairM, 0, y, -.01, head, 1, sy, 1);
    if (['buzz', 'crew', 'undercut'].includes(hs)) shell(.62, .05);
    else if (['short', 'side-part', 'waves', 'curls'].includes(hs)) shell(.75, .045);
    else if (hs === 'afro') sphere(.2, hairM, 0, .07, -.01, head);
    else if (hs === 'bob') { shell(.85, .03); sphere(.15, hairM, 0, -.03, -.05, head, 1, .9, .8); }
    else if (hs === 'bun') { shell(.7, .045); sphere(.055, hairM, 0, .1, -.15, head); }
    else if (hs === 'ponytail') { shell(.7, .045); capsule(.04, .16, hairM, 0, -.06, -.16, head); }
    else if (hs === 'braids') { shell(.7, .045);
      for (const sx of [-1, 0, 1]) capsule(.025, .16, hairM, sx * .07, -.08, -.13, head); }
    else if (hs === 'locs') { shell(.75, .05);
      for (const sx of [-2, -1, 0, 1, 2]) capsule(.022, .12, hairM, sx * .05, -.05, -.12, head); }
    else if (hs === 'cornrows') { shell(.66, .045);
      for (const sx of [-2, -1, 0, 1, 2])
        box(.018, .012, .26, hairM, sx * .045, .09 - Math.abs(sx) * .012, -.01, head, false); }
    else if (hs === 'twists') { shell(.72, .045);
      for (const sx of [-2, -1, 0, 1, 2]) for (const sz of [-1, 1])
        capsule(.018, .07, hairM, sx * .045, .02, -.01 + sz * .09, head); }
    else if (hs === 'mohawk') box(.035, .09, .24, hairM, 0, .12, -.01, head);
    else if (hs === 'long') { shell(.8, .04);
      box(.2, .3, .05, hairM, 0, -.12, -.12, head, false); }
    if (hs === 'curls') sphere(.16, hairM, 0, .06, -.01, head, 1, .7, 1);
  }

  // headwear, on its own group so the hat-tip emote can lift it
  const hat = new THREE.Group(); hat.position.y = ANIMAL ? .17 : .13;
  head.add(hat);
  const hw = ANIMAL ? 'none' : cfg.headwear;
  const markFront = () => {
    const mk = markPlane(.09, .1, crewId);
    mk.position.set(0, .035, .135); mk.rotation.x = -.15; hat.add(mk);
  };
  /* The dome family. A vented shell, a shell worn over a winter liner and
     a shell with a sun shade are all the same shell - so they join this
     branch rather than getting their own, which also keeps markFront()
     stamping the crew mark on them. A bump cap is NOT in this family: it
     is a thin shell that is explicitly not impact-rated, and drawing it
     like a hard hat would be the one thing the locker must not say. */
  if (['hard-cap', 'full-brim', 'climbing', 'vintage', 'carbon',
       'vented-cap', 'hard-cap-liner', 'sun-shade'].includes(hw)) {
    const dome = new THREE.Mesh(new THREE.CylinderGeometry(
      hw === 'vintage' ? .12 : .135, .15,
      hw === 'vintage' ? .13 : .09, 14),
      hw === 'carbon' ? M('#2a2d31', .35) : hatM);
    dome.position.y = .06; dome.castShadow = true; hat.add(dome);
    if (hw === 'full-brim') {
      const brim = new THREE.Mesh(new THREE.CylinderGeometry(.21, .225, .02, 16),
        hw === 'carbon' ? M('#2a2d31', .35) : hatM);
      brim.position.y = .015; hat.add(brim);
    } else if (hw !== 'climbing') box(.14, .02, .1, hatM, 0, .015, .17, hat, false);
    if (hw === 'climbing') box(.04, .06, .2, hatM, 0, .05, 0, hat, false);
    // the vents, the liner showing below the shell, and the shade skirt
    if (hw === 'vented-cap') for (const sx of [-1, 1])
      box(.03, .012, .1, M('#1d2023', .8), sx * .085, .09, 0, hat, false);
    if (hw === 'hard-cap-liner')
      sphere(.146, M('#2e3438', .9), 0, .015, 0, hat, 1, .55, 1);
    if (hw === 'sun-shade') {
      const skirt = new THREE.Mesh(new THREE.CylinderGeometry(.17, .2, .12, 16, 1, true),
        M('#c9c2a6', .9));
      skirt.position.set(0, -.02, -.03); hat.add(skirt);
    }
    markFront();
  } else if (hw === 'ball-cap' || hw === 'ball-cap-back') {
    sphere(.15, hatM, 0, .03, 0, hat, 1, .68, 1);
    const brim = box(.13, .015, .12, hatM, 0, .02, hw === 'ball-cap' ? .19 : -.19, hat, false);
    if (hw === 'ball-cap') markFront();
  } else if (hw === 'flat-cap') {
    sphere(.15, hatM, 0, .025, -.02, hat, 1, .5, 1.05);
    box(.12, .012, .08, hatM, 0, .01, .16, hat, false);
  } else if (hw === 'bump-cap') {
    // a thin shell, and nothing that reads as a hard hat: this one is not
    // impact-rated and the locker's own note says so
    const shell2 = new THREE.Mesh(new THREE.SphereGeometry(.142, 12, 8, 0, 6.3, 0, 1.25),
      M('#3a4046', .75));
    shell2.position.y = .035; hat.add(shell2);
    box(.13, .016, .09, M('#3a4046', .75), 0, .02, .155, hat, false);
  } else if (hw === 'beanie' || hw === 'winter-liner') {
    sphere(.152, hatM, 0, .03, 0, hat, 1, .8, 1);
    if (hw === 'winter-liner') for (const sx of [-1, 1])
      box(.03, .1, .08, hatM, sx * .14, -.05, .01, hat, false);
  } else if (hw === 'bucket') {
    const dm = new THREE.Mesh(new THREE.CylinderGeometry(.13, .14, .1, 14), hatM);
    dm.position.y = .05; hat.add(dm);
    const br = new THREE.Mesh(new THREE.CylinderGeometry(.19, .2, .015, 16), hatM);
    br.position.y = 0; hat.add(br);
  } else if (hw === 'welding-cap') {
    const dm = new THREE.Mesh(new THREE.CylinderGeometry(.135, .14, .09, 12), hatM);
    dm.position.y = .045; hat.add(dm);
    box(.1, .012, .07, hatM, 0, .005, .16, hat, false);
  } else if (hw === 'visor') {
    const band = new THREE.Mesh(new THREE.TorusGeometry(.145, .022, 8, 18), hatM);
    band.rotation.x = Math.PI / 2; band.position.y = .02; hat.add(band);
    box(.13, .014, .11, hatM, 0, .02, .18, hat, false);
  } else if (hw === 'headband') {
    const band = new THREE.Mesh(new THREE.TorusGeometry(.148, .02, 8, 18), hatM);
    band.rotation.x = Math.PI / 2; band.position.y = .015; hat.add(band);
  } else if (hw === 'bandana') {
    sphere(.152, hatM, 0, .02, 0, hat, 1, .55, 1);
    box(.05, .06, .02, hatM, 0, -.02, -.15, hat, false);
  }

  // extras: eye, ear and chest kit
  const ex = cfg.extras;
  /* Prescription safety glasses are ONE pair that corrects and protects,
     which is the whole point of the option: it exists so that neither is
     the thing left off. They draw like safety glasses because that is what
     they are. */
  if (ex === 'safety-glasses' || ex === 'sunglasses' || ex === 'rx-safety-glasses') {
    const lm = ex === 'sunglasses' ? M('#1a1c20', .3)
      : new THREE.MeshStandardMaterial({ color: 0xcfd8dc, roughness: .2,
          transparent: true, opacity: .55 });
    box(.13, .035, .02, lm, 0, .02, .148, head, false);
    for (const sx of [-1, 1]) box(.09, .012, .01, dark, sx * .1, .03, .07, head, false);
  }
  if (ex === 'ear-muffs') {
    for (const sx of [-1, 1]) sphere(.045, dark, sx * .15, .01, 0, head, .6, 1, 1);
    box(.24, .02, .02, dark, 0, .15, 0, head, false);
  }
  // plugs are a fit question, not a lesser muff: they go under a welding
  // hood, where a muff cup cannot
  if (ex === 'ear-plugs') for (const sx of [-1, 1])
    sphere(.018, M('#e8a33d', .7), sx * .14, .005, 0, head);
  /* The respirator classes above a half-mask. A full facepiece seals on
     the face; a powered loose hood does not need to, which is exactly why
     it is the class that works on a face that cannot be shaved - and this
     locker holds nineteen ways to wear a beard. Supplied air is a line
     from somewhere else, so it draws the line. */
  if (ex === 'full-face-apr') {
    const vis = new THREE.MeshStandardMaterial({ color: 0xbfd0d8, roughness: .18,
      transparent: true, opacity: .5 });
    sphere(.155, vis, 0, -.01, .03, head, 1, 1, 1.02);
    for (const sx of [-1, 1]) sphere(.03, M('#33363a', .5), sx * .07, -.06, .13, head);
  }
  if (ex === 'papr-hood') {
    const hood = new THREE.MeshStandardMaterial({ color: 0xdfe4e6, roughness: .6,
      transparent: true, opacity: .72 });
    sphere(.185, hood, 0, -.02, 0, head, 1, 1.05, 1);
    capsule(.022, .14, M('#3a4046', .7), 0, -.22, -.12, head);
    box(.16, .05, .09, M('#2e3438', .6), 0, -.3, -.14, head, false);
  }
  if (ex === 'supplied-air') {
    sphere(.07, M('#6c7276', .5), 0, -.035, .12, head, 1, .8, .7);
    capsule(.02, .3, M('#e8a33d', .8), .1, -.3, -.08, head);
  }
  if (ex === 'respirator' || ex === 'dust-mask') {
    const mm = ex === 'respirator' ? M('#6c7276', .5) : M('#e6e6e2', .8);
    sphere(.07, mm, 0, -.035, .12, head, 1, .8, .7);
    if (ex === 'respirator')
      for (const sx of [-1, 1]) sphere(.028, M('#33363a', .5), sx * .05, -.05, .15, head);
  }
  if (ex === 'face-shield') {
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(.24, .2),
      new THREE.MeshStandardMaterial({ color: 0xcfd8dc, roughness: .15,
        transparent: true, opacity: .35, side: THREE.DoubleSide }));
    sh.position.set(0, 0, .19); head.add(sh);
  }
  if (ex === 'welding-shield') {
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(.22, .18),
      M('#173a2a', .4));
    sh.position.set(0, .16, .16); sh.rotation.x = -.5; hat.add(sh);
  }
  if (ex === 'headlamp') {
    box(.06, .04, .03, dark, 0, .05, .16, hat, false);
    sphere(.016, new THREE.MeshStandardMaterial({ color: 0xfff2cf,
      emissive: 0xffdf9a, emissiveIntensity: 1.2 }), 0, .05, .18, hat);
  }
  if (ex === 'radio') box(.06, .1, .04, dark, -.16, 1.44, .19, g, false);
  if (ex === 'id-badge') {
    const b2 = markPlane(.07, .09, crewId);
    b2.position.set(-.12, 1.3, .218); g.add(b2);
  }
  if (ex === 'tool-lanyard') {
    const ln = box(.015, .3, .015, M('#d9c22e', .6), .24, 1.14, .1, g, false);
    ln.rotation.z = .4;
  }

  // costume props
  if (CS) {
    const gold = M('#c9a227', .35); gold.metalness = .6;
    switch (cfg.costume) {
      case 'krewe':
        ['#5a2d82', '#c9a227', '#2f6b45'].forEach((c, i) => {
          const t = new THREE.Mesh(new THREE.TorusGeometry(.12 + .025 * i, .015, 6, 16), M(c, .35));
          t.position.set(0, 1.5 - .055 * i, .06); t.rotation.x = 1.25; g.add(t);
        });
        for (const sx of [-1, 1]) {
          const f = new THREE.Mesh(new THREE.ConeGeometry(.05, .16, 8), gold);
          f.position.set(sx * .3, 1.62, 0); g.add(f);
        }
        break;
      case 'foundry': {
        const hd = new THREE.Mesh(new THREE.CylinderGeometry(.16, .18, .2, 12),
          M('#b9bcbe', .3));
        hd.position.y = .06; hat.add(hd);
        box(.3, .4, .03, M('#8a8f94', .4), 0, 1.2, .22, g); break;
      }
      case 'diver': {
        const helm = new THREE.Mesh(new THREE.SphereGeometry(.2, 16, 12),
          M('#8a6a2a', .35));
        helm.position.y = .02; head.add(helm);
        const win = new THREE.Mesh(new THREE.CircleGeometry(.075, 16),
          new THREE.MeshStandardMaterial({ color: 0xbfe0e8, roughness: .15,
            transparent: true, opacity: .6 }));
        win.position.set(0, .02, .2); head.add(win);
        const hose = new THREE.Mesh(new THREE.TorusGeometry(.12, .02, 6, 14), dark);
        hose.position.set(0, 1.42, -.16); hose.rotation.y = .6; g.add(hose); break;
      }
      case 'vintage-33':
        for (const sx of [-1, 1])
          box(.05, .42, .03, M('#4a4238', .9), sx * .1, 1.34, .2, g, false);
        break;
      case 'gold-journey': {
        const sash = box(.1, .5, .03, gold, 0, 1.32, .21, g, false);
        sash.rotation.z = .6; break;
      }
      case 'parade': {
        const sash = box(.1, .5, .03, M('#a03a34', .6), 0, 1.32, .21, g, false);
        sash.rotation.z = -.6;
        const plume = new THREE.Mesh(new THREE.ConeGeometry(.03, .16, 8),
          M('#a03a34', .7));
        plume.position.set(0, .16, 0); hat.add(plume);
        for (const sx of [-1, 1]) box(.1, .03, .1, gold, sx * .3, 1.6, 0, g, false);
        break;
      }
      case 'hazmat': {
        const hd = new THREE.Mesh(new THREE.SphereGeometry(.185, 14, 10),
          M('#e3dc9a', .6));
        hd.position.y = .01; hd.scale.y = 1.1; head.add(hd);
        const win2 = new THREE.Mesh(new THREE.CircleGeometry(.08, 16),
          new THREE.MeshStandardMaterial({ color: 0xcfd8dc, roughness: .15,
            transparent: true, opacity: .5 }));
        win2.position.set(0, .02, .19); head.add(win2); break;
      }
      case 'arc-guard':
        box(.34, .12, .3, M('#6c7276', .6), 0, 1.6, 0, g); break;
      case 'tunnel':
        box(.42, .05, .28, reflect, 0, 1.3, 0, g, false);
        box(.42, .05, .28, reflect, 0, 1.14, 0, g, false); break;
      case 'night-reflective':
        box(.42, .05, .28, reflect, 0, 1.36, 0, g, false);
        box(.42, .05, .28, reflect, 0, 1.18, 0, g, false); break;
      case 'mascot': hat.scale.setScalar(1.7); break;
      case 'frost': {
        const cl = new THREE.Mesh(new THREE.TorusGeometry(.11, .04, 8, 14),
          M('#e6eef4', .7));
        cl.position.set(0, 1.56, 0); cl.rotation.x = Math.PI / 2; g.add(cl); break;
      }
      case 'gala':
        box(.16, .3, .02, M('#e6e6e2', .5), 0, 1.36, .21, g, false);
        box(.09, .035, .03, M('#1d1f24', .5), 0, 1.5, .215, g, false);
        for (const sx of [-1, 1])
          box(.03, .2, .022, M('#101114', .4), sx * .09, 1.42, .212, g, false);
        break;
      case 'storm-rider':
        box(.44, .06, .3, M('#d9c22e', .5), 0, 1.5, 0, g, false); break;
    }
  }

  const sc = optOf('build').scale ?? [1, 1, 1];
  g.scale.set(sc[0], sc[1], sc[2]);
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  g.userData = { ...g.userData, arms, head, hat, bones };
  // The rig is NAMED for export in the VRM / Unity humanoid vocabulary
  // (vrm-c/UniVRM, MIT): bone() above named every bone as it was built,
  // so an importer meets the whole hierarchy rather than three loose
  // nodes. Only the root and the headwear are not VRM bones.
  g.name = 'tc-avatar';
  hat.name = 'headwear';                    // accessory, not a VRM bone
  return g;
}

function refreshAvatarMeshes() {
  if (avatarMesh) {
    const parent = avatarMesh.parent;
    parent.remove(avatarMesh);
    disposeOf(avatarMesh);
    avatarMesh = buildAvatarMesh(avatarCfg);
    parent.add(avatarMesh);
  }
  if (walkAvatar) {
    const pos = walkAvatar.position.clone(), rot = walkAvatar.rotation.y;
    scene.remove(walkAvatar);
    walkAvatar = buildAvatarMesh(avatarCfg);
    walkAvatar.position.copy(pos); walkAvatar.rotation.y = rot;
    scene.add(walkAvatar);
  }
}

/* --------------------------------------------------------- the gait ----
   With a real skeleton the walk can be a walk: the legs swing in
   opposition with the knees bending only on the return, the feet roll,
   the arms counter-swing at the elbow, and the hips rise on each step.
   Driven by DISTANCE TRAVELLED rather than elapsed time, so the stride
   is tied to the ground and never moonwalks when the frame rate dips.
   Reduced-motion users keep the rest pose. */
const GAIT_LIMBS = ['leftUpperLeg', 'rightUpperLeg', 'leftLowerLeg',
  'rightLowerLeg', 'leftFoot', 'rightFoot', 'leftUpperArm', 'rightUpperArm',
  'leftLowerArm', 'rightLowerArm'];
function gait(av, dist) {
  const b = av?.userData?.bones;
  if (!b || reduced) return;
  const ph = dist * 2.2;                      // one stride per ~2.9 m
  const sw = Math.sin(ph), op = Math.sin(ph + Math.PI);
  b.leftUpperLeg.rotation.x = sw * .55;
  b.rightUpperLeg.rotation.x = op * .55;
  b.leftLowerLeg.rotation.x = Math.max(0, -sw) * .95;   // knees bend one way
  b.rightLowerLeg.rotation.x = Math.max(0, -op) * .95;
  b.leftFoot.rotation.x = -b.leftLowerLeg.rotation.x * .45;
  b.rightFoot.rotation.x = -b.rightLowerLeg.rotation.x * .45;
  b.leftUpperArm.rotation.x = op * .40;
  b.rightUpperArm.rotation.x = sw * .40;
  b.leftLowerArm.rotation.x = -Math.abs(op) * .35;
  b.rightLowerArm.rotation.x = -Math.abs(sw) * .35;
  b.chest.rotation.y = sw * .08;
  b.hips.rotation.y = -sw * .05;
  b.hips.position.y = .95 + Math.abs(sw) * .03;
}
function gaitRest(av, dt) {                    // settle back to the rest pose
  const b = av?.userData?.bones;
  if (!b) return;
  // decay per SECOND, not per frame, so the settle looks the same on a
  // 120 Hz laptop and on a phone the quality ladder has dropped to 20 fps
  const k = Math.exp(-11 * Math.min(dt || .016, .1));
  for (const n of GAIT_LIMBS) b[n].rotation.x *= k;
  b.chest.rotation.y *= k; b.hips.rotation.y *= k;
  b.hips.position.y += (.95 - b.hips.position.y) * (1 - k);
}
// the locker's idle: a breath in the spine, and a head that notices you.
// Both are bounded - the neck turns at most ~34 deg and the head ~23, so
// the avatar looks around rather than swivelling like a doll.
const NECK_MAX = .6, HEAD_MAX = .4;
function idleBreath(av, t, dt) {
  const b = av?.userData?.bones;
  if (!b || reduced) return;
  b.spine.rotation.x = Math.sin(t * 1.1) * .014;
  b.chest.rotation.x = Math.sin(t * 1.1 + .5) * .012;
  // look toward the camera: the yaw between where the body faces and where
  // the viewer stands, split between neck and head and clamped at both
  const eye = eyePos();
  const dx = eye.x - av.position.x;
  const dz = eye.z - av.position.z;
  let yaw = Math.atan2(dx, dz) - av.rotation.y;
  yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw));       // wrap to +/- PI
  const pitch = Math.max(-.3, Math.min(.3,
    -(eye.y - (av.position.y + 1.6)) * .08));
  const k = Math.min(1, (dt || .016) * 4);
  const nY = Math.max(-NECK_MAX, Math.min(NECK_MAX, yaw * .45));
  const hY = Math.max(-HEAD_MAX, Math.min(HEAD_MAX, yaw * .35));
  b.neck.rotation.y += (nY - b.neck.rotation.y) * k;
  b.head.rotation.y += (hY - b.head.rotation.y) * k;
  b.head.rotation.x += (pitch - b.head.rotation.x) * k;
}

/* ------------------------------------------------------ emote engine ---- */
function playEmote(id) {
  const e = D.avatars.emotes.find((x) => x.id === id);
  if (!e) return;
  lastEmote = id; emo = { move: e.move, t: 0 };
  buzz(30, .2);
}
const _emoTargets = [null, null];
function stepEmote(dt) {
  if (!emo) return;
  _emoTargets[0] = avatarMesh; _emoTargets[1] = walkAvatar;
  emo.t += dt;
  const T = 1.3, k = Math.min(1, emo.t / T);
  const s = Math.sin(k * Math.PI);            // rise and settle
  for (const av of _emoTargets) {
    if (!av) continue;
    const { arms, head, hat } = av.userData;
    arms.armL.rotation.set(0, 0, 0); arms.armR.rotation.set(0, 0, 0);
    arms.armLLo.rotation.set(0, 0, 0); arms.armRLo.rotation.set(0, 0, 0);
    hat.position.y = .13; av.position.y = av.userData.baseY ?? av.position.y;
    switch (emo.move) {
      /* The yard's own hand vocabulary. These are the moves a rigger or a
         signalperson makes all day, and the locker's own note is careful
         about what playing one is NOT: not a signalperson qualification,
         and on a real lift only the qualified signalperson signals. */
      case 'arm-hoist':                        // forearm up, finger circling
        arms.armR.rotation.z = -1.5; arms.armRLo.rotation.x = -1.4 * s;
        arms.armRLo.rotation.z = -.5 * Math.sin(emo.t * 9);
        break;
      case 'arm-lower':                        // arm out, palm down, circling
        arms.armR.rotation.z = -1.0; arms.armRLo.rotation.x = .9 * s;
        arms.armRLo.rotation.z = .5 * Math.sin(emo.t * 9);
        break;
      case 'arm-stop':                         // both arms out, held flat
        arms.armR.rotation.z = -1.55 * s; arms.armL.rotation.z = 1.55 * s;
        break;
      case 'clip-on':                          // reach back to the D-ring
        arms.armR.rotation.z = -.6 * s; arms.armR.rotation.x = 1.5 * s;
        arms.armRLo.rotation.x = -1.9 * s;
        break;
      case 'arm-wave':
        arms.armR.rotation.z = -2.6 * s;
        arms.armR.rotation.x = Math.sin(emo.t * 14) * .5 * s;
        arms.armRLo.rotation.z = -.5 * s; break;   // the elbow joins in
      case 'arm-up': arms.armR.rotation.x = -2.9 * s; break;
      case 'arm-point': arms.armR.rotation.x = -1.55 * s; break;
      case 'hat-tip':
        arms.armR.rotation.x = -2.4 * s;
        hat.position.y = .13 + .14 * s; hat.rotation.z = .35 * s; break;
      case 'clap':
        arms.armLLo.rotation.x = arms.armRLo.rotation.x = -.9;
        arms.armL.rotation.x = arms.armR.rotation.x = -1.4;
        arms.armL.rotation.z = .5 * Math.abs(Math.sin(emo.t * 12));
        arms.armR.rotation.z = -.5 * Math.abs(Math.sin(emo.t * 12)); break;
      case 'flex':
        arms.armL.rotation.z = 2.2 * s; arms.armR.rotation.z = -2.2 * s; break;
      case 'spin': av.rotation.y += dt * 10 * s; break;
      case 'jump':
        av.userData.baseY ??= av.position.y;
        av.position.y = av.userData.baseY + Math.abs(Math.sin(emo.t * 9)) * .35 * s;
        break;
    }
    // an emote owns the whole body: unwind any idle head-turn under it
    const b = av.userData.bones;
    if (b) {
      const d = Math.min(1, dt * 6);
      b.neck.rotation.y *= 1 - d;
      b.head.rotation.y *= 1 - d; b.head.rotation.x *= 1 - d;
    }
    if (k >= 1) {
      arms.armL.rotation.set(0, 0, 0); arms.armR.rotation.set(0, 0, 0);
      arms.armLLo.rotation.set(0, 0, 0); arms.armRLo.rotation.set(0, 0, 0);
      hat.position.y = .13; hat.rotation.z = 0;
      if (av.userData.baseY !== undefined) av.position.y = av.userData.baseY;
    }
  }
  if (k >= 1) emo = null;
}

/* ------------------------------------------------- the thumb wheel ------ */
// One radial control, sized for a thumb: wedges are the current locker
// section's options (colour or glyph), or the emote emojis on the last
// tab. Tap a wedge to apply or play.
function renderWheel() {
  const tabs = document.getElementById('wheelTabs');
  const sections = D.avatars.sections;
  const isChars = wheelSection === sections.length;
  const isEmotes = wheelSection === sections.length + 1;
  const isApes = wheelSection === sections.length + 2;
  tabs.innerHTML = sections.map((s, i) =>
    `<button class="wtab ${i === wheelSection ? 'on' : ''}" data-tab="${i}"
       title="${s.label}">${s.emoji}</button>`).join('')
    + `<button class="wtab ${isChars ? 'on' : ''}" data-tab="${sections.length}"
        title="Characters">\\ud83c\\udfaa</button>`
    + `<button class="wtab ${isEmotes ? 'on' : ''}" data-tab="${sections.length + 1}"
        title="Emotes">\\ud83d\\ude00</button>`
    + `<button class="wtab ${isApes ? 'on' : ''}" data-tab="${sections.length + 2}"
        title="${D.avatars.tradeapes.collection}">\\ud83e\\udd8d</button>`;
  const svg = document.getElementById('wheel');
  const sec = sections[wheelSection] ?? null;
  const isCrew = sec?.kind === 'crew';
  // the crew wheel is two levels deep: pick a district, then a hall
  let items, pickAttr = 'data-pick', hubGlyph;
  if (isEmotes) { items = D.avatars.emotes; hubGlyph = '\\ud83d\\ude00'; }
  else if (isChars) {
    items = D.avatars.characters.map((c) => ({ id: c.id, emoji: c.emoji }));
    pickAttr = 'data-charpick'; hubGlyph = '\\ud83c\\udfaa';
  }
  else if ((isCrew || isApes) && !crewDistrict) {
    const crewSec = sections.find((x) => x.kind === 'crew');
    const seen = new Map();
    for (const o of crewSec.options)
      if (!seen.has(o.district)) seen.set(o.district, o.hue);
    items = [...seen].map(([d, hue]) => ({
      id: d, glyph: d.slice(0, 2).toUpperCase(), hue,
      value: `hsl(${hue},45%,34%)` }));
    pickAttr = 'data-crewdist';
    hubGlyph = isApes ? '\\ud83e\\udd8d' : sec.emoji;
  } else if (isApes) {
    items = D.avatars.tradeapes.apes
      .filter((t) => t.district === crewDistrict)
      .map((t) => ({ id: t.hall, glyph: t.code,
        value: `hsl(${t.hue},45%,34%)` }));
    pickAttr = 'data-apepick'; hubGlyph = '\\u2190';
  } else if (isCrew) {
    items = sec.options.filter((o) => o.district === crewDistrict)
      .map((o) => ({ ...o, value: `hsl(${o.hue},45%,34%)` }));
    pickAttr = 'data-pick'; hubGlyph = '\u2190';
  } else { items = sec.options; hubGlyph = sec.emoji; }
  const cur = isEmotes ? lastEmote
    : isApes ? (avatarCfg.costume === 'ape-mascot' ? avatarCfg.crew : null)
    : sec ? avatarCfg[sec.id] : null;
  const N = items.length, R = 92, r0 = 34, cx = 100, cy = 100;
  const wedge = (i) => {
    const a0 = (i / N) * Math.PI * 2 - Math.PI / 2 + .015;
    const a1 = ((i + 1) / N) * Math.PI * 2 - Math.PI / 2 - .015;
    const p = (a, rr) => `${cx + Math.cos(a) * rr},${cy + Math.sin(a) * rr}`;
    return `M ${p(a0, r0)} L ${p(a0, R)} A ${R} ${R} 0 0 1 ${p(a1, R)} `
      + `L ${p(a1, r0)} A ${r0} ${r0} 0 0 0 ${p(a0, r0)} Z`;
  };
  const mid = (i, rr) => {
    const a = ((i + .5) / N) * Math.PI * 2 - Math.PI / 2;
    return [cx + Math.cos(a) * rr, cy + Math.sin(a) * rr];
  };
  const fsz = N > 14 ? 11 : 15;
  svg.innerHTML = items.map((o, i) => {
    const sel = o.id === cur;
    const fill = (isEmotes || isChars) ? 'var(--panel)'
      : o.value ?? 'var(--panel)';
    const [tx, ty] = mid(i, (r0 + R) / 2);
    const glyph = (isEmotes || isChars) ? o.emoji : o.glyph ?? '';
    return `<path d="${wedge(i)}" fill="${fill}"
        stroke="${sel ? 'var(--mark)' : 'var(--rule)'}"
        stroke-width="${sel ? 3 : 1}" ${pickAttr}="${o.id}"/>`
      + (glyph ? `<text x="${tx}" y="${ty}" text-anchor="middle"
          dominant-baseline="central" font-size="${isEmotes ? 17 : fsz}"
          fill="var(--ink)" pointer-events="none">${glyph}</text>` : '');
  }).join('')
    + `<circle cx="${cx}" cy="${cy}" r="${r0 - 6}" fill="var(--sunk)"
        stroke="var(--rule)" ${(isCrew || isApes) && crewDistrict ? 'data-crewback="1"' : ''}
        style="${(isCrew || isApes) && crewDistrict ? 'cursor:pointer' : ''}"/>`
    + `<text x="${cx}" y="${cy}" text-anchor="middle" dominant-baseline="central"
        font-size="20" pointer-events="none">${hubGlyph}</text>`;
}
function wheelShow(on) {
  document.getElementById('wheelWrap').style.display = on ? '' : 'none';
  if (on) renderWheel();
}
document.getElementById('wheelWrap').addEventListener('click', (e) => {
  const tab = e.target.closest('[data-tab]');
  if (tab) { wheelSection = +tab.dataset.tab; crewDistrict = null; renderWheel(); return; }
  const dist = e.target.closest('[data-crewdist]');
  if (dist) { crewDistrict = dist.dataset.crewdist; renderWheel(); return; }
  if (e.target.closest('[data-crewback]')) { crewDistrict = null; renderWheel(); return; }
  const ap = e.target.closest('[data-apepick]');
  if (ap) {
    const t = D.avatars.tradeapes.apes.find((x) => x.hall === ap.dataset.apepick);
    if (t) {
      avatarCfg = { ...t.cfg };
      prog.avatar = avatarCfg; saveProg();
      refreshAvatarMeshes(); renderWheel();
      if (view === 'avatar') {
        document.getElementById('hname').textContent = t.name;
        document.getElementById('hfocus').textContent =
          D.halls.find((h) => h.slug === t.hall).name + ' \\u00b7 '
          + D.avatars.tradeapes.honesty;
      }
    }
    return;
  }
  const chp = e.target.closest('[data-charpick]');
  if (chp) {
    const ch = D.avatars.characters.find((c) => c.id === chp.dataset.charpick);
    if (ch) {
      avatarCfg = { ...ch.cfg };
      prog.avatar = avatarCfg; saveProg();
      refreshAvatarMeshes(); renderWheel();
      if (view === 'avatar') {
        document.getElementById('hname').textContent = ch.name;
        document.getElementById('hfocus').textContent =
          ch.blurb + ' \u00b7 ' + D.avatars.guarantee;
      }
    }
    return;
  }
  const pick = e.target.closest('[data-pick]');
  if (!pick) return;
  const sections = D.avatars.sections;
  if (wheelSection === sections.length + 1) { playEmote(pick.dataset.pick); return; }
  avatarCfg[sections[wheelSection].id] = pick.dataset.pick;
  prog.avatar = avatarCfg; saveProg();
  refreshAvatarMeshes(); renderWheel();
});

/* ---------------------------------------------------- the locker view --- */
/* ---------------------------------------------- the metaverse layer ----- */
// Files, not a place: the connection to Unity, Sketchfab, Blender or any
// other glTF 2.0 consumer is standard files out and the learner's own
// files in. No service, no account, no upload - the meta registry states
// the contract and this page implements exactly it. The exporter/loader
// modules load on demand (repository or Pages build); where module
// resolution is unavailable the buttons degrade to a HUD line.
let lastExport = null, importedGlb = null;
function exportable(root) {
  const c = root.clone(true);
  const rm = [];
  c.traverse((o) => { if (o.isSprite || o.isLine || o.isPoints) rm.push(o); });
  rm.forEach((o) => o.parent?.remove(o));
  return c;
}
/* A minimal STORE-method zip around one file: where a host mediates
   saves (the published artifact) the allowlist takes .zip, so the .glb
   travels inside one, unchanged. */
const crcTable = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
    t[i] = c >>> 0;
  }
  return t;
})();
function zipOne(name, u8) {
  let crc = 0xFFFFFFFF;
  for (let i = 0; i < u8.length; i++)
    crc = crcTable[(crc ^ u8[i]) & 0xFF] ^ (crc >>> 8);
  crc = (crc ^ 0xFFFFFFFF) >>> 0;
  const nm = new TextEncoder().encode(name);
  const out = new Uint8Array(30 + nm.length + u8.length + 46 + nm.length + 22);
  const dv = new DataView(out.buffer);
  const put = (off, bytes) => out.set(bytes, off);
  // local file header
  dv.setUint32(0, 0x04034b50, true); dv.setUint16(4, 20, true);
  dv.setUint32(14, crc, true);
  dv.setUint32(18, u8.length, true); dv.setUint32(22, u8.length, true);
  dv.setUint16(26, nm.length, true);
  put(30, nm); put(30 + nm.length, u8);
  // central directory
  const cd = 30 + nm.length + u8.length;
  dv.setUint32(cd, 0x02014b50, true); dv.setUint16(cd + 4, 20, true);
  dv.setUint16(cd + 6, 20, true);
  dv.setUint32(cd + 16, crc, true);
  dv.setUint32(cd + 20, u8.length, true); dv.setUint32(cd + 24, u8.length, true);
  dv.setUint16(cd + 28, nm.length, true);
  put(cd + 46, nm);
  // end of central directory
  const eo = cd + 46 + nm.length;
  dv.setUint32(eo, 0x06054b50, true);
  dv.setUint16(eo + 8, 1, true); dv.setUint16(eo + 10, 1, true);
  dv.setUint32(eo + 12, 46 + nm.length, true); dv.setUint32(eo + 16, cd, true);
  return out;
}
async function exportGlb(root, name) {
  try {
    const { GLTFExporter } = await import('three/addons/gltf/GLTFExporter.js');
    const bin = await new Promise((res, rej) =>
      new GLTFExporter().parse(exportable(root), res, rej, { binary: true }));
    lastExport = { name, bytes: bin.byteLength };
    const kb = (bin.byteLength / 1024).toFixed(0);
    // where the host mediates saves, offer the confirmed .zip door first
    const dlc = window.claude?.use ? await claude.use('downloads') : null;
    if (dlc) {
      try {
        await dlc.save({ filename: name + '.zip',
          data: new Blob([zipOne(name, new Uint8Array(bin))]) });
        document.getElementById('hint').textContent = name + '.zip · ' + kb
          + ' KB — unzip for the .glb (glTF 2.0, Unity / Sketchfab / Blender ready)';
      } catch (err) {
        document.getElementById('hint').textContent = err?.code === 'declined'
          ? 'save declined' : 'save unavailable — ' + (err?.message ?? err);
      }
      return;
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([bin], { type: 'model/gltf-binary' }));
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    document.getElementById('hint').textContent = name + ' · ' + kb
      + ' KB · glTF 2.0 — Unity / Sketchfab / Blender ready';
  } catch (e) {
    document.getElementById('hint').textContent =
      'glTF export unavailable here — ' + (e?.message ?? e);
  }
}
async function importGlb(file) {
  try {
    const { GLTFLoader } = await import('three/addons/gltf/GLTFLoader.js');
    const buf = await file.arrayBuffer();
    const gltf = await new Promise((res, rej) =>
      new GLTFLoader().parse(buf, '', res, rej));
    if (importedGlb) avatarGroup.remove(importedGlb.stand);
    const obj = gltf.scene;
    // the guest stand: the learner's OWN file, fitted, local only
    const bb = new THREE.Box3().setFromObject(obj);
    const size = bb.getSize(new THREE.Vector3());
    obj.scale.setScalar(1.3 / Math.max(size.x, size.y, size.z, .001));
    bb.setFromObject(obj);
    obj.position.set(2.2 - (bb.min.x + bb.max.x) / 2,
      .35 - bb.min.y, -(bb.min.z + bb.max.z) / 2);
    const stand = new THREE.Group(); stand.name = 'guest-asset';
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(.9, 1.05, .35, 20),
      mat.slab);
    ped.position.set(2.2, .17, 0); ped.receiveShadow = true;
    stand.add(ped, obj);
    avatarGroup.add(stand);
    let nodes = 0; obj.traverse(() => nodes++);
    importedGlb = { stand, nodes, name: file.name };
    document.getElementById('hint').textContent = file.name + ' · ' + nodes
      + ' nodes on the guest stand — local only, never uploaded; its licence'
      + ' (e.g. CC-BY attribution) stays the learner\\'s to honour';
  } catch (e) {
    document.getElementById('hint').textContent =
      'could not read that file as glTF — ' + (e?.message ?? e);
  }
}
document.getElementById('glbBtn').addEventListener('click', () => {
  if (view === 'avatar' && avatarMesh) exportGlb(avatarMesh, 'tc-avatar.glb');
  else if (view === 'hall' && hallGroup)
    exportGlb(hallGroup, 'tc-hall-' + slug + '.glb');
});
document.getElementById('glbInBtn').addEventListener('click', () =>
  document.getElementById('glbFile').click());
document.getElementById('glbFile').addEventListener('change', (e) => {
  if (e.target.files?.[0]) importGlb(e.target.files[0]);
  e.target.value = '';
});

function showAvatar() {
  if (sim) teardownSim();
  if (walkActive) exitWalkMode();
  view = 'avatar';
  renderHallLessons();
  if (hallGroup) hallGroup.visible = false;
  if (campusGroup) campusGroup.visible = false;
  if (regionGroup) regionGroup.visible = false;
  ground.visible = true;
  applyAtmos(null);
  scene.fog.near = 40; scene.fog.far = 140;
  document.getElementById('mm').style.display = 'none';
  if (!avatarGroup) {
    avatarGroup = new THREE.Group();
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.9, .35, 24),
      mat.slab);
    ped.position.y = .17; ped.receiveShadow = true; avatarGroup.add(ped);
    avatarMesh = buildAvatarMesh(avatarCfg);
    avatarMesh.position.y = .35; avatarGroup.add(avatarMesh);
    scene.add(avatarGroup);
  }
  avatarGroup.visible = true;
  controls.enabled = true; controls.autoRotate = !reduced;
  controls.minDistance = 2.5; controls.maxDistance = 14;
  camera.position.set(3.1, 2.5, 5.2); controls.target.set(0, 1.1, 0);
  document.getElementById('hname').textContent = t('avatar.title');
  document.getElementById('hfocus').textContent = D.avatars.guarantee;
  document.getElementById('hint').textContent = '';
  for (const id of ['walkBtn', 'simBtn', 'campusBtn', 'camBtn', 'sndBtn'])
    document.getElementById(id).style.display = 'none';
  document.getElementById('glbBtn').style.display = '';
  document.getElementById('glbInBtn').style.display = '';
  wheelShow(true);
}
document.getElementById('avaBtn').addEventListener('click', showAvatar);

/* --------------------------------------------- touch walk (3rd person) -- */
// On touch devices walk mode is third-person: a left thumb-stick moves the
// avatar, a right-side drag turns the view, and the emote wheel rides the
// right thumb. Desktop keeps first-person pointer lock.
let tYaw = 0, tPitch = .28, joyVec = { x: 0, y: 0 };
function enterTouchWalk() {
  walkActive = true;
  controls.enabled = false; controls.autoRotate = false;
  cfgInit(); // ensure cfg
  if (!walkAvatar) {
    walkAvatar = buildAvatarMesh(avatarCfg);
    scene.add(walkAvatar);
  }
  walkAvatar.visible = true;
  const spawn = view === 'hall'
    ? new THREE.Vector3(0, 0, -(D.halls.find(x => x.slug === slug).depth * U) / 2 - 8)
    : new THREE.Vector3(0, 0, 30);
  walkAvatar.position.copy(spawn);
  walkAvatar.userData.baseY = spawn.y;
  tYaw = Math.PI; tPitch = .28;
  document.getElementById('joy').style.display = '';
  document.getElementById('emoBtn').style.display = '';
  document.getElementById('hint').textContent = '';
}
function exitWalkMode() {
  if (xrWalk) { walkEnded(); return; }
  if (!isTouch && walkActive) { plc.unlock(); return; }
  walkActive = false;
  if (walkAvatar) walkAvatar.visible = false;
  document.getElementById('joy').style.display = 'none';
  document.getElementById('emoBtn').style.display = 'none';
  document.getElementById('actBtn').style.display = 'none';
  wheelShow(false);
  controls.enabled = true;
  nearSlug = null; nearPoi = null; nearTrack = null;
}
function touchWalkStep(dt) {
  const sp = 5.2 * dt;
  const was = _twWas.copy(walkAvatar.position);
  const f = _twF.set(Math.sin(tYaw), 0, Math.cos(tYaw));
  const r = _twR.set(f.z, 0, -f.x);
  walkAvatar.position.addScaledVector(f, -joyVec.y * sp);
  walkAvatar.position.addScaledVector(r, -joyVec.x * sp);
  if (Math.hypot(joyVec.x, joyVec.y) > .1)
    walkAvatar.rotation.y = tYaw + Math.PI + Math.atan2(-joyVec.x, -joyVec.y);
  // stay on the grounds (campus) or in the hall envelope
  if (view === 'campus') {
    const len = Math.hypot(walkAvatar.position.x, walkAvatar.position.z);
    if (len > walkLim) walkAvatar.position.multiplyScalar(walkLim / len);
  } else if (view === 'hall') {
    const DEP = hallRec.depth * U;
    walkAvatar.position.x = Math.min(21, Math.max(-21, walkAvatar.position.x));
    walkAvatar.position.z = Math.min(DEP / 2 - .8,
      Math.max(-DEP / 2 - 26, walkAvatar.position.z));
  } else if (view === 'restoration') {
    const len = Math.hypot(walkAvatar.position.x, walkAvatar.position.z);
    if (len > RESTO_R) walkAvatar.position.multiplyScalar(RESTO_R / len);
  }
  // the gait rides the distance actually covered, after the clamps
  const moved = walkAvatar.position.distanceTo(was);
  walkAvatar.userData.dist = (walkAvatar.userData.dist ?? 0) + moved;
  if (moved > .0015) gait(walkAvatar, walkAvatar.userData.dist);
  else gaitRest(walkAvatar, dt);
  // third-person camera
  const back = _twF.set(Math.sin(tYaw), 0, Math.cos(tYaw));
  const eye = _twEye.copy(walkAvatar.position)
    .addScaledVector(back, 5.6).setY(walkAvatar.position.y + 2.2 + tPitch * 4);
  camera.position.lerp(eye, Math.min(1, 8 * dt));
  camera.lookAt(walkAvatar.position.x, walkAvatar.position.y + 1.4,
    walkAvatar.position.z);
  // nearest door / institution for the action button
  if (view === 'campus') {
    let best = null, bd = 1e9, bp = null, pd = 1e9;
    const wp = _wp;
    for (const b of buildings) {
      b.getWorldPosition(wp);
      const d = Math.hypot(wp.x - walkAvatar.position.x, wp.z - walkAvatar.position.z);
      if (d < bd) { bd = d; best = b; }
    }
    for (const b of cityHits) {
      b.getWorldPosition(wp);
      const d = Math.hypot(wp.x - walkAvatar.position.x, wp.z - walkAvatar.position.z);
      if (d < pd) { pd = d; bp = b; }
    }
    // the training yard's stands, on the same footing as a hall door
    let bs = null, sd = 1e9;
    for (const b of seatHits) {
      b.getWorldPosition(wp);
      const d = Math.hypot(wp.x - walkAvatar.position.x, wp.z - walkAvatar.position.z);
      if (d < sd) { sd = d; bs = b; }
    }
    const act = document.getElementById('actBtn');
    if (bs && sd < 6) {
      // nearest wins where they overlap, and a seat stand is a smaller
      // target than a building, so it is tested first
      nearSeat = bs.userData.seat; nearSlug = nearPoi = null;
      act.style.display = '';
      act.textContent = '\\u23ce ' + D.sims.sims[nearSeat].name;
    } else if (best && bd < 12) {
      nearSlug = best.userData.slug; nearPoi = null; nearSeat = null;
      act.style.display = '';
      act.textContent = '\\u23ce ' + D.halls.find(x => x.slug === nearSlug).name;
    } else if (bp && pd < 15) {
      nearPoi = bp.userData.poi; nearSlug = null; nearSeat = null;
      act.style.display = ''; act.textContent = '\\u23ce ' + nearPoi;
    } else { nearSlug = nearPoi = nearSeat = null; act.style.display = 'none'; }
  } else if (view === 'restoration') {
    let bt = null, td = 1e9;
    const wp = _wp;
    for (const b of restoBeacons) {
      b.getWorldPosition(wp);
      const d = Math.hypot(wp.x - walkAvatar.position.x, wp.z - walkAvatar.position.z);
      if (d < td) { td = d; bt = b; }
    }
    const act = document.getElementById('actBtn');
    if (bt && td < 6) {
      nearTrack = bt.userData.restoTrack;
      act.style.display = '';
      act.textContent = '\\u23ce ' + D.restoration.tracks.find((x) => x.id === nearTrack).title;
    } else { nearTrack = null; act.style.display = 'none'; }
  }
}
document.getElementById('actBtn').addEventListener('click', () => {
  if (nearSeat) enterSeatFromYard(nearSeat);
  else if (nearSlug) { showHall(nearSlug); enterTouchWalk(); }
  else if (nearTrack) openRestoTrack(nearTrack);
  else if (nearPoi) openCityPoi(nearPoi);
});
document.getElementById('emoBtn').addEventListener('click', () => {
  wheelSection = D.avatars.sections.length + 1;   // the emote tab
  const w = document.getElementById('wheelWrap');
  wheelShow(w.style.display === 'none');
});

// left thumb-stick
(() => {
  const joy = document.getElementById('joy'), knob = document.getElementById('knob');
  let pid = null, cx = 0, cy = 0;
  joy.addEventListener('pointerdown', (e) => {
    pid = e.pointerId;
    try { joy.setPointerCapture(pid); } catch (err) { /* pointer already gone */ }
    const r = joy.getBoundingClientRect();
    cx = r.left + r.width / 2; cy = r.top + r.height / 2;
  });
  joy.addEventListener('pointermove', (e) => {
    if (e.pointerId !== pid) return;
    const dx = (e.clientX - cx) / 46, dy = (e.clientY - cy) / 46;
    const len = Math.hypot(dx, dy) || 1, cl = Math.min(1, len);
    joyVec.x = dx / len * cl; joyVec.y = dy / len * cl;
    knob.style.transform = `translate(${joyVec.x * 34}px, ${joyVec.y * 34}px)`;
  });
  const end = (e) => {
    if (e.pointerId !== pid) return;
    pid = null; joyVec.x = joyVec.y = 0;
    knob.style.transform = '';
  };
  joy.addEventListener('pointerup', end);
  joy.addEventListener('pointercancel', end);
})();

// right-side look drag
renderer.domElement.addEventListener('pointermove', (e) => {
  if (!(walkActive && isTouch)) return;
  if (e.buttons === 0 && e.pointerType === 'mouse') return;
  if (e.clientX < innerWidth * .45) return;   // left half is the stick's
  tYaw -= e.movementX * .006;
  tPitch = Math.min(1.1, Math.max(-.2, tPitch + e.movementY * .004));
});

"""

ADVISOR_JS = """/* ------------------------------------------------ advisor agents -------
   Somebody to ask. Each advisor is one of the Academy's own rigged
   avatars, standing in the room it speaks for, breathing and turning its
   head toward you like any other figure here - and answering a FIXED list
   of questions.

   Nothing is generated. A topic is either a `say` written in the advisor
   registry, or a `read` naming a binding that is resolved HERE against the
   record that already holds the fact - the hall's own condition record,
   the district's own crib, the seat's own walkaround. So the advisor never
   becomes a second copy of anything: change the condition record and the
   safety steward's answer changes with it.

   An advisor is not an instructor and not a gate. No grader reads any of
   this state, and there is nothing here for one to read. */
const ADVISOR_TABLE = D.advisors.who;
const CREW_TABLE = D.crews?.crews ?? {};
let advisorMeshes = [], nearAdvisor = null, curAdvisor = null, curTopic = null;

/* One figure lookup for two kinds of figure.
   An advisor stands alone and answers for a room or a seat. A CREW ROLE is
   one of several people running one job together, keyed "<crew>:<role>",
   and the crews pack shapes a role's topics byte-identically to an
   advisor's - deliberately, so everything downstream of this lookup works
   on either without knowing which it has. The two tables name the outfit
   differently (`crew` against `wears`) and the caption differently (`role`
   against `job`), so those are normalised here rather than at each of the
   six places that read them. */
function figureOf(key) {
  if (!key) return null;
  if (!key.includes(':')) return ADVISOR_TABLE[key] ?? null;
  const [cid, rid] = key.split(':');
  const r = CREW_TABLE[cid]?.roles?.[rid];
  if (!r) return null;
  return { ...r, role: r.job, crew: r.wears, inCrew: cid };
}

function advisorCfg(aid, crewSlug) {
  // an advisor wears locker options only - the look is one a learner could
  // also choose, and it takes the crew mark of the hall it stands in
  return { ...D.avatars.defaults, ...(figureOf(aid)?.crew ?? {}),
           crew: crewSlug || D.avatars.defaults.crew };
}

function clearAdvisors() {
  for (const m of advisorMeshes) { m.parent?.remove(m); disposeOf(m); }
  advisorMeshes = []; nearAdvisor = null;
  const b = document.getElementById('advBtn');
  if (b) b.style.display = 'none';
}

// A whole rigged avatar is about forty draw calls. Seven of them standing
// in one hall is not worth what it costs at the far end of the room, so an
// advisor carries two bodies: the real one, and a three-box stand-in that
// reads as a person from across the floor. Only one is ever visible, and
// the swap happens well outside conversation range.
const ADV_DETAIL = 20;
/* ...and at most this many of them at once.

   Distance on its own bounds nothing. A hall is 36 m across and up to 48 m
   deep, so a learner standing anywhere near the middle of it is inside
   ADV_DETAIL of every advisor in the building at the same time, and the
   hall would draw seven rigged bodies - about two hundred draw calls - on
   top of a building that is already the most expensive view in the bundle.
   The swap was written as a saving and was really a deferral.

   You talk to one advisor at a time. The second is here so that a body
   never pops while you turn between two of them, and the rest wear the
   stand-in however close you stand. This is what makes a hall's cost a
   number priceHall() can state rather than a function of where the
   camera happens to be. */
const ADV_DETAIL_MAX = 2;
function proxyFigure() {
  const g = new THREE.Group();
  const torso = new THREE.Mesh(boxGeo(.44, .62, .26), mat.part);
  torso.position.y = 1.22;
  const legs = new THREE.Mesh(boxGeo(.38, .82, .24), mat.wall);
  legs.position.y = .5;
  const head = new THREE.Mesh(boxGeo(.22, .24, .22), mat.metal);
  head.position.y = 1.66;
  g.add(torso, legs, head);
  return g;
}

function placeAdvisor(aid, parent, x, z, crewSlug) {
  const a = figureOf(aid);
  if (!a) return null;
  const g = new THREE.Group();
  const body = buildAvatarMesh(advisorCfg(aid, crewSlug));
  const proxy = proxyFigure();
  proxy.visible = false;
  g.add(body, proxy);
  g.position.set(x, .45, z);
  g.rotation.y = Math.atan2(-x, -z);          // face the middle of the room
  g.scale.setScalar(.98);
  g.userData = { advisor: aid, body, proxy };
  const plate = label(a.glyph + '  ' + a.name, a.role, .44,
    { kind: 'advisor' });
  plate.position.set(0, 2.72, 0);
  g.add(plate);
  parent.add(g); advisorMeshes.push(g);
  return g;
}

/* A crew belongs to one seat, and posts around that seat's yard at the
   bearing and radius the crews pack declares for each role. Two crews can
   share a seat - a tank interior runs hot work and a confined-space entry
   at once, and that is the lesson - so every crew whose seat matches is
   spawned, not the first one found. */
function spawnCrew(simId, parent, cx2 = 0, cz2 = 0) {
  for (const [cid, c] of Object.entries(CREW_TABLE)) {
    if (c.seat !== simId) continue;
    for (const [rid, r] of Object.entries(c.roles)) {
      const a = r.post.deg * Math.PI / 180;
      placeAdvisor(cid + ':' + rid, parent,
                   cx2 + Math.sin(a) * r.post.r,
                   cz2 + Math.cos(a) * r.post.r, null);
    }
  }
}

// the hall: one advisor per room that has one, plus the guide at the door
function spawnHallAdvisors(h, W, DEP) {
  for (const [aid, a] of Object.entries(ADVISOR_TABLE)) {
    // the campus green (dispatcher) and a sim's own yard (operator) are
    // both placed by their own spawners, never as a hall room
    if (a.stands_in === 'green' || a.stands_in === 'yard') continue;
    if (a.stands_in === 'door') { placeAdvisor(aid, hallGroup, 2.6,
      DEP / 2 - 3.2, h.slug); continue; }
    const r = roomRects.find((x) => x.strand === a.stands_in);
    if (!r) continue;                         // not every hall has every room
    const mx = (r.x0 + r.x1) / 2, mz = (r.z0 + r.z1) / 2;
    const len = Math.hypot(mx, mz) || 1;      // stand a step toward the aisle
    placeAdvisor(aid, hallGroup, mx - mx / len * .9, mz - mz / len * .9,
      h.slug);
  }
}

// the campus green: the dispatcher, who speaks for the whole site
function spawnCampusAdvisors() {
  for (const [aid, a] of Object.entries(ADVISOR_TABLE))
    if (a.stands_in === 'green')
      placeAdvisor(aid, campusGroup, 0, 11, null);
}

/* ---- what an advisor is standing near enough to be asked ---------------- */
const ADV_REACH = 4.2;
const _advNear = new THREE.Vector3();
function advisorNear(pos) {
  let best = null, bd = 1e9, v = _advNear;
  for (const m of advisorMeshes) {
    const d = m.getWorldPosition(v).distanceTo(pos);
    if (d < bd) { bd = d; best = m; }
  }
  return bd < ADV_REACH ? best.userData.advisor : null;
}

// Called every frame: offers the nearest advisor while walking, and keeps
// them alive - the same breath and head-turn every other figure here gets,
// so they read as people standing in a room rather than as signage.
const _advV = new THREE.Vector3();
let advBtnEl = null;
function advisorProximity(dt) {
  const btn = advBtnEl ??= document.getElementById('advBtn');
  if (!advisorMeshes.length) { if (nearAdvisor) clearAdvisors(); return; }
  const t = clock.elapsedTime;
  // how far each advisor is standing, once. The Operator is asked via a
  // button, never approached on foot - a sim's own orbitCam often sits well
  // inside ADV_DETAIL, so distance alone would leave its full ~40-draw-call
  // rigged body on screen for the whole run; it stays low-poly always, the
  // same way it stays reachable without ever needing to be walked up to.
  const eye = eyePos();
  for (const m of advisorMeshes)
    m.userData.dist = m.userData.advisor === 'operator' ? Infinity
      : m.getWorldPosition(_advV).distanceTo(eye);
  // ...and only the ADV_DETAIL_MAX nearest of them are drawn in full. The
  // rank is counted in place - no sort, no array, nothing allocated in a
  // frame loop - and ties break on the order they were spawned in, so the
  // count can never exceed the cap.
  for (let i = 0; i < advisorMeshes.length; i++) {
    const m = advisorMeshes[i], d = m.userData.dist;
    let rank = 0;
    for (let j = 0; j < advisorMeshes.length; j++) {
      const e = advisorMeshes[j].userData.dist;
      if (e < d || (e === d && j < i)) rank++;
    }
    const near = d < ADV_DETAIL && rank < ADV_DETAIL_MAX;
    m.userData.body.visible = near;
    m.userData.proxy.visible = !near;
    if (near) idleBreath(m.userData.body, t + m.position.x, dt);
  }
  if (!walkActive) {
    if (nearAdvisor) { nearAdvisor = null; btn.style.display = 'none'; }
    return;
  }
  const here = isTouch && walkAvatar && !xrWalk ? walkAvatar.position : eyePos();
  const who = advisorNear(here);
  if (who === nearAdvisor) return;
  nearAdvisor = who;
  btn.style.display = who ? '' : 'none';
  const f = figureOf(who);
  if (f) btn.textContent = f.glyph + '  Ask the ' + f.name.toLowerCase();
}

/* ---- resolving a `read` topic against the record that holds the fact ---- */
// the seat bound to a hall, if it has one: bindings are a list because a
// hall can host more than one machine, and the first is the hall's own
function seatOf(sg) {
  const bl = D.sims.bindings[sg];
  return bl && bl.length ? D.sims.sims[bl[0].sim] : null;
}
function advRead(bind, aid) {
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const h = D.halls.find((x) => x.slug === slug);
  // a room-bound answer is about the room this advisor is standing in,
  // never a room picked here: move the steward and the answer moves
  // only a room advisor stands in a room; a crew role is at its seat's yard
  const st = (figureOf(aid) || {}).stands_in;
  const room = () => h && h.rooms.find((r) => r.strand === st);
  const cond = () => (D.condOver[slug] && D.condOver[slug][st])
    || D.baseCond[st] || D.baseCond.safety;
  const li = (xs) => '<ul>' + xs.map((x) => '<li>' + x + '</li>').join('') + '</ul>';
  const cite = (w) => '<p class="src">' + esc(w) + '</p>';
  switch (bind) {
    case 'conditions.ppe': {
      const c = cond();
      // what this room demands, and then what the floor the trade is
      // actually learned on demands - the second is usually the longer
      // list, and hearing it at the door is the point of the door
      const bay = (D.condOver[slug] && D.condOver[slug].procedure)
        || D.baseCond.procedure;
      const extra = bay.ppe.filter((x) => !c.ppe.includes(x));
      return li(c.ppe.map(esc))
        + (extra.length ? '<h3>And on the practice floor, also</h3>'
            + li(extra.map(esc)) : '')
        + cite('read from this hall\\u2019s own condition records '
          + '(surfaces registry, \\u00a724.2)');
    }
    case 'conditions.hazards': {
      const c = cond();
      return (c.hazards && c.hazards.length
        ? li(c.hazards.map(esc))
        : '<p>None declared for this room \\u2014 which is a statement about '
          + 'the record, not a promise about a real one.</p>')
        + cite('read from this room\\u2019s condition record');
    }
    case 'conditions.env': {
      const c = cond();
      return '<p>' + c.lux + ' lux, ' + c.ach + ' air changes an hour, '
        + c.noise_db + ' dB, ' + c.temp_c[0] + '\\u2013' + c.temp_c[1]
        + ' \\u00b0C.</p>' + cite('read from this room\\u2019s condition record');
    }
    case 'surface.finish': {
      const r = room();
      if (!r) return '<p>That room is not laid out in this hall.</p>';
      const f = D.finCat[D.finishes[slug][r.strand].surface];
      return '<p><b>' + esc(f.name) + '</b> \\u2014 ' + esc(f.why) + '</p>'
        + cite('read from the finishes registry');
    }
    case 'crib.tools': {
      const c = h && D.tools.cribs[h.district];
      if (!c) return '<p>No crib is bound to this hall.</p>';
      return li(c.tools.map((t) => t.glyph + ' <b>' + esc(t.name) + '</b> \\u2014 '
        + esc(t.use))) + cite('read from the toolcrib registry');
    }
    case 'crib.drill':
      return '<p><b>' + esc(D.tools.drill.name) + '</b>, '
        + D.tools.drill.picks + ' picks. ' + esc(D.tools.drill.contract)
        + '</p>' + cite('read from the toolcrib registry');
    case 'sim.walkaround': {
      const s = seatOf(slug);
      if (!s) return '<p>No seat is bound to this hall, so there is nothing '
        + 'to walk before a start.</p>';
      return li(s.walkaround.map((w) => '<b>' + esc(w.point) + '</b> \\u2014 '
        + esc(w.check))) + cite('read from the simulator registry');
    }
    case 'sim.rubric': {
      const s = seatOf(slug);
      if (!s) return '<p>No seat is bound to this hall.</p>';
      return li(s.rubric.map((r) => '<b>' + esc(r.axis) + '</b> \\u2014 '
        + esc(r.measure) + ' (pass ' + esc(r.pass) + ')'))
        + '<p>' + esc(D.sims.honesty) + '</p>'
        + cite('read from the simulator registry');
    }
    // the Operator's own bindings: the ACTUAL running seat (curSimId), not
    // the hall's first bound one - see agents/build.py's header note
    case 'seat.task': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return '<p><b>' + esc(s.name) + '</b></p><p>' + esc(s.task) + '</p>'
        + cite('read from the simulator registry');
    }
    case 'seat.controls': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return li(s.controls.map((c) => '<b>' + esc(c.keys) + '</b> \\u2014 '
        + esc(c.action))) + cite('read from the simulator registry');
    }
    case 'seat.dash': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return li(s.dash.map((g) => '<b>' + esc(g.label) + '</b>'
        + (g.unit ? ' (' + esc(g.unit) + ')' : '')
        + (g.warn_at !== undefined ? ' \\u2014 warns past ' + esc(g.warn_at) : '')))
        + cite('read from the simulator registry');
    }
    case 'seat.rubric': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return li(s.rubric.map((r) => '<b>' + esc(r.axis) + '</b> \\u2014 '
        + esc(r.measure) + ' (pass ' + esc(r.pass) + ')'))
        + '<p>' + esc(D.sims.honesty) + '</p>'
        + cite('read from the simulator registry');
    }
    case 'seat.walkaround': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return li(s.walkaround.map((w) => '<b>' + esc(w.point) + '</b> \\u2014 '
        + esc(w.check))) + cite('read from the simulator registry');
    }
    case 'seat.trade': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      return li(s.halls.map((sg) => {
        const hh = D.halls.find((x) => x.slug === sg);
        return '<b>' + esc(hh ? hh.name : sg) + '</b>';
      })) + cite('read from the simulator registry\\u2019s hall bindings');
    }
    case 'seat.procedure': {
      const s = D.sims.sims[curSimId];
      if (!s) return '<p>No seat is running.</p>';
      // the scripted reference operator's own step list - the same ids the
      // page's policy for this seat is written as a switch over
      const op = s.operator;
      return '<ol>' + op.procedure.map((p) => '<li>' + esc(p.step) + '</li>').join('')
        + '</ol><p>At the <b>optimal</b> level this passes <b>'
        + op.guarantees.map(esc).join('</b>, <b>') + '</b> on every regional '
        + 'scenario; ' + op.levels.filter((l) => l !== 'optimal').map(esc).join(' and ')
        + ' are its labelled, seeded degradations.</p><p>'
        + esc(D.sims.operatorHonesty) + '</p>'
        + cite('read from the simulator registry\\u2019s scripted reference operator');
    }
    case 'hall.rooms':
      return li((h ? h.rooms : []).map((r) => '<b>' + esc(r.label) + '</b> \\u2014 '
        + esc(r.purpose))) + cite('read from this hall\\u2019s own layout');
    case 'hall.focus':
      return '<p>' + esc(h ? h.focus : '') + '</p>'
        + cite('read from the hall registry');
    case 'campus.districts': {
      const c = D.campuses[campusKey];
      return li(c.districts.map((k) => '<b>' + esc(D.districts[k].name)
        + '</b> \\u2014 ' + D.districts[k].halls.length + ' halls'))
        + cite('read from the campus registry');
    }
    case 'campus.network':
      return li(D.geo.routes.filter((r) => r.from === campusKey
          || r.to === campusKey)
        .map((r) => '<b>' + esc(D.campuses[r.from === campusKey ? r.to : r.from]
          .name) + '</b> \\u2014 ' + r.km + ' km, bearing ' + r.bearing_deg
          + '\\u00b0'))
        + cite('DERIVED by great circle from the RECORDED coordinates');
    case 'city.anchors': {
      // the citation follows the anchors' OWN real tier - RECORDED where a
      // sibling Locator.X table backs them, AUTHORED where none does (the
      // hub campuses) - never a hardcoded claim
      const cp = D.geo.cityPois[campusKey] || [];
      const allRecorded = cp.length > 0 && cp.every((a) => a.prov === 'RECORDED');
      return li((D.geo.anchors[campusKey] || []).map((a) => '<b>' + esc(a.name)
        + '</b> \\u2014 ' + a.km + ' km, bearing ' + a.bearing_deg + '\\u00b0'))
        + cite(allRecorded ? 'RECORDED anchors, Locator.X (Apache-2.0)'
          : 'AUTHORED anchors, typed from public record \\u2014 not cross-checked against a committed source');
    }
    case 'city.walk': {
      const W = D.advisors.walk, r10 = W.bands_m.ten_minute / 1000;
      const r15 = W.bands_m.fifteen_minute / 1000;
      const an = D.geo.anchors[campusKey] || [];
      const inside = an.filter((a) => a.km <= r15);
      const head = '<p>' + W.pace_note + '.</p>';
      const body = inside.length
        ? li(inside.map((a) => '<b>' + esc(a.name) + '</b> \\u2014 ' + a.km
            + ' km, inside the ' + (a.km <= r10 ? 'ten' : 'fifteen')
            + '-minute band'))
        : '<p>Not one recorded place around this campus is inside the '
          + 'fifteen-minute band \\u2014 the nearest is '
          + (an.length ? esc(an[0].name) + ' at ' + an[0].km + ' km'
             : 'not recorded') + '. This is car territory, and saying so is '
          + 'the useful part.</p>';
      return head + body + '<p class="src">' + esc(W.honesty.straight_line)
        + '</p><p class="src">' + esc(W.honesty.not_a_score) + '</p>';
    }
  }
  return '<p>No binding.</p>';
}

/* ---- the panel --------------------------------------------------------- */
function openAdvisor(aid, topicId) {
  const a = figureOf(aid);
  if (!a) return;
  curAdvisor = aid; curTopic = topicId || null;
  const crew = a.inCrew ? CREW_TABLE[a.inCrew] : null;
  if (topicId) {
    const tp = a.topics.find((x) => x.id === topicId);
    /* A crew answer is recorded as a crew answer: which crew, which role.
       Written as two literal calls rather than one conditional, because
       training/build.py counts the recorder's integration points against
       its declared episode kinds - and a call whose shape is decided at
       runtime is exactly the thing that count exists to refuse. */
    /* CREW-EPISODE BEGIN: the seat and the muster are the crew's own entry
       in the crews registry, copied verbatim into the episode, so a lesson
       step that names a crew can be matched on every reference it carries. */
    if (tp && crew) recordEpisode({ kind: 'crew', campus: campusKey,
      hall: slug, crew: a.inCrew, role: aid.split(':')[1],
      topic: topicId, answer_kind: tp.kind,
      seat: crew.seat, muster: crew.muster });
    /* CREW-EPISODE END */
    else if (tp) recordEpisode({ kind: 'advisor', campus: campusKey,
      hall: slug, advisor: aid, topic: topicId, answer_kind: tp.kind });
  }
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const t = topicId && a.topics.find((x) => x.id === topicId);
  const answer = !t ? '<p class="focus">' + esc(a.greeting) + '</p>'
    : (t.kind === 'read' ? advRead(t.bind, aid)
       : '<p>' + esc(t.say) + '</p><p class="src">written in '
         + esc(t.cites) + '</p>');
  /* The crew header and the run. Four people each answering for
     themselves is four narrators; what makes it a crew is the ORDER the
     job passes through them, so the hand-offs are printed as a numbered
     run with this role's own steps marked. The role's `stops` line is
     given its own place, because the one condition a role stops the work
     for is the reason the role is on the job at all. */
  const crewHead = !crew ? '' :
    '<p class="focus">' + esc(crew.name) + ' \u2014 ' + esc(crew.job) + '</p>'
    + '<p>' + esc(crew.why_a_crew) + '</p>'
    + '<p class="src">Stop work: ' + esc(crew.stop_work) + '</p>';
  const stopsLine = !crew ? '' :
    '<h3>What this role stops the work for</h3><p>' + esc(a.stops) + '</p>'
    + '<p class="src">' + esc(D.crews.standing[a.standing]) + '</p>';
  const rid = crew ? aid.split(':')[1] : null;
  const runList = !crew ? '' :
    '<h3>How the job passes through the crew</h3><ol class="run">'
    + crew.run.map((sx) => '<li' + (sx.by === rid || sx.to === rid
          ? ' style="border-left:3px solid var(--mark);padding-left:8px"' : '')
        + '><b>' + esc(crew.roles[sx.by].name) + '</b> \u2192 <b>'
        + esc(crew.roles[sx.to].name) + '</b> \u2014 ' + esc(sx.step)
        + '</li>').join('') + '</ol>';
  const honesty = crew
    ? [D.crews.honesty.status, D.crews.honesty.unverified,
       D.crews.honesty.not_a_permit, D.crews.honesty.not_a_person]
    : [D.advisors.honesty.status, D.advisors.honesty.not_scored,
       D.advisors.honesty.not_a_person];
  document.getElementById('pbody').innerHTML =
    '<h2>' + a.glyph + ' ' + esc(a.name) + '</h2>'
    + '<span class="chip">' + esc(a.role) + '</span>'
    + crewHead
    + (t ? '<h3>' + esc(t.ask) + '</h3>' : '')
    + answer
    + '<h3>Ask</h3><div class="asks">'
    + a.topics.map((x) => '<button class="opt" data-adv="' + aid
        + '" data-topic="' + x.id + '"' + (t && t.id === x.id
          ? ' style="border-color:var(--mark)"' : '') + '>'
        + esc(x.ask) + '</button>').join('')
    + '</div>'
    + stopsLine
    + runList
    + honesty.map((hx) => '<p class="src">' + esc(hx) + '</p>').join('')
    // the emotional-intelligence layer binds to the ADVISOR, so it is
    // printed on the advisor and nowhere else. A crew role has no binding
    // and advisorConduct() returns nothing for one.
    + advisorConduct(aid);
  // same reason as the responder panel: the conduct block below carries
  // the '0 of 59 reviewed' banner, and a panel that opened at the last
  // one's scroll offset could drop a reader into the middle of it
  document.getElementById('panel').scrollTop = 0;
  document.body.classList.add('open');
  questAdvisorEgg(aid, topicId);
}


/* ---- the emotional-intelligence layer, where it actually acts ---------- *
   An advisor is a scripted helper for the trade work. The ei pack says
   what that helper may do when the person in front of it is struggling,
   what it must not do, and the point at which it stops being a helper and
   names a category of person instead.

   It is surfaced HERE, on the advisor, because that is the only place it
   binds: ei.agent_bindings names which of these nine carries which
   response set, which states it is out of scope for, which red lines hold
   it and which debrief moves it may make. A crew role has no binding and
   gets no block - nothing is invented for a figure the pack never named.

   The panel renders `does` beside `does_not`, because the second is the
   half that gets dropped, and every response's stop condition and handoff
   rung beside both. Every rung names a TYPE of person and no contact
   detail of any kind; build_3d.py re-runs the pack's own banned patterns
   over exactly these bytes before they ship. */
function eiRung(id) {
  const r = D.ei.ladder.find((x) => x.id === id);
  if (!r) throw new Error('ei: no handoff rung called ' + id
    + ' - a response or red line hands to a rung the ladder does not have');
  return r;
}

function eiRungLine(id, noHandoffBecause) {
  const esc = eiEsc;
  if (id === null) {
    if (!noHandoffBecause) throw new Error('ei: a record hands to nobody and '
      + 'does not say why - that reason is the record, not a default');
    return '<span style="color:var(--muted)">hands to nobody: '
      + esc(noHandoffBecause) + '</span>';
  }
  const r = eiRung(id);
  return 'hands to <b>rung ' + r.rank + ' of ' + D.ei.ladder.length + '</b> — '
    + esc(r.resource_type);
}

function eiEsc(s) {
  return String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
}

function eiState(id) {
  const st = D.ei.states[id];
  if (!st) throw new Error('ei: no state record called ' + id);
  return st;
}

function eiDoes(r) {
  const esc = eiEsc;
  return '<h4>What it does</h4><ul style="font-size:12.5px">'
    + r.does.map((x) => '<li>' + esc(x) + '</li>').join('') + '</ul>'
    + '<h4>What it does not do</h4><ul style="font-size:12.5px;color:var(--crit)">'
    + r.does_not.map((x) => '<li>' + esc(x) + '</li>').join('') + '</ul>'
    + '<h4>Where it stops</h4><p style="font-size:12.5px">'
    + esc(r.stop_condition) + '</p>'
    + '<p style="font-size:12px">' + eiRungLine(r.handoff, '') + '</p>';
}

function eiResponse(id) {
  const r = D.ei.responses[id];
  if (!r) throw new Error('ei: no response record called ' + id
    + ' - an agent binding names a response set the pack does not carry');
  return r;
}

function eiSignalRows(ids) {
  const esc = eiEsc;
  if (!ids.length) return '<p style="font-size:12px;color:var(--muted)">'
    + 'This response watches for nothing: it begins when a learner says '
    + 'something, never when the app notices something.</p>';
  return '<ul style="font-size:12px;list-style:none;padding:0">'
    + ids.map((sid) => {
        const sg = D.ei.signals[sid];
        if (!sg) throw new Error('ei: no signal record called ' + sid);
        return '<li style="margin:5px 0"><b>' + esc(sg.observable) + '</b><br>'
          + '<span style="color:var(--muted)">it could just as easily mean: '
          + esc(sg.confound) + '</span><br>'
          + '<span style="color:var(--crit)">' + esc(sg.not_a_diagnosis)
          + '</span>' + (sg.threshold.value === null
            ? '<br><span style="color:var(--muted)">no threshold is set: '
              + esc(sg.threshold.why) + '</span>' : '') + '</li>';
      }).join('') + '</ul>';
}

function advisorConduct(aid) {
  const b = D.ei.bindings[aid];
  if (!b) return '';                 // a crew role: the pack binds no set to one
  const esc = eiEsc, H = D.ei.honesty, C = D.ei.counts;

  // the universal response first, and rendered as the refusal it is. This
  // is the one state the agent may not answer at all: one turn, no
  // question about what happened, no technique, and the ladder is the
  // whole of the response.
  const universal = b.universal_responses.map((id) => {
    const r = eiResponse(id);
    const st = eiState(r.state);
    if (st.agent_may !== 'hand-off-only') throw new Error('ei: ' + id
      + ' is bound as a universal response but its state ' + st.id
      + ' is not hand-off-only - this block renders a refusal, not a coach');
    return '<div class="warn"><b>' + esc(st.name) + ' — hand-off only, '
      + r.max_turns + ' turn.</b><br>' + esc(r.intent) + eiDoes(r) + '</div>';
  }).join('');

  const rows = b.responses.filter((id) => !b.universal_responses.includes(id))
    .map((id) => {
      const r = eiResponse(id);
      const st = eiState(r.state);
      return '<details class="respf"><summary><b>' + esc(st.name)
        + '</b> <span style="color:var(--muted);font-size:12px">'
        + esc(r.moment.replace(/_/g, ' ')) + ' · at most ' + r.max_turns
        + ' of ' + C.max_turns_ceiling + ' turns</span></summary>'
        + '<p style="font-size:12.5px">' + esc(r.intent) + '</p>'
        + '<p style="font-size:12px;color:var(--muted)">Its scope: '
        + esc(r.scope) + '</p>'
        + '<h4>What this state is not</h4><p style="font-size:12px;'
        + 'color:var(--muted)">' + esc(st.is_not) + '</p>'
        + '<h4>What the app would be going on</h4>' + eiSignalRows(r.notices)
        + eiDoes(r)
        + '<p class="src">shape taken from ' + esc(r.framework.replace(/-/g, ' '))
        + ', reproduced from none of it</p></details>';
    }).join('');

  const out = !b.states_out_of_scope.length ? '' :
    '<h4>Not this advisor’s to answer (' + b.states_out_of_scope.length
    + ' of ' + C.states + ')</h4><ul style="font-size:12.5px">'
    + b.states_out_of_scope.map((sid) => '<li><b>' + esc(eiState(sid).name)
        + '</b> — ' + esc(eiState(sid).is_not) + '</li>').join('') + '</ul>';

  const lines = b.red_lines.map((rid) => {
    const rl = D.ei.redLines[rid];
    if (!rl) throw new Error('ei: no red line called ' + rid);
    return '<li style="margin:7px 0"><b style="color:var(--crit)">Never</b> '
      + esc(rl.never) + '<br><span style="font-size:12px">Instead: '
      + esc(rl.required_action) + '</span><br><span style="font-size:11.5px;'
      + 'color:var(--muted)">' + eiRungLine(rl.handoff, rl.no_handoff_because)
      + '</span></li>';
  }).join('');

  const moves = !b.debrief_moves.length
    ? '<p style="font-size:12px;color:var(--muted)">This advisor makes no '
      + 'debrief move: it is not in the room when a run is reviewed.</p>'
    : '<ul style="list-style:none;padding:0">' + b.debrief_moves.map((mid) => {
        const m = D.ei.moves[mid];
        if (!m) throw new Error('ei: no debrief move called ' + mid);
        return '<li style="margin:7px 0"><b>' + esc(m.name) + '</b> '
          + '<span style="font-size:11px;color:var(--muted)">' + esc(m.when)
          + '</span><br><span style="font-size:12.5px">' + esc(m.structure)
          + '</span><br><span style="font-size:11.5px;color:var(--crit)">'
          + 'not this: ' + esc(m.forbidden_variant) + '</span>'
          + (m.available_today ? '' : '<br><span style="font-size:11.5px;'
             + 'color:var(--muted)">not available today: '
             + esc(m.unavailable_because) + '</span>') + '</li>';
      }).join('') + '</ul>';

  const ladder = '<ol style="padding-inline-start:20px">'
    + D.ei.ladder.map((r) => '<li style="margin:7px 0"><b>'
        + esc(r.resource_type) + '</b><br><span style="font-size:12.5px">'
        + esc(r.agent_does) + '</span><br><span style="font-size:12px;'
        + 'color:var(--crit)">it must not ' + esc(r.agent_must_not)
        + '</span><br><span style="font-size:11.5px;color:var(--muted)">'
        + esc(r.reached_how) + ' · ' + esc(r.latency) + ' · no contact detail: '
        + esc(r.why_no_contact_detail) + '</span></li>').join('') + '</ol>';

  return '<h3>What this advisor does when something is wrong</h3>'
    + '<div class="warn"><b>' + C.clinician_reviewed_records + ' of '
      + C.records + ' records in this layer have been read by a clinician.</b>'
      + '<br>' + esc(H.not_reviewed) + '</div>'
    + '<p style="font-size:12.5px">' + esc(b.scope_note) + '</p>'
    + '<p class="src">' + esc(H.not_a_therapist) + '</p>'
    + '<h4>Whatever else is being talked about</h4>' + universal
    + (rows ? '<h4>What it may respond to</h4>' + rows : '')
    + out
    + '<h4>Red lines (' + b.red_lines.length + ' of ' + C.red_lines + ')</h4>'
    + '<ul style="list-style:none;padding:0">' + lines + '</ul>'
    + '<h4>Debrief moves it may make</h4>' + moves
    + '<h4>The handoff ladder, ' + D.ei.ladder.length + ' rungs</h4>'
    + '<p style="font-size:12px;color:var(--muted)">' + esc(H.no_contact_details)
      + '</p>' + ladder
    + '<p class="src">' + esc(H.ladder_is_untested) + '</p>'
    + '<p class="src">' + esc(H.no_dialogue) + '</p>'
    + '<p class="src">' + esc(H.nothing_is_stored) + '</p>'
    + '<p class="src">' + esc(H.nothing_here_is_scored) + '</p>'
    + '<p class="src">' + esc(H.status) + '</p>';
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-adv]');
  if (b) openAdvisor(b.dataset.adv, b.dataset.topic);
});
document.getElementById('advBtn').addEventListener('click', () => {
  if (nearAdvisor) { if (walkActive && plc.isLocked) plc.unlock();
                     openAdvisor(nearAdvisor); }
});
"""

RESPOND_JS = r"""/* ------------------------------------------- first responders ----------
   The respond pack, given a surface. Five services, their role tiers, the
   competency domains, the scenario frames and the cross-links that tie a
   frame to trade halls this bundle already builds - and, beside every one
   of them, the fact that nobody who does this work has read any of it.

   The link is bidirectional and both halves are the same data read from
   two ends: a frame lists the halls it touches as buttons into those
   halls, and a hall whose slug appears in D.respond.crossLinks gets a
   badge in its own header straight back into this panel, scrolled to its
   own block. Neither direction stores a second copy of the pairing.

   Nothing here is a protocol. The pack records no correct answer - it
   says so itself, in honesty.what_a_frame_is, which this panel prints. */

// A record is unreviewed when its OWN two fields say so, never because a
// count elsewhere was read as a blanket. `signed_off_by` is null on all
// 117 today; the day one is filled in, that row stops carrying the mark
// and the chip beside the heading moves with the registry's own count.
function respUnsigned(rec) {
  return rec.needs_practitioner_review === true && rec.signed_off_by === null;
}
const RESP_MARK = '<span class="unsigned">needs practitioner review'
  + ' · not signed off</span>';

/* An authority is named so a reader goes to the SOURCE for the actual
   requirement, and the one thing this panel must never do is render the
   name in a way that reads as provenance. So the authority's own two
   sentences travel with every mention: what it owns, and that this pack
   reproduces none of it - plus, where the registry says no document was
   opened, that too. A missing key throws: a default here would be a
   policy decision about somebody else's standard. */
function respAuthority(key) {
  const a = D.respond.authorities[key];
  if (!a) throw new Error('respond: no authority record at D.respond.'
    + 'authorities.' + key + ' - a frame or competency names a body the '
    + 'registry does not carry');
  const esc = respEsc;
  const opened = a.document_read_by_this_build === true
    ? 'a document of this body was opened by this build'
    : 'no document of this body was opened by this build';
  return '<b>' + esc(a.name) + '</b> <span style="color:var(--muted)">('
    + esc(a.kind) + ')</span><br><span style="font-size:12px">owns '
    + esc(a.owns) + '</span><br><span style="font-size:11.5px;color:var(--crit)">'
    + 'this pack reproduces ' + esc(a.this_pack_reproduces) + ' · '
    + opened + '</span>';
}

function respEsc(s) {
  return String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
}

// one frame's title, wherever a frame is named away from its own block
function respFrame(id) {
  const f = D.respond.frames.find((x) => x.id === id);
  if (!f) throw new Error('respond: no scenario frame with id ' + id);
  return f;
}

function respFrameCard(f) {
  const esc = respEsc;
  const svc = f.services.map((k) => esc(D.respond.services[k].name)).join(' + ');
  const comps = f.competencies.map((cid) => {
    const c = D.respond.competencies.find((x) => x.id === cid);
    if (!c) throw new Error('respond: frame ' + f.id + ' exercises ' + cid
      + ', which is in no competency record');
    return '<li>' + esc(c.title) + '</li>';
  }).join('');
  const halls = f.halls.map((sg) => {
    const h = D.halls.find((x) => x.slug === sg);
    if (!h) throw new Error('respond: frame ' + f.id + ' names hall ' + sg
      + ', which this bundle does not build');
    return '<button class="barbtn" data-hall-goto="' + esc(sg)
      + '" style="font-size:11.5px;padding:2px 8px;margin:0 4px 4px 0">→ '
      + esc(h.name) + '</button>';
  }).join('');
  return '<details id="respf-' + esc(f.id) + '" class="respf">'
    + '<summary><b>' + esc(f.title) + '</b> <span style="color:var(--muted);'
    + 'font-size:12px">' + svc + '</span></summary>'
    + (respUnsigned(f) ? '<p>' + RESP_MARK + '</p>' : '')
    + '<p style="font-size:12px;color:var(--muted)">' + esc(f.setting) + '</p>'
    + '<p style="font-size:13px">' + esc(f.situation) + '</p>'
    + '<h4>What makes it hard</h4><p style="font-size:12.5px">'
    + esc(f.decision_pressure) + '</p>'
    + '<h4>Competencies it exercises</h4><ul style="font-size:12.5px">'
    + comps + '</ul>'
    + '<h4>What a debrief would ask</h4><ol style="font-size:12.5px;'
    + 'color:var(--muted);padding-inline-start:20px">'
    + f.debrief_questions.map((q) => '<li>' + esc(q) + '</li>').join('')
    + '</ol>'
    + '<p class="src">This frame is not ' + esc(f.this_frame_is_not) + '</p>'
    + '<h4>Trade halls it touches</h4>'
    + (halls || '<p style="font-size:12px;color:var(--muted)">No trade hall '
       + 'in this bundle is touched by this frame.</p>')
    + '<h4>Where the authority is</h4><p style="font-size:12px">'
    + respAuthority(f.authority) + '</p>'
    + '</details>';
}

function openResponder(focusHall) {
  // no guide place is declared for this panel, so the guide answers about
  // the view behind it rather than confidently answering about somewhere
  // else - the same fail-closed answer guidePlaceNow() already gives
  document.getElementById('panel').dataset.guidePlace = '';
  const esc = respEsc, C = D.respond.counts, H = D.respond.honesty;

  // the review banner, first thing under the heading and not in a
  // footnote: the two numbers are the registry's own
  const banner = '<div class="warn"><b>' + C.signed_off_items + ' of '
    + C.training_items + ' training items carry a practitioner sign-off.</b>'
    + '<br>' + esc(H.nobody_qualified_has_read_this) + '</div>'
    + '<div class="warn"><b>' + C.authority_documents_opened + ' of '
    + C.authorities + ' standards bodies had a document opened by this '
    + 'build.</b><br>' + esc(H.status) + '</div>';

  // the hall a learner arrived from, if they arrived from one
  const link = focusHall ? D.respond.crossLinks[focusHall] : null;
  const here = !link ? '' : '<h3>Frames that touch ' + esc(link.hall_name)
    + '</h3><p style="font-size:12px;color:var(--muted)">'
    + link.frames.length + ' of ' + C.scenario_frames + ' scenario frames '
    + 'name this hall.</p>'
    + link.frames.map((id) => '<button class="barbtn" data-respond-frame="'
        + esc(id) + '" style="font-size:12px;padding:3px 9px;margin:0 4px 5px 0"'
        + '>' + esc(respFrame(id).title) + '</button>').join('')
    + '<p class="src">' + esc(H.ppe_is_not_transferable) + '</p>';

  const services = Object.entries(D.respond.services).map(([k, s]) => {
    const tiers = s.tiers.map((t) => '<li><b>' + esc(t.name) + '</b><br>'
      + '<span style="font-size:12px;color:var(--muted)">'
      + esc(t.what_the_role_is) + '</span>'
      + (respUnsigned(t) ? '<br>' + RESP_MARK : '') + '</li>').join('');
    const bodies = s.standards_bodies.map((b) =>
      '<li>' + respAuthority(b) + '</li>').join('');
    return '<details class="respf"><summary><b>' + esc(s.name) + '</b> '
      + '<span style="color:var(--muted);font-size:12px">'
      + C.by_service[k].role_tiers + ' tiers · '
      + C.by_service[k].competencies + ' competencies · '
      + C.by_service[k].frames + ' frames</span></summary>'
      + '<p style="font-size:12.5px">' + esc(s.scope) + '</p>'
      + '<h4>Role tiers</h4><ul style="list-style:none;padding:0">' + tiers + '</ul>'
      + '<h4>Who represents this workforce</h4><p style="font-size:12px">'
      + s.acronyms.map(esc).join(' · ') + '</p>'
      + '<ul style="font-size:12px">' + s.kinds.map((x) => '<li>' + esc(x)
          + '</li>').join('') + '</ul>'
      + '<p class="src">' + esc(s.endorsementNote) + '</p>'
      + '<h4>Standards bodies named</h4><ul style="list-style:none;padding:0;'
      + 'font-size:12px">' + bodies + '</ul></details>';
  }).join('');

  const frames = D.respond.frames.map(respFrameCard).join('');

  // the other end of the same pairing: every hall a frame touches, with a
  // button into the hall and the frames that named it
  const hallRows = Object.entries(D.respond.crossLinks).map(([sg, x]) => {
    const mine = sg === focusHall;
    return '<li id="resph-' + esc(sg) + '" style="margin:5px 0;' + (mine
        ? 'border:1px solid var(--mark);border-radius:8px;padding:6px' : '')
      + '"><button class="barbtn" data-hall-goto="' + esc(sg)
      + '" style="font-size:11.5px;padding:2px 8px">→ '
      + esc(x.hall_name) + '</button> <span style="font-size:11px;'
      + 'color:var(--muted)">' + esc(D.campuses[x.campus].name) + '</span><br>'
      + x.frames.map((id) => '<button class="barbtn" data-respond-frame="'
          + esc(id) + '" style="font-size:11px;padding:1px 7px;margin:2px 4px 0 0">'
          + esc(respFrame(id).title) + '</button>').join('') + '</li>';
  }).join('');

  const comps = Object.entries(D.respond.services).map(([k, s]) => {
    const rows = D.respond.competencies.filter((c) => c.service === k)
      .map((c) => '<li style="margin:7px 0"><b>' + esc(c.title) + '</b>'
        + ' <span style="font-size:11px;color:var(--muted)">from '
        + esc(c.tier_floor) + '</span><br>'
        + '<span style="font-size:12.5px">' + esc(c.what_it_is) + '</span><br>'
        + '<span style="font-size:12px;color:var(--muted)">'
        + esc(c.why_it_matters) + '</span>'
        + '<ul style="font-size:12px">' + c.look_for.map((w) => '<li>'
            + esc(w) + '</li>').join('') + '</ul>'
        + (respUnsigned(c) ? RESP_MARK : '') + '</li>').join('');
    return '<details class="respf"><summary><b>' + esc(s.name)
      + '</b> <span style="color:var(--muted);font-size:12px">'
      + C.by_service[k].competencies + ' domains</span></summary>'
      + '<ul style="list-style:none;padding:0">' + rows + '</ul></details>';
  }).join('');

  const debrief = D.respond.debrief.map((st) => '<li style="margin:5px 0">'
    + '<b>' + esc(st.question) + '</b><br><span style="font-size:12px;'
    + 'color:var(--muted)">' + esc(st.purpose) + '</span></li>').join('');

  const gaps = D.respond.gaps.map((g) => '<li style="margin:6px 0">'
    + '<b>' + g.have + ' of ' + g.of + ' ' + esc(g.unit) + '</b> — '
    + esc(g.question) + '<br><span style="font-size:11.5px;color:var(--muted)">'
    + esc(g.note) + '</span></li>').join('');

  document.getElementById('pbody').innerHTML =
    '<h2>🚒 First responders · a training scaffold</h2>'
    + '<span class="chip">' + C.services + ' services</span>'
    + '<span class="chip">' + C.role_tiers + ' role tiers</span>'
    + '<span class="chip">' + C.competencies + ' competency domains</span>'
    + '<span class="chip">' + C.scenario_frames + ' scenario frames</span>'
    + '<span class="chip">' + C.hall_cross_links + ' cross-links into '
      + C.halls_touched + ' of ' + C.halls_total + ' halls</span>'
    + banner
    + '<p style="font-size:12.5px">' + esc(H.scaffold_not_protocol) + '</p>'
    + here
    + '<h3>The five services</h3>' + services
    + '<h3>Scenario frames</h3>'
    + '<p style="font-size:12px;color:var(--muted)">' + esc(H.what_a_frame_is)
      + '</p>' + frames
    + '<h3>Trade halls a frame touches</h3>'
    + '<p style="font-size:12px;color:var(--muted)">' + esc(H.the_cross_links_are_real)
      + '</p><ul style="list-style:none;padding:0">' + hallRows + '</ul>'
    + '<h4>Touched by no frame at all (' + C.halls_untouched + ')</h4>'
    + '<p style="font-size:11.5px;color:var(--muted)">'
      + D.respond.hallsUntouched.map((sg) => {
          const h = D.halls.find((x) => x.slug === sg);
          return esc(h ? h.name : sg); }).join(' · ') + '</p>'
    + '<h4>Frames that touch no trade hall (' + C.frames_without_hall_contact
      + ')</h4><p style="font-size:11.5px;color:var(--muted)">'
      + D.respond.noHallContact.map((id) => esc(respFrame(id).title))
          .join(' · ') + '</p>'
    + '<h3>Competency domains</h3>' + comps
    + '<h4>Exercised by no frame (' + C.competencies_unexercised + ')</h4>'
    + '<p style="font-size:11.5px;color:var(--muted)">'
      + D.respond.unexercised.map((cid) => {
          const c = D.respond.competencies.find((x) => x.id === cid);
          if (!c) throw new Error('respond: unexercised names ' + cid
            + ', which is in no competency record');
          return esc(c.title); }).join(' · ') + '</p>'
    + '<h3>The debrief structure</h3>'
    + '<p style="font-size:12px;color:var(--muted)">'
      + esc(H.the_debrief_structure_is_ours) + '</p>'
    + '<ol style="padding-inline-start:20px">' + debrief + '</ol>'
    + '<h3>Where the authority actually is</h3>'
    + '<p style="font-size:12px;color:var(--muted)">'
      + esc(H.the_authority_is_elsewhere) + '</p>'
    + '<ul style="list-style:none;padding:0;font-size:12px">'
      + Object.keys(D.respond.authorities).map((k) => '<li style="margin:6px 0">'
          + respAuthority(k) + '</li>').join('') + '</ul>'
    + '<h3>What is missing, counted</h3>'
    + '<ul style="list-style:none;padding:0">' + gaps + '</ul>'
    + '<p class="src">' + esc(H.coverage_is_published_as_a_number) + '</p>'
    + '<p class="src">' + esc(H.unions_and_associations) + '</p>';

  // the panel keeps whatever scroll the last one left it at, and this one
  // opens with the sign-off banner at the top. A reader who lands halfway
  // down a long panel has been shown the content without the caveat.
  document.getElementById('panel').scrollTop = 0;
  if (focusHall) document.getElementById('resph-' + focusHall)
    ?.scrollIntoView({ block: 'center' });
  document.body.classList.add('open');
}
window.__tc3dRespond = openResponder;

// a frame named from a hall row or from the arrival block: open its own
// card and put it in front of the reader
function respShowFrame(id) {
  let d = document.getElementById('respf-' + id);
  // the panel may be showing one hall's arrival block and nothing else;
  // build the whole thing once and look again, rather than recursing
  if (!d) { openResponder(); d = document.getElementById('respf-' + id); }
  if (!d) throw new Error('respond: no scenario frame card for ' + id);
  d.open = true;
  d.scrollIntoView({ block: 'center' });
}

document.addEventListener('click', (e) => {
  const rh = e.target.closest('[data-respond-hall]');
  if (rh) { openResponder(rh.dataset.respondHall); return; }
  const rf = e.target.closest('[data-respond-frame]');
  if (rf) { respShowFrame(rf.dataset.respondFrame); return; }
});
document.getElementById('respondBtn').addEventListener('click', () => {
  if (walkActive) plc.unlock();
  openResponder();
});
"""

GUIDE_JS = r"""/* -------------------------------------------------------- the guide ----
   One control, reachable from every view and from over every panel, that
   answers the same six questions about wherever you are standing: what
   this place is, what you can do here, how to move in it, how to get back,
   what is measured, and what it does not claim. Nothing here accepts free
   text, because there is nothing behind it that could answer free text -
   the six asks are the whole surface, and the answers are written in
   guide/registry/guide.json rather than generated when you look at them.

   The control rows under "how do I move" are not retyped here: a shared
   scheme is the registry's rows, and a seat's scheme is the literal id
   `seat:running`, resolved against D.sims.sims[curSimId] at the moment you
   ask so it can never drift from the seat you are actually sitting in. */
const G = D.guide;
// view -> place id, inverted from each place's own `view` field. Writing
// this map out would be a second copy of the routing, and the two copies
// would disagree the first time a view was renamed.
const GUIDE_OF_VIEW = {};
for (const [id, pl] of Object.entries(G.places)) if (pl.view) GUIDE_OF_VIEW[pl.view] = id;
// which panel is in front of you, if any: the four panel openers set it, so
// the guide answers about the panel you are reading rather than the world
// behind it.
// what the panel is actually showing. The ask buttons used to re-derive the
// place on every click, which is the same answer right up until it is not:
// the panel would silently swap to whatever view was behind it rather than
// staying on the place the reader opened. Render once, then stay there.
let guidePlaceId = null, guideAskId = null, guideNote = '';

function guidePlaceNow() {
  const marked = document.getElementById('panel').dataset.guidePlace;
  if (marked && G.places[marked] && document.body.classList.contains('open'))
    return marked;
  // `?? null` is the fail-closed answer, not a fallback place: a view with
  // no entry gets a panel that says which view has no entry, rather than
  // the guide confidently answering about somewhere else.
  return GUIDE_OF_VIEW[view] ?? null;
}

/* ---- voice: two switches, both off until you turn them on -------------- */
// A missing key is never read as consent. `=== '1'` means an absent key, a
// blocked store and a thrown read all come back the same way - off - which
// is the only safe direction for a default that can turn on a microphone.
const VOICE = G.voice, VK = VOICE.storage;
const vOn = (k) => { try { return localStorage.getItem(k) === '1'; }
                     catch (e) { return false; } };
const vSet = (k, on) => { try { localStorage.setItem(k, on ? '1' : '0'); }
                          catch (e) { /* blocked store: the switch is just not remembered */ } };
// The constructor under whichever name this browser offers. `null` is the
// fail-closed value and it is load-bearing: where the browser exposes
// neither name the control is absent rather than degraded, and nothing
// here substitutes another service for the one the browser declined.
const SR = window.SpeechRecognition ?? window.webkitSpeechRecognition ?? null;
const synth = window.speechSynthesis ?? null;
let guideRec = null, guideHearing = false;

function guideVoice() {
  if (!synth) return null;
  let vs = [];
  try { vs = synth.getVoices() ?? []; } catch (e) { return null; }
  if (!vs.length) return null;
  const lang = (document.documentElement.lang || 'en').slice(0, 2);
  const mine = vs.filter((v) => (v.lang || '').slice(0, 2) === lang);
  const pool = mine.length ? mine : vs;
  // prefer a voice that speaks on this machine; fall back to a network one
  // only after saying so, never silently
  return pool.find((v) => v.localService) ?? pool[0];
}

function guideSpeak(text) {
  if (!vOn(VK.read_aloud_key) || !synth) return;
  try {
    synth.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const v = guideVoice();
    if (v) { u.voice = v; u.lang = v.lang; }
    synth.speak(u);
  } catch (e) { /* a refused synthesiser leaves the answer on screen */ }
}

function guideStopVoice() {
  try { synth?.cancel(); } catch (e) { /* nothing was speaking */ }
  if (guideRec) { try { guideRec.abort(); } catch (e) { /* already stopped */ } }
  guideRec = null; guideHearing = false;
}

// Match what was heard to one of the six asks by counting words they share.
// Deterministic and local: no model, no service, no free text. A transcript
// that matches nothing well enough is REFUSED by name rather than rounded
// to the nearest ask, because guessing which question someone asked is a
// worse failure than admitting the words did not land.
const GUIDE_STOP = new Set(['the', 'a', 'an', 'is', 'are', 'do', 'does', 'i',
  'me', 'my', 'this', 'that', 'it', 'to', 'in', 'on', 'of', 'and', 'what',
  'how', 'can', 'here', 'you', 'am']);
const words = (t) => String(t).toLowerCase().match(/[a-z]+/g)
  ?.filter((w) => !GUIDE_STOP.has(w)) ?? [];
function guideMatch(said, place) {
  const heard = new Set(words(said));
  if (!heard.size) return null;
  let best = null, bestScore = 0;
  for (const t of G.places[place].topics) {
    const w = words(t.ask + ' ' + t.answer.slice(0, 160));
    let hit = 0;
    for (const x of new Set(w)) if (heard.has(x)) hit++;
    const score = hit / Math.max(3, new Set(w).size ** .5 * 2);
    if (score > bestScore) { bestScore = score; best = t.id; }
  }
  return bestScore >= .34 ? best : null;
}

async function guideListen() {
  if (!vOn(VK.ask_by_voice_key) || !SR || guideHearing) return;
  const r = new SR();
  r.lang = document.documentElement.lang || 'en-US';
  r.continuous = false; r.interimResults = false; r.maxAlternatives = 1;
  // The declared policy, and it FAILS CLOSED: ask to recognise on the
  // device wherever that is offered, and if the language pack is missing,
  // stop and say so rather than quietly retrying through the browser
  // vendor's service with the audio the learner just gave us.
  if (typeof SR.availableOnDevice === 'function') {
    let avail = null;
    try { avail = await SR.availableOnDevice(r.lang); } catch (e) { avail = null; }
    if (avail === 'available' || avail === true) r.processLocally = true;
  }
  r.onerror = (e) => {
    guideHearing = false;
    guideNote = e?.error === 'language-not-supported'
      ? 'Stopped: this browser has no on-device language pack for '
        + r.lang + ', and the guide does not fall back to the vendor service.'
      : 'The browser stopped listening: ' + (e?.error ?? 'no reason given') + '.';
    guideRender(guidePlaceId, guideAskId);
  };
  r.onend = () => { guideHearing = false; };
  r.onresult = (e) => {
    guideHearing = false;
    const said = e.results?.[0]?.[0]?.transcript ?? '';
    const hit = guideMatch(said, guidePlaceId);
    guideNote = hit ? 'Heard: "' + said.trim() + '"'
      : 'Heard "' + said.trim() + '", which did not match one of the six '
        + 'questions closely enough to answer. Pick one instead.';
    guideRender(guidePlaceId, hit ?? guideAskId);
  };
  try { guideHearing = true; r.start(); guideRec = r;
        guideNote = 'Listening…'; guideRender(guidePlaceId, guideAskId); }
  catch (e) { guideHearing = false;
              guideNote = 'The browser refused the microphone: '
                + (e?.message ?? e) + '.'; }
}

/* ---- the panel -------------------------------------------------------- */
const gesc = (t) => String(t).replace(/[&<>"]/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// the rows that answer "how do I move here", resolved rather than copied
function guideScheme(id) {
  if (id === 'seat:running') {
    if (!curSimId) return null;
    const sm = D.sims.sims[curSimId];
    return { name: sm.name + ' — the seat you are in', where: 'this seat',
             rows: sm.controls.map((c) => ({ input: c.keys, does: c.action })) };
  }
  return G.controls.shared[id] ?? null;
}

function guideRows(sc, schemeId) {
  // A scheme that resolves to nothing is not nothing to say. `seat:running`
  // resolves against the seat you are actually in, so reading the seat page
  // while standing in the yard used to render an empty space where the
  // controls belong - which reads as a bug rather than as an answer.
  if (!sc) return schemeId === 'seat:running'
    ? `<h3>The controls of the seat you are in</h3>
       <p style="color:var(--muted);font-size:12px">No seat is running, so
       there are no controls to list: each seat brings its own, and the
       guide reads them off whichever one you take rather than printing a
       table that might not match it.</p>` : '';
  return `<h3>${gesc(sc.name)}</h3>
    <p style="color:var(--muted);font-size:11.5px">${gesc(sc.where)}</p>
    <table style="width:100%;border-collapse:collapse;font-size:12.5px">
      ${sc.rows.map((r) => `<tr>
        <td style="padding:3px 10px 3px 0;white-space:nowrap;color:var(--mark);
                   font-family:ui-monospace,monospace">${gesc(r.input)}</td>
        <td style="padding:3px 0">${gesc(r.does)}</td></tr>`).join('')}
    </table>`;
}

function guideVoiceBox() {
  const rows = [];
  for (const [id, f] of Object.entries(VOICE.features)) {
    const key = f.storage_key;
    // Where the browser offers nothing, the control is ABSENT rather than
    // shown broken - a switch that cannot do what it says is worse than no
    // switch, and a disabled one still implies the capability is there.
    const have = id === 'ask_by_voice' ? !!SR : !!synth;
    if (!have) {
      rows.push(`<p style="font-size:12px;color:var(--muted)">
        <b>${gesc(f.title)}</b> — ${gesc(f.unavailable)}</p>`);
      continue;
    }
    const on = vOn(key);
    let extra = '';
    if (id === 'read_aloud') {
      const v = guideVoice();
      if (v && !v.localService)
        extra = `<span style="color:var(--mark)">The only voice this browser
          offers for your language is a network one (${gesc(v.name)}), so the
          text of the answer is sent to its vendor to be spoken.</span>`;
    }
    rows.push(`<p style="margin:10px 0 4px">
      <label style="font-size:13px"><input type="checkbox" data-guide-voice="${gesc(key)}"
        ${on ? 'checked' : ''}> ${gesc(f.title)}</label></p>
      <p style="font-size:11px;color:var(--muted);margin:0 0 8px">${gesc(f.banner)} ${extra}</p>`);
  }
  const ask = vOn(VK.ask_by_voice_key) && SR
    ? `<p><button class="barbtn" id="guideHear" style="font-size:12px">
         ${guideHearing ? '● listening…' : '\U0001f3a4 ask by voice'}</button></p>` : '';
  return `<h3>Voice</h3>${ask}${rows.join('')}`;
}

function guideRender(placeId, askId) {
  const body = document.getElementById('pbody');
  if (!placeId) {
    body.innerHTML = `<h2>❓ Guide</h2>
      <p>The guide has no entry for this view (<code>${gesc(view)}</code>).
      That is a gap in guide/registry/guide.json, not something you did.</p>`;
    document.body.classList.add('open');
    return;
  }
  guidePlaceId = placeId;
  const pl = G.places[placeId];
  const topics = pl.topics;
  guideAskId = askId && topics.some((t) => t.id === askId) ? askId : topics[0].id;
  const t = topics.find((x) => x.id === guideAskId);
  const sc = t.scheme ? guideScheme(t.scheme) : null;
  const tabs = topics.map((x) => `<button class="barbtn"
      data-guide-ask="${gesc(x.id)}" style="font-size:12px;margin:0 4px 4px 0;${
      x.id === guideAskId ? 'border-color:var(--mark);color:var(--mark)' : ''}"
      >${gesc(x.ask)}</button>`).join('');
  const cites = t.cites
    ? `<p style="font-size:11px;color:var(--muted)">read from
       <code>${gesc(t.cites)}</code></p>` : '';
  const note = guideNote
    ? `<p style="font-size:12px;color:var(--mark)">${gesc(guideNote)}</p>` : '';
  const hands = pl.walkable ? guideHandsBox() : '';
  body.innerHTML = `<h2>❓ Guide · ${gesc(pl.name)}</h2>
    <p style="color:var(--muted);font-size:12px">${gesc(pl.what_line)}</p>
    <p style="font-size:11.5px;color:var(--muted)">You got here: ${gesc(pl.opened_by)}</p>
    <div style="margin:10px 0">${tabs}</div>
    ${note}
    <p id="guideAnswer" style="font-size:13.5px;line-height:1.6">${gesc(t.answer)}</p>
    ${cites}
    ${guideRows(sc, t.scheme)}
    ${hands}
    ${guideVoiceBox()}
    <p style="font-size:11px;color:var(--muted);margin-top:14px">${gesc(G.honesty.status)}</p>`;
  document.body.classList.add('open');
  guideSpeak(t.answer);
}

function guideHandsBox() {
  const H = G.hands;
  const rows = Object.entries(H.gestures).map(([id, g]) => `<tr>
    <td style="padding:3px 10px 3px 0;color:var(--mark);white-space:nowrap">${gesc(g.name)}</td>
    <td style="padding:3px 0">${gesc(g.does)}</td></tr>`).join('');
  return `<h3>Hands, in a headset</h3>
    <p style="font-size:11px;color:var(--mark)">${gesc(H.honesty.status)}</p>
    <table style="width:100%;border-collapse:collapse;font-size:12.5px">${rows}</table>`;
}

function openGuide(placeId) {
  const want = placeId ?? guidePlaceNow();
  document.getElementById('panel').dataset.guidePlace = '';
  guideNote = '';
  guideRender(want, null);
}
window.__tc3dGuide = openGuide;

document.getElementById('guideBtn').addEventListener('click', () => {
  if (walkActive && plc.isLocked) plc.unlock();
  openGuide();
});
document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-guide-ask]');
  if (a) { guideNote = ''; guideRender(guidePlaceId, a.dataset.guideAsk); return; }
  if (e.target.closest('#guideHear')) { guideListen(); return; }
});
document.addEventListener('change', (e) => {
  const v = e.target.closest('[data-guide-voice]');
  if (!v) return;
  vSet(v.dataset.guideVoice, v.checked);
  // turning EITHER switch off stops whatever it started, in the same gesture
  if (!v.checked) guideStopVoice();
  guideNote = '';
  guideRender(guidePlaceId, guideAskId);
});
// closing the panel stops the voice: a synthesiser still reading an answer
// nobody can see is the kind of thing that makes people distrust a toggle
document.addEventListener('click', (e) => {
  if (e.target.closest('#pclose') || e.target.id === 'ov') {
    document.getElementById('panel').dataset.guidePlace = '';
    guideStopVoice();
  }
});
"""

XR_JS = r"""/* ------------------------------------------------------------- WebXR ----
   Experimental, and a viewpoint, not a second world: the same scene, the
   same registries, the same seats and the same graders. What exists here:
   a rig the headset rides in (xrRig, the camera's parent), a local-floor
   reference space with a plain local fallback, AR passthrough (the drawn
   sky, ground, grid and fog banks suppressed around the draw, clear alpha
   0), controller input - thumbsticks, trigger, grip, the two face buttons -
   landing in the same `keys` a keyboard fills, snap-turn locomotion on the
   rig (a comfort default: no smooth rotation), a wrist panel of `readout`
   signs driven by the same gauges() the dash reads, and every seat
   operable in-session through the registry's own `xr` mapping, and four
   hand gestures read off WebXR Hand Input joints - pinch to select, point
   to move, open palm to stop, palm up to open the guide - each with a
   hysteresis band and a dwell, all four thresholds AUTHORED in
   guide/registry/guide.json and labelled there as authored. What does NOT
   exist: rendered hands or a body beyond two schematic controllers, and any
   run on a physical headset. How it is held: every XR contract is held at
   the SOURCE by regex (web/test_3d.mjs, meta/test.mjs), and the gesture
   recogniser is proven against synthetic joint positions fed straight
   through it (__tc3dHandProbe) - hand joints are read, hands are not
   rendered. */
/* XR-SESSION BEGIN
   One seat (the rigging signal call) is also driven end to end in a
   MOCKED WebXR session in headless Chromium, by xr/test_session.mjs
   --browser: three.js's WebXRManager over a fake session, frame and input
   sources; controllers only, no hand input source.
   No session on a physical headset has been driven in this tree.
   Mocked half met, headset half not met.
   Nobody has held a real hand up to these distances.
   XR-SESSION END */
let xrMode = null, vrSupported = false, arSupported = false, xrProbeNote = null;
let xrBlend = 'opaque', xrFloor = true, xrWalk = false, xrWalkKey = null;
const XR_LOCAL_EYE = 1.6;              // rig lift in a plain `local` space
const XR_SNAP = Math.PI / 6;           // 30 degrees a click
const XR_SCALES = [1, .8, .65];        // the framebuffer ladder
const XR_FPS = 60, XR_WINDOW = 3;      // the headset's own budget and window
let xrScaleIdx = 0, xrFov = 0, xrQAcc = 0, xrQFrames = 0, xrQNote = null;
let xrHeadY = XR_LOCAL_EYE;            // the headset's last reported height over the rig
const xrStat = { frames: 0, arHidden: null, lastInput: null, picks: 0 };

async function xrProbe() {
  if (!navigator.xr?.isSessionSupported) {
    xrProbeNote = t('xr.noNavigatorXr'); return;
  }
  for (const [mode, id, set] of [
    ['immersive-vr', 'vrBtn', (v) => { vrSupported = v; }],
    ['immersive-ar', 'arBtn', (v) => { arSupported = v; }]]) {
    try {
      if (await navigator.xr.isSessionSupported(mode)) {
        document.getElementById(id).style.display = '';
        set(true);
      }
    } catch (e) {
      // a refused probe is a fact worth a line, not a silently hidden button
      xrProbeNote = mode + ' probe refused: ' + (e?.message ?? e);
      document.getElementById('hint').textContent = 'XR: ' + xrProbeNote;
    }
  }
}
xrProbe();
function xrSay(msg) {
  document.getElementById('hint').textContent = msg;
  xrHudLines(true);
}
async function xrStart(mode) {
  if (renderer.xr.isPresenting) return null;
  try {
    let session;
    try {
      session = await navigator.xr.requestSession(mode,
        { requiredFeatures: ['local-floor'], optionalFeatures: [XR_HANDS] });
      xrFloor = true;
    } catch (e1) {
      session = await navigator.xr.requestSession(mode,
        { requiredFeatures: ['local'], optionalFeatures: [XR_HANDS] });
      xrFloor = false;
    }
    renderer.xr.setReferenceSpaceType(xrFloor ? 'local-floor' : 'local');
    renderer.xr.setFramebufferScaleFactor(XR_SCALES[xrScaleIdx]);
    xrMode = mode;
    // a browser that reports no blend mode: an immersive-ar session is by
    // definition composited over the room (WebXR AR Module - an AR session
    // never has an 'opaque' environment), so the closed default for it is
    // 'alpha-blend'; only a VR session defaults to 'opaque'
    xrBlend = session.environmentBlendMode ?? (mode === 'immersive-ar' ? 'alpha-blend' : 'opaque');
    xrHeadY = xrFloor ? XR_LOCAL_EYE : 0;
    session.addEventListener('end', xrEnded);
    // the controllers exist before the session does: three.js maps input
    // sources onto controllers it already knows at the change event
    xrCtlBuild();
    await renderer.xr.setSession(session);
    xrBegan();
    return session;
  } catch (e) {
    xrMode = null;
    xrSay(t('xr.unavailable').replace('{err}', e?.message ?? e));
    return null;
  }
}
document.getElementById('vrBtn').addEventListener('click', () => xrStart('immersive-vr'));
document.getElementById('arBtn').addEventListener('click', () => xrStart('immersive-ar'));

function xrBegan() {
  key.castShadow = false;                        // shadows off in a headset by default
  if (xrBlend !== 'opaque') renderer.setClearAlpha(0);
  xrCtlBuild();
  xrHudBuild();
  walkLeave();
  // page and layer agree on foveation: three r160 initialises the layer's
  // at 1.0 in setSession, so a page counting from 0 would LOWER it on its
  // first quality step. Write the page's, read back the layer's (r160
  // returns undefined with no layer - the page's number stands then)
  renderer.xr.setFoveation(xrFov);
  const fov = renderer.xr.getFoveation();
  xrFov = fov === undefined ? xrFov : fov;
  if (sim) {
    if (simView === 'orbit') {
      const oc = sim.orbitCam;
      xrOrbitPlace(oc?.pos ?? [36, 28, 42], oc?.tgt ?? [0, 11, 0]);
    }
  } else if (['hall', 'campus', 'restoration'].includes(view)) {
    xrWalkStart();
  } else {
    // the region board, the locker: the rig stands where the camera was
    xrRig.position.set(camera.position.x, camera.position.y - xrHeadY, camera.position.z);
    xrRig.rotation.set(0, 0, 0); camera.position.set(0, 0, 0);
  }
  xrSay(t('xr.banner').replace('{mode}', xrMode === 'immersive-ar' ? 'AR' : 'VR')
    .replace('{space}', xrFloor ? t('xr.spaceFloor') : t('xr.spaceLocal').replace('{m}', XR_LOCAL_EYE))
    .replace('{blend}', xrBlend));
}
// presenting, and not on the way out: the session's 'end' event reaches
// this page's listener BEFORE three.js's own (registered later, in
// setSession), so inside xrEnded renderer.xr.isPresenting still reads true
// - anything that would re-place the rig for a headset must ask this instead
function xrLive() { return renderer.xr.isPresenting && xrMode !== null; }
// lift every key the controller adapter wrote and forget its edge cache: at
// session end (a stick held as the session ends must not keep driving the
// seat from a headset that is gone) and when a seat is torn down (the next
// seat starts from a clean cache, so a stick still held registers again).
// The face-button latches are NOT touched here: a seat is torn down by the
// A/X and B/Y presses themselves, and clearing the latch under a press
// still held would re-fire its rising edge on the very next frame
function xrPadRelease() {
  for (const kk in xrPad.edge) if (xrPad.edge[kk]) keys[kk] = false;
  xrPad.edge = {};
}
function xrEnded() {
  xrMode = null; xrBlend = 'opaque';
  xrPadRelease();
  xrPad.trig = xrPad.lTrig = xrPad.grip = xrPad.a = xrPad.b = false;   // no session: nothing is held
  renderer.setClearAlpha(1);
  key.castShadow = qLevel !== 'low';
  xrHudClear();
  if (xrWalk) walkEnded();
  else if (sim) {
    xrRig.position.set(0, 0, 0); xrRig.rotation.set(0, 0, 0);
    if (simView === 'orbit') setSimView('orbit');
  } else rigCollapse();
  document.getElementById('hint').textContent = t('xr.ended');
}
// fold the rig into the camera: the camera keeps its world pose, the rig
// returns to the identity, and every desktop control sees the camera alone
const _rcP = new THREE.Vector3(), _rcQ = new THREE.Quaternion();
function rigCollapse() {
  camera.getWorldPosition(_rcP); camera.getWorldQuaternion(_rcQ);
  xrRig.position.set(0, 0, 0); xrRig.rotation.set(0, 0, 0); xrRig.updateMatrixWorld(true);
  camera.position.copy(_rcP); camera.quaternion.copy(_rcQ);
}

/* ---- walking in a headset: the rig is the body ------------------------ */
function xrWalkStart() {
  const [sx, sz] = walkSpawn();
  xrWalk = true; walkActive = true;
  controls.enabled = false; controls.autoRotate = false;
  xrRig.position.set(sx, xrFloor ? 0 : XR_LOCAL_EYE, sz);
  xrRig.rotation.set(0, Math.atan2(sx, sz), 0);          // facing the origin
  xrWalkKey = view + ':' + slug + ':' + (curRestoSite?.id ?? '');
  document.getElementById('cross').style.display = 'none';
  document.getElementById('hint').textContent = t('hint.walk');
  nearSlug = null; nearPoi = null; nearTrack = null;
}
const _xf = new THREE.Vector3(), _xr = new THREE.Vector3(), _xh = new THREE.Vector3();
// smooth locomotion on the left stick, relative to where the head looks:
// the stick is a COMMAND handed back to walkStep, which drives it through
// the same WALK_MS / RUN_MS top and WALK_SPOOL a keyboard walk has - a
// headset walks at the speeds the README claims, not at its own flat rate;
// a snap turn on the right stick, about the head, re-armed near centre
function xrMove(dt) {
  const [lx, ly] = xrPad.l, mag = Math.hypot(lx, ly);
  const cmd = mag > .15 ? [-ly, lx] : [0, 0];
  const rx = xrPad.r[0];
  if (xrPad.snapArmed && Math.abs(rx) > .6) { xrSnap(-Math.sign(rx) * XR_SNAP); xrPad.snapArmed = false; }
  else if (Math.abs(rx) < .3) xrPad.snapArmed = true;
  return cmd;
}
function xrSnap(a) {
  camera.getWorldPosition(_xh);
  xrRig.rotation.y += a; xrRig.updateMatrixWorld(true);
  const after = camera.getWorldPosition(_xf);
  xrRig.position.add(_xh.sub(after));            // the head stays put
}
// per-frame housekeeping while presenting: a view change under a walking
// rig (a door entered, the campus button, a seat left) re-places the walker
// at that view's spawn; a seat or the board takes the rig for itself
function xrFrame(dt) {
  xrStat.frames++;
  xrHeadY = camera.position.y;
  const onFoot = !sim && ['hall', 'campus', 'restoration'].includes(view);
  if (onFoot) {
    const k = view + ':' + slug + ':' + (curRestoSite?.id ?? '');
    if (!xrWalk || k !== xrWalkKey) xrWalkStart();
  } else if (xrWalk) { xrWalk = false; walkActive = false; }
  if (xrHud.fallback) xrHud.group.position.set(0, xrHeadY - .3, -.6);
  xrHudLines(false);
}

/* ---- the controller adapter ------------------------------------------ */
const xrPad = { l: [0, 0], r: [0, 0], trig: false, lTrig: false, grip: false,
                a: false, b: false, snapArmed: true, edge: {} };
/* ---- hands ------------------------------------------------------------
   Four gestures, read off WebXR Hand Input joints. Every distance, every
   release distance and every hold below is the guide registry's - AUTHORED,
   and stated there as authored: nobody has held a real headset up to these
   numbers, and no session on a physical headset has driven this layer in
   this tree; the contracts are held at the source. What IS proven here is the shape: a gesture
   fires on its threshold and releases on a separate, looser one, because a
   single threshold on a stop gesture chatters at the boundary and a stop
   that chatters is worse than no stop at all.

   A hand writes into the same `keys` a keyboard fills and calls the same
   xrPickLeft() the left trigger calls, so nothing downstream can tell a
   pinch from a trigger pull - the same rule the thumbstick adapter follows. */
const XR_HANDS = 'hand-tracking';
const HANDS = D.guide.hands;
// gesture id -> { on, since }: the hysteresis state, one per hand, because
// two hands making the same gesture are two independent gestures
const xrGest = { left: {}, right: {} };
const _hj = new THREE.Vector3(), _hk = new THREE.Vector3();

// a joint's position, or null when the hand is not tracked - `null` and not
// the origin, which would read as a pinch every time tracking dropped
function jointAt(hand, name, out) {
  const j = hand?.joints?.[name];
  if (!j || j.visible === false) return null;
  return out.copy(j.position);
}
const jdist = (hand, a, b) => {
  const p = jointAt(hand, a, _hj), q = jointAt(hand, b, _hk);
  return (p && q) ? p.distanceTo(q) : null;
};

// Does this gesture's measurement read as held, given whether it was held?
// The band between threshold and release is the whole point: once a gesture
// is on it stays on until the measurement crosses the looser number.
function gestHeld(g, was, hand) {
  if (g.measure.startsWith('the distance between the two tips')) {
    const d = jdist(hand, g.joints[0], g.joints[1]);
    if (d === null) return false;
    return was ? d < g.release_m : d < g.threshold_m;
  }
  // the two open-hand gestures and the point: each tip's distance from its
  // own metacarpal, read as "extended" above the threshold
  const TIPS = [['index-finger-tip', 'index-finger-metacarpal'],
                ['middle-finger-tip', 'middle-finger-metacarpal'],
                ['ring-finger-tip', 'ring-finger-metacarpal'],
                ['pinky-finger-tip', 'pinky-finger-metacarpal'],
                ['thumb-tip', 'thumb-metacarpal']];
  const ext = TIPS.map(([t, m]) => jdist(hand, t, m));
  if (ext.some((d) => d === null)) return false;
  const hi = was ? g.release_m : g.threshold_m;
  if (g.curl_m !== undefined) {
    // the point: index out, the other three curled in
    return ext[0] > hi && ext[1] < g.curl_m && ext[2] < g.curl_m && ext[3] < g.curl_m;
  }
  const open = ext.every((d) => d > hi);
  if (g.angle_deg === undefined) return open;
  // palm-up also wants the palm facing the sky, within the declared angle
  const w = jointAt(hand, 'wrist', _hj), i = jointAt(hand, 'index-finger-metacarpal', _hk);
  if (!w || !i) return false;
  const pk = jointAt(hand, 'pinky-finger-metacarpal', new THREE.Vector3());
  if (!pk) return false;
  const n = new THREE.Vector3().crossVectors(
    i.clone().sub(w), pk.clone().sub(w)).normalize();
  const up = new THREE.Vector3(0, 1, 0).applyQuaternion(
    xrRig.getWorldQuaternion(new THREE.Quaternion()).invert());
  return open && n.angleTo(up) < g.angle_deg * Math.PI / 180;
}

function xrHands(dt, ses) {
  if (!ses.inputSources) return;
  const now = performance.now();
  for (const src of ses.inputSources) {
    if (!src.hand) continue;                 // a controller, not a hand
    const side = src.handedness === 'left' ? 'left' : 'right';
    // three r160 fills controller slots in connection order, not by hand:
    // the slot is the one whose 'connected' event recorded this handedness
    const slot = xrCtl.hands[0] === side ? 0 : xrCtl.hands[1] === side ? 1 : -1;
    if (slot < 0) continue;
    const hand = renderer.xr.getHand(slot);
    const st = xrGest[side];
    for (const [id, g] of Object.entries(HANDS.gestures)) {
      const prev = st[id] ?? { on: false, since: 0, fired: false };
      const held = gestHeld(g, prev.on, hand);
      if (held && !prev.on) { st[id] = { on: true, since: now, fired: false }; continue; }
      if (!held) { st[id] = { on: false, since: 0, fired: false };
                   if (prev.on) xrGestEnd(id); continue; }
      st[id] = prev;
      // the hold: a gesture with a dwell fires once it has been held that
      // long, not the instant it is recognised
      if (!prev.fired && now - prev.since >= g.hold_ms) {
        prev.fired = true; xrGestFire(id, side, hand);
      }
      if (prev.fired) xrGestHold(id, side, hand, dt);
    }
  }
}

function xrGestFire(id, side, hand) {
  xrStat.gestures = (xrStat.gestures ?? 0) + 1;
  xrStat.lastGesture = id + ':' + side;
  if (id === 'pinch-select') xrPickLeft();
  else if (id === 'palm-up-guide') openGuide();
  else if (id === 'open-palm-stop') {
    // stop means stop: zero the walk command and release every key a hand
    // or a stick is holding down, rather than only the ones this hand set
    for (const k of ['KeyW', 'KeyS', 'KeyA', 'KeyD', 'ShiftLeft']) keys[k] = false;
    xrPad.edge = {};
  }
}
function xrGestHold(id, side, hand) {
  if (id !== 'point-move') return;
  // walk where the finger points, at the speed the left stick is capped at
  const tip = jointAt(hand, 'index-finger-tip', _hj);
  const knu = jointAt(hand, 'index-finger-metacarpal', _hk);
  if (!tip || !knu) return;
  const d = tip.clone().sub(knu).setY(0);
  if (d.lengthSq() < 1e-6) return;
  d.normalize();
  const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(xrRig.quaternion);
  const rgt = new THREE.Vector3(1, 0, 0).applyQuaternion(xrRig.quaternion);
  xrPad.l = [Math.max(-1, Math.min(1, d.dot(rgt))),
             Math.max(-1, Math.min(1, -d.dot(fwd)))];
}
function xrGestEnd(id) {
  if (id === 'point-move') xrPad.l = [0, 0];
}

// The recogniser, testable without a session, a headset or a hand: feed it
// joint positions and ask what it reads. This is the only claim this build
// can honestly make about the gestures - that the geometry, the hysteresis
// band and the dwell behave as declared - and it is worth making, because
// the band is the part that is easy to get backwards.
window.__tc3dHandProbe = (id, joints, was = false) => {
  const g = HANDS.gestures[id];
  if (!g) return { error: 'no gesture ' + id };
  const hand = { joints: {} };
  for (const [name, xyz] of Object.entries(joints))
    hand.joints[name] = { visible: true, position: new THREE.Vector3(...xyz) };
  return { id, was, held: gestHeld(g, was, hand),
           threshold_m: g.threshold_m, release_m: g.release_m,
           hold_ms: g.hold_ms };
};
window.__tc3dHandJoints = () => HANDS.joints.slice();

function xrInput(dt) {
  const ses = renderer.xr.getSession(); if (!ses) return;
  let L = null, R = null;
  for (const src of ses.inputSources ?? []) {
    const gp = src.gamepad; if (!gp) continue;
    if (src.handedness === 'left') L = gp;
    else if (src.handedness === 'right') R = gp;
    else if (!R) R = gp;
  }
  // xr-standard mapping: axes 2/3 are the thumbstick (0/1 a touchpad),
  // buttons 0 trigger, 1 squeeze, 4 A/X, 5 B/Y
  const stick = (gp) => !gp ? [0, 0]
    : gp.mapping === 'xr-standard' && gp.axes.length >= 4 ? [gp.axes[2] || 0, gp.axes[3] || 0] : [gp.axes[0] || 0, gp.axes[1] || 0];
  const btn = (gp, i) => !!gp?.buttons?.[i]?.pressed;
  xrPad.l = stick(L); xrPad.r = stick(R);
  const trig = btn(R, 0), lTrig = btn(L, 0), grip = btn(R, 1) || btn(L, 1);
  const a = btn(R, 4) || btn(L, 4), b = btn(R, 5) || btn(L, 5);
  const rose = (name, now) => { const was = xrPad[name]; xrPad[name] = now; return now && !was; };
  const DZ = .5;
  if (sim) {
    // the seat's own mapping, declared once in the registry: sticks to the
    // W/S/A/D and Q/E verbs, grip to the seat's secondary edge key
    const map = D.sims.sims[curSimId].xr;
    const [lx, ly] = xrPad.l, [rx] = xrPad.r;
    const want = { KeyW: ly < -DZ, KeyS: ly > DZ, KeyA: lx < -DZ, KeyD: lx > DZ,
                   KeyQ: rx < -DZ, KeyE: rx > DZ };
    if (map.grip_key) want[map.grip_key] = grip;
    // written on change only, so a keyboard beside the headset still counts
    for (const kk in want) if (want[kk] !== xrPad.edge[kk]) { keys[kk] = want[kk]; xrPad.edge[kk] = want[kk]; }
    // the Space verb, on the press edge - and the operator's while it drives
    if (rose('trig', trig) && !opRun) sim.action?.();
    xrPad.grip = grip;
    if (rose('a', a)) xrWatchToggle();
    if (rose('b', b)) exitSim();
  } else {
    xrPad.trig = trig; xrPad.grip = grip; xrPad.a = a;
    if (rose('b', b)) ses.end();
  }
  if (rose('lTrig', lTrig)) xrPickLeft();
  xrStat.lastInput = { l: xrPad.l, r: xrPad.r, trig, lTrig, grip, a, b };
  // after the sticks, so a pointing hand sets the walk command rather than
  // having it overwritten by a stick that is sitting at rest
  xrHands(dt, ses);
}
// the A/X button: start watching the scripted reference operator at the
// level the HUD last selected, or take the seat back - the same restart
// the HUD's watch button does
function xrWatchToggle() {
  if (!sim) return;
  const id = curSimId, sc = curScenario?.id;
  if (opRun) { startSim(id, sc); xrSay(t('xr.seatYours')); return; }
  const level = document.getElementById('opLvl').value || 'optimal';
  startSim(id, sc); opAttach(level, 1, false);
}
// the left ray picks whatever a click would: a clipboard, an advisor, a
// station, a door
const _xrM = new THREE.Matrix4();
function xrPickLeft() {
  const ctl = xrCtl.rays.left; if (!ctl) return;
  _xrM.identity().extractRotation(ctl.matrixWorld);
  ray.ray.origin.setFromMatrixPosition(ctl.matrixWorld);
  ray.ray.direction.set(0, 0, -1).applyMatrix4(_xrM);
  ray.camera = camera;                 // sprites (labels) raycast against a camera
  xrStat.picks++;
  pickWith(ray);
}

/* ---- two schematic controllers, and the left hand's ray --------------- */
const xrCtl = { built: false, grips: [], rays: {}, hands: {} };
function xrCtlBuild() {
  if (xrCtl.built) return; xrCtl.built = true;
  const body = new THREE.MeshStandardMaterial({ color: 0x2c3639, roughness: .7 });
  const ring = new THREE.MeshStandardMaterial({ color: 0x41C4D4, roughness: .5, emissive: 0x0e3a40 });
  for (let i = 0; i < 2; i++) {
    const grip = renderer.xr.getControllerGrip(i);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(.015, .018, .1, 12), body);
    handle.rotation.x = -Math.PI / 2 + .35; handle.position.set(0, -.02, .04);
    const halo = new THREE.Mesh(new THREE.TorusGeometry(.03, .004, 8, 24), ring);
    halo.rotation.x = Math.PI / 2; halo.position.set(0, .01, -.03);
    grip.add(handle); grip.add(halo);
    xrRig.add(grip);
    const ctl = renderer.xr.getController(i);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(
      [new THREE.Vector3(), new THREE.Vector3(0, 0, -2)]),
      new THREE.LineBasicMaterial({ color: 0xE8A33D, transparent: true, opacity: .6 }));
    line.visible = false; ctl.add(line); xrRig.add(ctl);
    ctl.addEventListener('connected', (e) => {
      const h = e.data?.handedness ?? 'none';
      xrCtl.hands[i] = h; grip.userData.hand = h;
      // a hand input source has no gripSpace, so its grip never moves: the
      // panel mounts head-locked on the rig for a hand, on the grip for a controller
      if (h === 'left') { xrCtl.rays.left = ctl; line.visible = true; if (e.data && e.data.hand) xrHudMount(null); else xrHudMount(grip); }
    });
    ctl.addEventListener('disconnected', () => {
      if (xrCtl.hands[i] === 'left') { xrCtl.rays.left = null; line.visible = false; xrHudMount(null); }
      xrCtl.hands[i] = null;
    });
    xrCtl.grips.push(grip);
  }
}

/* ---- the wrist panel: readout signs off the same gauges as the dash --- */
const xrHud = { group: new THREE.Group(), sprites: {}, texts: {}, last: 0,
                lastLines: 0, mounted: null, fallback: false };
xrHud.group.name = 'xr-wrist-panel';
function xrHudBuild() { if (!xrHud.mounted) xrHudMount(null); }
function xrHudMount(grip) {
  if (xrHud.group.parent) xrHud.group.parent.remove(xrHud.group);
  if (grip) {
    grip.add(xrHud.group); xrHud.group.position.set(0, .05, .1);
    xrHud.fallback = false; xrHud.mounted = 'left-grip';
  } else {
    // no left controller: a panel 0.6 m ahead of the rig, 0.3 m below the eye
    xrRig.add(xrHud.group); xrHud.group.position.set(0, xrHeadY - .3, -.6);
    xrHud.fallback = true; xrHud.mounted = 'rig';
  }
}
function xrHudDrop(slot) {
  const sp = xrHud.sprites[slot]; if (!sp) return;
  // its map is a shared label texture: released through the cache, not disposed here
  xrHud.group.remove(sp); lblTexRelease(sp.userData.lbl?.texKey); sp.material.dispose();
  delete xrHud.sprites[slot]; delete xrHud.texts[slot];
}
function xrHudClear() { for (const k of Object.keys(xrHud.sprites)) xrHudDrop(k); }
// a sign is redrawn only when its text changes - the canvas is the cost
function xrHudSprite(slot, text, sub, scale, warn) {
  const k = text + '' + (sub ?? '') + (warn ? '!' : '');
  if (xrHud.texts[slot] === k) return xrHud.sprites[slot];
  xrHudDrop(slot);
  const sp = label(text, sub, scale, { kind: 'readout', accent: warn ? LPAL.crit : undefined });
  const i = labelSet.indexOf(sp); if (i >= 0) labelSet.splice(i, 1);   // on the hand: not view-scored
  sp.material.opacity = 1; sp.renderOrder = 10;
  xrHud.group.add(sp); xrHud.sprites[slot] = sp; xrHud.texts[slot] = k;
  return sp;
}
function setXRDash(def, vals) {
  if (!renderer.xr.isPresenting) return;
  const now = performance.now();
  if (now - xrHud.last < 150) return;
  xrHud.last = now;
  const per = 4;
  for (let i = 0; i < def.dash.length; i++) {
    const g = def.dash[i];
    const x = vals[g.id]; if (x === undefined) continue;
    const v = typeof x === 'object' ? x.v : x;
    const warn = g.warn_at !== undefined && v >= g.warn_at;
    const sp = xrHudSprite('g:' + g.id, (warn ? '▲ ' : '') + gaugeText(x),
      g.label + (g.unit ? ' ' + g.unit : ''), .045, warn);
    sp.position.set((i % per - (per - 1) / 2) * .08, -.07 - Math.floor(i / per) * .06, 0);
  }
}
function xrOpStatus() {
  if (!sim) return null;
  if (!opRun || opRun.sweep) return t('xr.handsOnSeat');
  const proc = opRun.def.operator.procedure, p = proc[opRun.m.phase];
  return t('xr.operator') + ' · ' + opRun.level + ' · '
    + (opRun.result ? t('xr.operatorDone') : t('xr.operatorWatching'))
    + (p && !opRun.result ? ' · ' + (opRun.m.phase + 1) + '/' + proc.length + ' ' + p.step.slice(0, 48) : '');
}
function xrHudLines(force) {
  if (!renderer.xr.isPresenting) return;
  const now = performance.now();
  if (!force && now - xrHud.lastLines < 250) return;
  xrHud.lastLines = now;
  const hint = (document.getElementById('hint').textContent || '').slice(0, 72);
  xrHudSprite('hint', hint || '–', null, .04, false).position.set(0, .06, 0);
  const op = xrOpStatus();
  if (op) xrHudSprite('op', op, null, .04, false).position.set(0, 0, 0);
  else xrHudDrop('op');
  /* SLOW-NOTICE BEGIN (wave 24): the same sentence on the wrist panel, where the page's own HUD cannot be seen */
  if (slowShown && !slowDismissed) xrHudSprite('slow', t('sim.slowNotice'), null, .035, false).position.set(0, .12, 0);
  else xrHudDrop('slow');
  /* SLOW-NOTICE END */
}

/* ---- the draw: passthrough, and the headset's own quality ladder ------ */
const _bankVis = [];
function xrRender() {
  if (renderer.xr.isPresenting && xrBlend !== 'opaque') {
    // passthrough: the drawn sky, the ground disc, the grid and the fog
    // banks would paint over the room. They are hidden around the draw
    // only, so every view change that sets them stays exactly as written.
    const bg = scene.background, fn = scene.fog.near, ff = scene.fog.far;
    const gv = ground.visible, grv = grid.visible, banks = _bankVis;
    banks.length = fogBanks.length;
    for (let i = 0; i < fogBanks.length; i++) {
      banks[i] = fogBanks[i].m.visible; fogBanks[i].m.visible = false;
    }
    scene.background = null; scene.fog.near = 1e6; scene.fog.far = 2e6;
    ground.visible = false; grid.visible = false;
    xrStat.arHidden = { sky: scene.background === null, ground: !ground.visible,
      grid: !grid.visible, fogFar: scene.fog.far, banks: banks.length,
      clearAlpha: renderer.getClearAlpha() };
    renderer.render(scene, camera);
    scene.background = bg; scene.fog.near = fn; scene.fog.far = ff;
    ground.visible = gv; grid.visible = grv;
    for (let i = 0; i < fogBanks.length; i++) fogBanks[i].m.visible = banks[i];
    return;
  }
  xrStat.arHidden = null;
  renderer.render(scene, camera);
}
function xrQStep(dt) {
  if (!renderer.xr.isPresenting || navigator.webdriver) return;
  xrQAcc += dt; xrQFrames++;
  if (xrQAcc >= XR_WINDOW) {
    const fps = xrQFrames / xrQAcc;
    if (fps < XR_FPS) xrQDrop(fps);
    xrQAcc = 0; xrQFrames = 0;
  }
}
// the ladder, honestly: three.js r160 cannot resize the XR framebuffer
// while presenting (setFramebufferScaleFactor only warns), so a scale step
// is recorded here and applied when the next session starts; in-session
// the live levers are fixed foveation (setFoveation applies at once) and
// the fog banks
function xrQDrop(fps) {
  if (xrFov < 1) {
    xrFov = Math.min(1, xrFov + .5); renderer.xr.setFoveation(xrFov);
    for (const b of fogBanks) b.m.visible = false;
  } else if (xrScaleIdx < XR_SCALES.length - 1) xrScaleIdx++;
  else return;
  xrQNote = t('xr.perf').replace('{fps}', Math.round(fps)).replace('{fov}', xrFov)
    .replace('{scale}', XR_SCALES[xrScaleIdx])
    + (xrScaleIdx ? ' ' + t('xr.perfNextSession') : '');
  xrSay(xrQNote);
}
// what a harness reads and drives: the MOCKED session harness (xr/session_harness.mjs)
// reads this surface; no harness has run it on a physical headset
window.__tc3dXR = {
  start: xrStart,
  end: () => renderer.xr.getSession()?.end(),
  presenting: () => renderer.xr.isPresenting,
  forceQ: (fps) => xrQDrop(fps),
  state: () => ({ mode: xrMode, blend: xrBlend, floor: xrFloor, walk: xrWalk,
    walkKey: xrWalkKey, probe: xrProbeNote, scale: XR_SCALES[xrScaleIdx],
    foveation: xrFov, qNote: xrQNote, frames: xrStat.frames, picks: xrStat.picks,
    arHidden: xrStat.arHidden, clearAlpha: renderer.getClearAlpha(),
    shadows: key.castShadow, refSpace: xrFloor ? 'local-floor' : 'local',
    hud: { mounted: xrHud.mounted, fallback: xrHud.fallback,
      sprites: Object.keys(xrHud.sprites), texts: { ...xrHud.texts },
      at: xrHud.group.getWorldPosition(new THREE.Vector3()).toArray().map((v) => Math.round(v * 100) / 100) },
    hands: { ...xrCtl.hands }, ctlBuilt: xrCtl.built,
    rig: xrRig.position.toArray().map((v) => Math.round(v * 1000) / 1000),
    rigYaw: Math.round(xrRig.rotation.y * 1000) / 1000,
    head: camera.position.toArray().map((v) => Math.round(v * 1000) / 1000),
    eye: eyePos().toArray().map((v) => Math.round(v * 1000) / 1000),
    input: xrStat.lastInput }),
};
/* XR-SEATS BEGIN
   A read-and-advise hook for the MOCKED session harness (xr/session_harness.mjs,
   --seats): it lets the harness put the other ten seats through the controller
   map. `begin` builds a SCRIPTED coach for the seat now running - the same
   reference policy and the same context the A button watches (opAttach) - but
   it is never attached as opRun: `next` only RETURNS the keys and the Space
   verb the policy would press for the seat's current gauges, and the harness
   writes them onto the mocked controllers' thumbsticks, grip and trigger. The
   seat then sees ordinary controller input through xrInput, so a result is a
   run the controllers made, recorded as a human run on this device; the policy
   behind the sticks is SCRIPTED, not a person. It adds no input the HUD's watch
   button does not already have, and no physical headset has run any of it. */
const xrCoach = { c: null, t: 0 };
window.__tc3dCoach = {
  begin(level = 'optimal', seed = 1) {
    const def = D.sims.sims[curSimId], op = OPERATORS[curSimId];
    if (!sim || !op || !def.operator.levels.includes(level)) return null;
    const proc = def.operator.procedure, scenario = curScenario?.id ?? null;
    // a fresh result panel: the last seat's must not read as this one's
    document.getElementById('pbody').innerHTML = '';
    document.body.classList.remove('open');
    xrCoach.t = performance.now();
    xrCoach.c = { sim: curSimId, level, seed, scenario, sweep: false, def, fixedDt: null,
      P: curScenario?.params ?? {}, L: op.levels[level], m: { phase: 0 },
      step: 0, dt: 1 / 60, result: null,
      rng: opRng(curSimId + ':' + scenario + ':' + level + ':' + seed),
      next() { this.m.phase++; },
      goto(pid) { this.m.phase = proc.findIndex((p) => p.id === pid); },
      get id() { return proc[this.m.phase]?.id ?? null; } };
    return { sim: curSimId, scenario, level, phases: proc.length };
  },
  next() {
    const c = xrCoach.c; if (!c || !sim) return null;
    const now = performance.now(); c.dt = (now - xrCoach.t) / 1000; xrCoach.t = now;
    const out = OPERATORS[c.sim].step(sim.gauges(), c) ?? {};
    c.step++;
    return { keys: OP_KEYS.filter((k) => out.keys && out.keys[k]), act: !!out.act, phase: c.id };
  },
  // the seat's own result panel is open and names this seat
  done() {
    const h = document.getElementById('pbody').querySelector('h2');
    return !!sim && document.body.classList.contains('open') && !!h && h.textContent === D.sims.sims[curSimId].name;
  },
  state() {
    const c = xrCoach.c;
    return c ? { sim: c.sim, phase: c.id, phaseIdx: c.m.phase, phases: c.def.operator.procedure.length, step: c.step } : null;
  },
  end() { xrCoach.c = null; },
};
/* XR-SEATS END */"""

page = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230C1113'/%3E%3Cpath d='M7 21 L16 7 L25 21 Z' fill='none' stroke='%23E8A33D' stroke-width='2.6' stroke-linejoin='round'/%3E%3Cpath d='M11 21 h10' stroke='%2341C4D4' stroke-width='2.6' stroke-linecap='round'/%3E%3C/svg%3E">
<title>SmartCiti.X : Trade Craft Academy — 3D hall environment</title>
<script>__STYLE_HEAD_JS__</script>
<style>
:root{
  --plate:#12181B; --panel:#182023; --sunk:#0C1113; --ink:#E8EDEC; --muted:#93A3A6;
  --rule:#28353A; --mark:#E8A33D; --mark-ink:#12181B; --steel:#41C4D4;
  --good:#5CB584; --crit:#E07C68;
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--plate);color:var(--ink);
  font:14px/1.5 "IBM Plex Sans",system-ui,sans-serif;overflow:hidden}
#bar{position:fixed;top:0;left:0;right:0;z-index:5;display:flex;flex-wrap:wrap;
  gap:8px 14px;align-items:center;padding:10px 16px;
  background:var(--plate);
  border-bottom:2px solid var(--mark)}
#bar .brand{font:700 19px/1 "Barlow Condensed",system-ui,sans-serif;white-space:nowrap}
#bar .brand .x{color:var(--mark)}
#bar a{color:var(--tc-link);text-decoration:none;font-size:13px;white-space:nowrap}
select{background:var(--panel);color:var(--ink);border:1px solid var(--rule);
  border-radius:6px;padding:6px 9px;font:inherit;max-width:46vw}
#lang{margin-inline-start:auto}
.barbtn{background:var(--panel);color:var(--ink);border:1px solid var(--rule);
  border-radius:6px;padding:6px 11px;font:inherit;cursor:pointer;white-space:nowrap}
.barbtn:hover{border-color:var(--mark)}
#cross{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:6;
  color:var(--mark);font:400 26px/1 "IBM Plex Mono",monospace;display:none;
  pointer-events:none;text-shadow:0 0 6px rgba(0,0,0,.8)}
#hud{position:fixed;left:16px;bottom:14px;z-index:5;max-width:min(430px,86vw);
  background:color-mix(in oklab, var(--panel) 90%, transparent);
  border:1px solid var(--rule);border-radius:9px;padding:10px 14px}
#hud h2{font:600 20px "Barlow Condensed",sans-serif;margin:0}
#hud .focus{color:var(--muted);font-size:12.5px;margin:2px 0 0}
#hud .hint{color:var(--muted);font-size:11.5px;margin:6px 0 0}
/* the hall's lesson roster: the return half of the link web/build_lessons.py
   already draws from every lesson to trade_craft_3d.html?hall=<slug>. A chip
   is a way in, never a gate - nothing here disables, dims or locks one. */
#hud .lessons{display:flex;flex-wrap:wrap;gap:5px;margin:7px 0 0}
#hud .lchip{display:inline-flex;align-items:baseline;gap:6px;max-width:100%;
  background:var(--sunk);border:1px solid var(--rule);border-radius:999px;
  padding:3px 10px;font-size:11.5px;color:var(--ink);text-decoration:none}
#hud .lchip:hover{border-color:var(--mark)}
/* the room the learner is standing in is marked by shape AND colour, never
   colour alone - same rule the dash warning follows */
#hud .lchip.on{border-color:var(--mark);color:var(--mark)}
#hud .lchip.on::before{content:"\25b8 "}
#hud .lroom{color:var(--muted);font-size:10.5px;white-space:nowrap}
/* SUPPLEMENT-LINK BEGIN (wave 16): each lesson chip is followed by a link to its supplement on the course page - a plain
   link, it grants, locks and records nothing */
#hud .lsup{display:inline-flex;align-items:center;min-height:24px;padding:2px 8px;font-size:11px;color:var(--mark);
  border:1px dashed var(--rule);border-radius:999px;text-decoration:none}
#hud .lsup:hover{border-color:var(--mark)}
/* SUPPLEMENT-LINK END */
#honesty{position:fixed;right:16px;bottom:14px;z-index:5;max-width:300px;
  color:var(--muted);font-size:10.5px;text-align:end;opacity:.85}
#dash{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:6;
  display:none;gap:2px;background:color-mix(in oklab, var(--sunk) 90%, transparent);
  border:1px solid var(--rule);border-radius:10px;padding:8px 14px;
  backdrop-filter:blur(6px)}
#dash .g{min-width:66px;text-align:center;border-inline-start:1px solid var(--rule);
  padding:0 9px}
#dash .g:first-child{border-inline-start:none}
#dash .gv{display:block;font:600 21px/1.2 "IBM Plex Mono",monospace}
#dash .gl{display:block;color:var(--muted);font-size:10px;letter-spacing:.06em;
  text-transform:uppercase;margin-top:2px}
#dash .g.warn .gv{color:var(--crit)}
/* warning is shape AND colour, never colour alone (colourblind-safe) */
#dash .g.warn .gl::before{content:"\\25b2  ";color:var(--crit)}
/* SLOW-NOTICE BEGIN (wave 24): a calm status line over the dash; a clock glyph carries it as well as the colour */
#slowNote{position:fixed;left:50%;bottom:96px;transform:translateX(-50%);z-index:7;
  max-width:min(92vw,560px);pointer-events:none}
#slowNote .sn{display:flex;align-items:center;gap:10px;pointer-events:auto;
  background:color-mix(in oklab, var(--sunk) 94%, transparent);border:1px solid var(--rule);
  border-inline-start:3px solid var(--mark);border-radius:8px;padding:6px 10px;
  color:var(--ink);font-size:12px;line-height:1.4}
#slowNote .sn[hidden]{display:none}
#slowNote .sn::before{content:"\\25f7";content:"\\25f7" / "";color:var(--mark);font-size:15px}
#slowNote button{min-width:24px;min-height:24px;padding:0 6px;background:transparent;color:var(--ink);
  border:1px solid var(--rule);border-radius:6px;font:inherit;cursor:pointer}
#slowNote button:focus-visible{outline:2px solid var(--mark);outline-offset:2px}
/* SLOW-NOTICE END */
/* the minimap: the campus from above, you as the amber arrow */
#mm{position:fixed;right:14px;top:62px;z-index:5;border:1px solid var(--rule);
  border-radius:9px;width:150px;height:150px}
@media(pointer:coarse){#mm{width:110px;height:110px;top:auto;bottom:200px}}
/* the thumb wheel: radial options sized for a phone thumb */
#wheelWrap{position:fixed;left:50%;bottom:10px;transform:translateX(-50%);
  z-index:7;display:flex;flex-direction:column;align-items:center;gap:6px}
#wheelTabs{display:flex;gap:4px;flex-wrap:wrap;justify-content:center;
  max-width:min(92vw,360px)}
.wtab{background:var(--panel);border:1px solid var(--rule);border-radius:999px;
  min-width:40px;min-height:40px;font-size:18px;cursor:pointer;padding:2px}
.wtab.on{border-color:var(--mark);box-shadow:0 0 0 1px var(--mark)}
#wheel{width:min(64vw,250px);height:min(64vw,250px);
  filter:drop-shadow(0 4px 14px rgba(0,0,0,.5))}
#wheel path{cursor:pointer}
/* touch-walk controls */
#joy{position:fixed;left:18px;bottom:22px;z-index:7;width:112px;height:112px;
  border-radius:50%;background:color-mix(in oklab, var(--panel) 70%, transparent);
  border:1px solid var(--rule);touch-action:none}
#knob{position:absolute;left:50%;top:50%;width:52px;height:52px;margin:-26px;
  border-radius:50%;background:var(--panel);border:2px solid var(--mark)}
.fab{position:fixed;right:18px;bottom:22px;z-index:7;min-width:56px;
  min-height:56px;border-radius:999px;background:var(--panel);color:var(--ink);
  border:1px solid var(--rule);font:inherit;font-size:24px;cursor:pointer}
.fab.wide{right:18px;bottom:90px;font-size:14px;padding:0 16px;max-width:60vw;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media(pointer:coarse){
  .barbtn,select{min-height:42px}
  #hud{max-width:min(300px,72vw);padding:8px 11px}
  #hud h2{font-size:17px}
  #honesty{display:none}
  /* keep the wheel clear of the thumb-stick while walking */
  #wheelWrap{left:auto;right:10px;transform:none;bottom:150px}
}
canvas{display:block}
#nogl{display:none;position:fixed;inset:0;place-content:center;text-align:center;
  color:var(--muted);padding:40px}
/* station panel */
#ov{position:fixed;inset:0;background:rgba(6,10,12,.7);display:none;z-index:9}
#panel{position:fixed;top:0;inset-inline-end:0;bottom:0;width:min(480px,100%);
  background:var(--panel);border-inline-start:1px solid var(--rule);z-index:10;
  transform:translateX(105%);transition:transform .22s ease;overflow-y:auto;
  padding:20px 22px 40px}
html[dir="rtl"] #panel{transform:translateX(-105%)}
body.open #ov{display:block}
body.open #panel{transform:none}
/* The guide is the one control that has to stay reachable from every view
   AND from over a panel - that is what makes it a guide rather than a sixth
   panel. Driving the page found it was not: the bar sits at z-index 5, the
   panel's scrim at 9, and the click landed on the scrim. Lifting the button
   alone does nothing either, because #bar's own z-index makes a stacking
   context its children cannot climb out of. So the whole bar rises above
   the scrim while a panel is open and everything on it EXCEPT the guide is
   deadened - dimmed and unclickable - which is what those controls should
   be behind a panel anyway. The corners were not an option: bottom-left is
   the touch joystick and the HUD, bottom-right the two fabs, top-right the
   minimap. */
body.open #bar{z-index:12}
body.open #bar > *:not(#guideBtn){pointer-events:none;opacity:.3}
#guideBtn{border-color:var(--mark)}
#guideBtn:hover{color:var(--mark)}
#panel h2{font:600 22px "Barlow Condensed",sans-serif;margin:2px 0 4px;
  padding-inline-end:70px}
#panel .chip{display:inline-block;border:1px solid var(--rule);border-radius:999px;
  padding:2px 10px;font-size:12px;color:var(--muted);margin:0 4px 10px 0}
#panel h3{font:600 14px "Barlow Condensed",sans-serif;letter-spacing:.04em;
  text-transform:uppercase;color:var(--steel);margin:16px 0 6px}
#panel ul{margin:4px 0;padding-inline-start:20px;color:var(--muted)}
#pclose{position:absolute;top:12px;inset-inline-end:14px;background:none;
  border:1px solid var(--rule);color:var(--muted);border-radius:6px;
  padding:5px 11px;cursor:pointer;font:inherit}
.q{background:var(--sunk);border-radius:6px;padding:9px 12px;margin-top:8px}
.q .opt{display:block;background:none;border:1px solid var(--rule);color:var(--ink);
  border-radius:5px;padding:6px 9px;margin:5px 0;cursor:pointer;font:inherit;
  width:100%;text-align:start}
.q .opt.ok{border-color:var(--good);color:var(--good)}
.q .opt.bad{border-color:var(--crit);color:var(--crit)}
#panel p.src{color:var(--muted);font-size:11px;margin:6px 0 0}
/* the Tasks panel (simulated tasks): filter chips and cards */
.t3-chips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 10px}
.t3-chip{background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:999px;
  padding:4px 11px;font:inherit;font-size:12.5px;cursor:pointer;min-height:32px}
.t3-chip span{color:var(--muted);font-family:"IBM Plex Mono",monospace;font-size:11.5px}
.t3-chip[aria-pressed="true"]{border-color:var(--mark);color:var(--mark)}
#panel ul.t3-list{list-style:none;padding:0;margin:0;color:var(--ink)}
.t3-card{background:var(--sunk);border:1px solid var(--rule);border-radius:8px;padding:10px 12px;margin:8px 0}
.asks{display:flex;flex-direction:column;gap:4px}
.asks .opt{background:var(--sunk);border:1px solid var(--rule);color:var(--ink);border-radius:6px;padding:8px 10px;cursor:pointer;font:inherit;text-align:start;min-height:40px}
.asks .opt:hover{border-color:var(--mark)}
#advBtn{right:18px;bottom:158px}
#panel h4{font:600 12.5px "Barlow Condensed",sans-serif;letter-spacing:.03em;
  text-transform:uppercase;color:var(--steel);margin:12px 0 4px}
/* An unreviewed record says so where it is read, not in a footnote: the
   respond pack publishes 0 of 117 items signed off and the EI pack 0 of 59
   read by a clinician, and a surface that files that at the bottom of a
   long panel has quietly decided the reader will scroll. */
#panel .warn{border:1px solid var(--crit);border-radius:8px;padding:9px 12px;
  margin:10px 0;font-size:12.5px;line-height:1.5}
#panel .warn b{color:var(--crit)}
#panel .unsigned{display:inline-block;font-size:10.5px;color:var(--crit);
  border:1px solid var(--crit);border-radius:999px;padding:1px 8px;margin:3px 0}
#panel details.respf{border-block-start:1px solid var(--rule);padding:7px 0}
#panel details.respf > summary{cursor:pointer;font-size:13px;line-height:1.5}
@media(prefers-reduced-motion:reduce){#panel{transition:none}}
</style>
<style>__NAV_CSS__</style>
<style>__THEME_CSS__</style>
<style>__QUEST_CSS__</style>
<style>__TQKIT_CSS__
.tqk-dock{position:fixed;inset-inline-end:12px;top:calc(var(--hudtop) + 8px);z-index:6;max-width:min(360px,calc(100vw - 24px));
  max-height:min(60vh,520px);overflow:auto;background:var(--panel);color:var(--ink);border:1px solid var(--rule);border-radius:10px}
.tqk-dock>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;padding-inline:12px;font-weight:600}
.tqk-dock>summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.tqk-dock[hidden]{display:none}</style>
<style>
/* The site nav on a full-window canvas. It is fixed, so it takes no flow
   space and the canvas keeps innerWidth x innerHeight (every pointer and
   raycast sum here divides by those). Folded it is one clipped row; hover
   or keyboard focus opens it over the scene. It sits under the panel scrim
   (9) and over the bar (5), and the bar and minimap move down by its row.
   --navh is that row: measured off the nav's home link once the page runs
   (the shared nav's type and padding are sitenav.py's to change), with a
   fallback for the first paint. Opened, it lets its own disclosure drop
   past its edge (overflow visible) rather than scrolling inside itself. */
:root{--navh:34px}
.vh{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;
  overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);white-space:nowrap;border:0}
nav.sitenav{position:fixed;top:0;inset-inline:0;z-index:8;height:var(--navh);
  overflow:hidden;padding-block:4px;
  background:color-mix(in oklab, var(--sunk) 94%, transparent);backdrop-filter:blur(6px)}
nav.sitenav .sitenav-row,nav.sitenav .sitenav-groups,nav.sitenav .sitenav-group,
nav.sitenav .sitenav-row ul{flex-wrap:nowrap;white-space:nowrap}
nav.sitenav .sitenav-row > *,nav.sitenav .sitenav-groups > *{flex-shrink:0}
nav.sitenav:hover,nav.sitenav:focus-within{height:auto;
  overflow:visible;box-shadow:0 10px 28px rgba(0,0,0,.55)}
nav.sitenav:hover .sitenav-row,nav.sitenav:focus-within .sitenav-row,
nav.sitenav:hover .sitenav-groups,nav.sitenav:focus-within .sitenav-groups,
nav.sitenav:hover .sitenav-group,nav.sitenav:focus-within .sitenav-group,
nav.sitenav:hover .sitenav-row ul,nav.sitenav:focus-within .sitenav-row ul{flex-wrap:wrap;white-space:normal}
/* The narrow layout (sitenav.py's own breakpoint): the groups sit in the
   "Site pages" disclosure. Opened, they drop IN FLOW (position static)
   inside this fixed bar rather than absolutely below it, and the bar grows
   to hold them and scrolls within the viewport if it has to - so an open
   menu is never clipped by the folded height, whether or not the summary
   still has focus. */
nav.sitenav:has(.sitenav-menu[open]){height:auto;max-height:100dvh;overflow-y:auto;
  box-shadow:0 10px 28px rgba(0,0,0,.55)}
nav.sitenav .sitenav-menu[open]>.sitenav-groups{position:static;box-shadow:none}
nav.sitenav .sitenav-menu[open] .sitenav-groups,nav.sitenav .sitenav-menu[open] .sitenav-group,
nav.sitenav .sitenav-menu[open] ul{flex-wrap:wrap;white-space:normal}
nav.sitenav:has(.sitenav-menu[open]) .sitenav-row{flex-wrap:wrap}
nav.sitenav .sitenav-menu[open]{flex:1 1 100%;min-width:0;max-width:100%}
nav.sitenav .sitenav-menu[open]>summary{position:absolute;top:4px;inset-inline-end:12px}
nav.sitenav .sitenav-menu[open]>.sitenav-groups,nav.sitenav .sitenav-menu[open] .sitenav-group{min-width:0;max-width:100%}
#bar{top:var(--navh)}
/* BEGIN UX (AUDIT rows 7 and 6): a visible "More" chip where the folded nav row is clipped, and the scene-build
   status. The chip is drawn only while the row really overflows (data-more is set by measurement, below) and never
   takes a pointer, so hovering it opens the nav as before. */
@media (min-width:721px){
nav.sitenav[data-more]:not(:hover):not(:focus-within)::before{content:attr(data-more) " ▾" / "";position:absolute;
  inset-block:0;inset-inline-end:0;z-index:2;display:flex;align-items:center;padding-inline:40px 16px;font-weight:700;
  color:var(--ink);background:linear-gradient(90deg,transparent,var(--sunk) 36px);pointer-events:none}
nav.sitenav[data-more]:dir(rtl):not(:hover):not(:focus-within)::before{background:linear-gradient(270deg,transparent,var(--sunk) 36px)}}
#uxBuild{position:fixed;inset:0;margin:auto;inline-size:max-content;block-size:max-content;max-inline-size:calc(100% - 32px);
  z-index:7;display:flex;align-items:center;gap:10px;padding-block:12px;padding-inline:18px;border-radius:10px;
  background:var(--panel);color:var(--ink);border:1px solid var(--rule);font:600 15px/1.3 "IBM Plex Sans",system-ui,sans-serif;
  box-shadow:0 10px 28px rgba(0,0,0,.45);pointer-events:none}
#uxBuild .uxb-spin{flex:none;inline-size:18px;block-size:18px;border-radius:50%;border:3px solid var(--rule);
  border-block-start-color:var(--mark);animation:uxbspin .9s linear infinite}
@keyframes uxbspin{to{transform:rotate(1turn)}}
@media (prefers-reduced-motion:reduce){#uxBuild .uxb-spin{animation:none}}
/* END UX */
/* PHONES: ONE SCROLLING ROW, NOT FIVE WRAPPED ONES (wave 10, AUDIT finding).
   At 390 px the bar wrapped its twenty controls into a 390 x 291 block -
   with the nav, 39% of the screen was chrome over the scene. Below 640 px
   it is one row that scrolls sideways (every control still in it, in the
   same order, still focusable), and the brand line - which the site nav
   above already carries - steps out. --hudtop follows by measurement. */
@media (max-width:640px){
  #bar{flex-wrap:nowrap;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:thin;gap:6px;padding:6px 10px}
  #bar > *{flex:0 0 auto}
  #bar .brand{display:none}
  #lang{margin-inline-start:0}
}
#mm{top:calc(62px + var(--navh))}
/* The panel opens BELOW the HUD bar. It used to start at top:0, and while
   a panel is open the bar is lifted over its scrim (z 12, see #guideBtn),
   so the bar sat on the panel's heading and first lines: every panel
   opened with its title hidden. --hudtop is the bar's measured bottom edge
   (nav row + the bar's own wrapped rows), re-read whenever the bar resizes;
   the value here is only the first paint's. */
:root{--hudtop:96px}
#panel{top:var(--hudtop)}
/* The canvas theme (web/pagehero.py theme('canvas'), body.tc-theme-canvas):
   the panel wears its glass, line and elevation over the world; the task
   launch links are its primary buttons, the task chips its badges. The
   bar's own buttons keep their size - the theme's 44 px button would
   double the bar's rows over the scene. */
body.tc-theme-canvas #panel{background:var(--tc-panel);color:var(--tc-ink);border:0;
  border-inline-start:1px solid var(--tc-line);border-start-start-radius:var(--tc-r-lg);
  border-end-start-radius:var(--tc-r-lg);box-shadow:var(--tc-e-3)}
@supports (backdrop-filter:blur(1px)){body.tc-theme-canvas #panel{
  background:color-mix(in srgb,var(--tc-panel) 90%,transparent);backdrop-filter:blur(12px) saturate(1.2)}}
body.tc-theme-canvas #panel .tc-badge{margin:6px 4px 4px 0}
body.tc-theme-canvas #panel a.tc-btn{min-block-size:40px;padding:8px 16px}
</style>
</head>
<body>
__NAV__<main id="main">
<p id="pkicker" class="vh" lang="en" dir="ltr">SmartCiti.X : Trade Craft Academy</p>
<h1 id="ptitle" class="vh">__H1_TEXT__</h1>
<!-- SLOW-NOTICE BEGIN: a polite status region; its text is set only while the seat runs slower than real time. It stands early in the page so that Tab reaches its close button within a few presses instead of after the whole toolbar -->
<div id="slowNote" role="status" aria-live="polite" aria-atomic="true"><span class="sn" id="slowBox" hidden><span id="slowTxt"></span><button id="slowX" type="button">×</button></span></div>
<!-- SLOW-NOTICE END -->
__EGG_HOOKS__
<script>
// the nav's folded row, measured (see --navh in the stylesheet)
(function () {
  const home = document.querySelector('nav.sitenav .sitenav-home');
  if (!home) throw new Error('the site nav has no home link to measure its row by');
  // the row is the taller of the home link and the menu button (the button
  // is display:none, height 0, on a wide screen)
  const menu = document.querySelector('nav.sitenav .sitenav-menu > summary');
  const fit = () => document.documentElement.style.setProperty('--navh',
    Math.ceil(Math.max(home.getBoundingClientRect().height,
      menu ? menu.getBoundingClientRect().height : 0) + 8) + 'px');
  fit(); addEventListener('resize', fit);
}());
</script>
<div id="bar">
  <span class="brand">SmartCiti<span class="x">.X</span> : Trade Craft Academy</span>
  <a href="trade_craft_interactive.html" id="back">← __L_nav.campus__</a>
  <select id="hall" aria-label="hall"></select>
  <button id="regionBtn" class="barbtn">⌂ __L_view.region__</button>
  <button id="campusBtn" class="barbtn">↑ __L_view.campus__</button>
  <button id="walkBtn" class="barbtn">⤞ __L_ui.walk__</button>
  <button id="simBtn" class="barbtn">▶ __L_sim.start__</button>
  <button id="avaBtn" class="barbtn">👤 __L_avatar.title__</button>
  <button id="camBtn" class="barbtn" style="display:none">▦ __L_sim.view__</button>
  <button id="sndBtn" class="barbtn" style="display:none">♪ __L_sim.sound__</button>
  <button id="opBtn" class="barbtn" style="display:none">👷 __L_sim.operator__</button>
  <button id="dnBtn" class="barbtn" aria-label="day / night">🌙</button>
  <button id="recBtn" class="barbtn" aria-label="records">⏱</button>
  <button id="orbisBtn" class="barbtn" aria-label="Orbis synthetic-training prompt">🎬</button>
  <button id="schoolsBtn" class="barbtn" aria-label="schools flipped-classroom program">🎓</button>
  <button id="respondBtn" class="barbtn" aria-label="first-responder and disaster-relief training scaffold">🚒</button>
  <button id="restorationBtn" class="barbtn" aria-label="Bay Restoration sites and training tracks">🌊</button>
  <select id="hour" aria-label="hour of the day"></select>
  <button id="guideBtn" class="barbtn" aria-label="open the guide: what this place is and how to move in it">❓ Guide</button>
  <button id="questBtn" class="barbtn" aria-label="__QUESTLOG_LABEL__">🧭</button>
  <button id="tasksBtn" class="barbtn" aria-label="__TASKS_LABEL__">📋</button>

  <button id="vrBtn" class="barbtn" style="display:none">🥽 VR</button>
  <button id="arBtn" class="barbtn" style="display:none">📱 AR</button>
  <button id="satBtn" class="barbtn" style="display:none">🛰️</button>
  <button id="glbBtn" class="barbtn" style="display:none">⬇ .glb</button>
  <button id="glbInBtn" class="barbtn" style="display:none">＋ .glb</button>
  <input id="glbFile" type="file" accept=".glb,.gltf" style="display:none">
  <select id="lang"></select>
</div>
<script>
// the canvas theme's scope (THEME_CONTRACT v1), set before the scene paints;
// the class rides on <body> by script because the nav must stay the first
// thing after a bare <body> tag
document.body.classList.add('tc-theme-canvas');
// the reader's Style (the nav's radios; stored choice re-checked)
__STYLE_JS__
// the bar's bottom edge, measured (see --hudtop in the stylesheet)
(function () {
  const bar = document.getElementById('bar');
  if (!bar) throw new Error('the HUD bar is missing, so the panel has no edge to open below');
  const fit = () => document.documentElement.style.setProperty('--hudtop',
    Math.ceil(bar.getBoundingClientRect().bottom) + 'px');
  fit(); addEventListener('resize', fit);
  new ResizeObserver(fit).observe(bar);
}());
</script>
<div id="wheelWrap" style="display:none">
  <div id="wheelTabs"></div>
  <svg id="wheel" viewBox="0 0 200 200" role="listbox" aria-label="options"></svg>
</div>
<div id="joy" style="display:none"><div id="knob"></div></div>
<button id="emoBtn" class="fab" style="display:none">😀</button>
<button id="advBtn" class="fab wide" style="display:none">💬</button>
<button id="actBtn" class="fab wide" style="display:none">⏎</button>
<div id="hud"><h2 id="hname"></h2><p class="focus" id="hfocus"></p><p class="hint" id="hint"></p>
  <div class="lessons" id="hlessons" style="display:none"></div>
  <p class="hint" id="opCtl" style="display:none">🤖 scripted reference operator
    <select id="opLvl" aria-label="operator level" style="padding:2px 6px;font-size:11.5px"></select>
    <button id="opRefBtn" class="barbtn" style="padding:2px 8px;font-size:11.5px">▶ watch it drive</button></p></div>
<canvas id="mm" width="150" height="150" style="display:none"></canvas>
<div id="dash"></div>
<div id="honesty"></div>
<div id="nogl"></div>
<div id="cross">+</div>
<div id="ov"></div>
<!-- BEGIN UX (AUDIT row 6): the scene takes seconds to build after load; say so until window.__tc3d exists.
     There is no build-phase hook to report (window.__tc3dPhase is the sky's hour), so the status is indeterminate. -->
<div id="uxBuild" role="status" aria-live="polite"><span class="uxb-spin" aria-hidden="true"></span><span>__UXL_ux.campus.building__</span></div>
<script>
(function () {
  let o = document.getElementById('uxBuild');
  const t0 = performance.now();
  const done = () => { if (o) { o.remove(); o = null; } };
  const wait = () => { if (!o) return; if (window.__tc3d || performance.now() - t0 > 60000) { done(); return; } setTimeout(wait, 250); };
  addEventListener('error', done);
  wait();
  // AUDIT row 7: mark the folded nav row when it is clipped, so the "More" chip shows only then
  const nav = document.querySelector('nav.sitenav');
  if (!nav) throw new Error('the site nav is missing, so there is no row to mark as clipped');
  const clip = () => {
    if (nav.matches(':hover,:focus-within')) return;
    if (nav.scrollWidth > nav.clientWidth + 1) nav.setAttribute('data-more', '__UXL_ux.nav.more__');
    else nav.removeAttribute('data-more');
  };
  clip(); addEventListener('resize', clip);
}());
</script>
<!-- END UX -->
<details id="tqDock" class="tqk-dock" hidden><summary id="tqDockSum"></summary><div class="tqk-dock-body"></div></details>
<aside id="panel"><button id="pclose">__L_ui.close__</button><div id="pbody"></div></aside>
</main>
<script id="data" type="application/json">__DATA__</script>
<script type="importmap">
{"imports":{
  "three":"./vendor/three.module.min.js",
  "three/addons/":"./vendor/addons/"
}}
</script>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { PointerLockControls } from 'three/addons/controls/PointerLockControls.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/* BOOT PHASES (wave 13, AUDIT row 6: the slowest page to ready). Milliseconds since navigation start at
   each step of the build, read by a harness through window.__tc3dBoot(), so time-to-ready is a measured
   row split by phase rather than one number nobody can act on. Presentation-free: nothing reads it. */
const BOOT = { module: Math.round(performance.now()), frames: [] };
const bootMark = (k) => { if (!(k in BOOT)) BOOT[k] = Math.round(performance.now()); };
window.__tc3dBoot = () => ({ ...BOOT });
const D = JSON.parse(document.getElementById('data').textContent);
bootMark('data');
// inflate the deduped payload: rooms from the per-depth layout and the
// per-strand defs, finishes from the 12 distinct maps - one truth per
// fact on the wire, the full shape everywhere downstream
for (const h of D.halls) {
  h.rooms = D.layouts[h.lay].map((r) => ({
    ...r, label: D.roomDefs[r.strand].label,
    purpose: D.roomDefs[r.strand].purpose,
    fixtures: h.fixtures?.[r.strand] ?? [] }));
}
D.finishes = Object.fromEntries(Object.entries(D.finIdx)
  .map(([sl, i2]) => [sl, D.finMaps[i2]]));
D.walls = Object.fromEntries(Object.entries(D.wallIdx)
  .map(([sl, i2]) => [sl, D.wallMaps[i2]]));
D.avatars.characters = D.avatars.characters.map((c) => ({
  ...c, cfg: { ...D.avatars.defaults, ...c.d } }));
D.avatars.tradeapes.apes = D.avatars.tradeapes.apes.map((a) => ({
  ...a, name: 'TradeApe ' + a.code,
  cfg: { ...D.avatars.defaults, ...a.d, crew: a.hall } }));
const params = new URLSearchParams(location.search);
/* CUSTOM-SPACE-WALK BEGIN: ?space=<id> names one declared training space (spaces/registry); the hall is the one the link
   names when that hall serves the space, else the space's first serving hall. An unknown id opens nothing. */
const spaceDeep = Object.hasOwn(D.spaces3d.spaces, params.get('space')) ? params.get('space') : null;
if (spaceDeep && !D.spaces3d.spaces[spaceDeep].halls.includes(params.get('hall')))
  params.set('hall', D.spaces3d.spaces[spaceDeep].halls[0]);
let spaceActive = spaceDeep ? { id: spaceDeep, hall: params.get('hall') } : null;
/* CUSTOM-SPACE-WALK END */
let loc = D.i18n[params.get('lang')] ? params.get('lang') : 'en';
let slug = D.halls.some(h => h.slug === params.get('hall')) ? params.get('hall') : 'bricklayers';
/* ?sim=<slug> - a deep link straight into one training seat, so the front
   door can link to a machine rather than to the door of the world.
   Validated against the registry exactly the way `hall` is validated
   against D.halls, and for the same reason: a URL is typed by hand and a
   typo must not be guessed at. An unknown seat name opens NO seat - the
   world stands up as it otherwise would - rather than throwing, and rather
   than quietly seating the learner in a different machine than the one the
   link named. There is no default seat here on purpose: a default is a
   policy decision, and the policy for an unreadable link is to open
   nothing. */
const simDeep = Object.keys(D.sims.sims).includes(params.get('sim'))
  ? params.get('sim') : null;
// ?scenario=<id> names one of that seat's OWN scenarios outright - the task
// registry links the scenarios whose campus has no hall teaching the seat
// this way. Any other value is ignored and the campus picks, as before.
const scenarioDeep = simDeep && D.sims.sims[simDeep].scenarios
  && D.sims.sims[simDeep].scenarios.some((s) => s.id === params.get('scenario'))
  ? params.get('scenario') : null;
let view = 'region';
const t = (k) => D.i18n[loc].strings[k] ?? D.i18n.en.strings[k] ?? k;
const U = 3;                       // metres per grid unit
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ------------------------------------------------------------- scene ---- */
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true });
} catch (e) {
  document.getElementById('nogl').style.display = 'grid';
  document.getElementById('nogl').textContent =
    'WebGL is unavailable in this browser; the 3D environment needs it. ' +
    'The interactive map carries the same content in 2D.';
  throw e;
}
/* What this machine can actually filter. Every surface texture in the
   world reads this instead of the 4 that used to be typed at each one - a
   desktop GPU offers 16, and a floor seen at a grazing angle is exactly
   where the difference between 4 and 16 is the difference between a
   surface and a smear. */
const maxAniso = renderer.capabilities.getMaxAnisotropy();
/* ...but filtering is not free, and a machine that cannot afford the
   texture size cannot afford the filtering either. So it rides the same
   ladder: the low rung keeps the 4 this page has always used, and only a
   machine holding frames at the high rung pays for what its GPU offers.
   Both surface caches are keyed on the size, which differs per rung, so a
   texture built for one rung is never handed back for the other. */
const anisoNow = () => qLevel === 'low' ? Math.min(4, maxAniso) : maxAniso;
/* Does this device drive itself by touch? Declared HERE, not where it reads
   most naturally, because the emitted page puts this renderer block at line
   269 and the walking code that also wants it some seven thousand lines
   later. Sharing a `const` across that gap only works in one direction, and
   this is the direction. */
const isTouch = 'ontouchstart' in window;

/* Mobile budget: cap the pixel ratio, and size the shadow map to the device
   rather than taking it away.

   Shadows used to be switched off outright by `!('ontouchstart' in window)`,
   which was answering the wrong question. That flag is true on every
   touchscreen laptop and every Windows 2-in-1 - hardware that renders this
   scene comfortably - and equally true on a budget phone that cannot. It
   says "this device has a touchscreen"; it was being read as "this device
   cannot afford a shadow map". So every touch device lost the only cue that
   puts an object on the ground, including the ones with the GPU to spare,
   and a walker on a phone floated over the apron with nothing under them.

   The page already has something that measures the right thing: the quality
   ladder watches real frame time and demotes when frames slip, and its
   bottom rung already clears key.castShadow. So shadows are on everywhere
   now, at a map sized to what the device plausibly has, and a device that
   genuinely cannot hold them loses them within about a second of measured
   frames instead of never having had them. A device that can, keeps them. */
renderer.setPixelRatio(Math.min(devicePixelRatio, isTouch ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// Quarter the texels on touch. Paired with the sun box that now rides with
// the view at a 70 m radius on foot, 1024 is 13.7 cm per shadow texel -
// coarser than the desktop's 6.8, and still a shadow where there was none.
const SHADOW_PX = isTouch ? 1024 : 2048;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.xr.enabled = true;
// the world is the page's main region: the skip link lands on it
const mainEl = document.getElementById('main');
if (!mainEl) throw new Error('the page has no main region (#main) for the renderer');
mainEl.appendChild(renderer.domElement);

/* WebXR - experimental: the buttons appear only where the platform
   actually offers the session kind, and a refused session degrades to a
   HUD line, never an error. The same scene, the same registries; XR is
   a viewpoint, not a second world. */
/* Adaptive quality: when the frame rate stays under budget the page
   steps itself down ONCE - pixel ratio to 1, the sun stops casting
   shadows, the fog banks rest - and says so in the HUD. Manual override
   via the __tc3dDo hook; reduced-motion users are already served. */
let qLevel = 'high', qAuto = true, qAcc = 0, qFrames = 0;
// declared up here because setQuality() below reads it and the ladder can
// fire before the first hall is ever built
let roomLights = [];

/* Candela, not "brightness".
   three.js r155 flipped `useLegacyLights` to false and r160 removed the
   legacy path, so a PointLight's intensity is now CANDELA and its
   contribution falls off as I / r^decay. Every luminaire in this bundle was
   first written with legacy-scale numbers (0.5 - 2.6), which at a 2.7 m
   ceiling or an 8.7 m mast head is indistinguishable from no light at all:
   measured on a hall interior, cranking them 60x lifted the frame from near-black to readable. The exact pair was written down twice and the two records disagree - 46 to 96 in this file, 46 to 89 in the suite beside it - and the frame that would settle which is right is gone. So neither number is quoted as measured any more: what survives the disagreement is the direction and the order of magnitude, and a check now holds the two files to the same sentence so they cannot drift apart again unnoticed. They WERE real lights and they DID vary
   with the registry's lux - they just were not lighting anything, which is
   the same near-miss as an emissive box that only looks like a lamp.

   `lampCd` converts a relative brightness into the candela that delivers it
   at the height the fitting is actually mounted at. One conversion, so a
   lamp cannot be bright in one room and invisible in the next. */
const LAMP_K = 11;
const lampCd = (rel, height_m, decay) => rel * Math.pow(height_m, decay) * LAMP_K;
function setQuality(l) {
  qLevel = l;
  renderer.setPixelRatio(l === 'low' ? 1
    : Math.min(devicePixelRatio, isTouch ? 1.5 : 2));
  key.castShadow = l !== 'low';
  // the ladder douses them all, and coming back up restores only the
  // number THIS weather asked for rather than every bank ever built
  for (let i = 0; i < fogBanks.length; i++)
    fogBanks[i].m.visible = l !== 'low' && i < bankWant;
  // the per-room lights are on the same budget the shadows and the fog
  // banks are on: a device that cannot afford the ladder's top rung does
  // not pay eleven point lights for it either. Coming back UP hands the
  // choice to roomLitStep rather than lighting all eleven and leaving them.
  for (const rl of roomLights) rl.visible = l !== 'low';
  _rlDirty = true;
  /* And the sky's own lighting. Textures already on the GPU are not
     rebuilt when the rung changes, but image-based lighting is not a
     texture on a material - it is a per-fragment cost on EVERY material,
     so a demotion has to take it away now rather than at the next view.
     Coming back up rebuilds it from the sky already standing. */
  if (l === 'low') { skyEnvRT?.dispose(); skyEnvRT = null; scene.environment = null; }
  else if (!skyEnvRT && scene.background) {
    pmrem ??= new THREE.PMREMGenerator(renderer);
    skyEnvRT = pmrem.fromEquirectangular(scene.background);
    scene.environment = skyEnvRT.texture;
  }
}
/* Eleven point lights, and a walker stands in one room.
   A forward renderer costs every fragment for every light in range, and a
   hall carries one per room. Measured on this page with the camera inside
   the ironworkers hall, holding everything else constant:

     11 room lights lit   1.24 fps      (software raster, so read the ratio)
      4 lit               1.64 fps      +32%
      0 lit               2.06 fps      +66%

   So the hall lights the few rooms nearest the eye and douses the rest.
   The doused ones do not go black - the hall's hemisphere and the sun still
   reach them - they simply stop costing a per-fragment light each. Only the
   hall's OWN room lights are culled: a yard's masts and its hemisphere are
   its whole lighting rig and are left alone.

   It re-evaluates on movement, not every frame: sorting eleven lights on a
   camera that has not moved is work for nothing. */
const ROOM_LIT_MAX = 4;
const _rlEye = new THREE.Vector3(), _rlPos = new THREE.Vector3();
let _rlLastEye = new THREE.Vector3(1e9, 0, 0), _rlDirty = true;
function roomLitStep() {
  if (qLevel === 'low') return;          // the ladder already doused them all
  camera.getWorldPosition(_rlEye);
  if (!_rlDirty && _rlEye.distanceToSquared(_rlLastEye) < 2.25) return;  // 1.5 m
  _rlDirty = false;
  _rlLastEye.copy(_rlEye);
  const room = [];
  for (const l of roomLights) {
    if (!l.userData?.roomLight) continue;
    l.getWorldPosition(_rlPos);
    room.push([_rlPos.distanceToSquared(_rlEye), l]);
  }
  if (room.length <= ROOM_LIT_MAX) return;
  room.sort((a, b) => a[0] - b[0]);
  for (let i = 0; i < room.length; i++) room[i][1].visible = i < ROOM_LIT_MAX;
}

let qRose = false;
function qStep(dt) {
  // harness runs (webdriver) keep deterministic visuals; they force via the hook
  if (!qAuto || reduced || navigator.webdriver) return;
  if (renderer.xr.isPresenting) return;       // a headset has its own ladder: xrQStep
  qLadder(dt);
}

// The ladder itself, separated from the guard above so it can be PROVEN.
// Shadows are now on for every device rather than switched off by a
// touchscreen flag, and the whole justification for that is this function:
// a device that genuinely cannot hold them loses them here, on measured
// frames. A justification that rests on code nobody has watched work is not
// a justification, and the guard above means no browser run can watch it -
// so __tc3dQualityProbe feeds it synthetic frame times instead.
function qLadder(dt) {
  qAcc += dt; qFrames++;
  if (qLevel === 'low') {
    // one step back up, once: a 10 s window comfortably over budget (a
    // stalled tab that recovered, a heavy view left behind) restores the
    // full ladder; a second drop after that stays down, so it cannot flap
    if (qRose) return;
    if (qAcc >= 10) {
      if (qFrames / qAcc >= 45) { qRose = true; setQuality('high'); }
      qAcc = 0; qFrames = 0;
    }
    return;
  }
  if (qAcc >= 5) {
    if (qFrames / qAcc < 22) {
      setQuality('low');
      document.getElementById('hint').textContent =
        '⚡ performance mode: resolution and shadows stepped down';
    }
    qAcc = 0; qFrames = 0;
  }
}

// Feed the ladder a steady frame rate for a stretch of seconds and report
// where it ended up. This is the check on the claim that a weak device
// loses shadows rather than never having had them.
window.__tc3dQualityProbe = (fps, seconds) => {
  const was = { q: qLevel, acc: qAcc, frames: qFrames, rose: qRose };
  qAcc = 0; qFrames = 0; qRose = false;
  setQuality('high');
  const dt = 1 / fps;
  for (let t = 0; t < seconds * fps; t++) qLadder(dt);
  const out = { fps, seconds, ended: qLevel, shadows: key.castShadow,
                px: renderer.getPixelRatio() };
  // put the page back exactly as it was found: a probe that leaves the
  // scene on a different rung has measured one thing and broken another
  qAcc = was.acc; qFrames = was.frames; qRose = was.rose;
  setQuality(was.q);
  return out;
};

// the WebXR layer itself - probe, session, rig, controllers, wrist panel -
// lives in the XR block (XR_JS) just above the frame loop, once the scene
// it moves through exists

const scene = new THREE.Scene();

/* ---------------------------------------------------------- the sky ----
   An equirectangular dome drawn into one canvas: the campus's own four
   gradient bands, a sun or a moon with its glow, a band of value-noise
   cloud thickened or thinned by the weather record, and after dark a star
   field placed by a FIXED seed - so it is a night sky, the same one every
   time, rather than a photograph of the night sky. No image is loaded to
   make any of it; see D.world.honesty.sky. */
const SKY = D.world.sky;
// the most any weather asks for, so the banks are built once and the rest
// is visibility rather than a rebuild on every weather change
const BANK_MUL_MAX = Math.max(1, ...Object.values(D.world.weather)
  .map((w) => w.bank_mul ?? 1));
const BANK_FLOOR_MAX = Math.max(0, ...Object.values(D.world.weather)
  .map((w) => w.bank_floor ?? 0));
let bankWant = 0;                   // how many this weather asks to see
// a small deterministic generator: the same world every visit
function seeded(seed) {
  let x = seed >>> 0;
  return () => ((x = (x * 1664525 + 1013904223) >>> 0) / 4294967296);
}
// two-dimensional value noise, tiled, summed over octaves
function valueNoise(rnd, size) {
  const g = new Float32Array(size * size);
  for (let i = 0; i < g.length; i++) g[i] = rnd();
  return (x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y);
    const fx = x - xi, fy = y - yi;
    const at = (a, b) => g[((b % size) + size) % size * size
      + ((a % size) + size) % size];
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const t = at(xi, yi) + (at(xi + 1, yi) - at(xi, yi)) * sx;
    const u = at(xi, yi + 1) + (at(xi + 1, yi + 1) - at(xi, yi + 1)) * sx;
    return t + (u - t) * sy;
  };
}

function skyCanvas(stops, opts) {
  const W = 1024, H = 512;
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, stops[0]); gr.addColorStop(.55, stops[1]);
  gr.addColorStop(.8, stops[2]); gr.addColorStop(1, stops[3]);
  g.fillStyle = gr; g.fillRect(0, 0, W, H);

  // the stars go under everything else, and never move between visits
  // Whether the stars are up is the HOUR's business; how much of them you
  // see through is the weather's. `starAlpha` scales every star's alpha
  // rather than culling some of them, because an overcast night does not
  // show you a smaller sky - it shows you a dimmer one.
  if (opts.stars) {
    const rnd = seeded(0x5EEDDA7A);
    const vis = opts.starAlpha ?? 1;
    for (let i = 0; i < SKY.stars.count; i++) {
      const x = rnd() * W, y = rnd() * H * .62, a = .25 + rnd() * .7;
      const r = rnd() < .08 ? 2.1 : rnd() < .32 ? 1.4 : .9;
      const alpha = a * (1 - y / (H * .95)) * vis;
      if (alpha < .01) continue;      // drawn at zero it is a wasted arc
      g.fillStyle = `rgba(232,240,255,${alpha.toFixed(3)})`;
      g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
    }
  }

  // Sun or moon, drawn where the key light ACTUALLY comes from: azimuth
  // and elevation are read off the light itself, so the disc in the sky
  // and the shadows on the ground agree instead of merely coexisting.
  const disc = opts.moon ? SKY.disc.moon : SKY.disc.sun;
  const kp = key.position;
  const klen = Math.hypot(kp.x, kp.y, kp.z) || 1;
  const dx = W * ((Math.atan2(kp.z, kp.x) / (Math.PI * 2)) + .5);
  const dy = H * (1 - (Math.asin(Math.min(1, kp.y / klen)) / Math.PI + .5));
  const glow = g.createRadialGradient(dx, dy, 0, dx, dy, disc.glow_px);
  glow.addColorStop(0, disc.color + 'cc');
  glow.addColorStop(.35, disc.color + '44');
  glow.addColorStop(1, disc.color + '00');
  g.fillStyle = glow;
  g.fillRect(dx - disc.glow_px, dy - disc.glow_px,
    disc.glow_px * 2, disc.glow_px * 2);
  g.fillStyle = disc.color;
  g.beginPath(); g.arc(dx, dy, disc.radius_px, 0, 7); g.fill();
  // the canvas wraps around the horizon, so a disc near the seam is drawn
  // on both sides of it rather than being sliced in half
  if (dx < disc.glow_px || dx > W - disc.glow_px) {
    const wrap = dx < disc.glow_px ? dx + W : dx - W;
    const g2 = g.createRadialGradient(wrap, dy, 0, wrap, dy, disc.glow_px);
    g2.addColorStop(0, disc.color + 'cc');
    g2.addColorStop(.35, disc.color + '44');
    g2.addColorStop(1, disc.color + '00');
    g.fillStyle = g2;
    g.fillRect(wrap - disc.glow_px, dy - disc.glow_px,
      disc.glow_px * 2, disc.glow_px * 2);
    g.fillStyle = disc.color;
    g.beginPath(); g.arc(wrap, dy, disc.radius_px, 0, 7); g.fill();
  }
  if (opts.moon) {                       // bite a crescent out of it
    g.globalCompositeOperation = 'destination-out';
    g.beginPath();
    g.arc(dx - disc.radius_px * .5, dy - disc.radius_px * .25,
      disc.radius_px * .92, 0, 7);
    g.fill();
    g.globalCompositeOperation = 'source-over';
  }

  // the cloud band: value noise over octaves, alpha driven by the weather
  const amount = opts.cloud ?? .2;
  if (amount > .02) {
    const rnd = seeded(0xC10D5);
    const n = valueNoise(rnd, 64);
    const y0 = H * SKY.clouds.band_from, y1 = H * SKY.clouds.band_to;
    const img = g.getImageData(0, y0, W, y1 - y0);
    const d = img.data;
    for (let y = 0; y < y1 - y0; y++) {
      const fade = Math.sin(Math.PI * (y / (y1 - y0)));
      for (let x = 0; x < W; x++) {
        let v = 0, amp = .5, f = SKY.clouds.base_frequency;
        for (let o = 0; o < SKY.clouds.octaves; o++) {
          v += n(x * f, (y + y0) * f) * amp; amp *= .5; f *= SKY.clouds.lacunarity;
        }
        const a = Math.max(0, (v - (1 - amount) * .58)) * fade * 3.2
          * Math.min(1, opts.dim ?? 1);
        if (a <= 0) continue;
        const i = (y * W + x) * 4;
        // the cloud's own luminance, day and night, from the record that
        // already describes the cloud rather than a second opinion here
        const lum = opts.moon ? SKY.clouds.night_lum : SKY.clouds.day_lum;
        d[i] += (lum - d[i]) * Math.min(1, a);
        d[i + 1] += (lum - d[i + 1]) * Math.min(1, a);
        d[i + 2] += (lum + 6 - d[i + 2]) * Math.min(1, a);
      }
    }
    g.putImageData(img, 0, y0);
  }
  // a bright band just above the horizon, so the dome does not end on an
  // edge the eye can find
  const hz = SKY.horizon_haze;
  const hg = g.createLinearGradient(0, H * (1 - hz.height * 2), 0, H);
  /* The band just above the horizon. It used to be two literals here, the
     same on all ten campuses, which is a large part of why the skies read
     alike: a salt-hazed Bay station and a clear Front Range yard end their
     domes identically. The tints are the registry's now, and a campus that
     names its own `haze` overrides the day one. */
  const hz2 = SKY.horizon_haze;
  const haze = opts.moon ? hz2.night_tint : (opts.haze ?? hz2.day_tint);
  hg.addColorStop(0, `rgba(${haze},0)`);
  // the weather's own multiplier on the horizon band, from sky/. Fog thickens
  // the band, a clear hour leaves it alone; `?? 1` here is not a policy
  // default but the identity, and it is named as such.
  hg.addColorStop(1, `rgba(${haze},${(hz.strength
    * (opts.moon ? SKY.horizon_haze.night_strength_mul : 1)
    * (opts.hazeMul ?? 1))
    .toFixed(2)})`);
  g.fillStyle = hg;
  g.fillRect(0, H * (1 - hz.height * 2), W, H * hz.height * 2);
  return c;
}

/* The sky lights the world, not just the background behind it.
   Until now `scene.environment` was never set, so every metal in this
   bundle - checkerplate, grating, the crane's jib, a hall's roof trusses,
   a machine's dash - had nothing to reflect and shaded as a flat grey.
   That is the single reason the metal read as painted cardboard.

   The sky is already an equirectangular texture, so a prefiltered
   environment is one PMREM pass off the one that was just built: no second
   sky, no file, nothing fetched. It is regenerated when the atmosphere or
   the weather changes, because a storm sky should not still be lighting a
   clear one, and the render target it produces is DISPOSED first - a
   PMREM target is a GPU allocation like any other and the leak check
   counts them.

   It rides the ladder: the low rung keeps the flat shading it has always
   had rather than paying for image-based lighting on a machine already
   struggling. */
/* Hold the render TARGET, not just its texture. fromEquirectangular()
   returns a WebGLRenderTarget; disposing the `.texture` off it leaves the
   target itself allocated, and the leak check caught exactly that - eight
   textures per view cycle, climbing and never returned. */
let skyEnvRT = null, pmrem = null;
/* TIME-TO-READY (wave 13, measured by __tc3dBoot): the module asked for the sky THREE times before the first
   frame - the placeholder below, setWeather()'s reAtmos() and the first view's applyAtmos() - and each one
   painted a sky canvas and ran a PMREM pass, two of them thrown away unseen. While the module builds, setSky()
   only records what was asked; the first view's LAST request is drawn once, right after that view stands and
   before window.__tc3d exists, with exactly the arguments it was called with. Nothing renders in between. */
let skyBoot = { ask: null, n: 0 };
function setSky(stops, opts = {}) {
  if (skyBoot) { skyBoot.ask = [stops, opts]; skyBoot.n++; return; }
  scene.background?.dispose?.();
  const t = new THREE.CanvasTexture(skyCanvas(stops, opts));
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  scene.background = t;
  skyEnvRT?.dispose(); skyEnvRT = null; scene.environment = null;
  if (qLevel === 'low') return;
  pmrem ??= new THREE.PMREMGenerator(renderer);
  skyEnvRT = pmrem.fromEquirectangular(t);
  scene.environment = skyEnvRT.texture;
}
scene.fog = new THREE.Fog(0x1a2229, 70, 170);

/* ------------------------------------------------- generated surfaces ----
   Every surface in this bundle is a RECIPE, never a file: a base colour, a
   grain, an octave count and a relief depth, all declared in the world
   registry. The colour map and its NORMAL map are both generated here, in
   this browser, at boot - which is why the render contains no third-party
   artwork, and why the whole surface set can be regenerated smaller when
   the quality ladder steps down. See D.world.honesty.textures. */
const GROUND_RECIPES = D.world.ground;
const groundCache = new Map();

function noiseTex(base, grain, n = 1400, size = 256) {
  const c = document.createElement('canvas'); c.width = c.height = size;
  const g = c.getContext('2d');
  g.fillStyle = base; g.fillRect(0, 0, size, size);
  for (let i = 0; i < n; i++) {
    g.fillStyle = `rgba(${grain},${.05 + Math.random() * .1})`;
    const r = Math.random() * 2.2;
    g.fillRect(Math.random() * size, Math.random() * size, r, r);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = anisoNow();
  return t;
}

// one recipe -> { map, normalMap }, generated once and shared
function groundTex(id, size = 256) {
  const hit = groundCache.get(id + ':' + size);
  if (hit) return hit;
  const r = GROUND_RECIPES[id];
  if (!r) return { map: null, normalMap: null };
  const rnd = seeded(0xA5 + id.length * 7919);
  const n = valueNoise(rnd, 32);
  const c = document.createElement('canvas'); c.width = c.height = size;
  const g = c.getContext('2d');
  g.fillStyle = r.base; g.fillRect(0, 0, size, size);
  // the height field the relief is read from, built as we shade
  const h = new Float32Array(size * size);
  const img = g.getImageData(0, 0, size, size), d = img.data;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let v = 0, amp = .5, f = 1 / 22;
    for (let o = 0; o < r.octaves; o++) {
      v += n(x * f, y * f) * amp; amp *= .5; f *= 2.07;
    }
    h[y * size + x] = v;
    const i = (y * size + x) * 4;
    const k = (v - .5) * 46;
    d[i] = Math.max(0, Math.min(255, d[i] + k));
    d[i + 1] = Math.max(0, Math.min(255, d[i + 1] + k));
    d[i + 2] = Math.max(0, Math.min(255, d[i + 2] + k));
  }
  g.putImageData(img, 0, 0);
  // the speckle sits on top of the noise, in the recipe's grain colour
  for (let i = 0; i < r.speckle; i++) {
    g.fillStyle = `rgba(${r.grain},${(.05 + rnd() * .12).toFixed(3)})`;
    const rr = rnd() * 2.4;
    g.fillRect(rnd() * size, rnd() * size, rr, rr);
  }
  const map = new THREE.CanvasTexture(c);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.anisotropy = anisoNow(); map.colorSpace = THREE.SRGBColorSpace;

  // the normal map, read straight off the height field by central difference
  let normalMap = null;
  if (r.relief > .01) {
    const nc = document.createElement('canvas'); nc.width = nc.height = size;
    const ng = nc.getContext('2d');
    const nimg = ng.createImageData(size, size), nd = nimg.data;
    const at = (x, y) => h[(((y % size) + size) % size) * size
      + (((x % size) + size) % size)];
    const k = r.relief * 5.5;
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * k;
      const dy = (at(x, y + 1) - at(x, y - 1)) * k;
      const len = Math.hypot(dx, dy, 1);
      const i = (y * size + x) * 4;
      nd[i] = (-dx / len * .5 + .5) * 255;
      nd[i + 1] = (-dy / len * .5 + .5) * 255;
      nd[i + 2] = (1 / len * .5 + .5) * 255;
      nd[i + 3] = 255;
    }
    ng.putImageData(nimg, 0, 0);
    normalMap = new THREE.CanvasTexture(nc);
    normalMap.wrapS = normalMap.wrapT = THREE.RepeatWrapping;
    normalMap.anisotropy = anisoNow();
  }
  const out = { map, normalMap, recipe: r };
  groundCache.set(id + ':' + size, out);
  return out;
}

// One recipe can be laid at several scales, and a texture carries its own
// repeat, so the pair is cached per (recipe, repeat) rather than per
// recipe. The canvas underneath is still generated once and shared.
const groundMapCache = new Map();
function groundMaps(id, repeat) {
  const key = id + '@' + repeat;
  const hit = groundMapCache.get(key);
  if (hit) return hit;
  const base = groundTex(id);
  const map = base.map.clone(); map.needsUpdate = true;
  map.repeat.set(repeat, repeat);
  let normalMap = null;
  if (base.normalMap) {
    normalMap = base.normalMap.clone(); normalMap.needsUpdate = true;
    normalMap.repeat.set(repeat, repeat);
  }
  const out = { map, normalMap };
  groundMapCache.set(key, out);
  return out;
}

// a standard material straight off a recipe, repeat and relief included
function groundMat(id, tint, repeat) {
  const r = GROUND_RECIPES[id];
  const t = groundMaps(id, repeat ?? r.repeat);
  return new THREE.MeshStandardMaterial({
    map: t.map, normalMap: t.normalMap,
    normalScale: t.normalMap ? new THREE.Vector2(r.relief, r.relief) : null,
    color: tint ?? 0xffffff,
    roughness: r.roughness, metalness: r.metalness });
}

const asphaltTex = groundMaps('asphalt', 34).map;
const concreteTex = groundMaps('concrete', 9).map;

// far clears both the campus fog-far (1280) and the region board's
// (1300) with margin, so nothing pops at the clip plane before fog hides it
const camera = new THREE.PerspectiveCamera(50, innerWidth/innerHeight, .1, 1600);
camera.position.set(30, 26, 42);
/* The XR rig: the camera's parent, and the thing that MOVES when a body
   moves - walking, a seat pose, a snap turn. On a desktop it sits at the
   identity except in walk mode, so orbit and pointer-lock math see the
   camera exactly as before; in a headset three.js writes the head pose
   into the camera relative to this group, so the rig is the only thing
   the page may ever move. eyePos() is where the eye actually is, in world
   space, and every reader that used to take camera.position for that
   reads it instead. */
const xrRig = new THREE.Group(); xrRig.name = 'xr-rig';
xrRig.add(camera);
const _eye = new THREE.Vector3();
function eyePos() { return camera.getWorldPosition(_eye); }
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * .49;
controls.minDistance = 8; controls.maxDistance = 120;
controls.autoRotate = !reduced;
controls.autoRotateSpeed = .45;
controls.addEventListener('start', () => { controls.autoRotate = false; });

scene.add(xrRig);
const hemi = new THREE.HemisphereLight(0xaec2cb, 0x241d16, 1.05);
scene.add(hemi);
const key = new THREE.DirectionalLight(0xffe0b0, 1.6);
key.position.set(35, 48, 20);
key.castShadow = true;
key.shadow.mapSize.set(SHADOW_PX, SHADOW_PX);
scene.add(key);
// The sun's target has to be IN the scene graph. three.js leaves a
// DirectionalLight's default target sitting at the origin outside it, which
// works only for as long as nobody moves it - its matrixWorld stays the
// identity because nothing updates it. Moving it, as trackSun() does every
// frame, requires it to be a child like anything else.
scene.add(key.target);

/* -------------------------------------------------------- sun frustum --- */
// A directional light's shadow map is an orthographic box, and geometry
// outside it is not softly unshadowed - it is unshadowed at a hard line
// where the box ends. This box used to be a fixed +/-60 in light space
// nailed to the world origin. Measured, it covered x in [-112.8, 104.4] and
// z in [-99.6, 94.7] while the campus's shadow casters span 307.8 m, so
// roughly a third of the campus stood in permanent flat light and the
// walker lost their own shadow past about x = 104.
//
// So the box follows the viewer instead. The sun KEEPS ITS DIRECTION - the
// light is repositioned along a fixed vector, never re-aimed - because a
// sun whose angle changed as you walked would move every shadow on the
// campus with you, which is worse than the hard line it replaces.
/* The sun's direction is now the HOUR's, not a constant.

   It used to be `new THREE.Vector3(35, 48, 20).normalize()` - 49.98 degrees
   of elevation and 29.74 of azimuth, one permanent hour shared by all ten
   campuses forever. (Which, measured against this campus's own latitude,
   turns out to be within two degrees of local noon rather than the
   mid-morning those numbers look like at a glance.)

   sky/ solves the sun's real elevation and azimuth for each of fourteen
   phases at the flagship campus's latitude, so setSun() places the light
   along that direction instead. The DISTANCE is unchanged and still has
   nothing to do with the hour: it is how far up-sun the shadow box sits.

   Azimuth in sky/ is degrees clockwise from true north, which is the
   convention a surveyor uses and not the one three.js does. North is -Z
   here, east is +X, so x = sin(az), z = -cos(az). */
let sunR = 0;                       // set by setSun / trackSun
const SUN_DIST = 96;
const SUN_OFF = new THREE.Vector3();
// The light's basis, used to snap the shadow box to whole texels. These are
// derived from SUN_OFF and must be REBUILT whenever it moves - they were
// cached once precisely because it never did, and leaving them stale would
// snap the box in a basis belonging to a different hour.
const SUN_FWD = new THREE.Vector3();
const SUN_RIGHT = new THREE.Vector3();
const SUN_UP = new THREE.Vector3();
const _sunAxis = new THREE.Vector3(0, 1, 0);

function setSun(elevDeg, azDeg) {
  const el = elevDeg * Math.PI / 180, az = azDeg * Math.PI / 180;
  const c = Math.cos(el);
  SUN_OFF.set(c * Math.sin(az), Math.sin(el), -c * Math.cos(az))
    .normalize().multiplyScalar(SUN_DIST);
  SUN_FWD.copy(SUN_OFF).normalize();
  SUN_RIGHT.crossVectors(_sunAxis, SUN_FWD).normalize();
  SUN_UP.crossVectors(SUN_FWD, SUN_RIGHT);
  // the box's centre was snapped in the OLD basis; force trackSun() to
  // resize and re-snap rather than carry a stale grid into the new hour
  sunR = 0;
}
// Half-extent of the box, in metres. It is not one number, because the two
// ways of looking at this world want opposite things: on foot you see a few
// dozen metres and want every shadow edge crisp, while the opening orbit
// sits 225 m up and wants the whole campus lit correctly at whatever
// sharpness that costs. So the radius follows how far down the view the
// ground actually is - tight when you are walking, wide when you are above
// it - and at 2048 texels that is 6.8 cm per texel on foot against the old
// fixed box's 10.6 cm, and 17.6 cm from overhead where nothing is close
// enough to show it.
const SUN_R_MIN = 70, SUN_R_MAX = 180;
// The radius is quantised before use. Left continuous it would change by
// centimetres every frame as the view tilts, which both rebuilds the
// projection matrix for nothing and, worse, moves the texel grid the snap
// below depends on - so the shadows would crawl exactly where the snapping
// exists to stop them.
const SUN_R_STEP = 10;
const _sunEye = new THREE.Vector3();
const _sunDir = new THREE.Vector3();
const _sunFocus = new THREE.Vector3();
// The box is sized once here rather than on the first frame, so nothing can
// render against an unconfigured frustum; trackSun() resizes it only when
// the view moves far enough for the radius to cross a step.
sunR = SUN_R_MIN;
Object.assign(key.shadow.camera,
              { left: -sunR, right: sunR, top: sunR, bottom: -sunR,
                near: 1, far: SUN_DIST + sunR * 2 });
key.shadow.camera.updateProjectionMatrix();

// Snap the box's centre to whole shadow-map texels. Without this the box
// slides by fractions of a texel as you walk and every shadow edge in the
// scene crawls and fizzes - the classic artefact of a moving shadow
// frustum, and far more distracting than the static box ever was. Rounding
// the centre in the light's own basis makes the sampling grid stand still
// relative to the world while the box travels.
function trackSun() {
  if (!key.castShadow) return;
  (walkActive ? xrRig : camera).getWorldPosition(_sunEye);
  camera.getWorldDirection(_sunDir);
  // Aim the box at the ground the viewer is looking at, not at the viewer.
  // Centring it on the eye wastes half the box behind you, and centring it
  // on the eye's HEIGHT is worse still: from the opening orbit 225 m up
  // that put the whole box in the air above the campus and every shadow in
  // the scene disappeared. So the focus is where the view meets y = 0.
  const down = -_sunDir.y;
  // Looking level or upward there is no ground hit to aim at - the ray
  // meets y = 0 at infinity, or never - so bias the box a little way down
  // the view instead of chasing the horizon.
  const reach = down > .15 ? Math.min(_sunEye.y / down, SUN_R_MAX * 2)
                           : SUN_R_MIN * .35;
  _sunFocus.copy(_sunEye).addScaledVector(_sunDir, reach);
  _sunFocus.y = 0;
  const want = Math.min(SUN_R_MAX, Math.max(SUN_R_MIN, 60 + reach * .45));
  const R = Math.round(want / SUN_R_STEP) * SUN_R_STEP;
  if (R !== sunR) {
    sunR = R;
    Object.assign(key.shadow.camera, { left: -R, right: R, top: R, bottom: -R,
                                       near: 1, far: SUN_DIST + R * 2 });
    key.shadow.camera.updateProjectionMatrix();
  }
  // Snap the box's centre to whole shadow-map texels, in the light's own
  // basis. Without this the box slides by fractions of a texel as you walk
  // and every shadow edge in the scene crawls and fizzes - the classic
  // artefact of a moving shadow frustum, and far more distracting than the
  // static box it replaces ever was.
  const texel = (R * 2) / key.shadow.mapSize.x;
  const u = Math.round(_sunFocus.dot(SUN_RIGHT) / texel) * texel;
  const v = Math.round(_sunFocus.dot(SUN_UP) / texel) * texel;
  const w = _sunFocus.dot(SUN_FWD);
  key.target.position.copy(SUN_RIGHT).multiplyScalar(u)
    .addScaledVector(SUN_UP, v).addScaledVector(SUN_FWD, w);
  key.position.copy(key.target.position).add(SUN_OFF);
  key.target.updateMatrixWorld(true);
}
const FILL_I = .25;                 // the cool bounce, declared once
const INDOOR_RIG = .35;             // how much of the outdoor rig a room sees
const fill = new THREE.DirectionalLight(0x41C4D4, FILL_I);
fill.position.set(-30, 20, -30);
scene.add(fill);

// the first sky, now that the light it draws the sun from exists
bootMark('lights');
setSky(['#0c141c', '#1a2a36', '#33404a', '#463a2a'], { cloud: .18 });
bootMark('sky');

/* ------------------------------------------------------- atmosphere ----- */
// Authored ambience per campus and six weather states, both read from the
// world registry rather than written here: the fog is San Francisco's and
// the haze is New Orleans's BY REPUTATION, not by any weather record, and
// a weather state is a set of multipliers applied to whichever campus
// atmosphere is loaded - so a campus keeps its own character in the rain
// instead of every campus looking alike under it.
const ATMOS = D.world.atmos;
const WX = D.world.weather;
const WX_CYCLE = Object.entries(WX).sort((a, b) => a[1].order - b[1].order)
  .map(([k]) => k);
const DEF_ATMOS = {
  sky: ['#0c141c', '#1a2a36', '#33404a', '#463a2a'],
  fog: { color: 0x1a2229, mul: 1 }, banks: 0,
  sun: { color: 0xffe0b0, i: 1.6 },
  hemi: { sky: 0xaec2cb, ground: 0x241d16, i: 1.05 },
  amb: { wind: .2 }, ground: 'concrete', verge: 'grass',
};
let atmosKey = null, fogMul = 1, fogBanks = [], wx = 'clear', night = false;
let genMs = 0;
/* Mix two hex colours per channel. The sky's gradient is composed from
   three sources in a declared order - the campus's own stops, the hour's,
   then the weather's tint - and each step is a per-stop mix, so this is the
   one operation all three share. sRGB, not linear: these are authored
   colours picked by eye against a screen, and mixing them in linear space
   would move them somewhere their author did not choose. */
const mixHex = (a, b, t) => '#' + [1, 3, 5].map((i) => {
  const av = parseInt(a.slice(i, i + 2), 16), bv = parseInt(b.slice(i, i + 2), 16);
  return Math.round(av + (bv - av) * t).toString(16).padStart(2, '0');
}).join('');

const darkHex = (hex, f) => '#' + [1, 3, 5].map((i) =>
  Math.round(Math.min(255, parseInt(hex.slice(i, i + 2), 16) * f))
    .toString(16).padStart(2, '0')).join('');

/* ------------------------------------------------------- the hour ------ */
/* Fourteen phases of a solar day, from sky/. The sun's elevation and
   azimuth at each are solved for this campus's own latitude; the colours
   that go with them are authored, and sky/ says so.

   applyPhase() sets the sun and the hemisphere for an hour and nothing
   else. applyAtmos() keeps doing everything it already did and calls this
   LAST, so a campus change, a weather change and an hour change all land
   the same way and there is one place that decides the light. */
const SKYDAY = D.sky;
const PHASES = SKYDAY.phases;
const PHASE_OF = Object.fromEntries(PHASES.map((p) => [p.id, p]));
// `?? ` here is not a fallback for a missing phase - a bad id throws below.
// It is the opening hour, and the choice is stated: noon, because the view
// the page opens on is an overhead orbit and the campus reads worst at a
// raking angle.
let phaseId = 'noon';
const phaseNow = () => PHASE_OF[phaseId];

function applyPhase() {
  const ph = PHASE_OF[phaseId];
  if (!ph) throw new Error('no such sky phase: ' + phaseId);
  const a = ATMOS[atmosKey ?? ''] ?? DEF_ATMOS;
  const w = WX[wx] ?? WX.clear;
  const ws = SKYDAY.weather_sky[wx];
  // A weather state may pin the hour rather than dress it - `night` is
  // modelled in world/ as a weather STATE, not a time, so selecting it has
  // to mean something about the clock. sky/ marks that explicitly rather
  // than the page inferring it.
  const eff = ws?.phase_override ? PHASE_OF[ws.phase_override] : ph;
  // the sun's direction is the hour's. Set BEFORE setSky(), because
  // skyCanvas reads the disc's position off key.position and the disc and
  // the shadows have to agree.
  setSun(eff.elevation_deg, eff.azimuth_deg);
  key.color.setHex(parseInt(eff.sun.color_hex.slice(1), 16));
  hemi.color.setHex(parseInt(eff.hemi.sky_hex.slice(1), 16));
  hemi.groundColor.setHex(parseInt(eff.hemi.ground_hex.slice(1), 16));
  // the page keeps owning both base numbers; the phase only scales them
  const indoors = view === 'hall' ? INDOOR_RIG : 1;
  key.intensity = a.sun.i * w.sun_mul * eff.sun.intensity_mul;
  hemi.intensity = a.hemi.i * w.hemi_mul * indoors * eff.hemi.intensity_mul;
  // stars belong to the sun, not to the weather. They used to be drawn only
  // when the `night` weather asked for them, so no other state could ever
  // show one and `night` always showed all 420 whatever the cloud. Now the
  // hour decides whether they are up and the weather decides how much of
  // them you can see through.
  starsUp = eff.elevation_deg < SKYDAY.layers.find((l) => l.id === 'star-field')
    .renders_when.value;
  starAlpha = ws ? ws.star_visibility : 1;
  // The hour and the weather treatment applyAtmos needs to compose the
  // dome, carried out rather than resolved twice. Both are local to this
  // function and both are wanted by the caller immediately after.
  phaseGrad = eff; wxSky = ws;
}

function setPhase(id) {
  if (!PHASE_OF[id]) throw new Error('no such sky phase: ' + id);
  phaseId = id;
  // The control follows the hour, whoever set it. Capturing frames for the
  // overview found this: __tc3dPhase('night') changed the sky and left the
  // top bar reading "Solar noon", and so would ?hour=, the guide, or an XR
  // gesture. A control that shows the wrong state is worse than no control,
  // because it is the thing a person checks to find out what the state is.
  const sel = document.getElementById('hour');
  if (sel && sel.value !== id) sel.value = id;
  applyAtmos(campusKey);          // one path: the hour is part of the light
  questPhase(id);
}
window.__tc3dPhase = (id) => {
  if (id !== undefined) setPhase(id);
  const ph = phaseNow();
  return { id: phaseId, name: ph.name, t01: ph.t01,
           elevation_deg: ph.elevation_deg, azimuth_deg: ph.azimuth_deg,
           starsUp, starsDrawn, starAlpha,
           sunDir: SUN_OFF.clone().normalize().toArray().map((v) => +v.toFixed(3)),
           keyHex: key.color.getHexString(), keyI: +key.intensity.toFixed(3) };
};
let starsUp = false, starAlpha = 1;
// what setSky was actually handed, so the hour's answer and the drawn sky
// can be compared instead of assumed equal
let starsDrawn = false;
// the phase applyPhase() last resolved, weather override included, and the
// weather's own sky treatment beside it
let phaseGrad = null, wxSky = null;

function applyAtmos(k) {
  const a = ATMOS[k] ?? DEF_ATMOS;
  const w = WX[wx] ?? WX.clear;
  atmosKey = ATMOS[k] ? k : null;
  night = wx === 'night';
  fogMul = a.fog.mul * w.fog_mul;
  /* The hour is set BEFORE the sky is drawn, and that ordering is load
     bearing. setSky() reads two things applyPhase() decides: whether the
     stars are up, and where the sun is - skyCanvas puts the disc wherever
     key.position says, which is what makes the disc and the shadows agree.

     Calling applyPhase() at the END of this function, which is where it
     first went, drew every hour with the PREVIOUS hour's stars. Measured:
     selecting `night` reported "the hour says stars true, the sky was drawn
     with false", and selecting noon after it drew a starfield at midday.
     __tc3dPhase() reports both numbers so the two can be compared rather
     than assumed equal. */
  applyPhase();
  const t0 = performance.now();
  // `stars: !!w.stars` used to be the whole rule, so only the `night`
  // WEATHER could ever show one and it always showed all of them whatever
  // the cloud. The hour decides whether they are up; the weather decides
  // how much of them you see through.
  /* The gradient, composed in the order sky/registry/sky.json declares and
     no other - see its `compose_order`:

       1. the campus's own four stops, unchanged. This is what keeps a Bay
          station and a Front Range yard from ending their domes identically,
          and it stays the base rather than becoming one more thing mixed in.
       2. the HOUR's stops, mixed over them by 1 - campus_mix. Noon's
          campus_mix is 1.0, so noon leaves the campus exactly as it was;
          night's is 0.35, so a night sky is mostly night and a little bit
          which-campus-you-are-on.
       3. the weather's tint, by its own tint_mix.
       4. the weather's existing sky_mul through darkHex, last and unchanged,
          so nothing here alters what the weather switch already did.

     Until this was wired the sky was step 1 and step 4 only: the hour moved
     the sun and the lights but painted the dome for daytime whatever the
     time. Measured on the campus, night came out at luma 34.8 against
     golden hour's 36.6 - a difference of 1.8 out of 255, which is why night
     looked like dusk. */
  const ph = phaseGrad, ws = wxSky;
  const gStops = a.sky.map((h, i) => {
    const lit = mixHex(h, ph.gradient.stops[i], 1 - ph.gradient.campus_mix);
    return darkHex(mixHex(lit, ws.gradient_tint_hex, ws.tint_mix), w.sky_mul);
  });
  // The bay reflects the sky that is actually up. gStops was composed
  // just above from this campus's own colours, this phase's gradient and
  // this weather's tint; its last stop IS the horizon. Re-solving that
  // colour for the water would be a second copy of it, and the two would
  // drift the first time either half changed.
  tintTerrain(parseInt(gStops[gStops.length - 1].slice(1), 16));
  setSky(gStops,
    { cloud: w.cloud, moon: !!w.moon, stars: (starsDrawn = starsUp), starAlpha,
      haze: a.haze,                       // this campus's own horizon band
      hazeMul: ws.horizon_haze_mul,
      dim: Math.min(1, w.sky_mul) });
  genMs += performance.now() - t0;
  scene.fog.color.setHex(a.fog.color).multiplyScalar(w.fog_tint);
  // The two colour branches that used to live here - one for `night`, one
  // for `w.sun_mul < .7` - are gone. They carried six hex literals that
  // existed in no registry, and they made the light a function of the
  // WEATHER when it is a function of the hour. The colour is the phase's
  // every time now, and the weather only scales the strength; applyPhase()
  // at the end of this function does both.
  wetGround();                        // the yard takes the weather
  // how much fog this weather puts in this campus's air
  bankWant = Math.max(Math.round((campusGroup?.userData.banksBase ?? 0)
    * (w.bank_mul ?? 1)), w.bank_floor ?? 0);
  for (let i = 0; i < fogBanks.length; i++)
    fogBanks[i].m.visible = qLevel !== 'low' && i < bankWant;
  // key.intensity and hemi.intensity are set by applyPhase() near the top of
  // this function, from the campus's and the weather's own base numbers
  // times the hour's multiplier. Nothing below may write either one.
  /* Indoors, the outdoor rig steps back.
     A hall is an open-topped box, so the hemisphere, the sun's fill and
     the sky were all reaching every room at full strength - four
     unoccluded outdoor sources competing with the one lamp the registry's
     lux figure actually drives. Cutting the environment map alone moved
     the bright-room-to-dim-room ratio from 1.249 to 1.250, i.e. nothing,
     because it was one source of four. The rig has to step back with it.

     This is not occlusion: nothing here knows what is above a given room.
     It is an honest admission that a room inside a building sees less of
     the outdoors than the yard does, applied where the atmosphere is
     already being written so there is one place that decides it. */
  const indoors = view === 'hall' ? INDOOR_RIG : 1;
  fill.intensity = FILL_I * indoors;
  mat.win.emissiveIntensity = w.window_glow;
  rain.visible = w.rain > 0 && !reduced;
  rainRate = w.rain;
  ambSync({ ...a.amb, wind: (a.amb.wind ?? .2) + w.wind,
            ...(w.thunder ? { thunder: true } : {}) });
  faunaWeather(w);
}

/* ----------------------------------------------------------- fauna -----
   The animals that belong in a working yard, declared per campus in the
   world registry and built here out of the same shared boxes as
   everything else. Ambience, not a survey: common names, schematic
   bodies, authored paths. Nothing is drawn from any photograph and no
   sighting, count or species record is claimed - see D.world.honesty.fauna.

   They cost almost nothing (three or four shared-geometry meshes each),
   they are the only moving thing on an idle campus, and they give the
   scene something the buildings cannot: a sense of scale that a learner
   reads without being told. */
const FAUNA = D.world.fauna;
let faunaGroup = null, faunaBodies = [], faunaGust = 0;

function faunaBody(f) {
  const g = new THREE.Group();
  const col = new THREE.Color(f.color), acc = new THREE.Color(f.accent);
  const mBody = new THREE.MeshStandardMaterial({ color: col, roughness: .85 });
  const mAcc = new THREE.MeshStandardMaterial({ color: acc, roughness: .8 });
  const sp = f.span_m;
  if (f.body === 'bird' || f.body === 'wader') {
    const torso = new THREE.Mesh(boxGeo(sp * .3, sp * .2, sp * .5), mBody);
    g.add(torso);
    const wingL = new THREE.Mesh(boxGeo(sp * .48, sp * .05, sp * .26), mBody);
    const wingR = wingL.clone();
    wingL.position.set(-sp * .36, 0, 0); wingR.position.set(sp * .36, 0, 0);
    g.add(wingL, wingR);
    const head = new THREE.Mesh(boxGeo(sp * .16, sp * .16, sp * .2), mAcc);
    head.position.set(0, sp * .12, sp * .32); g.add(head);
    if (f.body === 'wader') {              // long neck, long legs, standing
      const neck = new THREE.Mesh(boxGeo(sp * .07, sp * .5, sp * .07), mBody);
      neck.position.set(0, sp * .34, sp * .2); g.add(neck);
      head.position.set(0, sp * .6, sp * .24);
      for (const sx of [-1, 1]) {
        const leg = new THREE.Mesh(boxGeo(sp * .05, sp * .55, sp * .05), mAcc);
        leg.position.set(sx * sp * .07, -sp * .34, 0); g.add(leg);
      }
      wingL.visible = wingR.visible = false;
    }
    g.userData.wings = [wingL, wingR];
  } else {                                  // quadruped: the yard dog
    const torso = new THREE.Mesh(boxGeo(sp * .26, sp * .28, sp * .62), mBody);
    torso.position.y = sp * .42; g.add(torso);
    const head = new THREE.Mesh(boxGeo(sp * .2, sp * .2, sp * .24), mAcc);
    head.position.set(0, sp * .58, sp * .38); g.add(head);
    const tail = new THREE.Mesh(boxGeo(sp * .06, sp * .06, sp * .3), mAcc);
    tail.position.set(0, sp * .52, -sp * .42); tail.rotation.x = -.5;
    g.add(tail);
    const legs = [];
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const leg = new THREE.Mesh(boxGeo(sp * .07, sp * .42, sp * .07), mBody);
      leg.position.set(sx * sp * .1, sp * .21, sz * sp * .22);
      g.add(leg); legs.push(leg);
    }
    g.userData.legs = legs; g.userData.tail = tail;
  }
  return g;
}

function clearFauna() {
  if (!faunaGroup) return;
  faunaGroup.parent?.remove(faunaGroup);
  disposeOf(faunaGroup);
  faunaGroup = null; faunaBodies = [];
}

// birds fly at a groundspeed: angular rate is scaled by radius so a
// bigger campus doesn't make them cover more ground per second
const FAUNA_REF_R = 84;
function spawnFauna(campusKey, radius) {
  clearFauna();
  if (reduced) return;                      // stillness for those who ask
  faunaGroup = new THREE.Group();
  faunaGroup.name = 'tc-fauna';
  const rnd = seeded(0xFA0A + (campusKey || '').length * 131);
  const angK = FAUNA_REF_R / radius;
  for (const [fk, f] of Object.entries(FAUNA)) {
    if (!f.campuses.includes(campusKey)) continue;
    for (let i = 0; i < f.flock; i++) {
      const b = faunaBody(f);
      b.userData.kind = fk;
      b.userData.motion = f.motion;
      b.userData.speed = f.speed * (.8 + rnd() * .45) * angK;
      b.userData.phase = rnd() * Math.PI * 2;
      b.userData.rad = radius * (.3 + rnd() * .55);
      b.userData.h = f.height_m[0]
        + rnd() * (f.height_m[1] - f.height_m[0]);
      b.userData.flap = 4 + rnd() * 3;
      b.userData.span = f.span_m;
      faunaGroup.add(b); faunaBodies.push(b);
    }
  }
  scene.add(faunaGroup);
}

// weather reaches the animals too: they fly lower and faster in wind, and
// in a storm they are simply not out
function faunaWeather(w) {
  faunaGust = w.wind;
  if (faunaGroup) faunaGroup.visible = w.rain < .9;
}

function faunaStep(t, dt) {
  if (!faunaGroup || !faunaGroup.visible) return;
  for (const b of faunaBodies) {
    const u = b.userData;
    const sp = u.speed * (1 + faunaGust * .6);
    const a = u.phase + t * sp * .22;
    if (u.motion === 'circuit' || u.motion === 'glide') {
      const wob = u.motion === 'glide' ? 0 : Math.sin(t * sp + u.phase) * 2.2;
      b.position.set(Math.cos(a) * u.rad, u.h + wob - faunaGust * 3,
        Math.sin(a) * u.rad);
      b.rotation.y = -a + Math.PI / 2;
      b.rotation.z = Math.sin(t * sp * .7 + u.phase) * .18;
      const fl = u.motion === 'glide'
        ? Math.sin(t * 1.1 + u.phase) * .12          // pelicans mostly glide
        : Math.sin(t * u.flap + u.phase) * .85;
      if (u.wings) { u.wings[0].rotation.z = fl; u.wings[1].rotation.z = -fl; }
    } else if (u.motion === 'hop') {
      const hop = Math.max(0, Math.sin(t * 2.4 + u.phase)) * .35;
      b.position.set(Math.cos(a * .6) * u.rad, hop,
        Math.sin(a * .6) * u.rad);
      b.rotation.y = -a * .6 + Math.PI / 2;
      if (u.wings) { const f2 = hop * 1.6;
        u.wings[0].rotation.z = f2; u.wings[1].rotation.z = -f2; }
    } else if (u.motion === 'perch') {
      b.position.set(Math.cos(u.phase) * u.rad, 0, Math.sin(u.phase) * u.rad);
      b.rotation.y = u.phase * 2;
      b.position.y = Math.sin(t * .6 + u.phase) * .03;   // barely, breathing
    } else {                                  // patrol: the yard dog, trotting
      const seg = (t * sp * .1 + u.phase) % (Math.PI * 2);
      b.position.set(Math.cos(seg) * u.rad, 0, Math.sin(seg) * u.rad);
      b.rotation.y = -seg + Math.PI / 2;
      if (u.legs) u.legs.forEach((l, i) => {
        l.rotation.x = Math.sin(t * 7 * sp + i * 1.7) * .5;
      });
      if (u.tail) u.tail.rotation.y = Math.sin(t * 4) * .35;
    }
  }
}

// the rain: one Points cloud recycled over the camera target in storms
const rain = (() => {
  const N = 900, pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    pos[i * 3] = (Math.random() - .5) * 220;
    pos[i * 3 + 1] = Math.random() * 90;
    pos[i * 3 + 2] = (Math.random() - .5) * 220;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({
    color: 0xaac2d2, size: .8, transparent: true, opacity: .6 }));
  pts.visible = false; pts.frustumCulled = false;
  return pts;
})();
scene.add(rain);
let rainRate = 0;
function rainStep(dt) {
  if (!rain.visible) return;
  // rain is a rate, not a switch: a shower falls slower and thinner than
  // a storm, from the same one particle cloud
  rain.material.opacity = .22 + rainRate * .42;
  rain.material.size = .5 + rainRate * .45;
  const p = rain.geometry.attributes.position.array;
  const cx2 = controls.target.x, cz2 = controls.target.z;
  for (let i = 0; i < p.length; i += 3) {
    p[i + 1] -= (28 + rainRate * 34) * dt;
    if (p[i + 1] < 0) {
      p[i + 1] = 80 + Math.random() * 10;
      p[i] = cx2 + (Math.random() - .5) * 220;
      p[i + 2] = cz2 + (Math.random() - .5) * 220;
    }
  }
  rain.geometry.attributes.position.needsUpdate = true;
}
// re-apply the current view's atmosphere and fog band (the night toggle)
function reAtmos() {
  if (view === 'campus') {
    applyAtmos(campusKey);
    setCampusFog();
  } else if (view === 'hall') {
    applyAtmos(campusKey);
    scene.fog.near = 70 * fogMul; scene.fog.far = 170 * fogMul;
  } else if (view === 'sim') {
    applyAtmos(campusKey);
    scene.fog.near = 90 * fogMul; scene.fog.far = 260 * fogMul;
  } else applyAtmos(null);
}

/* Ambient sound beds - synthesized like everything else (no recordings):
   looped filtered noise for the wind, sparse gull chirps, a rare harbor
   horn, the NOLA insect shimmer and far thunder. All ride the master
   gain, so the one mute silences the world too. */
let ambNodes = [], ambTimers = [], ambCfg = null;
function ambStop() {
  for (const t of ambTimers) clearTimeout(t);
  for (const n of ambNodes) { try { n.stop?.(); } catch (e) {} n.disconnect?.(); }
  ambTimers = []; ambNodes = [];
}
function noiseBuf(secs = 2) {
  const n = Math.floor(ac.sampleRate * secs);
  const buf = ac.createBuffer(1, n, ac.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
  return buf;
}
function ambLoop(fn, lo, hi) {
  const tick = () => { fn(); ambTimers.push(setTimeout(tick,
    (lo + Math.random() * (hi - lo)) * 1000)); };
  ambTimers.push(setTimeout(tick, (lo + Math.random() * (hi - lo)) * 500));
}
function ambSync(cfg) {
  ambCfg = cfg ?? ambCfg;
  if (!ac || !ambCfg) return;
  ambStop();
  const a = ambCfg;
  if (a.wind) {
    const src = ac.createBufferSource(); src.buffer = noiseBuf(); src.loop = true;
    const f = ac.createBiquadFilter(); f.type = 'lowpass';
    f.frequency.value = 240 + 360 * a.wind;
    const g = ac.createGain(); g.gain.value = .012 + .04 * a.wind;
    src.connect(f); f.connect(g); g.connect(master); src.start();
    ambNodes.push(src, f, g);
  }
  if (a.insects) {
    const src = ac.createBufferSource(); src.buffer = noiseBuf(); src.loop = true;
    const f = ac.createBiquadFilter(); f.type = 'bandpass';
    f.frequency.value = 4800; f.Q.value = 9;
    const g = ac.createGain(); g.gain.value = .011;
    const lfo = ac.createOscillator(), lg = ac.createGain();
    lfo.frequency.value = .6; lg.gain.value = .006;
    lfo.connect(lg); lg.connect(g.gain); lfo.start();
    src.connect(f); f.connect(g); g.connect(master); src.start();
    ambNodes.push(src, f, g, lfo, lg);
  }
  if (a.gulls) ambLoop(() => {
    const n = 2 + Math.floor(Math.random() * 2);
    for (let i = 0; i < n; i++)
      setTimeout(() => blip(1500 - i * 160, 950, .22, 'triangle', .04), i * 260);
  }, 8, 18);
  if (a.harbor) ambLoop(() => blip(98, 94, 1.6, 'square', .035), 28, 55);
  if (a.thunder) ambLoop(() => {
    const nb = ac.createBufferSource(); nb.buffer = noiseBuf(3);
    const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 110;
    const g = ac.createGain(); g.gain.setValueAtTime(.12, ac.currentTime);
    g.gain.exponentialRampToValueAtTime(.001, ac.currentTime + 2.8);
    nb.connect(f); f.connect(g); g.connect(master); nb.start();
    ambNodes.push(nb, f, g);
  }, 35, 75);
}
// the world gets its voice on the first gesture the browser allows
renderer.domElement.addEventListener('pointerdown', () => {
  acEnsure(); ambSync(ambCfg);
}, { once: true });

// the drawn ground's outer edge - sized to clear the campus dressing at
// the scale below, so nothing floats past it
const GROUND_R = 520;
// ground: dark apron with a faint work grid
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(GROUND_R, 64),
  groundMat('asphalt', 0x8f9698, 68));
// a campus can stand on a different surface from its neighbour, and the
// atmosphere record is where that is said
function setGroundSurface(campusKey) {
  const a = ATMOS[campusKey] ?? DEF_ATMOS;
  ground.material.dispose();
  ground.material = groundMat(a.ground, 0x8f9698, 68);
  wetGround();
}
/* Wet ground.
   The world pack declares a `wet` figure per weather - 0 clear, .12
   overcast, .4 fog, .85 rain, 1 storm, .25 night - and until now NOTHING
   read it, so the rain state's own line about "every surface in the yard
   reading differently" was a promise the render did not keep. A wet
   surface is smoother and darker, which is all it is: water fills the
   texture and reflects instead of scattering. Now that the sky lights the
   world, dropping roughness actually buys a reflection rather than just a
   flatter grey.

   Only the material is touched, never the texture: groundMat builds a
   fresh material per call and caches only the maps, so the live meshes
   can be re-toned without rebuilding anything on the GPU. Fog wets a yard
   with no rain falling, which is why `wet` is its own figure and not a
   function of the rain rate. */
function wetGround() {
  const w = WX[wx] ?? WX.clear;
  const k = w.wet ?? 0;
  const m = ground.material;
  // the DRY values are remembered once, so repeated weather changes tone
  // from the surface's own colour rather than compounding on the last wet
  if (m.userData.dryRough === undefined) {
    m.userData.dryRough = m.roughness;
    m.userData.dryColor = m.color.getHex();
  }
  m.roughness = m.userData.dryRough * (1 - .45 * k);
  m.color.setHex(m.userData.dryColor).lerp(_wetTint, .38 * k);
  m.needsUpdate = true;
}
const _wetTint = new THREE.Color(0x2b3236);
ground.rotation.x = -Math.PI/2; ground.receiveShadow = true;
scene.add(ground);

/* ------------------------------------------------------- real terrain ---
   Every campus in this app has stood on a disc. The coordinates were true
   and the world around them was a circle of asphalt fading into fog, which
   is why Oakland and Denver looked like the same place with different
   signs. This draws what is actually out there: Natural Earth's own
   coastline, rivers and lakes within 6 km of each campus, and the
   land/water mask derived from those outlines.

   Three rules, each of them load-bearing.

   ONE: the mask is never consulted inside the apron. At 1:10,000,000 a
   shoreline drawn through a downtown lands on whichever side it lands on,
   and the terrain pack measures the consequence rather than assuming it
   away - the mask puts the Miami and Detroit campus anchors on WATER, and
   Miami's first disagreeing cell is 442 m out, inside GROUND_R. A render
   that cut the ground wherever the mask said water would drop two of the
   ten campuses into a bay. So land is drawn from GROUND_R outward and the
   apron is always solid.

   TWO: the water takes its colour from the sky that is actually up. Water
   is a mirror; a fixed blue would be wrong at every hour but one, and the
   sky gradient's horizon stop is already solved per phase and per weather.
   Tying the two means dusk turns the bay the colour of dusk without a
   second palette to keep in step.

   THREE: one draw call for the land, one for the water, one for the lines.
   The mask is up to 9,216 cells and a cell per mesh would cost more draw
   calls than the entire campus. Consecutive land cells in a row are run
   together into a single quad first, which is a few hundred quads rather
   than nine thousand, and those are merged into one geometry. */
/* The campus fog used to end at 1,280 m, which was the right answer when
   the world ended at a 520 m disc: the fog was there to hide the edge of
   the data. There is six kilometres of real ground now, so the fog that
   hid the edge is hiding the bay instead - at 1,280 m a learner standing
   on Treasure Island could see 1.3 km of a shoreline that runs for 20.
   The far plane is therefore derived from how much ground there IS, and
   the weather still closes it: fog weather multiplies by 0.34 and the
   view shuts back down to under two kilometres, which is what fog does. */
function setCampusFog() {
  const k = campusGroup && campusGroup.userData.key;
  const T = k && D.terrain.campuses[k];
  const far = T ? T.local.half_m * .95 : 1280;
  scene.fog.near = 420 * fogMul;
  scene.fog.far = far * fogMul;
}
const TERRAIN_LINE_Y = 0.9, TERRAIN_WATER_Y = -1.2, TERRAIN_LAND_Y = -0.6;
let terrainWaterMat = null, terrainLandMat = null;
// how much of the water's colour comes from the body rather than the
// surface. See tintTerrain.
const WATER_ABSORB = .72;
const _waterBody = new THREE.Color(0x1d4a55);
let skyHorizonHex = 0x8fa6b8;

/* Greedy horizontal run-length over the mask. Returns [x0, x1, z0, z1] in
   metres for each run of land cells, skipping any run that lies wholly
   inside the apron - see rule ONE.

   terrain/ writes the mask in metres EAST/NORTH of the anchor, row j
   spanning north = -half + j*step .. +step (row 0 is the SOUTH edge). North
   is -Z in this scene (see the sun note: z = -cos(az)), so the row's z band
   is the NEGATED north band. Reading north straight in as +z drew every
   coastline mirrored north-south - a bay to the south of a campus stood
   to its north, while the sun and the city anchors (both -n) stood right. */
function terrainRuns(mask, half, inner) {
  const n = mask.n, step = 2 * half / n, out = [];
  for (let j = 0; j < n; j++) {
    const bits = BigInt('0x' + mask.rows[j]);
    const z0 = half - (j + 1) * step, z1 = z0 + step;
    let run = -1;
    for (let i = 0; i <= n; i++) {
      const land = i < n && ((bits >> BigInt(i)) & 1n) === 1n;
      if (land && run < 0) run = i;
      else if (!land && run >= 0) {
        const x0 = -half + run * step, x1 = -half + i * step;
        // the apron already covers this square, and drawing a second
        // ground over it would z-fight with the one the learner walks on
        const far = Math.max(Math.abs(x0), Math.abs(x1)) > inner
                 || Math.max(Math.abs(z0), Math.abs(z1)) > inner;
        if (far) out.push([x0, x1, z0, z1]);
        run = -1;
      }
    }
  }
  return out;
}

function terrainLines(lines, colour, opacity) {
  const pos = [];
  for (const line of lines) {
    for (let i = 1; i < line.length; i++) {
      // [east, north] metres -> scene (x = east, z = -north), as terrainRuns
      pos.push(line[i - 1][0], TERRAIN_LINE_Y, -line[i - 1][1],
               line[i][0], TERRAIN_LINE_Y, -line[i][1]);
    }
  }
  if (!pos.length) return null;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  return new THREE.LineSegments(g, new THREE.LineBasicMaterial(
    { color: colour, transparent: true, opacity, depthWrite: false }));
}

/* Build the terrain for one campus into `parent`, which owns it: the
   campus group is disposed as a unit, so nothing here needs its own
   teardown path. */
function buildTerrain(key, parent) {
  const T = D.terrain.campuses[key];
  if (!T) throw new Error('no terrain built for campus ' + key);
  const half = T.local.half_m;

  // water first, as a floor under everything - a single plane, because a
  // hole cut to the coastline would need the mask to be right inside the
  // apron, and rule ONE says it is not
  terrainWaterMat = new THREE.MeshStandardMaterial({
    color: skyHorizonHex, roughness: .16, metalness: .28,
    transparent: true, opacity: .93 });
  const water = new THREE.Mesh(
    new THREE.PlaneGeometry(half * 2, half * 2), terrainWaterMat);
  water.rotation.x = -Math.PI / 2;
  water.position.y = TERRAIN_WATER_Y;
  water.renderOrder = -2;
  parent.add(water);

  // then the land that the mask says is land, out past the apron
  const runs = terrainRuns(T.mask, half, GROUND_R);
  if (runs.length) {
    const geos = runs.map(([x0, x1, z0, z1]) => {
      const g = new THREE.PlaneGeometry(x1 - x0, z1 - z0);
      g.rotateX(-Math.PI / 2);
      g.translate((x0 + x1) / 2, TERRAIN_LAND_Y, (z0 + z1) / 2);
      return g;
    });
    const merged = mergeGeometries(geos);
    geos.forEach(g => g.dispose());
    const a = ATMOS[key] ?? DEF_ATMOS;
    terrainLandMat = new THREE.MeshStandardMaterial({
      color: 0x55605c, roughness: .96, metalness: 0 });
    terrainLandMat.userData.atmosGround = a.ground;
    const land = new THREE.Mesh(merged, terrainLandMat);
    land.receiveShadow = false;
    land.renderOrder = -1;
    parent.add(land);
  }

  // and the water's own edge, drawn as lines so a shoreline reads as a
  // shoreline rather than as the boundary between two greys
  const coast = terrainLines(T.local.coast, 0xdff0f6, .5);
  if (coast) parent.add(coast);
  const fresh = terrainLines([...T.local.rivers, ...T.local.lakes],
                             0xbfe3ef, .42);
  if (fresh) parent.add(fresh);

  parent.userData.terrainRuns = runs.length;
  parent.userData.terrainWater = water;
}

/* The bay follows the hour. Called from applyAtmos once the gradient for
   this phase and this weather is composed, with the horizon stop it
   already computed - not a second solve of the same colour. */
function tintTerrain(horizonHex) {
  skyHorizonHex = horizonHex;
  if (terrainWaterMat) {
    /* Water is not a mirror, and the first cut treated it as one: the
       reflected horizon alone put a CECE79 bay under Miami - a sheet of
       yellow where the sea should be. What that model left out is the
       other half of what water does. It REFLECTS the sky at the surface
       and ABSORBS through the body, and absorption takes the red end
       first, which is why deep water is blue-green under a gold sky
       rather than gold.

       So: reflect, then pull toward the body colour, then darken. The
       weight is the one thing here that is a judgement rather than a
       measurement, and it is written once, named, and used for every
       campus and every hour. */
    terrainWaterMat.color.setHex(horizonHex)
      .lerp(_waterBody, WATER_ABSORB).multiplyScalar(.42);
    terrainWaterMat.needsUpdate = true;
  }
  if (terrainLandMat) {
    // The land keeps most of its own tone. The first cut lerped it 22%
    // toward the same horizon the water was reflecting, which pulled the
    // two colours together until, at noon on Treasure Island, the bay was
    // #636f78 and the shore was #5e6a68 - a coastline drawn in two greys
    // a reader cannot tell apart. Ambient light tints the ground; it does
    // not repaint it.
    terrainLandMat.color.setHex(0x6b7466)
      .lerp(new THREE.Color(horizonHex), .10);
    terrainLandMat.needsUpdate = true;
  }
}
window.__tc3dTerrain = () => {
  const k = campusGroup && campusGroup.userData.key;
  if (!k) return null;
  const T = D.terrain.campuses[k];
  return { campus: k, runs: campusGroup.userData.terrainRuns,
           half_m: T.local.half_m, inner_m: GROUND_R,
           anchorOnLand: T.facts.anchor_on_land,
           boundary_m: T.facts.anchor_to_mask_boundary_m,
           waterHex: terrainWaterMat
             ? '#' + terrainWaterMat.color.getHexString() : null,
           landHex: terrainLandMat
             ? '#' + terrainLandMat.color.getHexString() : null,
           // the thing that decides whether a coastline is visible at all
           contrast: (terrainWaterMat && terrainLandMat)
             ? Math.round(Math.abs(
                 terrainWaterMat.color.r * 299 + terrainWaterMat.color.g * 587
                 + terrainWaterMat.color.b * 114
                 - (terrainLandMat.color.r * 299 + terrainLandMat.color.g * 587
                    + terrainLandMat.color.b * 114)) / 10) / 100
             : null };
};
/* The graph paper is gone.
   A 1,040 m GridHelper at 180 divisions was drawn 2 cm above the ground
   in both the campus and the hall - a 5.8 m grid whose far half was
   sub-pixel line moire and whose near half was a debug overlay. It was
   the loudest single "this is a three.js demo, not a place" signal in the
   render, and it was competing directly with the generated asphalt normal
   map underneath it that the surface engine works to produce.

   The object is KEPT and never added to the scene, because the XR
   passthrough path reads and restores `grid.visible` around its draw; a
   variable that exists and is always invisible keeps that logic honest
   without putting a helper back in front of the world. */
const grid = new THREE.GridHelper(GROUND_R * 2, 180, 0x28353A, 0x1b2427);
grid.position.y = .02;
grid.visible = false;

const mat = {
  slab:  new THREE.MeshStandardMaterial({ map: concreteTex, color: 0xb8bdbd, roughness: .9 }),
  win:   new THREE.MeshStandardMaterial({ color: 0x0b0f11,
           emissive: 0xffc27a, emissiveIntensity: .5, roughness: .4 }),
  // open water, rough grass, plant-yard gravel and stockpile sand all come
  // straight off their recipes in the world registry - colour map and
  // normal map both generated in this browser, never loaded
  water: groundMat('water', 0x8fb4c8, 10),
  grass: groundMat('grass'),
  gravel: groundMat('gravel'),
  sand:  groundMat('sand'),
  land:  new THREE.MeshStandardMaterial({ map: asphaltTex, color: 0xcdd2d3,
           roughness: .95 }),
  road:  new THREE.MeshStandardMaterial({ color: 0x565c60, roughness: .95 }),
  drive: new THREE.MeshStandardMaterial({ color: 0x777d81, roughness: .9 }),
  walkway: new THREE.MeshStandardMaterial({ map: concreteTex, color: 0xcdd2d0,
           roughness: .95 }),
  paint: new THREE.MeshStandardMaterial({ color: 0xd8dcd8, roughness: .5 }),
  wall:  new THREE.MeshStandardMaterial({ color: 0x39454a, roughness: .85 }),
  part:  new THREE.MeshStandardMaterial({ color: 0x2c3639, roughness: .85 }),
  post:  new THREE.MeshStandardMaterial({ color: 0xE8A33D, roughness: .45,
                                          emissive: 0x7a4d08 }),
  steel: new THREE.MeshStandardMaterial({ color: 0x41C4D4, roughness: .5 }),
  wood:  new THREE.MeshStandardMaterial({ color: 0x8a6a42, roughness: .9 }),
  metal: new THREE.MeshStandardMaterial({ color: 0x8f9a9d, roughness: .55,
                                          metalness: .55 }),
  brick: new THREE.MeshStandardMaterial({ color: 0xb3462f, roughness: .92 }),
  block: new THREE.MeshStandardMaterial({ color: 0x9aa0a2, roughness: .92 }),
  cone:  new THREE.MeshStandardMaterial({ color: 0xE07C48, roughness: .6 }),
  // schematic marsh/shrub vegetation clumps at the walkable restoration
  // sites - one shared low-poly material, never a downloaded plant asset
  veg:   new THREE.MeshStandardMaterial({ color: 0x4c6b3a, roughness: .95 }),
};
// every material above is a page-wide singleton, reused by name across
// halls, campuses and every sim yard - disposeOf() must never free one of
// these just because the group it happens to sit in is being torn down
for (const m of Object.values(mat)) m.userData.shared = true;

/* ------------------------------------------------------- the signs -----
   Every word in this world is on a sign, and a sign should be readable
   before it is read. Its SHAPE says what kind of thing it marks - a
   speech bubble is somebody who will talk to you, a tab with a pointer is
   a place you can enter, a pin on a stem is somewhere real out there, a
   chip is something you can open, a readout is a number a machine
   measured. Its COLOUR says whose it is and where it came from: a hall
   wears its district's own hue, a RECORDED place wears a solid accent, a
   SCHEMATIC one is drawn dashed and says so. Its TYPE says rank: display
   for names, sans for the line under them, mono for anything measured.

   All of that is declared in the label registry, never here. */
const LBL = D.labels;
const LKIND = LBL.kinds, LPAL = LBL.palette, LTYPE = LBL.type;
const LFOCUS = LBL.focus;
/* What yields to what when two signs land on the same pixels. Read out of
   the registry and never defaulted: a sign whose kind has no declared
   place in that order has no answer to "what do you step back for", and a
   guess made here would be a second, unchecked convention. */
const LDECL = (() => {
  const d = LBL.declutter;
  if (!d || !Array.isArray(d.precedence) || !d.precedence.length)
    throw new Error('D.labels.declutter.precedence: the label registry reached '
      + 'the page with no declared precedence, so two signs covering each '
      + 'other would have no declared winner');
  return d;
})();
const LRANK = new Map(LDECL.precedence.map((k, i) => [k, i]));
const lblRank = (kindId) => {
  const r = LRANK.get(kindId);
  if (r === undefined)
    throw new Error('D.labels.declutter.precedence ranks no sign of kind "'
      + kindId + '", so nothing declares what it yields to');
  return r;
};
let labelSet = [];

const lblFace = (f) => LTYPE[f] ?? LTYPE.display;
const lblAccent = (kind, hue) => kind.accent === 'district'
  ? (hue == null ? LPAL.mark : `hsl(${hue} 58% 62%)`)
  : (LPAL[kind.accent] ?? LPAL.mark);

// the ten plates, drawn on the 2D context; `case` per shape so the
// registry and the page cannot drift apart without the build noticing
/* How much room a shape wants before its first letter, and after its last.

   Five of the nineteen kinds are not name-plates: the registry asks for a
   ringed dot struck at a beacon's leading end, a punched hole at a
   stencil's head, an eyelet through a tag's cut corner, and a chevron
   whose plate runs out to a point. Each of those eats width that the text
   must not be laid into, so the two are declared HERE, once, and both
   label() (which sizes the canvas and sets the text) and labelShape()
   (which draws the plate) read the same numbers. */
const LHEAD = { beacon: 22, stencil: 20, tag: 12 };
const LTIP = { chevron: 18 };
const lblHead = (shape) => LHEAD[shape] ?? 0;
const lblTip = (shape) => LTIP[shape] ?? 0;
/* How deep the band across a board's head is. It is a drawn dimension the
   plate and the text layout must AGREE on - labelShape() fills it and
   label() lays the caption under it - so it is one number, and it is the
   registry's: a page that picked its own would be a second convention with
   nothing holding it to the first. §23.1 - no default: a registry that
   reached the page without it is a broken build, not a guess. */
/* Which jamb a board takes when a doorway sits exactly on the hall's
   centre line and its two jambs are therefore the same distance from it.

   That is 47 of the 795 boards in this world that hang beside a jamb, so
   it is a case and not a hypothetical, and it is a POLICY: named in
   the label registry with its reason (see KINDS['placard'] in
   labels/build.py) rather than decided here by whichever way a comparison
   of two equal numbers falls. That is precisely the mistake the rule this
   supports was written to end - §23.1, and no default: a registry that
   reaches the page without a side stops the page. */
function lblTieJamb() {
  const v = LKIND.placard.jamb_on_centre;
  if (v !== '-x' && v !== '+x')
    throw new Error('D.labels.kinds.placard.jamb_on_centre: the label '
      + 'registry names no jamb for a doorway centred on the hall axis, so '
      + 'the boards in those rooms would be placed by whichever way a '
      + 'comparison of two equal numbers fell');
  return v;
}
function lblBoardHead() {
  const v = LBL.shapes.board && LBL.shapes.board.head_px;
  if (typeof v !== 'number')
    throw new Error('D.labels.shapes.board.head_px: the label registry '
      + 'declares no head band for a board, so how deep it is drawn would '
      + 'be an invention of this page');
  return v;
}

function labelShape(g, shape, w, h, accent, dashed) {
  const S = LBL.shapes[shape] ?? LBL.shapes.plate;
  const r = Math.min(S.radius, h / 2);
  const body = h - (S.tail ? 14 : 0) - (S.stem ? 22 : 0);
  g.save();
  g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 10; g.shadowOffsetY = 3;
  g.fillStyle = LPAL.plate;
  switch (shape) {
    case 'speech':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.beginPath();                       // the tail, off to the left
      g.moveTo(26, body - 1); g.lineTo(44, body - 1); g.lineTo(30, body + 14);
      g.closePath(); g.fill();
      break;
    case 'tab':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.beginPath();                       // the pointer, centred
      g.moveTo(w / 2 - 11, body - 1); g.lineTo(w / 2 + 11, body - 1);
      g.lineTo(w / 2, body + 14); g.closePath(); g.fill();
      break;
    case 'chip':
      g.beginPath(); g.roundRect(0, 0, w, body, body / 2); g.fill();
      break;
    case 'plate':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      break;
    case 'pin':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0;
      g.strokeStyle = accent; g.lineWidth = 3;
      g.beginPath(); g.moveTo(w / 2, body); g.lineTo(w / 2, body + 15);
      g.stroke();
      g.fillStyle = accent;
      g.beginPath(); g.arc(w / 2, body + 18, 5, 0, 7); g.fill();
      break;
    case 'banner':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      break;
    case 'marquee':
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0;
      g.fillStyle = accent; g.fillRect(18, 12, w - 36, 3);
      break;
    case 'ribbon':
      g.beginPath();
      g.moveTo(14, 0); g.lineTo(w, 0); g.lineTo(w - 14, body); g.lineTo(0, body);
      g.closePath(); g.fill();
      break;
    case 'ghost':
      break;                               // no plate at all, by design
    case 'readout':
      g.fillStyle = 'rgba(6,10,12,.9)';
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0;
      g.strokeStyle = accent; g.lineWidth = 2;
      g.beginPath(); g.roundRect(1, 1, w - 2, body - 2, r); g.stroke();
      break;

    /* The five the registry declared and this page could not draw.

       labels/build.py held them on a PENDING_PAGE list computed from this
       file - a kind whose shape has no `case` here is pending, and a kind
       named pending whose shape HAS one fails that build - so the list is
       what forces these branches to land rather than a note somebody meant
       to act on. Until they did land, an egress chevron and a muster
       beacon fell through this switch and drew no plate at all: bare text
       with a shadow, which is what a campus name looks like from across a
       green, which is exactly how they were read when somebody looked at
       the hall. A shape that is not drawn is not a convention.

       Each follows the registry's own words for it rather than inventing
       a look here; `draws` in labels/registry/labels.json is the spec. */
    case 'chevron': {                      // the plate runs out to a point
      const tip = lblTip(shape);
      g.beginPath();
      g.moveTo(0, 0); g.lineTo(w - tip, 0); g.lineTo(w, body / 2);
      g.lineTo(w - tip, body); g.lineTo(0, body);
      g.closePath(); g.fill();
      g.shadowBlur = 0;
      g.fillStyle = accent; g.fillRect(0, 0, 6, body);
      break;
    }
    case 'beacon': {                       // a ringed dot at the leading end
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0;
      const cx2 = 22, cy2 = body / 2;
      g.strokeStyle = accent; g.lineWidth = 3;
      g.beginPath(); g.arc(cx2, cy2, 11, 0, 7); g.stroke();
      g.fillStyle = accent;
      g.beginPath(); g.arc(cx2, cy2, 4.5, 0, 7); g.fill();
      break;
    }
    case 'stencil': {                      // hard corners, punched, bordered
      g.fillRect(0, 0, w, body);
      g.shadowBlur = 0;
      g.strokeStyle = accent; g.lineWidth = 4;
      g.strokeRect(2, 2, w - 4, body - 4);
      g.globalCompositeOperation = 'destination-out';
      g.beginPath(); g.arc(20, body / 2, 6, 0, 7); g.fill();
      g.globalCompositeOperation = 'source-over';
      break;
    }
    case 'tag': {                          // head corner cut, eyelet punched
      const cut = 15;
      g.beginPath();
      g.moveTo(cut, 0); g.lineTo(w, 0); g.lineTo(w, body);
      g.lineTo(0, body); g.lineTo(0, cut);
      g.closePath(); g.fill();
      g.shadowBlur = 0;
      g.strokeStyle = accent; g.lineWidth = 2;
      g.beginPath(); g.moveTo(cut, 0); g.lineTo(0, cut); g.stroke();
      g.globalCompositeOperation = 'destination-out';
      g.beginPath(); g.arc(15, 15, 4.5, 0, 7); g.fill();
      g.globalCompositeOperation = 'source-over';
      break;
    }
    case 'notice': {                       // hatched bands, top and bottom
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0;
      g.save();
      g.beginPath(); g.rect(0, 0, w, 7); g.rect(0, body - 7, w, 7); g.clip();
      g.strokeStyle = accent; g.lineWidth = 4;
      for (let x2 = -body; x2 < w + body; x2 += 11) {
        g.beginPath(); g.moveTo(x2, body); g.lineTo(x2 + body, 0); g.stroke();
      }
      g.restore();
      break;
    }

    /* A BOARD, which is the one shape in this registry that is not a
       name-plate with a longer word on it.

       The PPE placard was a `plate`: one line of text, however long the
       list, so a room requiring seven things wore a sign twenty-two times
       wider than it was tall. Measured at eye level in the bricklayers'
       hall at 1280x800 - a learner standing at (0, 1.7, 14) looking down
       the aisle - the two widest ran 670 and 678 CSS px across a 1280 px
       screen and took six of that view's ten overlapping sign pairs with
       them. The cause was never the threshold the declutter pass uses; it
       was the aspect ratio, because labelStep()'s on-screen clamp fixes a
       sign's HEIGHT and the width follows from the bitmap.

       A list of requirements is read down a board, one item to a line.
       That is the real thing and it is also the narrow thing: the board's
       width is its widest single item rather than all of them end to end.
       The accent band runs across its head instead of down its left edge,
       because a board is portrait and a stripe down the side of a portrait
       plate reads as a margin. */
    case 'board': {
      g.beginPath(); g.roundRect(0, 0, w, body, r); g.fill();
      g.shadowBlur = 0; g.shadowOffsetY = 0;
      g.fillStyle = accent; g.fillRect(0, 0, w, lblBoardHead());
      break;
    }
  }
  g.restore();
  // the accent: a stripe for the wide shapes, a dashed outline where the
  // registry says the thing behind the sign is SCHEMATIC
  if (shape === 'banner' || shape === 'plate') {
    g.fillStyle = accent;
    g.fillRect(0, 0, shape === 'banner' ? 8 : 5, body);
  }
  if (dashed) {
    g.save();
    g.setLineDash([9, 7]); g.strokeStyle = accent; g.lineWidth = 2;
    g.beginPath(); g.roundRect(1, 1, w - 2, body - 2, r); g.stroke();
    g.restore();
  }
  return body;
}

/* label(text, sub, scale, opts)
   opts: { kind, hue, badge }  - kind names a row of the label registry;
   hue is the district's, for the kinds whose accent is 'district'. */
/* Identical signs share one texture: the same text on the same kind of
   sign with the same accent is the same bitmap, so it is drawn once and
   reference-counted - the sprite (its own material, its own scale, its own
   focus) stays per sign, and disposeOf() releases the texture with the
   last sprite that used it. No atlas: a sign is still its own draw. */
const lblTexCache = new Map();
function lblTexRelease(key) {
  const e = key && lblTexCache.get(key);
  if (!e) return;
  if (--e.refs <= 0) { e.tex.dispose(); lblTexCache.delete(key); }
}
function label(text, sub, scale = 1, opts = {}) {
  const kindId = opts.kind && LKIND[opts.kind] ? opts.kind : 'room';
  const kind = LKIND[kindId];
  const shape = kind.shape;
  // opts.accent: an explicit accent colour - the XR wrist panel's warning
  // readouts use the dash's own crit colour, the same rule as .warn
  const accent = opts.accent ?? lblAccent(kind, opts.hue);
  const texKey = kindId + '|' + accent + '|' + text + '|' + (sub ?? '');
  const hit = lblTexCache.get(texKey);
  if (hit) {
    hit.refs++;
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({
      map: hit.tex, transparent: true, depthTest: false }));
    sp.scale.set(hit.w / 90 * scale, hit.h / 90 * scale, 1);
    sp.userData.lbl = { kind: kindId, base: sp.scale.clone(), baseY: null,
                        accent, focus: 0, hide: kind.hide_beyond_m || 0,
                        floor: kind.min_focus, texKey, text, sub: sub ?? null,
                        rank: lblRank(kindId), cover: 0 };
    labelSet.push(sp);
    return sp;
  }
  const marquee = shape === 'marquee';
  /* A board is stacked, so it is laid out from the LIST and not from the
     sentence. `text` is that same list joined and is kept exactly as every
     other sign keeps it - it is what the texture cache keys on and what
     __tc3dLabelRects() names the sign by - but nothing here splits it
     back apart: parsing a string into the fields it was built from is how
     one fact becomes two that can disagree. A board with no items is a
     broken build and says so, rather than drawing an empty board. */
  const items = shape === 'board' ? (() => {
    if (!Array.isArray(opts.items) || !opts.items.length)
      throw new Error('label(): the "' + kindId + '" kind is drawn as a '
        + 'board - a list read one item to a line - and no items reached '
        + 'it, so there is nothing to stack. Pass opts.items.');
    return opts.items;
  })() : null;
  const dpr = Math.min(2, devicePixelRatio || 1);

  const c = document.createElement('canvas');
  const g = c.getContext('2d');
  const titlePx = marquee ? LTYPE.title_px + 4
    : shape === 'chip' ? LTYPE.chip_px : LTYPE.title_px;
  const titleFont = (kind.face === 'mono' ? '600 ' : '600 ')
    + titlePx + 'px ' + lblFace(kind.face);
  g.font = titleFont;
  const title = marquee ? text.toUpperCase() : text;
  const track = marquee ? LTYPE.tracking_marquee : 0;
  const tw = g.measureText(title).width + track * title.length;
  let sw = 0;
  if (sub) {
    g.font = LTYPE.sub_px + 'px ' + lblFace(kind.face === 'mono' ? 'mono' : 'body');
    sw = g.measureText(sub).width;
  }
  const padX = shape === 'chip' ? 26 : shape === 'ghost' ? 6 : 22;
  // the dot, the hole, the eyelet and the point all take width the text
  // must not be laid into - see LHEAD / LTIP above labelShape()
  const head = lblHead(shape), tip = lblTip(shape);
  /* A board's width is its WIDEST SINGLE ITEM, not the whole list end to
     end, and that is the entire point of stacking it: the widest word in
     the PPE vocabulary is 24 characters, so no board can ever run away
     the way a joined line of eleven of them did. Its height is the head
     band, the caption under it and one line per item. */
  const bandH = items ? lblBoardHead() : 0;
  const capH = items && sub ? Math.round(LTYPE.sub_px * 1.3) : 0;
  const lineH = items ? Math.round(LTYPE.title_px * 1.24) : 0;
  let itemW = 0;
  if (items) {
    g.font = titleFont;
    for (const it of items) itemW = Math.max(itemW, g.measureText(it).width);
  }
  const w = items
    ? Math.max(itemW, sw, 150) + padX * 2
    : Math.max(tw, sw, shape === 'chip' ? 48 : 110) + padX * 2
      + (shape === 'plate' || shape === 'banner' ? 10 : 0) + head + tip;
  const bodyH = items
    ? bandH + 10 + capH + items.length * lineH + 16
    : (sub ? 104 : shape === 'chip' ? 54 : 68) + (marquee ? 14 : 0);
  const h = bodyH + (LBL.shapes[shape].tail ? 14 : 0)
    + (LBL.shapes[shape].stem ? 22 : 0);

  c.width = Math.ceil(w * dpr); c.height = Math.ceil(h * dpr);
  g.scale(dpr, dpr);
  const body = labelShape(g, shape, w, h, accent, !!kind.dashed);

  const left = padX + (shape === 'plate' ? 5 : shape === 'banner' ? 8 : 0) + head;
  const baseline = sub ? (marquee ? 62 : 52) : body / 2 + titlePx * .35;
  g.save();
  g.shadowColor = 'rgba(0,0,0,.75)'; g.shadowBlur = 6;
  if (items) {
    /* Down the board: the band, the caption that says whose board it is,
       then one requirement to a line in the title face - because on a
       board the requirement is the message and the room name is the
       caption, which is the opposite of the rank a name-plate gives them. */
    if (sub) {
      g.fillStyle = LPAL.muted;
      g.font = LTYPE.sub_px + 'px ' + lblFace('body');
      g.fillText(sub, padX, bandH + 10 + LTYPE.sub_px * .82);
    }
    g.fillStyle = LPAL.ink;
    g.font = titleFont;
    for (let i = 0; i < items.length; i++)
      g.fillText(items[i], padX,
        bandH + 10 + capH + i * lineH + lineH * .76);
  } else {
  g.fillStyle = shape === 'readout' ? accent : LPAL.ink;
  g.font = titleFont;
  if (track) {                              // letter-spaced caps, by hand
    let x = left;
    for (const ch of title) { g.fillText(ch, x, baseline);
      x += g.measureText(ch).width + track; }
  } else g.fillText(title, left, baseline);
  if (sub) {
    g.fillStyle = shape === 'ghost' ? LPAL.ink : LPAL.muted;
    g.font = LTYPE.sub_px + 'px '
      + lblFace(kind.face === 'mono' ? 'mono' : 'body');
    g.fillText(sub, left, baseline + 36);
  }
  }
  g.restore();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  lblTexCache.set(texKey, { tex, w, h, refs: 1 });
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({
    map: tex, transparent: true, depthTest: false }));
  sp.scale.set(w / 90 * scale, h / 90 * scale, 1);
  sp.userData.lbl = { kind: kindId, base: sp.scale.clone(), baseY: null,
                      accent, focus: 0, hide: kind.hide_beyond_m || 0,
                      floor: kind.min_focus, texKey, text, sub: sub ?? null,
                      rank: lblRank(kindId), cover: 0 };
  labelSet.push(sp);
  return sp;
}

/* ---- and how a sign reads the view ------------------------------------
   Each frame every live label is scored on the angle between the view
   direction and the label (inside the declared cone) and again on
   distance; the two multiply. The score drives opacity, size and tint,
   eased rather than snapped so nothing flickers as the head turns. The
   single most centred label within reach is the FOCUS: it takes the
   accent tint and lifts, so a learner can see what they are about to act
   on without a cursor - which is what makes this work in a headset, where
   there is no cursor to have.

   This is presentation and nothing else: no label is a score, none gates
   anything, and no grader reads any of it. */
let labelFocus = null;
const _lblFwd = new THREE.Vector3(), _lblTo = new THREE.Vector3();
const _lblPos = new THREE.Vector3();
function labelStep(dt) {
  if (!labelSet.length) return;
  let live = 0, best = null, bestScore = 0;
  camera.getWorldDirection(_lblFwd);
  const eye = eyePos();
  const cos = Math.cos(LFOCUS.cone_deg * Math.PI / 180);
  const ease = reduced ? 1 : Math.min(1, (dt || .016) * LFOCUS.ease);
  const ref = Math.max(LFOCUS.near_full_m, eye.distanceTo(controls.target));
  const tanHalfFov = Math.tan(camera.fov * Math.PI / 360);
  for (const sp of labelSet) {
    if (!sp.parent) continue;               // its group was disposed
    labelSet[live++] = sp;
    // a sign in a hidden group (the cached region board behind a campus,
    // the campus behind a hall) is not scored: nothing on screen to score
    let hid = false;
    for (let o = sp.parent; o && o !== scene; o = o.parent)
      if (!o.visible) { hid = true; break; }
    if (hid) continue;
    const u = sp.userData.lbl;
    sp.getWorldPosition(_lblPos);
    const dist = _lblPos.distanceTo(eye);
    if (u.hide && dist > u.hide) { sp.visible = false; continue; }
    _lblTo.copy(_lblPos).sub(eye).normalize();
    const dot = _lblTo.dot(_lblFwd);
    // angle: 1 dead ahead, 0 at the edge of the cone and beyond
    const ang = dot <= cos ? 0 : (dot - cos) / (1 - cos);
    // distance, judged RELATIVE to how far out the view is: a sign 200 m
    // off is far when you are walking and near when you are looking at
    // the whole campus from above, so the reference is the camera's own
    // distance to what it is looking at
    const rel = dist / ref;
    const near = rel <= LFOCUS.fade_from_rel ? 1
      : rel >= LFOCUS.fade_to_rel ? 0
      : 1 - (rel - LFOCUS.fade_from_rel)
          / (LFOCUS.fade_to_rel - LFOCUS.fade_from_rel);
    const want = ang * near;
    u.focus += (want - u.focus) * ease;
    const lit = Math.max(u.floor, LFOCUS.floor) ;
    sp.visible = near > .01;
    sp.material.opacity = reduced ? 1
      : Math.min(1, lit + (1 - lit) * u.focus) * (.25 + .75 * near);
    // A world-space sign grows without limit as you walk up to it. Clamp
    // what the eye actually gets: never more than max_frac of the
    // viewport's height, never less than min_frac while it is in range.
    const grow = 1 + LFOCUS.grow * u.focus;
    let h = u.base.y * grow;
    const span = 2 * dist * tanHalfFov;           // world height of the view
    const lo = span * LFOCUS.screen.min_frac, hi = span * LFOCUS.screen.max_frac;
    const k2 = h > hi ? hi / h : h < lo ? lo / h : 1;
    sp.scale.set(u.base.x * grow * k2, h * k2, 1);
    if (want > bestScore && rel < LFOCUS.fade_from_rel) {
      bestScore = want; best = sp;
    }
  }
  labelSet.length = live;
  if (best !== labelFocus) {
    if (labelFocus) {
      labelFocus.material.color.setHex(0xffffff);
      const u = labelFocus.userData.lbl;
      if (u.baseY !== null) { labelFocus.position.y = u.baseY; u.baseY = null; }
    }
    labelFocus = best;
    if (best) {
      best.material.color.set(LPAL.mark);
      const u = best.userData.lbl;
      u.baseY = best.position.y;
      best.position.y += LFOCUS.lift_m;
    }
  }
  // scored, sized and lifted - now, and only now, whether any two of them
  // have landed on the same pixels
  labelDeclutter(ease);
}

/* ---- where a sign actually lands on the screen ------------------------

   Two things need this and they must not each have their own copy of it:
   the declutter pass below, which has to know whether two signs are
   covering each other, and the harness hook under it, which has to report
   the same rectangles to anything measuring legibility from outside. A
   second, slightly different projection would let the page and the eval
   disagree about the very thing the eval is checking.

   The projection is the sprite's own, not an approximation of it: a sprite
   is a camera-facing quad `scale` world units across, so its corners are
   its centre in CAMERA space offset by half the scale in x and y, put
   through the projection matrix. That is exactly what the renderer draws.

   It reports the QUAD - the whole plate, including the transparent margin
   the shadow needs - and not the inked glyphs, so two plates whose edges
   touch count as touching. Returns false, and fills nothing, for a sign
   that is not on the screen at all: behind the eye, or off the canvas. */
const _lrC = new THREE.Vector3(), _lrA = new THREE.Vector3(),
      _lrB = new THREE.Vector3();
const _lrInv = new THREE.Matrix4();
/* The view matrix these rectangles are projected through, brought up to
   date by whoever is about to ask for them.

   camera.matrixWorldInverse is the RENDERER's, refreshed inside
   render() - so reading it from the animation loop, which runs before the
   frame is drawn, projects this frame's sprites through last frame's
   camera. That is the same one-frame lag trackSun() has a note about, and
   here it would make the declutter pass answer about a view the learner
   has already turned away from. Both callers sync first, so the pass and
   the harness hook always agree about where the eye is. */
function lblViewSync() {
  camera.updateMatrixWorld();
  _lrInv.copy(camera.matrixWorld).invert();
}
function lblOnStage(sp) {
  if (!sp.parent || !sp.visible) return false;
  for (let o = sp.parent; o && o !== scene; o = o.parent)
    if (!o.visible) return false;
  return true;
}
function lblRect(sp, vw, vh, out) {
  sp.getWorldPosition(_lrC).applyMatrix4(_lrInv);
  if (_lrC.z > -camera.near) return false;             // behind the eye
  const hw = sp.scale.x / 2, hh = sp.scale.y / 2;
  _lrA.set(_lrC.x - hw, _lrC.y + hh, _lrC.z).applyMatrix4(camera.projectionMatrix);
  _lrB.set(_lrC.x + hw, _lrC.y - hh, _lrC.z).applyMatrix4(camera.projectionMatrix);
  out.x = (_lrA.x + 1) / 2 * vw;
  out.y = (1 - _lrA.y) / 2 * vh;
  out.w = (_lrB.x + 1) / 2 * vw - out.x;
  out.h = (1 - _lrB.y) / 2 * vh - out.y;
  if (out.x + out.w < 0 || out.x > vw) return false;   // off the canvas
  if (out.y + out.h < 0 || out.y > vh) return false;
  return true;
}
const lblOverlap = (a, b) => {
  const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
  const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
  if (w <= 0 || h <= 0) return 0;
  // as a fraction of the SMALLER plate: a small sign swallowed whole by a
  // big one is completely covered, however little of the big one it takes
  return w * h / Math.min(a.w * a.h, b.w * b.h);
};

/* ---- and which of them is sitting on top of which -----------------------

   labelStep() above scores every sign on its own and can never see a
   collision, because it never compares a pair. It doesn't need to for the
   score to be right, and the score being right is not the same as the
   signage being readable: `screen.min_frac` holds every distant sign at
   the same minimum height, so signs a metre apart in the world end up a
   few pixels apart on screen while each is tens of pixels tall. Measured
   in Chromium at 1280x800, the default hall put 22 signs on screen with 15
   overlapping pairs and the region board 125 signs with 488.

   So: take the signs in the order the registry declares - where you are
   beats who is there beats what it is called beats what was measured - and
   let one that is covered by a sign ahead of it step back. Not deleted,
   not dropped from labelSet, not taken out of the scene: faded, on the
   same easing as the focus score, and back the moment the view moves
   enough to uncover it. The two thresholds differ so a sign resting on the
   line cannot flicker between them. */
const _lclRects = [];
const _lclCand = [];
const _lclKept = [];
function labelDeclutter(ease) {
  const el = renderer.domElement;
  const vw = el.clientWidth || el.width, vh = el.clientHeight || el.height;
  lblViewSync();
  _lclCand.length = 0; _lclKept.length = 0;
  for (let i = 0; i < labelSet.length; i++) {
    const sp = labelSet[i], u = sp.userData.lbl;
    if (!_lclRects[i]) _lclRects[i] = { x: 0, y: 0, w: 0, h: 0 };
    if (!lblOnStage(sp) || !lblRect(sp, vw, vh, _lclRects[i])) { u.cover = 0; continue; }
    _lclCand.push({ sp, u, r: _lclRects[i] });
  }
  // precedence first, and only then how centred it is: a coin toss between
  // a room plate and the advisor standing in the middle of it would flip
  // as the view turned, which is worse than either answer
  _lclCand.sort((a, b) => a.u.rank - b.u.rank || b.u.focus - a.u.focus);
  for (const c of _lclCand) {
    let cover = 0;
    for (const k of _lclKept) cover = Math.max(cover, lblOverlap(c.r, k));
    const hidden = c.u.cover > .5;
    const out = cover > (hidden ? LDECL.cover_show : LDECL.cover_hide);
    c.u.cover += ((out ? 1 : 0) - c.u.cover) * ease;
    if (!out) _lclKept.push(c.r);
    c.sp.material.opacity *= 1 - c.u.cover;
    if (c.sp.material.opacity <= LDECL.min_op) c.sp.visible = false;
  }
}

/* ---- and what a harness outside the page may ask about all that --------

   A pile of signs is a fault you can SEE and, until this existed, could
   not COUNT. Three ladder plates and a room plate landed within a few
   pixels of each other in the hall view and every check in the bundle was
   green, because the only evidence was a screenshot and nobody had opened
   one. "I looked and it seemed fine" is not a check.

   What a harness needs to count that is each visible sign's rectangle on
   the screen - nothing more. The obvious hook is the camera, or three.js
   itself; both were rejected. Handing out the camera hands out a moving
   target - its matrices are only correct between particular calls in the
   frame - and makes every harness reimplement sprite projection, which is
   exactly the second slightly-wrong copy that lblRect() exists to prevent.
   Handing out THREE hands out everything and promises nothing.

   So this is the whole surface: one call, one array, one row per sign that
   is actually on screen, in CSS pixels with the origin at the canvas's
   top-left. It reports; it decides nothing. What counts as too much
   overlap is the harness's question - see web/eval_scene.mjs, which
   declares a ceiling for it the same way it declares one for draw calls.

   Limits, in the same breath as the capability: it is one frame's answer
   and says nothing about the next; it reports plates and not glyphs; and a
   sign under a hidden group, behind the eye, off the canvas or faded to
   the registry's own min_op - including one the declutter above has just
   stepped back - is not reported at all, because it is not on screen. */
const _lrOut = { x: 0, y: 0, w: 0, h: 0 };
window.__tc3dLabelRects = () => {
  const el = renderer.domElement;
  const vw = el.clientWidth || el.width, vh = el.clientHeight || el.height;
  lblViewSync();
  const r1 = (v) => Math.round(v * 10) / 10;
  const out = [];
  for (const sp of labelSet) {
    if (!lblOnStage(sp)) continue;
    if (sp.material.opacity <= LDECL.min_op) continue;
    if (!lblRect(sp, vw, vh, _lrOut)) continue;
    const u = sp.userData.lbl;
    out.push({ kind: u.kind, text: u.text, sub: u.sub, rank: u.rank,
      x: r1(_lrOut.x), y: r1(_lrOut.y), w: r1(_lrOut.w), h: r1(_lrOut.h),
      op: Math.round(sp.material.opacity * 100) });
  }
  return out;
};

/* Floor and wall surfaces: a colour map AND a normal map, both generated
   here from the registry's own pattern key.

   The floors used to return a colour map only, so a checkerplate floor and
   a sheet-vinyl floor caught the light identically - the pattern was
   PAINTED ON, and at a raking angle you could see it was painted on. The
   ground outside had proper relief (groundTex, above, reads a normal map
   off its own height field); the rooms inside did not. Same trick, applied
   where the learner actually stands.

   The height field is drawn alongside the colour, by the same pass, so a
   mortar course is low BECAUSE it was drawn low and not because a second
   table says it should be. `relief` is how far that reads - 0 is a flat
   painted surface and the normal map is skipped entirely. */
const PATTERN_RELIEF = {
  slab: .30, tile: .45, brick: .90, plank: .55, block: .80, checker: 1.00,
  grate: 1.20, broom: .25, smooth: .04, speckle: .30,
  panel: .60, plywood: .30, board: .10, fabric: .35, screen: .70, mesh: .95,
  // the deeper catalogue: a tread plate, a trench run and a slotted table
  // are relief you can see across a bay; a polished slab and a glazed bay
  // are not, and are honest about it rather than given a number that the
  // painter below would never put a mark on
  diamond: 1.10, corrugate: 1.15, tslot: 1.00, trench: 1.05, perf: .80,
  ashlar: .85, terrazzo: .28, ballast: 1.00, gunite: .55, flake: .34,
  cabinet: .40, sand: .38,
  polish: .03, sheet: .07, glazing: .05, plate: .12,
};

/* How much of the sky an INDOOR surface sees.
   A hall is an open-topped box - a back wall, two side walls, roof
   trusses and no deck - so once the sky became an environment map, every
   floor and wall in every room was lit by the full outdoor sky at
   strength 1, on top of the hemisphere, the sun and the fill. The room's
   own luminaire, the one thing the registry's lux figure actually drives,
   was competing against four unoccluded outdoor sources. That is why the
   careful per-room lux mapping was visually almost invisible: a 1000 lx
   inspection bay and a 300 lx leadership room were washed to the same
   value before their own lamps said anything.

   This is not occlusion - nothing here knows what is above a given room -
   it is an honest admission that a surface indoors sees a fraction of the
   sky. One number, on the two factories that build every room surface.
   Exterior materials keep the full sky.

   Be exact about what it bought, because it is less than it sounds.
   Cutting the environment map ALONE moved the bright-room-to-dim-room
   ratio from 1.249 to 1.250 - nothing, because it was one source of four.
   Stepping the rest of the outdoor rig back with it took it to 1.254.
   Sampling the FLOOR rather than the whole frame - which includes the sky
   above an open hall, the far rooms and the walls, all compressed by ACES
   - gave the honest number: 1.005 before, 1.012 after, against a registry
   that asks for 3.33.

   So this reduces the outdoor wash indoors, which is right in itself and
   costs nothing, and it does NOT make the per-room lux figures read in
   the render. That is still open. The next thing to look at is whether
   the room's own luminaire is reaching its floor at all at these candela,
   not whether something else is drowning it. */
const INDOOR_ENV = .3;

/* A height field to a normal map, by central difference - the same
   arithmetic groundTex uses, lifted out so the ground, the floors and the
   walls all read relief the same way instead of three times differently. */
function normalFromHeight(h, size, relief) {
  if (!(relief > .01)) return null;
  const nc = document.createElement('canvas'); nc.width = nc.height = size;
  const ng = nc.getContext('2d');
  const nimg = ng.createImageData(size, size), nd = nimg.data;
  const at = (x, y) => h[(((y % size) + size) % size) * size
    + (((x % size) + size) % size)];
  const k = relief * 5.5;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const dx = (at(x + 1, y) - at(x - 1, y)) * k;
    const dy = (at(x, y + 1) - at(x, y - 1)) * k;
    const len = Math.hypot(dx, dy, 1);
    const i = (y * size + x) * 4;
    nd[i] = (-dx / len * .5 + .5) * 255;
    nd[i + 1] = (-dy / len * .5 + .5) * 255;
    nd[i + 2] = (1 / len * .5 + .5) * 255;
    nd[i + 3] = 255;
  }
  ng.putImageData(nimg, 0, 0);
  const t = new THREE.CanvasTexture(nc);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = anisoNow();
  return t;
}

/* One pass paints the colour canvas and the height canvas together. `g` is
   the colour context, `hg` the height context (mid-grey is the datum; dark
   is a groove, light is proud). */
function paintPattern(g, hg, pat, S2) {
  const line = (ctx, x1, y1, x2, y2, w) => { ctx.lineWidth = w; ctx.beginPath();
    ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); };
  const groove = (x1, y1, x2, y2, w) => {
    g.strokeStyle = 'rgba(0,0,0,.28)'; line(g, x1, y1, x2, y2, w);
    hg.strokeStyle = '#3a3a3a'; line(hg, x1, y1, x2, y2, w);
  };
  const proud = (x, y, w, h2, a) => {
    g.fillStyle = `rgba(255,255,255,${a})`; g.fillRect(x, y, w, h2);
    hg.fillStyle = '#c8c8c8'; hg.fillRect(x, y, w, h2);
  };
  switch (pat) {
    case 'slab': groove(1, 1, S2 - 1, 1, 2); groove(1, 1, 1, S2 - 1, 2);
      groove(1, S2 - 1, S2 - 1, S2 - 1, 2); groove(S2 - 1, 1, S2 - 1, S2 - 1, 2); break;
    case 'tile': for (let i = 0; i <= S2; i += 32) {
      groove(i, 0, i, S2, 2); groove(0, i, S2, i, 2); } break;
    case 'brick': for (let y = 0; y < S2; y += 16) { groove(0, y, S2, y, 2);
      for (let x = ((y / 16) % 2) * 16; x < S2; x += 32) groove(x, y, x, y + 16, 2); } break;
    case 'plank': for (let x = 0; x <= S2; x += 16) groove(x, 0, x, S2, 2); break;
    case 'block': for (let i = 0; i <= S2; i += 10) {
      groove(i, 0, i, S2, 2); groove(0, i, S2, i, 2); } break;
    case 'checker':
      for (let y = 8; y < S2; y += 16) for (let x = 8; x < S2; x += 16) {
        for (const ctx of [g, hg]) {
          ctx.save(); ctx.translate(x, y); ctx.rotate(.785);
          ctx.fillStyle = ctx === g ? 'rgba(255,255,255,.16)' : '#d2d2d2';
          ctx.fillRect(-4, -1.4, 8, 2.8); ctx.restore();
        }
      }
      break;
    case 'grate':
      // the bars are proud and the slots between them read as holes
      for (let y = 2; y < S2; y += 10) {
        g.fillStyle = 'rgba(0,0,0,.5)'; g.fillRect(0, y, S2, 4);
        hg.fillStyle = '#242424'; hg.fillRect(0, y, S2, 4);
        proud(0, y + 4, S2, 6, .06);
      }
      break;
    // ---- the deeper catalogue -------------------------------------
    case 'glazing': {               // a curtain-wall bay: mullions, transoms
      const my = Math.max(26, S2 / 3), mx = Math.max(30, S2 / 3);
      for (let x = 0; x < S2; x += mx) proud(x, 0, Math.max(3, mx * .09), S2, .16);
      for (let y = 0; y < S2; y += my) proud(0, y, S2, Math.max(2, my * .06), .12);
      // the pane itself: a faint diagonal sheen, not aggregate speckle
      g.strokeStyle = 'rgba(255,255,255,.05)';
      for (let i = -S2; i < S2; i += Math.max(14, S2 / 9))
        line(g, i, 0, i + S2, S2, 6);
      break;
    }
    case 'plate': {                 // ground weld seams, one per sheet width
      const w2 = Math.max(24, S2 / 3);
      for (let x = w2 / 2; x < S2; x += w2) {
        proud(x - 1, 0, 3, S2, .07);
        groove(x + 2, 0, x + 2, S2, 2);
      }
      break;
    }
    case 'diamond': {               // raised lozenges, two opposed courses
      const st = Math.max(10, S2 / 16);
      for (let y = 0; y < S2; y += st) for (let x = 0; x < S2; x += st) {
        const o = ((y / st) & 1) ? st / 2 : 0;
        proud(x + o + st * .16, y + st * .3, st * .5, st * .16, .10);
        proud(x + o + st * .16, y + st * .58, st * .5, st * .16, .07);
      }
      break;
    }
    case 'corrugate': {             // profiled sheet: a rib, not a line
      const st = Math.max(8, S2 / 14);
      for (let x = 0; x < S2; x += st) {
        proud(x, 0, st * .42, S2, .09);
        groove(x + st * .72, 0, x + st * .72, S2, Math.max(2, st * .22));
      }
      break;
    }
    case 'tslot': {                 // a cast-iron table: slots on a pitch
      const st = Math.max(14, S2 / 10);
      for (let x = st / 2; x < S2; x += st) groove(x, 0, x, S2, Math.max(3, st * .2));
      for (let y = st / 2; y < S2; y += st) groove(0, y, S2, y, Math.max(3, st * .2));
      break;
    }
    case 'trench': {                // a floor laid to falls, and the drain
      const mid = S2 / 2, w = Math.max(6, S2 / 14);
      groove(0, mid, S2, mid, w);
      for (let x = 0; x < S2; x += Math.max(6, S2 / 18))
        groove(x, mid - w / 2, x, mid + w / 2, 2);
      break;
    }
    case 'perf': {                  // a perforated tile: holes on a grid
      const st = Math.max(8, S2 / 18);
      for (let y = st / 2; y < S2; y += st) for (let x = st / 2; x < S2; x += st) {
        g.fillStyle = 'rgba(0,0,0,.34)'; g.beginPath();
        g.arc(x, y, st * .2, 0, 6.3); g.fill();
        hg.fillStyle = '#2f2f2f'; hg.beginPath();
        hg.arc(x, y, st * .2, 0, 6.3); hg.fill();
      }
      break;
    }
    case 'ashlar': {                // coursed stone: long beds, broken joints
      const h2 = Math.max(12, S2 / 8);
      for (let y = 0; y < S2; y += h2) {
        groove(0, y, S2, y, 3);
        const o = ((y / h2) & 1) ? h2 : 0;
        for (let x = o; x < S2; x += h2 * 2) groove(x, y, x, y + h2, 3);
      }
      break;
    }
    case 'terrazzo': {              // chips, and the divider strips between
      for (let i = 0; i < S2 * 1.6; i++) {
        const r2 = 1 + Math.random() * (S2 / 64);
        g.fillStyle = `rgba(${Math.random() > .5 ? '255,255,255' : '40,44,48'},`
          + `${.10 + Math.random() * .22})`;
        g.beginPath(); g.arc(Math.random() * S2, Math.random() * S2, r2, 0, 6.3); g.fill();
      }
      const st = Math.max(24, S2 / 4);
      for (let x = 0; x < S2; x += st) proud(x, 0, 2, S2, .22);
      for (let y = 0; y < S2; y += st) proud(0, y, S2, 2, .22);
      break;
    }
    case 'ballast': {               // angular stone, laid to drain
      for (let i = 0; i < S2 * 2.2; i++) {
        const r2 = 1.5 + Math.random() * (S2 / 40);
        const x = Math.random() * S2, y = Math.random() * S2;
        g.fillStyle = `rgba(255,255,255,${Math.random() * .12})`;
        g.fillRect(x, y, r2, r2 * .8);
        hg.fillStyle = `rgba(255,255,255,${Math.random() * .5})`;
        hg.fillRect(x, y, r2, r2 * .8);
      }
      break;
    }
    case 'gunite': {                // sprayed: lumpy, never screeded flat
      for (let i = 0; i < S2 * 1.1; i++) {
        const r2 = 2 + Math.random() * (S2 / 26);
        const x = Math.random() * S2, y = Math.random() * S2;
        hg.fillStyle = `rgba(255,255,255,${.10 + Math.random() * .3})`;
        hg.beginPath(); hg.arc(x, y, r2, 0, 6.3); hg.fill();
        g.fillStyle = `rgba(255,255,255,${Math.random() * .05})`;
        g.beginPath(); g.arc(x, y, r2, 0, 6.3); g.fill();
      }
      break;
    }
    case 'flake': {                 // broadcast chip in a clear resin
      for (let i = 0; i < S2 * 1.4; i++) {
        const w2 = 2 + Math.random() * (S2 / 40);
        g.save(); g.translate(Math.random() * S2, Math.random() * S2);
        g.rotate(Math.random() * 6.3);
        g.fillStyle = `rgba(${Math.random() > .5 ? '235,238,240' : '58,64,68'},`
          + `${.16 + Math.random() * .3})`;
        g.fillRect(-w2 / 2, -w2 / 5, w2, w2 * .4); g.restore();
      }
      break;
    }
    case 'cabinet': {               // a switchgear lineup: cubicles and seams
      const w2 = Math.max(20, S2 / 5);
      for (let x = 0; x < S2; x += w2) {
        groove(x, 0, x, S2, 3);
        proud(x + w2 * .12, S2 * .18, w2 * .76, S2 * .1, .07);
        proud(x + w2 * .12, S2 * .52, w2 * .76, S2 * .1, .07);
      }
      break;
    }
    case 'sand': {                  // a rammed moulding floor: tool sweeps
      for (let i = 0; i < 26; i++) {
        const y = Math.random() * S2;
        g.strokeStyle = `rgba(0,0,0,${.04 + Math.random() * .07})`;
        line(g, 0, y, S2, y + (Math.random() - .5) * S2 * .2, 1 + Math.random() * 2);
      }
      break;
    }
    case 'broom': for (let x = 0; x < S2; x += 3) {
      const a = .04 + Math.random() * .06;
      g.strokeStyle = `rgba(0,0,0,${a})`; line(g, x, 0, x, S2, 1);
      hg.strokeStyle = '#6e6e6e'; line(hg, x, 0, x, S2, 1); } break;
    case 'panel':
      // a lined panel wall: a shallow rib every so often, a seam less often
      for (let x = 0; x < S2; x += 16) { proud(x + 2, 0, 5, S2, .05); groove(x, 0, x, S2, 2); }
      groove(0, S2 / 2, S2, S2 / 2, 3); break;
    case 'plywood':
      // sheet edges, and the long grain running with them
      groove(0, 0, 0, S2, 3); groove(0, 0, S2, 0, 3);
      for (let y = 0; y < S2; y += 2) {
        const a = .03 + Math.random() * .07;
        g.strokeStyle = `rgba(90,60,25,${a})`; line(g, 0, y, S2, y + (Math.random() * 4 - 2), 1);
        hg.strokeStyle = '#767676'; line(hg, 0, y, S2, y, 1); }
      break;
    case 'board':
      // a flat drawn-on board: a joint line, and nothing else standing proud
      groove(S2 / 2, 0, S2 / 2, S2, 2); break;
    case 'fabric':
      // a woven face: a fine two-way weave, no hard edges
      for (let i = 0; i < S2; i += 3) {
        g.strokeStyle = 'rgba(0,0,0,.10)'; line(g, i, 0, i, S2, 1.4);
        g.strokeStyle = 'rgba(255,255,255,.06)'; line(g, 0, i, S2, i, 1.4);
        hg.strokeStyle = '#6a6a6a'; line(hg, i, 0, i, S2, 1.4);
        hg.strokeStyle = '#969696'; line(hg, 0, i, S2, i, 1.4); }
      break;
    case 'screen':
      // a screened bay: heavy frame, light infill
      for (let i = 0; i <= S2; i += 42) { groove(i, 0, i, S2, 4); groove(0, i, S2, i, 4); }
      for (let i = 0; i <= S2; i += 14) { groove(i, 0, i, S2, 1); }
      break;
    case 'mesh':
      // you can see through this one, so the wire is what catches the light
      for (let i = 0; i <= S2; i += 9) { proud(i, 0, 2, S2, .10); proud(0, i, S2, 2, .10); }
      for (let i = 4; i <= S2; i += 9) { groove(i, 0, i, S2, 3); groove(0, i, S2, i, 3); }
      break;
    default:   // smooth, speckle: aggregate scatter, no joints
      for (let i = 0; i < 700; i++) {
        const x = Math.random() * S2, y = Math.random() * S2;
        const up = Math.random() > .5;
        g.fillStyle = `rgba(${up ? '255,255,255' : '0,0,0'},${.06 + Math.random() * .1})`;
        g.fillRect(x, y, 2, 2);
        hg.fillStyle = up ? '#9a9a9a' : '#666'; hg.fillRect(x, y, 2, 2);
      }
  }
}

/* One recipe -> { map, normalMap }, generated once and shared. Floors and
   walls both come through here; a wall is not a special case, it is a
   surface with its own pattern and its own reason for having one. */
const surfCache = new Map();
/* Every surface in the world is drawn at this size. 128 was chosen when
   the floors were flat colours; they now carry a pattern, a normal map and
   a grain, and at 128 a bay floor you are standing on is mush. The ladder
   already decides how much this machine can afford, so the texture size
   rides it rather than being one number for a phone and a workstation
   alike. The cache is keyed on the size as well, so stepping the ladder
   does not hand back a texture built for the other rung.

   Be precise about what that buys. A texture ALREADY on the GPU is not
   rebuilt when the ladder steps - the materials holding it keep it - so
   stepping down does not shrink the view you are standing in. The NEXT
   view built after the step picks up the new size, which on this page
   means the next hall, campus or site you walk into. Measured on the
   built page, booting straight into a hall and holding steady state:
   3.56 fps at 128 with anisotropy 4, 3.20 fps at 384 with what the GPU
   offers - a tenth of the frame rate under a software rasteriser, for
   nine times the texture pixels. */
const SURF_PX = { low: 128, high: 384 };
const surfPx = () => SURF_PX[qLevel] ?? SURF_PX.low;
function surfaceMaps(color, pattern) {
  const S2 = surfPx();
  const key = pattern + '|' + color + '|' + S2;
  const hit = surfCache.get(key);
  if (hit) return hit;
  const c = document.createElement('canvas'); c.width = c.height = S2;
  const g = c.getContext('2d');
  const hc = document.createElement('canvas'); hc.width = hc.height = S2;
  const hg = hc.getContext('2d');
  g.fillStyle = color; g.fillRect(0, 0, S2, S2);
  hg.fillStyle = '#808080'; hg.fillRect(0, 0, S2, S2);
  // the grain the surface has before anything is drawn on it. The count is
  // per unit AREA, not a flat 260: at 384 a fixed count is a sprinkle on a
  // field, and the grain is most of what stops a floor reading as plastic.
  const grains = Math.round(260 * (S2 / 128) * (S2 / 128));
  const gp = Math.max(1.6, S2 / 80);
  for (let i = 0; i < grains; i++) { g.fillStyle = `rgba(255,255,255,${Math.random() * .05})`;
    g.fillRect(Math.random() * S2, Math.random() * S2, gp, gp); }
  for (let i = 0; i < grains; i++) { g.fillStyle = `rgba(0,0,0,${Math.random() * .07})`;
    g.fillRect(Math.random() * S2, Math.random() * S2, gp, gp); }
  paintPattern(g, hg, pattern, S2);

  const map = new THREE.CanvasTexture(c);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  // a floor is seen at a grazing angle more often than face-on, which is
  // exactly where anisotropy decides whether it reads. 4 was a guess; the
  // machine says what it can do.
  map.anisotropy = anisoNow(); map.colorSpace = THREE.SRGBColorSpace;

  const hd = hg.getImageData(0, 0, S2, S2).data;
  const h = new Float32Array(S2 * S2);
  for (let i = 0; i < h.length; i++) h[i] = hd[i * 4] / 255;
  // the build asserts every registry pattern is declared here, so this
  // fallback cannot fire - see the pattern-cover gate in build_3d.py
  const normalMap = normalFromHeight(h, S2, PATTERN_RELIEF[pattern] ?? 0);
  if (normalMap) normalMap.anisotropy = anisoNow();

  const out = { map, normalMap };
  /* DRESSING BEGIN (wave 16 B1): mipmapped and anisotropic, stated rather than left to the library's
     defaults; recorded, so the device tier below can repaint it at its own size after the first frame */
  texMip(map); texMip(normalMap);
  Object.assign(out, { color, pattern, px: S2 });
  texTrack(out);
  /* DRESSING END */
  surfCache.set(key, out);
  return out;
}


/* DRESSING BEGIN (wave 16 B1): SURFACE TEXTURES BY DEVICE TIER.

   Every floor, wall and facade above is painted at the ladder's size - 384 px on the high rung - and
   that number was chosen for a software rasteriser, where nine times the texels cost a tenth of the
   frame rate. A desktop GPU is not that machine. So the page now asks what the device is:

     base   384 px  a software rasteriser (SwiftShader, llvmpipe), under 4 GB, or a GPU whose largest
                    texture is under 4096 - exactly what every surface had before this block
     high  1024 px  any other device
     ultra 2048 px  a desktop (no touch) with 8 GB, 8 cores and an 8192 px texture limit

   ?tex=base|high|ultra overrides it, and __tc3dDo('tex', tier) sets it from a harness.

   Boot is not slowed by any of it: a surface is painted at the ladder's size exactly as before, and
   only once the first frame has been drawn is it repainted at the tier's size, ONE surface per idle
   slot, and swapped into every material already wearing it. It is painted in the base tier's own
   design space, scaled up - so a brick course is the same size in the world at every tier and what the
   extra texels buy is a sharper joint and a finer grain, never a different pattern. A tier has a memory
   budget (colour + normal, with mipmaps); past it a surface keeps the size it has. The ladder's low
   rung stops the repaint, and nothing is repainted while it stands there. No image is fetched: every
   texel is generated in this browser. */
const TEX_TIER_PX = { base: 384, high: 1024, ultra: 2048 };
const TEX_TIER_MB = { base: 0, high: 320, ultra: 768 };
if (TEX_TIER_PX.base !== SURF_PX.high)
  throw new Error('the base texture tier is the high rung of the ladder (' + SURF_PX.high + ' px), not ' + TEX_TIER_PX.base);
function texTierAuto() {
  let soft = false;
  try {
    const gl = renderer.getContext();
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const who = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : '';
    soft = /swiftshader|llvmpipe|softpipe|software/i.test(who);
  } catch (e) { soft = false; }
  const maxTex = renderer.capabilities.maxTextureSize;
  const mem = navigator.deviceMemory ?? 4, cores = navigator.hardwareConcurrency ?? 4;
  if (soft || mem < 4 || maxTex < 4096) return 'base';
  if (!isTouch && mem >= 8 && cores >= 8 && maxTex >= 8192) return 'ultra';
  return 'high';
}
const texAsked = new URLSearchParams(location.search).get('tex');
let texTier = Object.hasOwn(TEX_TIER_PX, texAsked ?? '') ? texAsked : texTierAuto();
const texRecs = new Set(), texQ = [];
let texSched = false, texUpgraded = 0, texSkipped = 0, texMB = 0;
const texMiB = (px) => px * px * 4 * (4 / 3) / 1048576;      // RGBA8 with its mip chain
function texMip(t) {
  if (!t) return;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = anisoNow();
}
function texTrack(rec) { texRecs.add(rec); texEnqueue(rec); }
function texEnqueue(rec) {
  // only a surface painted at the high rung's size is a candidate: the low rung's 128 px surfaces
  // belong to a device the ladder has already said cannot afford more
  if (rec.px < SURF_PX.high || rec.px >= TEX_TIER_PX[texTier] || texQ.includes(rec)) return;
  texQ.push(rec); texKick();
}
function texKick(ms) {
  if (texSched || !texQ.length) return;
  texSched = true;
  const go = () => { texSched = false; texStep(); };
  if (ms) setTimeout(go, ms);
  else if (window.requestIdleCallback) requestIdleCallback(go, { timeout: 400 });
  else setTimeout(go, 120);
}
function texStep() {
  if (!texQ.length) return;
  // nothing is repainted before the first frame, and nothing while the ladder stands on its low rung
  if (!('frame1' in BOOT) || qLevel === 'low') { texKick(1000); return; }
  /* Only what the scene is wearing NOW is repainted, and the budget counts only texels the scene is
     wearing now. The cache keeps every surface ever painted (111 halls' worth after a tour), and a queue
     that repainted all of them would spend minutes and the whole budget on rooms nobody is standing in;
     a torn-down hall's clones are disposed, its texels leave the GPU, and they stop counting here. */
  const live = texLive();
  const i = texQ.findIndex((r) => live.has(r.map.source));
  if (i < 0) { texKick(1500); return; }               // nothing on screen wants it yet: look again later
  const rec = texQ.splice(i, 1)[0];
  let px = TEX_TIER_PX[texTier];
  if (rec.px >= px) { texKick(); return; }
  /* The budget is what REPAINTED surfaces the scene wears now hold - not every live texture wider than
     the base size: label sprites, the sky and the sign atlases are all wider than 384 px and are not this
     tier's to spend (the first browser run of the high tier counted them and repainted nothing). A
     surface that would cross the budget at the tier's size takes the next size down while that is still
     above the base tier (ultra 2048 -> 1024), and only then keeps the size it has. */
  const n = rec.normalMap ? 2 : 1;
  let liveMB = 0;
  for (const r of texRecs) if (r.px > TEX_TIER_PX.base)
    for (const t of [r.map, r.normalMap]) if (t && live.has(t.source)) liveMB += texMiB(r.px);
  texMB = liveMB;
  const cost = (p) => n * (texMiB(p) - texMiB(rec.px));
  while (px > TEX_TIER_PX.high && texMB + cost(px) > TEX_TIER_MB[texTier]) px /= 2;
  if (texMB + cost(px) > TEX_TIER_MB[texTier]) { texSkipped++; texKick(); return; }
  const fresh = texPaint(rec.color, rec.pattern, px);
  texSwap(rec, fresh);
  texMB += cost(px); rec.px = px; texUpgraded++;
  texKick();
}
// every texture source a material in the scene is wearing right now
function texLive() {
  const live = new Set();
  scene.traverse((o) => { for (const m of [].concat(o.material ?? []))
    if (m && m.isMaterial) { if (m.map) live.add(m.map.source); if (m.normalMap) live.add(m.normalMap.source); } });
  return live;
}
// the same recipe surfaceMaps() paints, in the base tier's design space scaled up by k, plus one octave
// of grain at the device's own texel size - the detail the extra resolution is for
function texPaint(color, pattern, px) {
  const D0 = TEX_TIER_PX.base, k = px / D0;
  const c = document.createElement('canvas'); c.width = c.height = px;
  const g = c.getContext('2d');
  const hc = document.createElement('canvas'); hc.width = hc.height = px;
  const hg = hc.getContext('2d');
  g.fillStyle = color; g.fillRect(0, 0, px, px);
  hg.fillStyle = '#808080'; hg.fillRect(0, 0, px, px);
  g.save(); hg.save(); g.scale(k, k); hg.scale(k, k);
  const grains = Math.round(260 * (D0 / 128) * (D0 / 128));
  const gp = Math.max(1.6, D0 / 80);
  for (let i = 0; i < grains; i++) { g.fillStyle = `rgba(255,255,255,${Math.random() * .05})`;
    g.fillRect(Math.random() * D0, Math.random() * D0, gp, gp); }
  for (let i = 0; i < grains; i++) { g.fillStyle = `rgba(0,0,0,${Math.random() * .07})`;
    g.fillRect(Math.random() * D0, Math.random() * D0, gp, gp); }
  paintPattern(g, hg, pattern, D0);
  g.restore(); hg.restore();
  const fine = Math.round(grains * k * k * .5);
  for (let i = 0; i < fine; i++) {
    const x = Math.random() * px, y = Math.random() * px, up = Math.random() > .5;
    g.fillStyle = `rgba(${up ? '255,255,255' : '0,0,0'},${(Math.random() * .045).toFixed(3)})`;
    g.fillRect(x, y, 1.6, 1.6);
    hg.fillStyle = up ? '#868686' : '#7a7a7a'; hg.fillRect(x, y, 1.6, 1.6);
  }
  const map = new THREE.CanvasTexture(c);
  map.wrapS = map.wrapT = THREE.RepeatWrapping; map.colorSpace = THREE.SRGBColorSpace;
  texMip(map);
  const hd = hg.getImageData(0, 0, px, px).data;
  const hf = new Float32Array(px * px);
  for (let i = 0; i < hf.length; i++) hf[i] = hd[i * 4] / 255;
  const normalMap = normalFromHeight(hf, px, PATTERN_RELIEF[pattern] ?? 0);
  texMip(normalMap);
  return { map, normalMap };
}
// every material wearing the old pair - the scene, the shared table and the campus fabric - gets a clone
// of the new one carrying the old clone's repeat; the old clone is disposed, and with the last of them
// the old texels leave the GPU
function texSwap(rec, fresh) {
  const pairs = [['map', rec.map, fresh.map], ['normalMap', rec.normalMap, fresh.normalMap]];
  const fix = (m) => {
    if (!m || !m.isMaterial) return;
    for (const [slot, was, now] of pairs) {
      const t = m[slot];
      if (!t || !was || !now || t.source !== was.source) continue;
      const nt = now.clone(); nt.repeat.copy(t.repeat); nt.offset.copy(t.offset);
      nt.needsUpdate = true; m[slot] = nt; t.dispose();
    }
  };
  scene.traverse((o) => { for (const m of [].concat(o.material ?? [])) fix(m); });
  for (const m of Object.values(mat)) fix(m);
  if (typeof fabMats !== 'undefined' && fabMats) for (const m of Object.values(fabMats)) fix(m);
  rec.map.dispose(); rec.normalMap?.dispose();
  rec.map = fresh.map; rec.normalMap = fresh.normalMap;
}
// a harness asks for a tier and then measures it, so the hook repaints the whole queue at once rather
// than one surface per idle slot - which on a software rasteriser, at seconds a frame, is minutes. The
// rules are the slot's own: not before the first frame, not on the low rung, never past the budget.
function texDrain() {
  if (!('frame1' in BOOT) || qLevel === 'low') return;
  let guard = texQ.length;
  while (texQ.length && guard-- > 0) {
    const live = texLive();
    if (!texQ.some((r) => live.has(r.map.source))) break;   // the rest is not on screen
    texSched = true; texStep();
  }
  texSched = false;
}
function texSet(tier) {
  if (!Object.hasOwn(TEX_TIER_PX, tier)) throw new Error('no texture tier called ' + tier + '; the tiers are ' + Object.keys(TEX_TIER_PX).join(', '));
  texTier = tier;
  for (const rec of texRecs) texEnqueue(rec);
}
window.__tc3dTex = () => {
  const all = [...texRecs].flatMap((r) => [r.map, r.normalMap]).filter(Boolean);
  // `pending` is what the scene on screen still waits for; `queued` also counts surfaces no view wears
  const live = texLive();
  return { tier: texTier, asked: texAsked ?? 'auto', px: TEX_TIER_PX[texTier], surfaces: texRecs.size,
           upgraded: texUpgraded, pending: texQ.filter((r) => live.has(r.map.source)).length,
           queued: texQ.length, skipped: texSkipped, mb: Math.round(texMB),
           budgetMb: TEX_TIER_MB[texTier], aniso: anisoNow(),
           mipmaps: all.length > 0 && all.every((t) => t.generateMipmaps && t.minFilter === THREE.LinearMipmapLinearFilter) };
};
/* DRESSING END */
/* A room's floor material, at the repeat its own tile size asks for. The
   canvas underneath is shared through surfaceMaps; only the repeat differs
   per room, so the texture pair is cloned and the clone carries the
   repeat - three.js reference-counts the shared source, so the clone a
   torn-down hall disposes never takes the cached original's GPU texture
   with it. */
function finishMat(fin, w, d) {
  const { map, normalMap } = surfaceMaps(fin.color, fin.pattern);
  const rx = Math.max(1, w / fin.tile_m), rz = Math.max(1, d / fin.tile_m);
  const m2 = map.clone(); m2.needsUpdate = true; m2.repeat.set(rx, rz);
  const spec = { map: m2, roughness: fin.roughness, metalness: fin.metalness,
                 envMapIntensity: INDOOR_ENV };
  if (normalMap) {
    const n2 = normalMap.clone(); n2.needsUpdate = true; n2.repeat.set(rx, rz);
    spec.normalMap = n2;
    spec.normalScale = new THREE.Vector2(.8, .8);
  }
  return new THREE.MeshStandardMaterial(spec);
}

/* A wall material, the same way. `runM` is how far the wall runs and
   `hM` how tall it is, so a long back wall tiles its blockwork across the
   run instead of stretching one course over twelve metres. */
function wallMat(wal, runM, hM) {
  const { map, normalMap } = surfaceMaps(wal.color, wal.pattern);
  const rx = Math.max(1, runM / wal.tile_m), ry = Math.max(1, hM / wal.tile_m);
  const m2 = map.clone(); m2.needsUpdate = true; m2.repeat.set(rx, ry);
  const spec = { map: m2, roughness: wal.roughness, metalness: wal.metalness,
                 envMapIntensity: INDOOR_ENV };
  if (normalMap) {
    const n2 = normalMap.clone(); n2.needsUpdate = true; n2.repeat.set(rx, ry);
    spec.normalMap = n2;
    spec.normalScale = new THREE.Vector2(.9, .9);
  }
  return new THREE.MeshStandardMaterial(spec);
}

/* The shared materials that describe a SURFACE rather than a colour now get
   the same treatment. mat.wall is the campus building envelope - 111 of them
   on the board, every one a flat slab of one colour until now - and mat.brick
   and mat.block exist precisely because brick and block have a pattern; a
   flat rectangle of brick-coloured paint is not brick.

   These are page-wide singletons, so this costs one texture pair each and
   not one draw call: the buildings already carry their own mesh for the
   raycast, and nothing new is added to the scene. mat.part is deliberately
   left flat - it is used on thirty-odd small parts at wildly different
   scales, where a repeat that suits one suits none of the others. */
for (const [key, pattern, rep] of [
  ['wall', 'panel', 3], ['brick', 'brick', 6], ['block', 'block', 5],
]) {
  const m2 = mat[key];
  const { map, normalMap } = surfaceMaps('#' + m2.color.getHexString(), pattern);
  m2.map = map.clone(); m2.map.repeat.set(rep, rep); m2.map.needsUpdate = true;
  if (normalMap) {
    m2.normalMap = normalMap.clone();
    m2.normalMap.repeat.set(rep, rep); m2.normalMap.needsUpdate = true;
    m2.normalScale = new THREE.Vector2(.7, .7);
  }
  // the map carries the colour now, so the tint must not double it
  m2.color.setHex(0xffffff);
  m2.needsUpdate = true;
}

/* The geometry cache: identical box dimensions share ONE BufferGeometry
   (a hall's fence posts alone repeat a size dozens of times). Shared
   geometries are marked and never disposed on teardown - disposeOf()
   below is the one legal teardown path. */
const geoCache = new Map();
function boxGeo(w, h, d) {
  const k = w + '|' + h + '|' + d;
  let g2 = geoCache.get(k);
  if (!g2) {
    g2 = new THREE.BoxGeometry(w, h, d);
    g2.userData.shared = true;
    geoCache.set(k, g2);
  }
  return g2;
}
const sphereGeoCache = new Map();
function sphereGeo(r, seg, rings) {
  const k = r + '|' + seg + '|' + rings;
  let g2 = sphereGeoCache.get(k);
  if (!g2) {
    g2 = new THREE.SphereGeometry(r, seg, rings);
    g2.userData.shared = true;
    sphereGeoCache.set(k, g2);
  }
  return g2;
}
// materials get the same shared/unshared split as geometry above: the
// `mat` table (and anything else marked userData.shared) is a page-wide
// singleton and must survive; a sim or an avatar builds its OWN fresh
// materials (and, for canvas-based ones, their own textures) every time
// it is entered/placed, and those are exactly what a teardown should free
const MAT_MAPS = ['map', 'normalMap', 'emissiveMap', 'roughnessMap',
  'metalnessMap', 'alphaMap', 'aoMap', 'bumpMap'];
function disposeOf(root) {
  root.traverse((o) => {
    if (o.geometry && !o.geometry.userData?.shared) o.geometry.dispose();
    // a label sprite leaves labelSet HERE, not when labelStep next notices
    // it is orphaned: a sprite inside a removed-but-intact group keeps its
    // parent, so every view's signs used to stay in the set forever, each
    // one scored, positioned and scaled again every frame (+328 sprites per
    // region->campus->hall->walk->sim->resto->region cycle, never freed)
    if (o.isSprite && o.userData.lbl) {
      const i = labelSet.indexOf(o);
      if (i >= 0) labelSet.splice(i, 1);
      if (labelFocus === o) labelFocus = null;
      lblTexRelease(o.userData.lbl.texKey);
      o.material.dispose();          // its map is the shared texture, released above
      return;
    }
    // a room or mast light leaves roomLights HERE, for the same reason a
    // label sprite leaves labelSet here: the list is walked by the quality
    // ladder, and a list that keeps every light every torn-down hall and
    // sim yard ever built grows without bound and re-shows lights that are
    // no longer in the scene
    if (o.isLight) {
      const li = roomLights.indexOf(o);
      if (li >= 0) roomLights.splice(li, 1);
      o.dispose?.();
      return;
    }
    if (!o.material) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m || m.userData?.shared) continue;
      for (const k of MAT_MAPS) m[k]?.dispose?.();
      m.dispose();
    }
  });
}
function box(w, h, d, m, x, y, z, group, shadow = true) {
  const b = new THREE.Mesh(boxGeo(w, h, d), m);
  b.position.set(x, y, z);
  b.castShadow = shadow; b.receiveShadow = true;
  group.add(b); return b;
}

/* A stand-in for a Group that collects geometry instead of hanging meshes.

   Everything that draws into the scene here does it by handing a mesh to a
   parent's .add(), which is what makes a recipe like PROPS.ladder - eight
   boxes - cost eight draw calls wherever it is used. Hand it one of these
   instead and the same recipe, unchanged, contributes eight geometries to a
   pool keyed by material, which flushParts() then merges into one mesh per
   material. The recipe does not know the difference and does not have to:
   the cost is decided by the parent it is given, not by how it is written.

   It takes the mesh's OWN matrix, so a recipe that rotates or scales a
   piece (PROPS.mixer tilts its drum, PROPS.wheelbarrow turns its wheel)
   merges exactly as it draws. The geometry is cloned first because boxGeo()
   hands back a page-wide shared box - baking a translation into that would
   move every box in the world. */
function partCollector(pool) {
  return { add(...objs) {
    for (const o of objs) {
      if (!o.isMesh) throw new Error('a part collector takes meshes; it was handed a ' + o.type);
      o.updateMatrix();
      const ge = o.geometry.clone().applyMatrix4(o.matrix);
      (pool.get(o.material) ?? pool.set(o.material, []).get(o.material)).push(ge);
    }
  } };
}

/* ------------------------------------------------------- yard props ----- */
const PROPS = {
  sawhorse: (g,x,z) => { box(1.6,.1,.25,mat.wood,x,.75,z,g);
    for (const dx of [-.65,.65]) { box(.08,.8,.5,mat.wood,x+dx,.4,z,g); } },
  wheelbarrow: (g,x,z) => { box(.9,.35,.6,mat.metal,x,.45,z,g);
    box(.06,.5,.06,mat.metal,x+.6,.3,z-.2,g); box(.06,.5,.06,mat.metal,x+.6,.3,z+.2,g);
    const wheel = new THREE.Mesh(new THREE.TorusGeometry(.2,.07,8,20), mat.part);
    wheel.position.set(x-.5,.2,z); wheel.castShadow = true; g.add(wheel); },
  mixer: (g,x,z) => { box(1,.7,.8,mat.metal,x,.35,z,g);
    const drum = new THREE.Mesh(new THREE.CylinderGeometry(.45,.3,.9,14), mat.cone);
    drum.rotation.z = .7; drum.position.set(x,.95,z); drum.castShadow = true; g.add(drum); },
  cone: (g,x,z) => { const c = new THREE.Mesh(new THREE.ConeGeometry(.28,.7,12), mat.cone);
    c.position.set(x,.35,z); c.castShadow = true; g.add(c);
    box(.55,.05,.55,mat.cone,x,.02,z,g,false); },
  ladder: (g,x,z) => { for (const dx of [-.28,.28]) box(.07,2.6,.07,mat.metal,x+dx,1.3,z,g);
    for (let i=0;i<6;i++) box(.6,.05,.05,mat.metal,x,.3+i*.42,z,g,false); },
  toolbox: (g,x,z) => { box(.8,.45,.45,mat.steel,x,.25,z,g); },
  rebar: (g,x,z) => { for (let i=0;i<5;i++)
    box(.05,.05,2.4,mat.metal,x+i*.09,.1+i*.02,z,g,false); },
  generator: (g,x,z) => { box(1.2,.9,.8,mat.part,x,.45,z,g);
    box(.1,.5,.1,mat.metal,x+.4,1.1,z,g,false); },
  signStand: (g,x,z) => { box(.08,1.5,.08,mat.metal,x,.75,z,g);
    box(.9,.6,.06,mat.post,x,1.5,z,g,false); },
  brickPallet: (g,x,z) => { box(1.1,.12,1.1,mat.wood,x,.06,z,g,false);
    box(.95,.55,.95,mat.brick,x,.42,z,g); },
  blockPallet: (g,x,z) => { box(1.1,.12,1.1,mat.wood,x,.06,z,g,false);
    box(.95,.6,.95,mat.block,x,.45,z,g); },
};

/* ---------------------------------------------------------- the hall ---- */
let hallGroup = null, beacons = [], floors = [], roomRects = [], curRoom = null;
/* STEP-EPISODE BEGIN: the door placards of the hall being walked, and the placard panel that is open */
let placardBoards = [], placardOpen = null;
/* STEP-EPISODE END */
// The hall's own solid fabric: shell walls and partition segments, as
// axis-aligned rectangles in the hall's frame (a hall is not turned). Built
// from the SAME runs that are drawn, so there is no opening you can see and
// cannot use, and none you can use and cannot see.
let hallSolids = [];
let cribCount = 0;
// what the hall standing in the view costs the renderer, counted by
// priceHall() as the last act of building it
let hallCost = null;

/* ------------------------------------------------------- the tool crib --- */
// The toolroom registry hangs a district's twelve tools on a pegboard in
// every hall's tools room. Shapes are schematic render kinds the registry
// declares; clicking the board opens the crib and its deterministic drill.
/* One tool's shape, in its own frame, ALREADY CARRYING ITS COLOUR.

   Each of the twelve tools on a crib board wears the hue its registry entry
   declares, and a hue used to mean a material of its own, so a pegboard cost
   twelve draw calls - in every one of the 111 halls, whether or not anybody
   ever opened the crib. The colour is a vertex attribute now, so the twelve
   shapes merge into one mesh wearing one shared material and the board costs
   one. The hue on the peg is the registry's, unchanged; only where it is
   stored moved, from a material to the vertices. */
function toolGeo(tl) {
  /* Each render kind is drawn as the tool a reader would pick off the
     board - a handle, a head, a working end - not a single block. The
     registry's hue goes where a real crib puts it: on the grip, the case or
     the body a trade colour-codes; the working steel stays steel and the
     rubber stays black. Pieces are laid out in a FACE frame (x across the
     board, y up, z out toward the reader) and the finished tool is turned
     once to hang on the board, which faces -x. Still one merged geometry per
     tool and one mesh per board: the parts only add triangles. */
  const col = new THREE.Color().setHSL(tl.hue / 360, .5, .55);
  const STEEL = new THREE.Color(0xaab3b7), GRIP = new THREE.Color(0x1f2225),
        LCD = new THREE.Color(0x8fc9b8), LEAD = new THREE.Color(0xb23a2e);
  const parts = [];
  const put = (geo, c, x = 0, y = 0, z = 0, rx = 0, rz = 0) => {
    if (rx) geo.rotateX(rx);
    if (rz) geo.rotateZ(rz);
    geo.translate(x, y, z);
    const n = geo.attributes.position.count, arr = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { arr[i * 3] = c.r; arr[i * 3 + 1] = c.g; arr[i * 3 + 2] = c.b; }
    geo.setAttribute('color', new THREE.BufferAttribute(arr, 3));
    parts.push(geo);
  };
  const B = (w, h, d) => new THREE.BoxGeometry(w, h, d);
  // low segment counts on purpose: twelve tools hang in every hall, the
  // board casts a shadow (so every triangle is paid twice) and a hall view
  // is held to a triangle ceiling in web/eval_scene.mjs
  const C = (r0, r1, h, seg = 6) => new THREE.CylinderGeometry(r0, r1, h, seg);
  switch (tl.shape) {
    case 'bar':      // pry bar / level: steel shaft, sleeved grip, chisel end
      put(C(.018, .018, .40), STEEL, 0, .02, 0);
      put(C(.027, .027, .17), col, 0, -.11, 0);
      put(C(.03, .03, .012), GRIP, 0, -.2, 0);
      put(new THREE.ConeGeometry(.018, .07, 4), STEEL, 0, .255, 0);
      break;
    case 'blade':    // trowel / knife / gauge: steel blade, ferrule, handle
      put(B(.13, .19, .012), STEEL, 0, .07, 0);
      put(new THREE.ConeGeometry(.065, .08, 4), STEEL, 0, .205, 0, 0, 0);
      put(C(.018, .018, .03), STEEL, 0, -.04, 0);
      put(C(.024, .02, .13), col, 0, -.12, 0);
      break;
    case 'cyl':      // driver / punch / gun: coloured body, rubber grip, steel tip
      put(C(.034, .034, .2), col, 0, .03, 0);
      put(C(.038, .038, .12), GRIP, 0, -.13, 0);
      put(C(.012, .012, .08), STEEL, 0, .17, 0);
      put(new THREE.ConeGeometry(.012, .04, 4), STEEL, 0, .23, 0);
      break;
    case 'cone':     // plumb bob on its line: point down, knurled cap, string
      put(new THREE.ConeGeometry(.06, .2, 8), col, 0, -.06, 0, Math.PI);
      put(C(.045, .06, .05, 8), STEEL, 0, .065, 0);
      put(C(.004, .004, .14, 3), GRIP, 0, .16, 0);
      break;
    case 'meter': {  // meter in its rubber boot: display, rotary dial, two leads
      put(B(.17, .27, .08), GRIP, 0, 0, 0);
      put(B(.14, .24, .012), col, 0, 0, .042);
      put(B(.1, .07, .006), LCD, 0, .065, .05);
      put(C(.035, .035, .012, 8), GRIP, 0, -.04, .05, Math.PI / 2);
      put(B(.006, .03, .004), STEEL, 0, -.03, .058);
      for (const [x, c] of [[-.04, LEAD], [.04, GRIP]]) put(C(.008, .008, .13, 4), c, x, -.2, .01);
      break;
    }
    case 'case':     // hard case: shell, parting line, carry handle, latches
      put(B(.3, .2, .12), col, 0, 0, 0);
      put(B(.305, .012, .125), GRIP, 0, .03, 0);
      put(B(.14, .022, .03), GRIP, 0, .135, 0);
      for (const x of [-.06, .06]) put(B(.02, .035, .02), GRIP, x, .115, 0);
      for (const x of [-.1, .1]) put(B(.035, .04, .012), STEEL, x, .03, .066);
      break;
    case 'coil':     // reel of line / tape / sling: coil, hub, winding handle
      put(new THREE.TorusGeometry(.12, .035, 6, 12), col, 0, 0, 0);
      put(C(.06, .06, .05, 8), GRIP, 0, 0, 0, Math.PI / 2);
      put(C(.01, .01, .06, 4), STEEL, 0, 0, .05, Math.PI / 2);
      put(B(.1, .02, .02), GRIP, .04, 0, .08);
      break;
    case 'hook':     // shackle / clamp / puller: bow, legs, screw pin across
      put(new THREE.TorusGeometry(.075, .018, 6, 8, Math.PI), col, 0, 0, 0);
      for (const x of [-.075, .075]) put(C(.018, .018, .09), col, x, -.045, 0);
      put(C(.014, .014, .21), STEEL, 0, -.1, 0, 0, Math.PI / 2);
      put(new THREE.SphereGeometry(.024, 6, 4), STEEL, .11, -.1, 0);
      break;
    default: {       // wrench: open jaw, dipped grip, box-end ring
      put(B(.034, .26, .014), STEEL, 0, 0, 0);
      put(B(.046, .15, .024), col, 0, -.03, 0);
      put(B(.09, .03, .018), STEEL, 0, .135, 0);
      for (const x of [-.035, .035]) put(B(.02, .07, .018), STEEL, x, .18, 0);
      put(new THREE.TorusGeometry(.034, .012, 4, 8), STEEL, 0, -.16, 0);
    }
  }
  const geo = mergeGeometries(parts);
  parts.forEach((ge) => ge.dispose());
  if (!geo) throw new Error('tool ' + tl.id + ': its parts did not merge');
  geo.rotateY(-Math.PI / 2);    // face frame -> the board's frame
  geo.userData.parts = parts.length;
  return geo;
}
function buildCrib(h, rx, rz, rw, rd) {
  const dk = h.district, crib = D.tools.cribs[dk];
  const bw = Math.max(2.4, Math.min(rd - 1.2, 4.2));
  const bx = rx + rw / 2 - .32;
  const board = box(.1, 1.7, bw, mat.part, bx, 1.5, rz, hallGroup);
  board.userData.crib = dk;
  beacons.push(board);
  box(.06, .08, bw, mat.post, bx - .06, 2.38, rz, hallGroup, false);  // rail
  // the twelve pegs merge into ONE mesh: see toolGeo() on where the hue went
  const pegs = crib.tools.map((tl, i) => {
    const row = i % 2, col = (i - row) / 2;
    const ge = toolGeo(tl);
    ge.applyMatrix4(new THREE.Matrix4().makeRotationX(.1).setPosition(
      bx - .16, row ? 1.02 : 1.9, rz - bw / 2 + (col + .5) * bw / 6));
    return ge;
  });
  /* One material for all twelve, and a HALL-OWNED one: the shared `mat`
     table is a vocabulary other packs are held to (kit/test.mjs asserts
     its own materials list is exactly that table), and a pegboard is not
     a word in it. It is left unmarked, so disposeOf() frees it with the
     hall, like the wainscots and luminaires around it. */
  const peg = new THREE.Mesh(mergeGeometries(pegs),
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .45,
                                     metalness: .35 }));
  pegs.forEach((ge) => ge.dispose());
  peg.castShadow = true; hallGroup.add(peg);
  // the crib chest below the board, and its check-out counter
  const chest = box(.8, .62, 1.1,
    new THREE.MeshStandardMaterial({ color: 0x8a2f22, roughness: .6 }),
    bx - .6, .69, rz - bw / 2 - .2, hallGroup);
  chest.userData.crib = dk;
  beacons.push(chest);
  box(.84, .03, 1.14, mat.metal, bx - .6, 1.02, rz - bw / 2 - .2, hallGroup, false);
  const lab = label(crib.name, D.tools.drill.name + ' · ' + crib.tools.length,
    .5, { kind: 'crib' });
  lab.position.set(bx - .6, 2.85, rz); hallGroup.add(lab);
  cribCount++;
  return { wall: 'right', z0: rz - bw / 2 - .75, z1: rz + bw / 2 };   // board and chest
}


/* ------------------------------------------------------ the room props ----
   props/registry/props.json declares twenty-nine props - benches, boards,
   racks, bins, stands, seats and five safety fixtures - each a recipe of
   boxes and cylinders with a triangle count, a material the page already
   builds, a layout (which partition it stands against, how much wall it
   takes, how many a room may hold) and a rule for which rooms get it. A
   strand prop stands in a room because a word it declares appears in that
   room's own purpose line; the registry did that derivation and ships the
   result as by_strand. A safety fixture stands in a room because that
   room's own conditions record names protective equipment the fixture
   holds - the same condOf() record the door placard is drawn from. The
   pack had been declared and never drawn.

   A hall interior is draw-call bound, so every pooled prop in the hall -
   all eleven rooms - merges into ONE mesh per material through the same
   flushParts() the campus uses, and each safety-fixture type is one
   InstancedMesh however many rooms hold it. Pooling per room would have
   multiplied those calls by eleven. Floor-standing props register with
   wallRect() so the walker cannot pass through them; wall-mounted ones
   hang above nothing a walker occupies. Nothing here is raycast and
   nothing here moves, so nothing earns a mesh of its own. */
/* DRESSING BEGIN (wave 16 B1): ROOM HEADER SIGNS - every room of a hall named over its way in, for ONE draw
   call per hall.

   A room was named by a floating plate at 2.2 m over its middle, which is a label in a diagram. A room in
   a building is named over its door. Each room now carries a header board standing on its front
   partition, over the doorway planDoors() cut in that edge (the one nearest the room's middle) with a
   lintel across the opening, or centred on the partition where that edge has none. The board reads the
   room's own registry label and its strand in this locale, under the room's number in the hall's
   programme - the same number the stencilled door tags use - on a tab in the district's hue.

   Eleven boards would be eleven materials. They are one: every board's face is a cell of one canvas
   atlas painted at the device tier's width, every face is a quad in ONE merged geometry with its own
   cell's UVs, and both faces of a board are drawn so it reads from either side. The board backs and the
   lintels are mat.metal and pool with the benches. These are boards, not label sprites: they take no
   part in the declutter and are not counted by __tc3dLabelRects(), so no legibility row moves for them. */
let bdStat = null;
const BD_PART_TOP = .9 + 1.1 / 2;          // the partition slab: centre .9, height 1.1 (buildHall)
function bdHeaderSigns(h, rooms, doors, collector) {
  if (!rooms.length) return { boards: 0, lintels: 0, atlas: 0, tris: 0 };
  const AW = TEX_TIER_PX[texTier] >= TEX_TIER_PX.high ? 1024 : 512, CH = AW / 8;
  const rowsPow2 = 1 << Math.ceil(Math.log2(rooms.length));
  const cv = document.createElement('canvas'); cv.width = AW; cv.height = rowsPow2 * CH;
  const g = cv.getContext('2d');
  const hue = D.districts[h.district].hue;
  const geos = [];
  let lintels = 0;
  rooms.forEach((s, i) => {
    const y0 = i * CH;
    g.fillStyle = `hsl(${hue} 30% 14%)`; g.fillRect(0, y0, AW, CH);
    g.fillStyle = `hsl(${hue} 58% 46%)`; g.fillRect(0, y0, CH, CH);
    g.fillStyle = '#ffffff'; g.textBaseline = 'middle'; g.textAlign = 'center';
    g.font = `700 ${Math.round(CH * .52)}px ${lblFace('mono')}`;
    g.fillText(String(s.n).padStart(2, '0'), CH / 2, y0 + CH / 2);
    g.textAlign = 'left';
    const room = String(s.r.label), sub = String(D.i18n[loc].strands[s.r.strand] ?? '');
    let fs = Math.round(CH * .44);
    g.font = `700 ${fs}px ${lblFace('display')}`;
    while (fs > 10 && g.measureText(room).width > AW - CH * 1.25) { fs--; g.font = `700 ${fs}px ${lblFace('display')}`; }
    g.fillText(room, CH * 1.2, y0 + CH * .38);
    let ss = Math.round(CH * .24);
    g.fillStyle = '#c3ccd0'; g.font = `${ss}px ${lblFace('body')}`;
    while (ss > 8 && g.measureText(sub).width > AW - CH * 1.25) { ss--; g.font = `${ss}px ${lblFace('body')}`; }
    g.fillText(sub, CH * 1.2, y0 + CH * .78);
    // where the board stands: over the opening in the room's front edge nearest its middle
    const zF = s.rz - s.rd / 2;
    const cuts = (doors.get('z@' + zF.toFixed(2)) || [])
      .filter(([a, b]) => a >= s.rx - s.rw / 2 - .01 && b <= s.rx + s.rw / 2 + .01)
      .sort((p, q) => Math.abs((p[0] + p[1]) / 2 - s.rx) - Math.abs((q[0] + q[1]) / 2 - s.rx));
    const cut = cuts[0];
    const x = cut ? (cut[0] + cut[1]) / 2 : s.rx;
    const PW = Math.min(s.rw - .4, 1.9), PH = PW / 8;
    const y = BD_PART_TOP + .06 + PH / 2;
    if (cut) {
      box(cut[1] - cut[0] + .12, .08, .12, mat.metal, x, BD_PART_TOP - .04, zF, collector, false);
      lintels++;
    }
    box(PW + .06, PH + .06, .04, mat.metal, x, y, zF, collector, false);
    const v1 = 1 - y0 / cv.height, v0 = 1 - (y0 + CH) / cv.height;
    for (const side of [-1, 1]) {
      const q = new THREE.PlaneGeometry(PW, PH);
      const uv = q.attributes.uv;
      for (let k = 0; k < uv.count; k++) uv.setY(k, uv.getY(k) > .5 ? v1 : v0);
      if (side < 0) q.rotateY(Math.PI);          // the face toward the hall front reads from the front
      q.translate(x, y, zF + side * .022);
      geos.push(q);
    }
  });
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace; texMip(tex);
  const m = new THREE.Mesh(mergeGeometries(geos), new THREE.MeshStandardMaterial({
    map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: .22, roughness: .55 }));
  geos.forEach((q) => q.dispose());
  m.name = 'bd-room-signs'; m.receiveShadow = false; m.castShadow = false;
  m.userData.boards = rooms.length;
  hallGroup.add(m);
  return { boards: rooms.length, lintels, atlas: AW + 'x' + cv.height,
           tris: m.geometry.index.count / 3 + 12 * (rooms.length + lintels) };
}
// what the hall now stands, priced the way the triangle ceiling counts: every visible drawable's
// triangles, instances multiplied out, read off the scene graph without a frame - so a sweep of all 111
// halls can find the dearest by triangles as priceHall() finds it by draw calls
function bdSceneTris() {
  let t = 0;
  const walk = (o) => {
    if (!o.visible) return;
    if ((o.isMesh || o.isSprite) && o.geometry) {
      const gi = o.geometry.index, gp = o.geometry.attributes.position;
      const n = gi ? gi.count / 3 : (gp ? gp.count / 3 : 0);
      t += o.isInstancedMesh ? n * o.count : n;
    }
    for (const c of o.children) walk(c);
  };
  walk(scene);
  return Math.round(t);
}
window.__tc3dDressing = () => (hallGroup && bdStat ? { ...bdStat, sceneTris: bdSceneTris() } : null);
/* DRESSING END */
const PROP_BY_ID = new Map(D.props.props.map((p) => [p.id, p]));
/* INTERIOR-KIT BEGIN (wave 17): the district pieces resolve through the same lookup */ for (const p of D.interiorKit.pieces) PROP_BY_ID.set(p.id, p); /* INTERIOR-KIT END */
let propPool = null, propInst = null, propStat = null;
const propGeoCache = new Map();
function propMat(name) {
  const m2 = mat[name];
  if (!m2 || !m2.isMaterial)
    throw new Error('prop material ' + name + ' names nothing this page builds');
  return m2;
}
/* A part with count > 1 is one recipe line standing for several: the
   registry gives ONE position and a count, and the page spreads them. Two
   mirror across the axis they sit off (x first, then z); four off centre
   on both x and z mirror across both; a run that starts left of centre
   spreads from -x to +x; anything else stacks up the prop's own height,
   from the stated height toward whichever end of the prop is further.
   The rule is written once, here. */
function propPartAt(q, yBot, yTop) {
  const [x, y, z] = q.at, n = q.count;
  if (n === 1) return [[x, y, z]];
  if (n === 2 && x !== 0) return [[x, y, z], [-x, y, z]];
  if (n === 2 && z !== 0) return [[x, y, z], [x, y, -z]];
  if (n === 4 && x > 0 && z !== 0) return [[x, y, z], [-x, y, z], [x, y, -z], [-x, y, -z]];
  if (x < 0) return Array.from({ length: n }, (_, i) => [x + i * (-2 * x) / (n - 1), y, z]);
  const hh = (q.prim === 'box' ? q.size[1] : q.h) / 2;
  const far = (yTop - y) >= (y - yBot) ? yTop - hh : yBot + hh;
  return Array.from({ length: n }, (_, i) => [x, y + i * (far - y) / (n - 1), z]);
}
// a prop's geometry in its own frame, built once per hall from its
// recipe and checked against the triangle count the registry states
function propGeo(p) {
  let g2 = propGeoCache.get(p.id);
  if (g2) return g2;
  const lay = p.layout, standing = lay.anchor !== 'wall-mounted';
  const yBot = standing ? lay.base_y_m : -p.size_m[1] / 2;
  const yTop = standing ? lay.base_y_m + p.size_m[1] : p.size_m[1] / 2;
  const parts = [];
  for (const q of p.parts) for (const [x, y, z] of propPartAt(q, yBot, yTop)) {
    let ge;
    if (q.prim === 'box') ge = new THREE.BoxGeometry(q.size[0], q.size[1], q.size[2]);
    else if (q.prim === 'cylinder')
      ge = new THREE.CylinderGeometry(q.r, q.r, q.h, q.radial_segments, 1, !q.capped);
    else throw new Error('prop part ' + q.prim + ' is not a primitive this page builds');
    ge.translate(x, y, z); parts.push(ge);
  }
  g2 = mergeGeometries(parts);
  parts.forEach((ge) => ge.dispose());
  const tris = g2.index.count / 3;
  if (tris !== p.tris)
    throw new Error('prop ' + p.id + ' built ' + tris + ' triangles; the registry counts ' + p.tris);
  propGeoCache.set(p.id, g2);
  return g2;
}
/* Stand one room's props. The rectangle is the one buildHall() computed
   for the room; the doorways are the ones its partitions were cut with,
   so a prop never stands across an opening; the benches are the fixture
   benches already registered as solid, so a corner prop never stands in
   one. `ppe` is the room's own conditions record. */
function placeRoomProps(h, r, rx, rz, rw, rd, doors, benches, ppe, inset, reserved) {
  const Pk = D.props;
  const ids = Pk.by_strand[r.strand];
  if (!ids) throw new Error('props registry covers no strand named ' + r.strand);
  // the fixtures the room's own record REQUIRES take their wall first;
  // the furniture its purpose line earns it stands where room is left
  const want = [];
  for (const p of Pk.props) {
    if (p.derive.from !== 'room.conditions.ppe') continue;
    const any = p.derive.ppe_any;
    if (any[0] === '*any*' ? ppe.length > 0 : any.some((x) => ppe.includes(x))) want.push(p.id);
  }
  want.push(...ids);
  /* INTERIOR-KIT BEGIN (wave 17): then the hall's district pieces for this strand, on what wall is left */
  const ikFrom = want.length; want.push(...ikPieces(h, r, rx, rz, rw, rd));
  let ikI = 0, ikW0 = 0, ikS0 = 0;
  /* INTERIOR-KIT END */
  const x0 = rx - rw / 2, x1 = rx + rw / 2, zF = rz - rd / 2, zB = rz + rd / 2;
  const partHalf = .06;      // the partition slabs above are .12 thick
  const seg = { left: runSegments(doors, 'x@' + x0.toFixed(2), zF, zB),
                right: runSegments(doors, 'x@' + x1.toFixed(2), zF, zB) };
  const used = { left: [], right: [] }, corners = [];
  for (const rv of reserved) used[rv.wall].push([rv.z0, rv.z1]);   // the tool crib's wall
  const backDoors = doors.get('z@' + zB.toFixed(2)) || [];
  const sideDoors = { left: doors.get('x@' + x0.toFixed(2)) || [],
                      right: doors.get('x@' + x1.toFixed(2)) || [] };
  const hits = (list, a, b) => list.some(([c, d]) => a < d && b > c);
  const pose = new THREE.Matrix4();
  const stand = (p, x, y, z, ry) => {
    pose.makeRotationY(ry).setPosition(x, y, z);
    /* INTERIOR-KIT BEGIN (wave 17) */ if (ikInto) { ikInto(p, pose); return; } /* INTERIOR-KIT END */
    if (p.merges === 'pooled') {
      const m2 = propMat(p.material);
      (propPool.get(m2) ?? propPool.set(m2, []).get(m2)).push(propGeo(p).clone().applyMatrix4(pose));
    } else if (p.merges === 'instanced') {
      (propInst.get(p.id) ?? propInst.set(p.id, []).get(p.id)).push(pose.clone());
    } else throw new Error('prop ' + p.id + ' asks to merge as ' + p.merges + ', which this page does not grant');
    propStat.drawn++; propStat.tris += p.tris;
    propStat.byProp[p.id] = (propStat.byProp[p.id] ?? 0) + 1;
  };
  for (const pid of want) {
    /* INTERIOR-KIT BEGIN (wave 17) */ if (ikI++ === ikFrom) { ikInto = ikStand; ikW0 = propStat.wanted; ikS0 = propStat.skipped.length; } /* INTERIOR-KIT END */
    const p = PROP_BY_ID.get(pid);
    if (!p) throw new Error('props registry places ' + pid + ' and declares no such prop');
    const lay = p.layout, [sw, sh, sd] = p.size_m, gap = lay.gap_m;
    const wallMounted = lay.anchor === 'wall-mounted';
    let n, placed = 0;
    if (lay.anchor === 'back-corner') n = Math.min(lay.max_per_room, lay.walls.length);
    else {
      // the registry's own count rule, resolved against this room's depth
      const run = rd - 2 * inset - lay.front_clear_m - lay.back_reserve_m;
      n = Math.min(lay.max_per_room, lay.walls.length * Math.max(0, Math.floor((run + gap) / (sw + gap))));
    }
    propStat.wanted += n;
    if (lay.anchor === 'side-wall' || wallMounted) {
      // the front clearance keeps the FLOOR open by a body width; a
      // wall-mounted prop occupies none, so it may hang there. The back
      // reserve is the fixture benches' band and holds for both.
      const band = [zF + inset + (wallMounted ? 0 : lay.front_clear_m),
                    zB - inset - lay.back_reserve_m];
      for (const wall of lay.walls) {
        const left = wall === 'left';
        for (const [c, len] of seg[wall]) {
          // the gap is air BETWEEN pieces; a piece may take a corner or
          // stand at a jamb, where a body width of the doorway still
          // clears it
          let cur = Math.max(c - len / 2, band[0]);
          const hi = Math.min(c + len / 2, band[1]);
          while (placed < n && cur + sw <= hi) {
            const z0 = cur, z1 = cur + sw;
            const clash = used[wall].find(([a, b]) => z0 < b && z1 > a);
            if (clash) { cur = clash[1] + gap; continue; }
            const face = left ? x0 + partHalf : x1 - partHalf;
            const x = wallMounted ? face + (left ? .02 : -.02)
                                  : face + (left ? 1 : -1) * (sd / 2 + .02);
            stand(p, x, wallMounted ? lay.base_y_m : 0, (z0 + z1) / 2, left ? Math.PI / 2 : -Math.PI / 2);
            if (!wallMounted) wallRect(x, (z0 + z1) / 2, sd / 2, sw / 2);
            used[wall].push([z0, z1]); placed++;
            cur = z1 + gap;
          }
        }
      }
    } else if (lay.anchor === 'back-corner') {
      const z = zB - inset - gap - sd / 2;
      const clear = (x) => x - sw / 2 >= x0 + inset && x + sw / 2 <= x1 - inset
        && !benches.some((b) => Math.abs(x - b.u) < sw / 2 + b.hw + BODY_R)
        && !hits(backDoors, x - sw / 2 - BODY_R, x + sw / 2 + BODY_R)
        && !corners.some(([a, b]) => x - sw / 2 < b && x + sw / 2 > a);
      for (const wall of lay.walls) {
        if (placed >= n) break;
        const left = wall === 'left';
        // the corner itself, unless a side doorway opens into it
        const cand = [];
        if (!hits(sideDoors[wall], z - sd / 2 - BODY_R, z + sd / 2 + BODY_R))
          cand.push(left ? x0 + inset + gap + sw / 2 : x1 - inset - gap - sw / 2);
        // else just past each bench, toward the middle of the room
        for (const b of benches)
          cand.push(left ? b.u + b.hw + BODY_R + gap + sw / 2 : b.u - b.hw - BODY_R - gap - sw / 2);
        const x = cand.find(clear);
        if (x === undefined) {
          propStat.skipped.push({ prop: pid, room: r.strand, why: 'no clear back corner' });
          continue;
        }
        stand(p, x, 0, z, Math.PI);
        wallRect(x, z, sw / 2, sd / 2);
        corners.push([x - sw / 2, x + sw / 2]); placed++;
      }
    } else throw new Error('prop anchor ' + lay.anchor + ' is not one this page resolves');
    if (placed < n && lay.anchor !== 'back-corner')
      propStat.skipped.push({ prop: pid, room: r.strand, why: (n - placed) + ' of ' + n + ' found no solid wall run' });
  }
  /* INTERIOR-KIT BEGIN (wave 17) */ ikIslands(h, rx, rz, rw, rd, doors, inset, want.slice(ikFrom)); ikEnd(ikFrom < want.length, ikW0, ikS0); /* INTERIOR-KIT END */
}
// the whole hall's props: one merged mesh per material, one InstancedMesh
// per safety fixture, all owned by the hall group and freed with it
function flushProps(g) {
  propStat.pooledCalls = flushParts(propPool, g).length;
  for (const [pid, mats] of propInst) {
    const p = PROP_BY_ID.get(pid);
    const im = new THREE.InstancedMesh(propGeo(p).clone(), propMat(p.material), mats.length);
    mats.forEach((m, i) => im.setMatrixAt(i, m));
    im.instanceMatrix.needsUpdate = true;
    im.castShadow = true; im.receiveShadow = true;
    im.userData.prop = pid;
    g.add(im);
    propStat.instancedCalls++;
  }
  propInst.clear();
  for (const ge of propGeoCache.values()) ge.dispose();  // clones went to the pool and the instances
  propGeoCache.clear();
}
/* INTERIOR-KIT BEGIN (wave 17) */
__INTERIOR_KIT_JS__
/* INTERIOR-KIT END */
/* EXTERIOR-KIT BEGIN (wave 17) */
__EXTERIOR_KIT_JS__
/* EXTERIOR-KIT END */
/* SCENE-KIT BEGIN (wave 17) */
__SCENE_KIT_JS__
/* SCENE-KIT END */
/* CUSTOM-SPACE-WALK BEGIN */
__SPACES_JS__
/* CUSTOM-SPACE-WALK END */
// the hall's own price, and the ceiling it was held to - both read, neither
// typed: the ceiling comes out of web/eval_scene.mjs at build time
window.__tc3dHall = () => hallCost && { ...hallCost, by: { ...hallCost.by } };
window.__tc3dProps = () => {
  if (!hallGroup || !propStat) return null;
  return { slug: propStat.slug, rooms: propStat.rooms, wanted: propStat.wanted,
           drawn: propStat.drawn, tris: propStat.tris,
           byProp: { ...propStat.byProp }, skipped: propStat.skipped.slice(),
           pooledCalls: propStat.pooledCalls, instancedCalls: propStat.instancedCalls,
           drawCallsAdded: propStat.pooledCalls + propStat.instancedCalls,
           declared: { per_hall: D.props.budget.per_hall,
                       self_imposed: D.props.budget.self_imposed } };
};

/* ---------------------------------------------- the three training levels ---
   Every hall teaches every one of its eleven strands at three levels -
   level 0 fundamentals, level 40 applied, level 80 mastery - and
   D.strandmods has carried them since the pack was built. They were
   readable in one panel and standing nowhere in the building: a learner
   could walk the whole hall without meeting the ladder they are on.

   The rungs are read out of the registry, not restated here, and they are
   read ONCE for the building because all eleven strands agree on them.
   That agreement is the thing that makes a hall-wide ladder a fact rather
   than a summary, so it is checked rather than assumed: if the strands ever
   stop agreeing, this throws and the page does not open with a ladder that
   is true of only one strand. */
const TIER_LADDER = (() => {
  const rungs = Object.entries(D.strandmods).map(([st, m]) =>
    [st, m.samples.map((x) => x.level + ':' + x.tier).join(' | ')]);
  const one = new Set(rungs.map(([, r]) => r));
  if (one.size !== 1)
    throw new Error('D.strandmods: the strands do not agree on one ladder, so a '
      + 'hall-wide one would be a guess - '
      + rungs.map(([st, r]) => st + ' = ' + r).join('; '));
  return D.strandmods[rungs[0][0]].samples.map((x) => ({ level: x.level, tier: x.tier }));
})();

/* ------------------------------------------ what a hall costs to draw ---
   Eleven of the 111 halls shipped over the draw-call ceiling and every
   check in the bundle was green, because the only thing that measures draw
   calls is web/eval_scene.mjs - a browser, a served page, an opt-in run -
   and it had only ever measured D.halls[0]. Ironworkers costs 164 and sits
   almost exactly at the median, so it reported comfortable headroom while
   bricklayers, the hall a visitor with no ?hall= actually landed on, cost
   238. A budget checked against the median case is not a budget.

   The page prices itself now, while it builds, against the SAME ceiling the
   eval scores it with - D.budget.hall_draw_calls, read out of
   web/eval_scene.mjs by the builder rather than typed here. Measured in
   this scene, a hall view's `renderer.info.render.calls` tracks the number
   of VISIBLE drawables standing in it one for one, plus the one the
   backdrop costs (bricklayers: 141 calls over 140 drawables; ironworkers:
   118 over 117), so counting them is not a model of the cost, it is the
   cost.

   Two deliberate choices:

   * It counts the whole SCENE, not just the hall group, because that is
     what the eval scores: the hall stands on a ground plane and under a
     sky, and those draw too.
   * It counts a sign whether or not the field-of-vision pass has hidden it
     yet, so the figure is what the hall CAN draw, never less. That makes
     it an over-count against a measured frame, which is the safe
     direction for a ceiling to be wrong in.

   And it FAILS CLOSED. A hall over its budget throws and does not open,
   rather than opening and being found out by a browser run somebody may
   not make. That is the whole lesson of the breach this replaces. */
function priceHall(sg) {
  const by = { mesh: 0, instanced: 0, sprite: 0 };
  const drawn = (o) => o.isInstancedMesh || o.isSprite || o.isMesh;
  // a whole subtree's drawables, IGNORING the visible flags inside it -
  // used only for the two advisor bodies, which are swapped per frame
  const sub = (o) => {
    let k = drawn(o) ? 1 : 0;
    for (const c of o.children) k += sub(c);
    return k;
  };
  const swaps = [];
  let total = 0, inHall = 0;
  const walk = (o, hall) => {
    if (!o.visible) return;
    const mine = hall || o === hallGroup;
    if (o.userData.advisor) {
      /* An advisor carries two bodies and a name plate and draws exactly
         one body, whichever advisorProximity() picked this frame. Price it
         at its stand-in, and remember what the rigged body would add; the
         dearest ADV_DETAIL_MAX of those are added back below, because that
         is the most the cap can ever show at once. Counting the flags as
         they stand here would price whatever the last frame happened to
         choose, which is not a budget. */
      const p = sub(o.userData.proxy), b = sub(o.userData.body);
      const rest = sub(o) - p - b;             // the plate over their head
      total += p + rest; if (mine) inHall += p + rest;
      by.mesh += p; by.sprite += rest;
      swaps.push(b - p);
      return;
    }
    if (o.isInstancedMesh) { by.instanced++; total++; if (mine) inHall++; }
    else if (o.isSprite) { by.sprite++; total++; if (mine) inHall++; }
    else if (o.isMesh) { by.mesh++; total++; if (mine) inHall++; }
    for (const c of o.children) walk(c, mine);
  };
  walk(scene, false);
  /* What the hall costs when somebody walks up to its advisors. It is a
     SWAP, not an addition - the stand-in priced above hides as the rigged
     body shows - so it is stated on its own line rather than folded into
     the figure the ceiling is about.

     It is reported and NOT held to the ceiling, and that is a deliberate,
     stated limit of this budget rather than an oversight. The 157 calls
     the ceiling is derived from were measured on the orbit view that
     web/eval_scene.mjs scores, where every advisor wears its stand-in;
     holding the walk-up peak to a number measured without it would be
     inventing a ceiling rather than reading one. What the cap above does
     buy is that this figure is now BOUNDED and computable at all: before
     it, every advisor in the building could be drawn in full at once. */
  swaps.sort((a, b2) => b2 - a);
  const peak = total + swaps.slice(0, ADV_DETAIL_MAX).reduce((a, b2) => a + b2, 0);
  const ceiling = D.budget.hall_draw_calls;
  if (total > ceiling)
    throw new Error('hall ' + sg + ' stands ' + total + ' drawables in the view and '
      + D.budget.from + ' holds the hall view to ' + ceiling + ' draw calls'
      + ' (' + inHall + ' of them are the hall itself). A hall over its budget does'
      + ' not open: merge or instance what is being drawn per item.');
  return { slug: sg, drawCalls: total, hall: inHall, walkPeak: peak,
           advisorsAtDetail: ADV_DETAIL_MAX, by,
           ceiling, measuredBaseline: D.budget.hall_calls_measured,
           from: D.budget.from };
}

/* WHERE A PPE BOARD HANGS, AND HOW BIG IT IS.

   Both were a floating banner's numbers and neither survived being looked
   at. The placard hung at 1.62 m on a 1.1 m partition - above the wall it
   was supposed to be fixed to, with clear air under it - at a scale that
   made a seven-item list 14.4 metres wide in the world. Standing at eye
   level in the aisle you did not see a board at a door; you saw two
   ribbons of text crossing the whole building.

   A board is a board: it hangs ON the partition, its head at reading
   height, and it is the size a board is. `BOARD_SCALE` is set from the
   two ends of the real range, measured off the built page rather than
   estimated: the longest list in the network - eleven items, in one room
   of one hall - stands 1.05 m tall, so its foot lands at 0.50 m and stays
   clear of the 0.35 m slab; the commonest board, two items in 323 rooms,
   is 0.62 m wide and 0.28 m tall.

   Heads align at BOARD_HEAD_M because signs on a wall line up at their
   tops. That does NOT buy a metre of clear air under the room plate
   above, and an earlier draft of this comment claimed it did: the room
   plate hangs at 2.20 m and the widest one measured reaches down to about
   1.81 m, so the gap is nearer 0.26 m, and it closes further on a long
   room name. The separation that decides whether these two signs collide
   is the one on SCREEN, not the one in the world, because labelStep()'s
   clamp rescales both - which is why it is measured by the `hall-eye` row
   in web/eval_scene.mjs and not asserted here. */
const BOARD_SCALE = .14;
const BOARD_HEAD_M = 1.55;

function buildHall(sg) {
  if (tqSt) { tqSt.dispose(); tqSt = null; tqAt = null; }   // its panel goes with the hall it stood in
  if (hallGroup) { scene.remove(hallGroup); disposeOf(hallGroup); }
  hallGroup = new THREE.Group(); beacons = []; floors = []; roomRects = []; curRoom = null;
  /* STEP-EPISODE BEGIN */ placardBoards = []; placardOpen = null; /* STEP-EPISODE END */
  hallSolids = [];
  // Every material this hall builds for itself - wall faces, wainscots,
  // floors, luminaires - is deliberately left UNMARKED, because
  // userData.shared is what disposeOf() checks before it frees something.
  // An explicit list of them would be a second copy of a fact the traverse
  // already has, and the two could drift; the contract is the absence of
  // the mark, and web/test_3d.mjs asserts that rather than a list.
  // the room lights go with the hall; the ladder re-reads this list rather
  // than walking the scene graph looking for point lights
  roomLights = [];
  _rlDirty = true;          // a new hall re-evaluates even from a still camera
  hallGroup.name = 'tc-hall-' + sg;
  cribCount = 0;
  const h = D.halls.find(x => x.slug === sg);
  const hue = D.districts[h.district].hue;
  const W = 12 * U, DEP = h.depth * U;
  /* The shed's clear height, and everything hung off it.

     It used to be 3.2 in every hall, which is where the number 3.2 stopped
     being a height and became a habit: a rigging loft, a hoistway trainer
     and a climbing tower all stood under the same 2.6 m of clear air as a
     records room. `clear` is derived per hall at build time from the
     fixtures the trade's OWN focus line earned it - see clear_height() in
     the builder - so it is read here, never defaulted: a hall that shipped
     without one is a broken build, not a 3.2 m fallback. */
  if (typeof h.clear !== 'number')
    throw new Error('D.halls[' + sg + '].clear: no eaves height reached the page. '
      + 'It is derived at build time from the fixtures this trade earned.');
  const HT = h.clear, EAVE = .35 + HT;     // slab top is .35
  const cx = (x) => x - W/2, cz = (z) => z - DEP/2;   // centre the building

  // slab and perimeter (front face open).
  //
  // The shell used to be three boxes of mat.wall - one flat colour, the
  // same in all 111 halls, in a world whose FLOORS had twenty-two finishes.
  // The shell now wears the wall the hall's own busiest room wears (the
  // practice bay, which is where a trade's hazards actually show up), so a
  // foundry is brick-faced to the eaves and a cleanroom is coved white.
  const wallRec = D.walls[h.slug];
  const shellW = D.wallCat[wallRec.procedure.wall];
  const shellMat = wallMat(shellW, W / U * 2, HT);
  box(W + .6, .35, DEP + .6, mat.slab, 0, .17, 0, hallGroup);
  box(W, HT, .25, shellMat, 0, .35 + HT / 2, cz(DEP), hallGroup);          // back
  box(.25, HT, DEP, shellMat, cx(0), .35 + HT / 2, 0, hallGroup);          // left
  box(.25, HT, DEP, shellMat, cx(W), .35 + HT / 2, 0, hallGroup);          // right
  // the shell is solid: the walker used to be held in a box 3 m wider than
  // the building on each side, so the side walls were scenery
  wallRect(0, cz(DEP), W / 2, .125);
  wallRect(cx(0), 0, .125, DEP / 2);
  wallRect(cx(W), 0, .125, DEP / 2);
  // the wainscot: the band at the height the work actually reaches. It is
  // the part of a working wall that gets hit, and leaving it off is most of
  // why a rendered room reads as a rendering.
  if (shellW.wainscot_m > 0) {
    const wsMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(shellW.wainscot), roughness: .8 });
    const wy = .35 + shellW.wainscot_m / 2;
    for (const b of [
      box(W - .02, shellW.wainscot_m, .06, wsMat, 0, wy, cz(DEP) - .16, hallGroup, false),
      box(.06, shellW.wainscot_m, DEP - .02, wsMat, cx(0) + .16, wy, 0, hallGroup, false),
      box(.06, shellW.wainscot_m, DEP - .02, wsMat, cx(W) - .16, wy, 0, hallGroup, false),
    ]) b.userData.wainscot = true;
  }
  // district fascia over the open front
  const fascia = new THREE.Mesh(boxGeo(W + .8, .55, .5),
    new THREE.MeshStandardMaterial({
      color: new THREE.Color().setHSL(hue/360, .55, .5), roughness: .5 }));
  fascia.position.set(0, EAVE + .05, cz(0)); fascia.castShadow = true;
  hallGroup.add(fascia);
  const sign = label(h.name, D.i18n[loc].districts[h.district], 1.35,
    { kind: 'hall', hue: D.districts[h.district].hue });
  sign.position.set(0, EAVE + 1.55, cz(0)); hallGroup.add(sign);
  /* THE HALL'S OWN BUILDING (wave 7b). The hall used to stand as three
     walls and an open top - one big shed with strips inside, the same shed
     for all 111 trades. It now wears its AUTHORED archetype (web/hallkit.py,
     unique on its campus): cladding on the three closed faces and a header
     over the open front, glazing, roll-up doors on the side walls sized to
     the plant the trade moves, an entrance canopy, the union's name on the
     facade, a roof form with its rooftop plant, and a yard kit for the
     trades that work outside. Two merged meshes and one sign: the shell,
     and the roof - drawn as a CUTAWAY from an orbit above the eaves (so
     the rooms stay readable, as a section drawing is) and whole from eye
     level, where a walker stands under it. */
  const hkOut = [], hkTop = [];
  const hkB = hkShell(h.arch, W, DEP, EAVE, 1, (part, c, w, hh, d2, x, y, z, rx, rz) =>
    (part === 'roof' ? hkTop : hkOut).push(hkBoxGeo(c, w, hh, d2, x, y, z, rx, rz)));
  for (const [list, nm] of [[hkOut, 'hk-shell'], [hkTop, 'hk-roof']]) {
    const m = new THREE.Mesh(mergeGeometries(list), hkMat());
    list.forEach((ge) => ge.dispose());
    m.name = nm; m.castShadow = true; m.receiveShadow = true; hallGroup.add(m);
    if (nm === 'hk-roof') { hkRoof = m; m.userData.cut = hkB.top + 1.5; }
  }
  const hkS = hkSign(h.name, Math.min(W * .45, 16), Math.min(1.8, (EAVE - hkB.headY) * .7));
  hkS.position.set(0, (EAVE + hkB.headY) / 2, cz(0) - .36); hkS.rotation.y = Math.PI;
  hallGroup.add(hkS);
  // what a walker bumps into outside: the portal posts and the yard kit
  if (h.arch.canopy === 'portal')
    for (const sx of [-1, 1]) wallRect(sx * ((9 * W / 36 + 2) / 2 - .3), cz(0) - 3.3, .3, .3);
  if (h.arch.yard) wallRect(W / 2 + 7, DEP * .15, 6, 2.6);

  /* Roof trusses across the span, and lit strips along the side walls.

     A truss every six metres and a lamp under it is a cost that grows with
     the building: the 12-unit halls hang six of each and the 16-unit halls
     eight, so the roof alone was worth eight draw calls of difference
     between the shallowest hall and the deepest. They are all one metal
     and one glow, and a roof does not move, so they pool. */
  const roofPool = new Map();
  const roof = partCollector(roofPool);
  for (let tz = 4; tz < DEP - 1; tz += 6) {
    box(W - .6, .18, .5, mat.metal, 0, EAVE - .5, cz(tz), roof, false);
    box(1.6, .1, .5, mat.win, 0, EAVE - .65, cz(tz), roof, false);
  }
  for (const wx of [cx(0) + .18, cx(W) - .18])
    box(.06, .55, DEP * .8, mat.win, wx, EAVE - 1, 0, roof, false);
  flushParts(roofPool, hallGroup, false);

  // rooms: tinted floor + low partitions + label.
  // The rectangles are worked out FIRST, because a doorway belongs to the
  // boundary between two rooms and cannot be placed while looking at one.
  for (const r of h.rooms)
    roomRects.push({ x0: r.x * U - W/2, x1: r.x * U - W/2 + r.w * U,
                     z0: r.y * U - DEP/2, z1: r.y * U - DEP/2 + r.h * U,
                     label: r.label, strand: r.strand });
  const doors = planDoors(roomRects, -DEP / 2);

  /* A GATE AT EVERY OPENING.

     The partitions have carried doorways since the reachability work, and
     a doorway was a GAP: the plan had openings and the building had
     nothing standing in them, which is most of what makes a rendered
     interior read as a diagram of a building rather than a building. Every
     cut planDoors() made now gets a leaf - a mesh gate, swung back flat
     against the wall beside its own opening, the height of the partition
     it hangs on rather than a full-height door, because these are 1.1 m
     partitions and a 2 m door on one would be a drawing of a different
     building.

     Each is its OWN mesh on purpose. Merging them is the cheaper drawing
     and the wrong one: a gate is a separate thing standing in the room,
     and the whole point of the floor web/eval_scene.mjs holds this view to
     is whether enough separate things are standing in it. They lie in the
     wall line, flat, so nothing that walks here has to go round one and
     none of them is recorded as solid.

     They are read off the SAME cuts the partitions were drawn around, so
     a gate can never hang where there is no way through. */
  const frontKey = 'z@' + (-DEP / 2).toFixed(2);
  for (const [key, cuts] of doors) {
    const on = Number(key.slice(2)), along = key[0];
    for (const [a, b] of cuts) {
      const w2 = b - a, at = b + w2 / 2;       // flat against the jamb it hangs on
      const g2 = along === 'z'
        ? box(w2, 1.0, .05, mat.metal, at, .85, on - .09, hallGroup)
        : box(.05, 1.0, w2, mat.metal, on - .09, .85, at, hallGroup);
      g2.userData.gate = key;
      /* ...and the WAYS IN carry a stencilled number.

         labels/registry declares a `door` sign - a stencil, mono, readable
         only within 14 m - and nothing in the world had ever hung one. The
         first draft hung one at every room, which is eleven mono plates in
         an eleven-room open shed where every room already wears a plate
         with its own name and strand on it: a number that repeats a name
         is noise, and it cost eight drawables in the dearest hall, which
         has none to spare. A number identifies the door you come IN by, so
         it hangs on the gates off the apron - the building's own frontage,
         which planDoors() cuts for exactly that reason - and it names the
         room behind it by its place in the hall's programme. */
      if (key !== frontKey) continue;
      const mid = (a + b) / 2;
      const ri2 = h.rooms.findIndex((r2) => {
        const x0 = r2.x * U - W / 2;
        return Math.abs(r2.y) < 1e-6 && mid >= x0 - .02 && mid <= x0 + r2.w * U + .02;
      });
      if (ri2 < 0) continue;           // a frontage run no room fronts onto
      const num = label(String(ri2 + 1).padStart(2, '0'),
        D.i18n[loc].strands[h.rooms[ri2].strand], .3, { kind: 'door' });
      num.position.set(mid, 1.55, on + .12);
      hallGroup.add(num);
    }
  }
  const stns = h.stations.map(id => D.stations[id]);
  // the props of all eleven rooms pool here and flush ONCE after the loop
  propPool = new Map(); propInst = new Map();
  propStat = { slug: sg, rooms: h.rooms.length, wanted: 0, drawn: 0, tris: 0,
               byProp: {}, skipped: [], pooledCalls: 0, instancedCalls: 0 };
  /* DRESSING BEGIN (wave 16 B1) */ const bdRooms = []; /* DRESSING END */
  /* INTERIOR-KIT BEGIN (wave 17) */ ikReset(sg); /* INTERIOR-KIT END */
  /* CUSTOM-SPACE-WALK BEGIN */ spaceReset(); /* CUSTOM-SPACE-WALK END */
  // the trade's fixture benches, pooled across all eleven rooms
  const benchPool = new Map(), benchTop = partCollector(benchPool);
  // the room luminaires, one material per distinct illuminance in the record
  const lumPool = new Map(), lumTop = partCollector(lumPool), lumMats = new Map();
  h.rooms.forEach((r) => {
    const rw = r.w * U, rd = r.h * U;
    const rx = cx(r.x * U + rw/2), rz = cz(r.y * U + rd/2);
    const fin = D.finCat[D.finishes[h.slug][r.strand].surface];
    const fmat = finishMat(fin, (rw - .3) / U * 2, (rd - .3) / U * 2);
    const floor = new THREE.Mesh(boxGeo(rw - .3, .06, rd - .3), fmat);
    floor.position.set(rx, .38, rz); floor.receiveShadow = true;
    floor.name = 'room-' + r.strand;
    floor.userData.room = r.label;
    hallGroup.add(floor); floors.push(floor);
    // safety rooms carry a hazard-stripe threshold at the doorway
    if (r.strand === 'safety') {
      const stripe = new THREE.Mesh(boxGeo(Math.min(rw-.6,2.4), .07, .5),
        mat.post);
      stripe.position.set(rx, .42, rz + rd/2 - .4); hallGroup.add(stripe);
    }
    /* The trade's own fixtures. The comment here has always said "benched
       along the back of the room" and the code has always put them 0.8 m
       in from the FRONT - which was harmless while a bench was something
       you walked through, and is not now: the front edge is where a room's
       doorway onto the row in front of it is, and a 1.3 m bench across a
       1.8 m opening closes it.

       So they go against the back wall, as the comment said, and into its
       SOLID pieces - the same list the partition is drawn from - so a
       bench can never stand across a doorway. A bay holds as many benches
       as fit; a room with no solid back wall at all benches at its centre
       and the reachability test is what would catch that. */
    const bays = runSegments(doors, 'z@' + (rz + rd / 2).toFixed(2),
                             rx - rw / 2, rx + rw / 2)
      .filter(([, len]) => len >= 1.6)
      .sort((a, b2) => b2[1] - a[1]);
    const spots = [];
    for (const [c, len] of bays) {
      const k = Math.max(1, Math.floor(len / 1.6));
      for (let i2 = 0; i2 < k; i2++) spots.push(c - len / 2 + (i2 + .5) * (len / k));
    }
    const benches = [];
    (r.fixtures || []).slice(0, 3).forEach((fx, fi) => {
      const bx = spots[fi] ?? rx;
      const bz = rz + rd/2 - .8;
      // four boxes a bench, and a hall benches as many fixtures as its own
      // focus line names - one in the plainest trade, four in the busiest.
      // They pool across the whole hall, so the bench a trade earns costs
      // the same nothing whether it is the first or the sixteenth.
      box(1.3, .12, .7, mat.steel, bx, .95, bz, benchTop);
      box(.12, .5, .6, mat.part, bx - .5, .62, bz, benchTop);
      box(.12, .5, .6, mat.part, bx + .5, .62, bz, benchTop);
      box(.5, .35, .35, mat.metal, bx, 1.25, bz, benchTop);
      const fl = label(fx, null, .34, { kind: 'fixture' });
      fl.position.set(bx, 1.85, bz); hallGroup.add(fl);
      wallRect(bx, bz, .7, .4);          // you cannot walk through a bench
      benches.push(hallSolids[0].rects[hallSolids[0].rects.length - 1]);
    });

    /* THE TRAINING LADDER, STOOD UP.

       The Classroom's own purpose line is "Level tests and the instructor
       track", and the levels it tests are real: TIER_LADDER above reads
       three of them - 0, 40 and 80 - straight out of D.strandmods, which
       every strand in every hall agrees on. They were a table in a panel.
       They are a rig now, and a rig you can see is multi-level: one
       platform per rung, each one higher than the one before it, so the
       shape of the ladder is the shape of the thing.

       It stands in a SOLID back bay - the same runSegments() pieces the
       benches use, so it can no more close a doorway than a bench can -
       and it takes the widest bay the fixtures have not already taken. A
       Classroom too narrow for the rig gets none rather than a rig across
       its door; `blast` is the only fixture any trade puts in this room,
       so that is a handful of halls at most. It registers as solid and
       joins `benches`, so the props that anchor to back corners stand
       clear of it the way they stand clear of a bench. */
    if (r.strand === 'leadership') {
      const bay = bays[benches.length ? 1 : 0];
      const rung = .16, step = .22;                  // first platform, then each
      const tread = 1.15, joint = .1;
      const span = TIER_LADDER.length * tread + (TIER_LADDER.length - 1) * joint;
      if (bay && bay[1] >= span + .4) {
        const [bc] = bay, bz2 = rz + rd / 2 - .95;
        TIER_LADDER.forEach((rg, ti) => {
          const tx = bc - span / 2 + tread / 2 + ti * (tread + joint);
          const hgt = rung + ti * step;
          box(tread, hgt, 1.1, mat.steel, tx, .35 + hgt / 2, bz2, benchTop);
          box(tread - .16, .05, .06, mat.post, tx, .35 + hgt + .03,
              bz2 - .52, benchTop);            // the nosing on each tread
        });
        /* ONE plate for the rig, not one per rung.

           It was three, and they were tried both ways in the world and
           both ways failed for the same reason. Side by side over their
           own treads they stand 1.25 m apart and each is wider than that.
           Stacked over the middle they climb, which is at least the shape
           of the thing they name - but a stack 46 cm apart collapses to
           nothing from a view that stands 57 m off, and the on-screen
           clamp then holds each plate at the same minimum height, so the
           three landed 8 px apart while each was 28 px tall. Measured
           through __tc3dLabelRects(): three plates, three overlapping
           pairs, the worst covering 72% of the smaller one, the bottom
           line clipped to "Fu...ntals". No camera distance separates them,
           because the clamp is what sets their height.

           The ladder is one thing - three rungs of one rig - so it takes
           one sign, and the sign says all three. Nothing is dropped: every
           tier name and every level the registry files it at is still
           read off D.strandmods and still on the plate. `route` is the
           kind the registry keeps for a way THROUGH something rather than
           a name for it, which is what a ladder is, and the rungs are set
           in its mono face because a level is a value a machine assigned. */
        const rl2 = label(
          TIER_LADDER.map((rg) => D.i18n[loc].tiers[rg.tier]).join(' \u00b7 '),
          'level ' + TIER_LADDER.map((rg) => rg.level).join(' \u00b7 '),
          .3, { kind: 'route' });
        rl2.position.set(bc, .35 + rung + (TIER_LADDER.length - 1) * step + .55,
          bz2);
        hallGroup.add(rl2);
        wallRect(bc, bz2, span / 2, .55);
        benches.push(hallSolids[0].rects[hallSolids[0].rects.length - 1]);
      }
    }
    // The partitions used to be four boxes of one flat mat.part, in every
    // room of every hall. A room's partition now wears that ROOM's wall -
    // the marker panel in the layout room, the fabric-faced panel where
    // people talk, the mesh guard around mobile plant - so standing in a
    // hall you can read what a room is for off its walls before you read
    // its sign.
    const wal = D.wallCat[wallRec[r.strand].wall];
    const pmat = wallMat(wal, rw / U * 2, 1.1);
    const ws = wal.wainscot_m > 0 ? new THREE.MeshStandardMaterial({
      color: new THREE.Color(wal.wainscot), roughness: .8 }) : null;
    const bh = ws ? Math.min(wal.wainscot_m, .9) : 0, by = .35 + bh / 2;
    /* Doored partitions cost more boxes than solid ones did - a run can
       break into several pieces - so a room's segments are MERGED into one
       geometry per material, exactly as the campus merges its parts. The
       hall interior went from 44 partition boxes to about 80 segments and
       from 177 draw calls to 213 while they were separate; merged, it
       draws fewer than it did before any of this. */
    const wallPool = new Map(), push = (m2, ge) =>
      (wallPool.get(m2) ?? wallPool.set(m2, []).get(m2)).push(ge);
    const slab = (w2, h2, d2, x2, y2, z2) => {
      const ge = new THREE.BoxGeometry(w2, h2, d2);
      ge.translate(x2, y2, z2);
      return ge;
    };
    // along the room's width, front and back
    for (const zz of [rz - rd / 2, rz + rd / 2])
      for (const [c, len] of runSegments(doors, 'z@' + zz.toFixed(2),
                                         rx - rw / 2, rx + rw / 2)) {
        push(pmat, slab(len, 1.1, .12, c, .9, zz));
        if (ws) push(ws, slab(len, bh, .14, c, by, zz));
        wallRect(c, zz, len / 2, .06);
      }
    // and along its depth, left and right
    for (const xx of [rx - rw / 2, rx + rw / 2])
      for (const [c, len] of runSegments(doors, 'x@' + xx.toFixed(2),
                                         rz - rd / 2, rz + rd / 2)) {
        push(pmat, slab(.12, 1.1, len, xx, .9, c));
        wallRect(xx, c, .06, len / 2);
      }
    for (const [m2, list] of wallPool) {
      const merged = mergeGeometries(list);
      list.forEach((ge) => ge.dispose());
      const mesh = new THREE.Mesh(merged, m2);
      mesh.castShadow = true; mesh.receiveShadow = true;
      if (m2 === ws) mesh.userData.wainscot = true;
      hallGroup.add(mesh);
    }
    const lab = label(r.label, D.i18n[loc].strands[r.strand], .55,
      { kind: 'room' });
    lab.position.set(rx, 2.2, rz); hallGroup.add(lab);

    /* Light the room at the illuminance its own record asks for.
       D.baseCond / D.condOver have carried a lux figure per room since
       §24.2 landed, and until now it was TEXT - printed in two panels and
       nowhere in the render, so a 1000 lx inspection room and a 300 lx
       leadership room were lit identically. The figure now drives the
       luminaire over the room: brighter rooms are brighter, and the
       difference is the registry's, not a mood choice made here.

       It is a RELATIVE mapping and nothing claims otherwise - 1000 lx in
       the record does not mean 1000 lx reaching a photometer in this
       scene, and the panel that prints the number keeps §24.3's caveat. */
    const rc = condOf(h.slug, r.strand);
    // the district's tool crib hangs in the tools room, on the right
    // partition; its board and chest reserve that run before a prop asks
    const reserved = r.strand === 'tools' ? [buildCrib(h, rx, rz, rw, rd)] : [];
    /* CUSTOM-SPACE-WALK BEGIN */ const spHere = spaceWanted(h.slug, r.strand); if (spHere) spaceStand(h, r, spHere, rx, rz, rw, rd, doors); else /* CUSTOM-SPACE-WALK END */
    placeRoomProps(h, r, rx, rz, rw, rd, doors, benches, rc.ppe,
                   (rw - floor.geometry.parameters.width) / 2, reserved);
    const luxN = Math.max(0, Math.min(1, (rc.lux - 200) / 800));
    /* The fitting is as bright as the room's own lux record asks, and rooms
       that ask for the same illuminance get the SAME material rather than a
       private copy of it - so the eleven luminaires cost one draw call per
       distinct illuminance in the building instead of eleven per building.
       The key is the record's own figure: two rooms share a fitting only
       when the registry says they are lit alike. */
    const lmat = lumMats.get(rc.lux) ?? lumMats.set(rc.lux,
      new THREE.MeshStandardMaterial({ color: 0x0b0f11, emissive: 0xffe6c0,
        emissiveIntensity: .30 + luxN * .85, roughness: .4 })).get(rc.lux);
    box(Math.min(rw * .5, 2.2), .08, .34, lmat, rx, EAVE - .69, rz, lumTop, false);
    /* DRESSING BEGIN (wave 16 B1): the fitting is a fitting - a housing over the diffuser and a hanger up
       to the roof steel - pooled with the benches, so it costs triangles and no draw call; and the room
       is queued for its header sign, drawn for the whole hall below */
    {
      const lw = Math.min(rw * .5, 2.2);
      box(lw + .1, .05, .44, mat.metal, rx, EAVE - .625, rz, benchTop, false);
      box(.04, .3, .04, mat.metal, rx, EAVE - .45, rz, benchTop, false);
      bdRooms.push({ r, n: h.rooms.indexOf(r) + 1, rx, rz, rw, rd });
    }
    /* DRESSING END */
    // An emissive box is a bright OBJECT, not a light - it would have made
    // the luminaire look brighter over a room that was lit exactly the same
    // as its neighbour, which is a picture of the fix rather than the fix.
    // The lamp therefore carries a real light, reaching only its own room
    // (the decay and the range are the room's, not the hall's), so a 1000 lx
    // inspection bench genuinely reads brighter than a 300 lx briefing room.
    // the fitting hangs at EAVE - .85 over a floor at .38, so the height
    // the candela conversion is given rides up with the eaves
    const rl = new THREE.PointLight(0xffe9c8,
      lampCd(.55 + luxN * 1.45, EAVE - 1.23, 1.7),
      Math.max(rw, rd) * .85, 1.7);
    rl.position.set(rx, EAVE - .85, rz);
    // a hall has eleven of these and a forward renderer pays for every one
    // of them on every fragment; roomLitStep() below lights the nearest few
    rl.userData.roomLight = true;
    rl.visible = qLevel !== 'low';   // the quality ladder's own budget
    hallGroup.add(rl); roomLights.push(rl);

    /* The door placard. What a room requires of you has lived in the
       registry since \u00a724.2 and could only be read by opening a panel,
       so it was possible to walk into a hot-work bay having never been told
       to put a hood on. It is hung at the doorway, at reading height, and
       it carries the room's OWN merged list - the hazard's additions
       included, because that is what the record says the room asks for.

       Rooms that require nothing get no placard rather than a sign that
       says "nothing": the explicit "none" answer is the door advisor's,
       which has a translated surface to say it in. A placard here would
       have to invent one. */
    if (rc.ppe.length) {
      const plac = label(rc.ppe.join(' \u00b7 '),
        D.i18n[loc].strands[r.strand], BOARD_SCALE,
        { kind: 'placard', items: rc.ppe });
      const bw = plac.userData.lbl.base.x, bh2 = plac.userData.lbl.base.y;
      /* Beside the jamb, not across the middle of the wall. The registry
         says this sign is "read at its door", and the doorway is where
         planDoors() cut one: the opening nearest the room's centre is the
         one this room is entered by, and the board goes on whichever of
         its two jambs has more wall behind it. A room whose back wall is
         the building's own has no opening in it and no jamb to hang
         beside, so that board hangs centred - which is a fact about the
         wall, not a preference about boards. */
      const cuts = (doors.get('z@' + (rz + rd / 2).toFixed(2)) || [])
        .filter(([a, b2]) => a >= rx - rw / 2 - .01 && b2 <= rx + rw / 2 + .01);
      /* Every jamb of every way into this room, and ONE criterion to pick
         between them: the one nearest the hall's centre line.

         The first version of this had two criteria and they fought. It
         chose the doorway nearest the ROOM's centre and then the jamb
         nearest the HALL's centre, which is not a rule - it is two rules
         whose answers have nothing to do with each other. These rooms are
         not small: the bricklayers' Practice Bays is 21 m wide with two
         ways into its back wall, so "beside its door" chose a jamb 10.5 m
         off the hall axis, 21.2 m from somebody standing in the aisle -
         past the 20 m the registry declares a placard is read from, so it
         was not drawn at all. Measured over that hall, one criterion
         throughout puts every board nearer the eye than either of the two
         rules it replaces: 18.4 / 12.8 / 11.2 / 6.4 / 3.2 m, none of them
         out of range.

         So: no sort by one measure and choose by another. Collect the
         jambs, take the one nearest x = 0, and let that single sentence be
         the whole rule. */
        /* WHICH jamb - decided by a rule somebody chose, not by a rounding.

           The first version asked which jamb had more wall behind it. For a
           doorway planDoors() centres on a room its neighbour fully
           overlaps, those two widths are the SAME QUANTITY reached by two
           different roundings - so the comparison is between two numbers
           that are bit-for-bit equal, `>` answers false, and the board goes
           to the +x jamb with nobody having chosen it.

           Replayed over the shipped payload: 393 of the 795 boards that
           hang beside a jamb in this world - 49%, in every one of the 111
           halls - compared two exactly equal numbers.

           THOSE FIGURES CORRECT AN EARLIER PAIR. 479 of 881 was reported
           first, and it is in the commit message of 91d27e0, which is
           pushed and will not be rewritten. It counted every room with a
           cut in its back wall and called the total boards; 86 of those
           rooms require no PPE and hang nothing. If you find 479/881 in
           the log and 393/795 here, HERE is right - the denominator there
           was rooms, and the sentence around it said boards.

           That error is worth a line because of its shape, not its size.
           Three faults were found in this one rule in one afternoon and
           all three are the same move: a quantity standing in for a
           different quantity. Two wall widths equal by construction
           standing in for a choice. Distance to the room's centre
           standing in for distance to the hall's. Rooms standing in for
           boards. If you are about to change this code, the question to
           ask first is whether the number you are comparing is the number
           you mean.

           The other 402 landed
           correctly by accident of a partial overlap giving the comparison
           something real to answer. That is the number to keep in mind
           before restoring anything like it: at 54% density, in every
           hall, a uniform lean does not read as a bug. It reads as a
           decision, and the next reader defends it. It was never chosen,
           and it was one ulp from flipping the moment any arithmetic
           upstream of it moved.

           It had symptoms that looked unrelated to each other. The
           bricklayers' Practice Bays board was pushed out to 20.49 m from
           a camera standing in the aisle, against the 20 m the registry
           itself declares a placard is read from, so it was simply not
           drawn - one hall's visible instance of a fault running through
           all of them.

           The rule, stated so it does not overclaim: the board hangs
           beside the jamb nearest the hall's centre line, EXCEPT for the
           31 of 795 whose width would carry them outside their own room,
           which the clamp below pulls back inside it. For those 31 the
           placement is "inside the room" and not "beside the doorway",
           and that is the honest limit of this rule.

           The jamb is the one NEARER THE HALL'S CENTRE LINE. The hall
           is built centred on x = 0, so that is the jamb somebody walking
           up the middle of the shed meets first, and - the point - it
           compares two DISTANCES that are equal only when the doorway sits
           exactly on the centre line, or two jambs of different doorways
           falling the same distance either side of it. That case is 47 of
           the 795, it is legitimate geometry rather than a hypothetical,
           and the side it takes is named in the label registry with its
           reason instead of being left to an operator a second time.

           One thing this rule does NOT get to decide, said here so the
           comment does not overclaim: 31 of those 795 boards land outside
           their own room once the board's width is added to the jamb, and
           the clamp below pulls them back inside it. For those 31 the
           placement is "inside the room" and not "beside the doorway". */
      const jambs = [];
      for (const [ca, cb] of cuts)
        jambs.push(ca - .12 - bw / 2, cb + .12 + bw / 2);
      // a room whose back wall is the building's own has no way through it
      // and so no jamb to hang beside; that board hangs on the middle of
      // the wall, which is a fact about the wall and not a preference
      let bx2 = jambs.length ? jambs[0] : rx;
      for (let ji = 1; ji < jambs.length; ji++) {
        const j = jambs[ji], d = Math.abs(j) - Math.abs(bx2);
        /* The tie is two jambs the same distance either side of the centre
           line - 47 of the 795 boards that hang beside a jamb. It
           is legitimate geometry, so it is not a build error; it is a
           POLICY, and the side is the registry's, named there with its
           reason rather than resolved here by whichever way a comparison
           of two equal numbers falls. That is the mistake this whole rule
           exists to end, and it must not be made again one line lower. */
        if (d < 0 || (d === 0
              && (lblTieJamb() === '-x' ? j < bx2 : j > bx2))) bx2 = j;
      }
      bx2 = Math.min(Math.max(bx2, rx - rw / 2 + bw / 2 + .1),
                     rx + rw / 2 - bw / 2 - .1);
      plac.position.set(bx2, BOARD_HEAD_M - bh2 / 2, rz + rd / 2 + .09);
      hallGroup.add(plac);
      /* STEP-EPISODE BEGIN: the board knows which room it hangs in, so a click on it can open its panel */
      plac.userData.placardStrand = r.strand; placardBoards.push(plac);
      /* STEP-EPISODE END */
    }

    /* The hazard notice, where the room's OWN record names a hazard.

       A room either records hazards or it does not - D.baseCond carries no
       `hazards` key at all and D.condOver adds one only where the trade has
       them - so the absence is an answer, not a missing fact, and it is
       read as one. 63 of the 111 halls have at least one such room; the
       other 48 get no notice rather than a notice saying there is nothing,
       which is the same rule the PPE placard above follows. */
    const hz = 'hazards' in rc ? rc.hazards : [];
    if (hz.length) {
      const note = label(hz.join(' \u00b7 '), D.i18n[loc].strands[r.strand],
        .4, { kind: 'hazard' });
      note.position.set(rx, 1.98, rz - rd / 2 + .3);
      hallGroup.add(note);
    }

    // stations standing in this room
    const here = stns.filter(s => s.room === r.label);
    here.forEach((s, i) => {
      const px = rx - rw/2 + (i + 1) * rw / (here.length + 1);
      const post = new THREE.Mesh(new THREE.CylinderGeometry(.09, .12, 1.5, 10), mat.post);
      post.position.set(px, 1.1, rz); post.castShadow = true;
      const gem = new THREE.Mesh(new THREE.OctahedronGeometry(.34), mat.post);
      gem.position.set(px, 2.15, rz); gem.castShadow = true;
      gem.userData.station = s.station_id; gem.userData.spin = true;
      post.userData.station = s.station_id;
      hallGroup.add(post, gem); beacons.push(gem, post);
      /* The machine tag. `asset` is the fifth sign labels/registry declares
         and the page never hung: a mono tag, readable within 18 m, carrying
         the thing's own identifier rather than a name somebody wrote for
         it. A station beacon stood here with no way to tell which seat it
         was without clicking it. */
      const tag = label(s.station_id, s.name, .3, { kind: 'asset' });
      tag.position.set(px, 2.66, rz); hallGroup.add(tag);
    });

  });
  /* DRESSING BEGIN (wave 16 B1) */ bdStat = bdHeaderSigns(h, bdRooms, doors, benchTop); /* DRESSING END */
  flushParts(benchPool, hallGroup);
  flushParts(lumPool, hallGroup, false);      // a lamp does not shadow itself
  flushProps(hallGroup);
  /* INTERIOR-KIT BEGIN (wave 17) */ ikFlush(hallGroup); /* INTERIOR-KIT END */
  /* CUSTOM-SPACE-WALK BEGIN */ spaceFlush(hallGroup); /* CUSTOM-SPACE-WALK END */

  /* THE WAY OUT, AND WHERE YOU GO WHEN YOU TAKE IT.

     `egress` and `muster` are the last two of the five signs
     labels/registry declares and the world had never hung. Both are read
     off the plan rather than placed by eye:

       * The building has exactly ONE open face - the plan draws a back and
         two sides and leaves the front open, and planDoors() treats that
         frontage as a doorway for the same reason - so the way out is that
         face, and a chevron stands in each back corner pointing down the
         hall at it.
       * What is through it is the campus this hall stands on, so that is
         what both signs name.
       * The muster point is the apron: the strip in front of the open face
         that the plan keeps clear of building, which is the one piece of
         ground here that is outside and not floor.

     They are training signage in a drawn building. The registry says so in
     its own honesty line, and neither is life-safety equipment nor an
     approved sign. */
  /* They are SIGNAGE, and they are sized like it.

     The first draft hung all three at the scale of a place plate, and a
     1280x800 capture of the default hall showed the campus name standing
     three times across the frame at three depths, over the top of the hall
     plate - which reads exactly like the campus board failing to be torn
     down, and was reported as that. The scene graph said otherwise: 25
     visible sprites, every one of them inside the hall group, three of
     them these. Nothing had leaked; three door signs had been drawn the
     size of a building name.

     A sign on a wall is read from a few metres, so it is scaled and placed
     like one: the chevrons sit at head height on the back wall of the
     hall, the beacon stands on the apron, and all three are well under the
     1.35 the hall's own name plate wears. */
  const outTo = D.campuses[campusKey].name;
  for (const ex of [cx(0) + 2.2, cx(W) - 2.2]) {
    const way = label(outTo, null, .3, { kind: 'egress' });
    way.position.set(ex, 2.1, cz(DEP) - .45);
    hallGroup.add(way);
  }
  const muster = label(outTo, h.name, .36, { kind: 'muster' });
  muster.position.set(0, 1.9, cz(0) - 7);
  hallGroup.add(muster);

  // the apron: recovered yard layout for seeded halls, a light deterministic
  // dressing for the rest. Original yard coords span ±16; fold them onto the
  // strip in front of the open face.
  const props = h.stations.length ? D.yard
    : Array.from({ length: 7 }, (_, i) => {
        const keys = Object.keys(PROPS);
        return { t: keys[(h.index * 7 + i * 3) % keys.length],
                 p: [((h.index + i * 5) % 13) - 6 + ((i % 2) ? 8 : -8), 0, -(4 + (i * 2.4) % 10)] };
      });
  /* The apron pools per material, exactly as the district decoration and
     the room props already do.

     This was the single largest source of per-hall variance, and it was
     invisible because only one hall was ever measured. A hall with seats
     lays out D.yard - 25 recovered pieces, 72 meshes - and a hall without
     lays out 7 generated ones, 17 to 26 meshes. So a seeded hall carried
     about fifty more draw calls than an unseeded one for scenery nothing
     raycasts, nothing moves and nothing picks: every hall over the 196
     ceiling was a hall with a seat on its apron, and every hall under it
     was one without. Merged, both cost one mesh per material used. */
  const apronPool = new Map();
  const apron = partCollector(apronPool);
  for (const pr of props) {
    const fn = PROPS[pr.t]; if (!fn) continue;
    const px = pr.p[0] * (h.stations.length ? .95 : 1);
    const pz = h.stations.length ? -(DEP/2 + 3 + (pr.p[2] + 16) * .42) : cz(0) + pr.p[2];
    if (Math.abs(px) > 60 || Math.abs(pz) > 60) continue;
    fn(apron, px, pz);
  }
  flushParts(apronPool, hallGroup);
  clearAdvisors();
  clearFauna();
  spawnHallAdvisors(h, W, DEP);
  /* A TRADESQUEST FIELD-JOB STATION stands in this hall's own clear floor
     when the hall is one BRIDGE_CONTRACT names (D.tqStations). It is placed
     LAST, after every bench, prop, seat post and advisor, so tqSpot() can
     read what already stands here - see tqPlaceInHall(). */
  tqPlaceInHall(h);
  scene.add(hallGroup);
  // the hall pays for itself before anybody sees it - see priceHall()
  hallCost = priceHall(sg);

  document.getElementById('hname').textContent = h.name + scoreChip();
  // the regional chapter line: home region marked, chapters at the rest
  const home = D.chapters.of[h.slug];
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  // the reverse of the Schools panel's own hall links: a hall that runs a
  // flipped unit gets a small badge straight back to that unit's entry
  const unit = D.schools.units.find((u) => u.hall === sg);
  document.getElementById('hfocus').innerHTML = esc(h.focus) + ' \\u00b7 '
    + Object.entries(D.chapters.regions)
        .map(([ck, ab]) => ab + (ck === home ? ' \\u2302' : ''))
        .join(' \\u00b7 ')
    + (unit ? ` <button class="barbtn" data-schools-hall="${esc(sg)}"
        style="font-size:10.5px;padding:1px 7px;vertical-align:2px">\U0001f393 flipped unit</button>` : '')
    // the reverse of the Bay Restoration panel's own hall links: a hall
    // that teaches a real field-skill track gets a badge straight back
    + (D.restoration.tracks.some((t) => t.skills.some((sk) => sk.split('.')[0] === sg))
        ? ` <button class="barbtn" data-restoration-hall="${esc(sg)}"
        style="font-size:10.5px;padding:1px 7px;vertical-align:2px">\U0001f30a Bay Restoration</button>` : '')
    // the other end of the responder cross-links: a hall a scenario frame
    // names gets a badge straight back into the responder panel, scrolled
    // to its own block. 81 of the 111 halls have one and 30 do not, and
    // the badge is decided per hall from the registry's own pairing - a
    // blanket flag would invent one for the 30 that no frame touches.
    + (D.respond.crossLinks[sg] ? ` <button class="barbtn" data-respond-hall="${esc(sg)}"
        style="font-size:10.5px;padding:1px 7px;vertical-align:2px">🚒 ${D.respond.crossLinks[sg].frames.length} responder frame${D.respond.crossLinks[sg].frames.length === 1 ? '' : 's'}</button>` : '');
  // the hall's own lesson roster, the return half of the lessons page's
  // hall links - DOM only, so the scene's draw-call budget is untouched
  renderHallLessons();
}

/* ------------------------------------------------ lessons in this hall --- */
/* The other half of a link that only ran one way. web/build_lessons.py sends
   a learner from a lesson to trade_craft_3d.html?hall=<slug>, and until now
   somebody standing in the hall had no way of seeing which lessons are
   taught there. D.lessons.page_contract.hall asks for one chip per lesson
   on the hall roster, and says what a chip is: a way in, not a gate. So it
   grants nothing, hides nothing and disables nothing - a lesson whose
   prerequisites are untouched gets the same chip as any other.

   Every word on a chip is READ. The title comes out of the lesson record;
   the room label comes out of D.roomDefs, the per-strand table every room
   in this building is already labelled from, and NOT out of the lesson's
   own `room_label`, which is that registry's copy of the same fact. The
   number of chips is whatever the hall has - there is no count here to get
   wrong. And nothing in here touches the scene: a chip is DOM, so the
   roster costs no draw call, no geometry and no material. */
const LESSONS = D.lessons.lessons;

function lessonsOfHall(sg) {
  return Object.values(LESSONS).filter((L) => L.hall === sg);
}

/* The room a lesson stands in, read from the strand rather than copied.
   A missing strand is a broken build, not a blank chip: a default here
   would be this page quietly deciding where a lesson happens. */
function lessonRoomLabel(L) {
  const def = D.roomDefs[L.strand];
  if (!def) throw new Error('D.roomDefs[' + L.strand + ']: lesson ' + L.id
    + ' stands in a strand this page lays out no room for');
  return def.label;
}

function renderHallLessons() {
  const el = document.getElementById('hlessons');
  const mine = view === 'hall' ? lessonsOfHall(slug) : [];
  el.innerHTML = '';
  el.style.display = mine.length ? '' : 'none';
  if (!mine.length) return;
  const esc = (x) => String(x).replace(/[&<>"]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  el.innerHTML = mine.map((L) =>
    `<a class="lchip" data-lesson="${esc(L.id)}" data-strand="${esc(L.strand)}"`
    + ` href="trade_craft_lessons.html#lesson-${esc(L.id)}">${esc(L.title)}`
    + `<span class="lroom">${esc(lessonRoomLabel(L))}</span></a>`).join('');
  /* SUPPLEMENT-LINK BEGIN (wave 16): a supplement link after each chip - glossary, safety notes, self-check, worksheet on
     trade_craft_courses.html. The label is the course.c.supp catalogue key; nothing is stored or recorded. */
  for (const a of el.querySelectorAll('.lchip')) {
    const s = document.createElement('a');
    s.className = 'lsup';
    s.dataset.supFor = a.dataset.lesson;
    s.href = 'trade_craft_courses.html?lesson=' + encodeURIComponent(a.dataset.lesson) + '#course-sup';
    s.textContent = t('course.c.supp');
    a.after(s);
  }
  /* SUPPLEMENT-LINK END */
  markActiveLesson(curRoom ? curRoom.strand : null);
}

/* D.lessons.page_contract.room: the lesson standing in the room the learner
   has walked into is the active one, and stops being active when they walk
   out. That is the whole of the state - nothing is stored, nothing is
   recorded, and walking somewhere finishes nothing. */
function markActiveLesson(strand) {
  for (const a of document.querySelectorAll('#hlessons .lchip')) {
    const on = !!strand && a.dataset.strand === strand;
    a.classList.toggle('on', on);
    if (on) a.setAttribute('aria-current', 'true');
    else a.removeAttribute('aria-current');
  }
}

/* -------------------------------------------------------- campus view --- */
let campusGroup = null, buildings = [], hallRec = null;
// Each district's building footprints, kept in THAT DISTRICT'S OWN frame
// with the turn that gets a world point into it. These are the same
// rectangles the road layout is already checked against - a hall is one
// solid thing, and both the streets and the walker are kept out of it.
let solids = [];
const BODY_R = .45;                // shoulders, near enough, in metres
let regionGroup = null, plates = [], anchorPins = 0;
let campusKey = D.halls.some(h => h.slug === params.get('hall'))
  ? Object.keys(D.campuses).find(k =>
      D.campuses[k].halls.includes(params.get('hall')))
  : (D.campuses[params.get('campus')] ? params.get('campus') : 'treasure-island');

const campusOfHall = (sg) =>
  Object.keys(D.campuses).find(k => D.campuses[k].halls.includes(sg));

/* ---- buildings, campus roads, and the cluster frame --------------------- */
// Buildings and roads share one cluster-local frame (u lateral, v radial),
// so "roads never intersect buildings" is a rectangle test the build runs
// on itself: any overlap counts in roadFaults, and the harness asserts 0.
let roadFaults = 0, roadCount = 0;

const STYLE_OF = { industry: 'saw', transport: 'saw', earthworks: 'saw',
                   envelope: 'gable', control: 'gable',
                   structural: 'flat', systems: 'flat', energy: 'flat' };

/* Buildings pool their decoration into ONE mesh per material PER DISTRICT
   - band, trims, window strips, door and roofline of every hall in the
   district become four draw calls for the district rather than four per
   building (a 51-hall campus went from 516 draws to a third of that). The
   main box stays its own mesh: it is the raycast target the hover and
   click handlers read, and buildings[] still counts one per hall. Merged
   geometries are per-district (not shared), so disposeOf() frees them on
   rebuild. The station beacons are one InstancedMesh per campus. */
const hueMatCache = new Map();
function hueMatOf(hue) {
  let m2 = hueMatCache.get(hue);
  if (!m2) {
    m2 = new THREE.MeshStandardMaterial({
      color: new THREE.Color().setHSL(hue / 360, .5, .45), roughness: .6 });
    m2.userData.shared = true;   // per-hue cache, page-wide like sphereGeoCache/boxGeoCache above -
                                  // disposeOf() must never free one of these on a campus teardown
    hueMatCache.set(hue, m2);
  }
  return m2;
}
/* The campus's own built fabric: what THIS city builds with.
   Ten campuses each had their own sky, fog, sun and ground, and then all
   ten drew the same flat envelope with the same trim - ten cities told
   apart only by their weather. The facade pattern, the envelope and trim
   colours and the roofline now come from the world registry's `fabric`
   block, authored by reputation and saying so, exactly like the
   `character` line beside it. Three materials per campus, built once when
   the campus is built and freed with it. */
let fabMats = null, fabKey = null;
/* The carriageway. Every campus paved its streets in one flat grey
   (mat.road, 0x565c60) whatever its ground was - a gravel-verged estuary
   yard and a concrete island both had the same asphalt. The campus already
   declares what it is surfaced with in the world registry's `atmos.ground`,
   and the roads take it now: the same recipe, laid at a road's own repeat.
   It costs nothing in draw calls - roads merge into one mesh per material
   per campus either way - and it is freed with the campus like the rest of
   the fabric. */
function roadMatOf(ck) {
  const g = D.world.atmos?.[ck]?.ground;
  return (g === 'grass' || g === 'sand' || !g)
    ? mat.road                     // a road is never grass: fall back
    : groundMat(g, 0xb9c0c2, 16);  // tinted down, so lane paint still reads
}
// The last resort if the registry ever ships no fabric at all: the page
// still renders, in the flagship's own colours, rather than failing to boot.
function fabricOf(ck) {
  if (fabKey === ck && fabMats) return fabMats;
  /* This used to degrade through three levels - `D.world.fabric ?? {}`,
     then `fab[ck] ?? fab['treasure-island'] ?? FABRIC_FALLBACK` - and that
     last constant was byte-for-byte the five drawn fields of
     world.fabric['treasure-island']. Two problems, and the second is the
     serious one.

     It was a second copy of somebody else's fact: five values with two
     owners, in the page that this bundle lints 206 files to prevent.

     And it failed OPEN. A campus whose fabric row went missing did not
     break - it quietly wore the flagship's livery, on every building, and
     looked entirely fine. Ten campuses told apart by their built fabric is
     the whole point of that registry; a silent fallback to one of them is
     the failure this page would never have noticed. The build now gates
     every campus on having a row, so reaching this at run time means the
     payload and the registry have come apart, which is worth a throw. */
  const fab = D.world.fabric;
  const f = fab?.[ck];
  if (!f) throw new Error('no built fabric for campus ' + ck
    + ' - world/registry/world.json declares one for every campus, so the '
    + 'page payload and the registry have come apart');
  const { map, normalMap } = surfaceMaps(f.facade_color, f.facade);
  const wall = new THREE.MeshStandardMaterial({ roughness: .82 });
  wall.map = map.clone(); wall.map.repeat.set(3, 3); wall.map.needsUpdate = true;
  if (normalMap) {
    wall.normalMap = normalMap.clone();
    wall.normalMap.repeat.set(3, 3); wall.normalMap.needsUpdate = true;
    wall.normalScale = new THREE.Vector2(.75, .75);
  }
  fabMats = {
    spec: f,
    road: roadMatOf(ck),
    wall,
    trim: new THREE.MeshStandardMaterial({
      color: new THREE.Color(f.trim), roughness: .55 }),
    roof: new THREE.MeshStandardMaterial({
      color: new THREE.Color(f.roof_color), roughness: .7, metalness: .25 }),
  };
  fabKey = ck;
  return fabMats;
}

__HALLKIT_JS__
__TQKIT_JS__
/* TRADESQUEST FIELD-JOB STATIONS IN THEIR UNION HALLS (wave 10).

   web/tqkit.py ports four TradesQuest field-job scenes (from game-world-focus
   @3ea15f0; AUTHORED schematic mock-ups, play only - never a completion
   record, the panel says so). D.tqStations maps the PRIMARY hall of each kind
   (BRIDGE_CONTRACT v1: electricians, pipefitters, hvacr, sheetmetal,
   carpenters) to its kind. The station is built inside hallGroup, so it is
   drawn only while you are in that hall, and it is priced by priceHall()
   with everything else there.

   WHERE IT STANDS is read off the built hall, not authored: tqSpot() takes
   the rooms, every solid the walker already bumps into (walls, partitions,
   benches, floor props - the same hallSolids the collision uses), and the
   points where seat posts and advisors stand, and returns the first spot
   (largest room first) where the station's footprint clears every solid by
   TQ_GAP_M and its walk-up zone - TQ_CLEAR_M deep across its full width, on
   its front - clears every solid and point, both inside one room. The
   footprint then registers as a solid itself. No spot, no station: the
   hook says so rather than forcing one onto a bench. */
const TQ_CLEAR_M = 1.2, TQ_GAP_M = .15, TQ_INSET_M = .3, TQ_POINT_M = .45;
let tqSt = null, tqAt = null;
function tqSpot(size, rooms, rects, pts, step = .25) {
  const hit = (a, b, pad) => Math.abs(a.x - b.u) < a.hw + b.hw + pad && Math.abs(a.z - b.v) < a.hd + b.hd + pad;
  const obs = rects.concat(pts.map((p) => ({ u: p.x, v: p.z, hw: TQ_POINT_M, hd: TQ_POINT_M })));
  const order = rooms.map((r, i) => ({ r, i, a: (r.x1 - r.x0) * (r.z1 - r.z0) }))
    .sort((p, q) => q.a - p.a || p.i - q.i);
  for (const { r } of order) for (const yaw of [Math.PI, 0, Math.PI / 2, -Math.PI / 2]) {
    const fx = Math.round(Math.sin(yaw)), fz = Math.round(Math.cos(yaw));
    const hw = (fx ? size.d : size.w) / 2, hd = (fx ? size.w : size.d) / 2;
    // the walk-up zone's centre offset and half extents
    const cOff = size.d / 2 + TQ_CLEAR_M / 2;
    const chw = fx ? TQ_CLEAR_M / 2 : size.w / 2, chd = fx ? size.w / 2 : TQ_CLEAR_M / 2;
    for (let z = r.z0 + TQ_INSET_M; z <= r.z1 - TQ_INSET_M + 1e-9; z += step)
      for (let x = r.x0 + TQ_INSET_M; x <= r.x1 - TQ_INSET_M + 1e-9; x += step) {
        const foot = { x, z, hw, hd }, clear = { x: x + fx * cOff, z: z + fz * cOff, hw: chw, hd: chd };
        const inRoom = (b) => b.x - b.hw >= r.x0 + TQ_INSET_M - 1e-9 && b.x + b.hw <= r.x1 - TQ_INSET_M + 1e-9
          && b.z - b.hd >= r.z0 + TQ_INSET_M - 1e-9 && b.z + b.hd <= r.z1 - TQ_INSET_M + 1e-9;
        if (!inRoom(foot) || !inRoom(clear)) continue;
        if (obs.some((o) => hit(foot, o, TQ_GAP_M) || hit(clear, o, 0))) continue;
        return { x, z, yaw, room: r.label, foot, clear };
      }
  }
  return null;
}
function tqPlaceInHall(h) {
  const dock = document.getElementById('tqDock');
  const kind = D.tqStations[h.slug];
  dock.hidden = true;
  if (kind === undefined) return;
  const strings = D.i18n[loc].strings;
  const st = createTQStation(kind, { THREE, strings, doc: document });
  const rects = hallSolids.length ? hallSolids[0].rects.slice() : [];
  const pts = beacons.filter((b) => b.userData.station).map((b) => ({ x: b.position.x, z: b.position.z }))
    .concat(advisorMeshes.map((m) => ({ x: m.position.x, z: m.position.z })));
  const at = tqSpot(st.size, roomRects, rects, pts);
  if (!at) { st.dispose(); tqAt = { slug: h.slug, kind, placed: false, why: 'no clear floor' }; return; }
  st.group.position.set(at.x, .41, at.z);      // on the room's floor finish (top .41)
  st.group.rotation.y = at.yaw;                // its front (local +z) faces the walk-up zone
  hallGroup.add(st.group);
  wallRect(at.foot.x, at.foot.z, at.foot.hw, at.foot.hd);   // you cannot walk through it
  tqSt = st;
  tqAt = { slug: h.slug, kind, placed: true, ...at, own: hallSolids[0].rects[hallSolids[0].rects.length - 1],
           rects, pts };
  document.getElementById('tqDockSum').textContent = strings['tqkit.kicker'];
  dock.querySelector('.tqk-dock-body').replaceChildren(st.panel);
  dock.open = false;
}
/* Test hook: the station standing in the open hall, re-checked against the
   hall as built (solids other than its own, seat posts, advisors, rooms). */
window.__tc3dTQ = () => {
  if (!tqAt) return null;
  if (!tqAt.placed) return { slug: tqAt.slug, kind: tqAt.kind, placed: false, why: tqAt.why };
  const hit = (a, b, pad) => Math.abs(a.x - b.u) < a.hw + b.hw + pad && Math.abs(a.z - b.v) < a.hd + b.hd + pad;
  const now = hallSolids[0].rects.filter((b) => b !== tqAt.own);
  const pts = tqAt.pts.map((p) => ({ u: p.x, v: p.z, hw: TQ_POINT_M, hd: TQ_POINT_M }));
  const room = roomRects.find((r) => r.label === tqAt.room);
  const inside = (b) => b.x - b.hw >= room.x0 && b.x + b.hw <= room.x1 && b.z - b.hd >= room.z0 && b.z + b.hd <= room.z1;
  const box = new THREE.Box3().setFromObject(tqSt.group);
  let meshes = 0; tqSt.group.traverse((o) => { if (o.isMesh) meshes++; });
  return { slug: tqAt.slug, kind: tqAt.kind, placed: true, x: tqAt.x, z: tqAt.z, yaw: tqAt.yaw, room: tqAt.room,
    foot: tqAt.foot, clear: tqAt.clear, inRoom: inside(tqAt.foot) && inside(tqAt.clear),
    footHits: now.filter((b) => hit(tqAt.foot, b, 0)).length + pts.filter((b) => hit(tqAt.foot, b, 0)).length,
    clearHits: now.filter((b) => hit(tqAt.clear, b, 0)).length + pts.filter((b) => hit(tqAt.clear, b, 0)).length,
    inHall: tqSt.group.parent === hallGroup, meshes,
    box: { x0: box.min.x, x1: box.max.x, z0: box.min.z, z1: box.max.z, y1: box.max.y },
    provenance: tqSt.provenance, panel: !!document.querySelector('#tqDock .tqk-panel') };
};
const _siteT = new THREE.Matrix4(), _siteR = new THREE.Matrix4(), _siteB = new THREE.Matrix4();
let hkRoof = null;               // the hall view's cutaway roof (hallkit)
function building(h, style, g, pool, ox = 0, oz = 0) {   // built at the local origin, door toward -z
  const fab = fabricOf(campusKey);
  // g.userData.real: the site plan's own footprint (36 m x 3d m, eaves +
  // slab) - the walkable interior's size, so the hall you walk into is the
  // one you see from the street
  const real = g.userData.real || null;
  // the schematic shed the kit registry (kit/) is PRICED on: its piece
  // counts stay those of this envelope, spread over the real walls, so a
  // real-scale campus carries the kit's declared pieces and triangles
  const kitRun = (() => {
    const dep = Math.max(h.depth, 5), wid = 12;
    const hgt = 6 + (h.depth % 3) * .7;
    return { dep, wid, hgt };
  })();
  g.userData.kitRun = kitRun;
  const dep = real ? real.d : kitRun.dep, wid = real ? real.w : kitRun.wid;
  const hgt = real ? real.h : kitRun.hgt;
  const bld = box(wid, hgt, dep, fab.wall, 0, hgt / 2, 0, g);
  bld.userData.slug = h.slug;
  const parts = pool;                // material -> [transformed geometries], district-wide
  // the highest point this hall's own envelope pieces reach (roofline,
  // rooftop unit, hue band), read off the transformed geometry itself so
  // window.__tc3dLayout() reports what was drawn, not a restated formula
  let top = hgt;
  const add = (m2, w, hh, d2, x, y, z, rz = 0) => {
    const ge = new THREE.BoxGeometry(w, hh, d2);
    const mx = new THREE.Matrix4().makeRotationZ(rz).setPosition(x + ox, y, z + oz);
    ge.applyMatrix4(mx);
    ge.computeBoundingBox();
    if (ge.boundingBox.max.y > top) top = ge.boundingBox.max.y;
    (parts.get(m2) ?? parts.set(m2, []).get(m2)).push(ge);
  };
  const hueMat = hueMatOf(D.districts[h.district].hue);
  add(hueMat, wid + .4, .9, dep + .4, 0, hgt - .2, 0);
  for (const [tx, tz] of [[-wid/2, -dep/2], [wid/2, -dep/2],
                          [-wid/2, dep/2], [wid/2, dep/2]])
    add(hueMat, .5, hgt, .5, tx, hgt / 2, tz);
  for (const zz of [-dep/2 - .03, dep/2 + .03])
    add(mat.win, wid * .78, .7, .06, 0, hgt * .55, zz);
  add(fab.trim, 1.6, 2.4, .1, 0, 1.2, -dep/2 - .06);   // the door surround
  /* The roof is the HALL's now, not the district's (wave 7b): every hall
     wears its own AUTHORED archetype from web/hallkit.py - roof form,
     cladding header, roll-up door, canopy, rooftop plant, yard kit - at
     campus LOD, into ONE vertex-coloured pool per district (hkMat), so a
     district of 21 different buildings still costs one draw more. The
     deck under it keeps the city's own roof colour. */
  add(fab.roof, wid + .2, .2, dep + .2, 0, hgt + .1, 0);
  const hkList = (parts.get(hkMat()) ?? parts.set(hkMat(), []).get(hkMat()));
  const hk = hkShell(h.arch, wid, dep, hgt, 0, (part, c, w, hh, d2, x, y, z, rx, rz) => {
    hkList.push(hkBoxGeo(c, w, hh, d2, x + ox, y, z + oz, rx, rz));
  });
  if (hk.top > top) top = hk.top;
  /* DRESSING BEGIN (wave 16 B2) */ g.userData.headY = hk.headY; /* DRESSING END */
  bld.userData.arch = h.arch.roof; bld.userData.sig = h.arch.sig;
  // the pilasters at the corners wear the city's trim, not one shared steel
  for (const px of [-wid/2 + .3, wid/2 - .3])
    add(fab.trim, .34, hgt * .92, .34, px, hgt * .46, -dep/2 + .2);
  // the kit hangs on this envelope: the same pool, the same materials, the
  // wall and roofline just drawn rather than a restated copy of them
  kitDress(h, style, fab, pool, ox, oz, wid, dep, hgt, g);
  bld.userData.top = top; bld.userData.style = style;
  if (h.stations.length) beaconAt.push(new THREE.Vector3(0, hgt + 2, 0));
  else beaconAt.push(null);
  return { mesh: bld, w: wid, d: dep };
}
/* The district's pooled decoration: one mesh per material, into the group.

   `shadow` is the pool's, not a per-piece flag, because a merged mesh has
   only one: the pieces that went in can no longer each answer for
   themselves. It matters - the hall roof pools its lamps with its trusses,
   and a luminaire that casts a shadow puts a dark bar under the light it is
   supposed to be giving - so it is stated at the flush rather than assumed. */
function flushParts(pool, g, shadow = true) {
  const out = [];
  for (const [m2, list] of pool) {
    const merged = mergeGeometries(list);
    list.forEach((ge) => ge.dispose());
    const mesh = new THREE.Mesh(merged, m2);
    mesh.castShadow = shadow; mesh.receiveShadow = true;
    g.add(mesh); out.push(mesh);
  }
  pool.clear();
  return out;
}
// the station beacons: one instanced draw for the campus, spun in the loop
let beaconAt = [], beaconInst = null, beaconSpin = 0;
const _bcnM = new THREE.Matrix4();
function flushBeacons(spots, g) {
  beaconInst = null;
  if (!spots.length) return;
  beaconInst = new THREE.InstancedMesh(new THREE.OctahedronGeometry(.9), mat.post, spots.length);
  beaconInst.userData.spots = spots;
  beaconInst.castShadow = true;
  spinBeacons(0);
  g.add(beaconInst);
}
function spinBeacons(dt) {
  if (!beaconInst) return;
  beaconSpin += dt * 1.1;
  const spots = beaconInst.userData.spots;
  for (let i = 0; i < spots.length; i++) {
    _bcnM.makeRotationY(beaconSpin).setPosition(spots[i]);
    beaconInst.setMatrixAt(i, _bcnM);
  }
  beaconInst.instanceMatrix.needsUpdate = true;
}


/* ------------------------------------------------------------ the kit ----
   kit/registry/kit.json declares eighteen pieces that hang on the OUTSIDE
   of every hall - stoop and tread, kerbs, parapet coping and corners,
   gutters, downpipes and a shoe, vents, an awning, a bollard, a hand rail,
   a sign bracket, conduit, a meter box, a planter and a roof ladder - each
   a recipe of boxes and cylinders with a triangle budget, a wall, a run, a
   datum and a count rule. It had been declared and never drawn.

   Pooled pieces go into the SAME district pool building() fills, keyed by
   the same material object, so flushParts() merges them into the mesh that
   material already has: a fabric.roof or fabric.trim piece costs no draw
   call at all, and mat.metal and mat.slab cost one each per district. The
   two instanced families (bollard, planter) are one InstancedMesh each per
   campus, built the way flushBeacons() builds the station beacons - but
   never THROUGH it: the beacons spin every frame, and a bollard that spins
   is a bug.

   The registry publishes no colours. A material is resolved BY NAME against
   the page's own tables and a name with nothing behind it throws, because
   a default here would be a piece wearing a colour nobody decided on.
   Every recipe produces EXACTLY the primitives the registry counted, and
   kitGeo() throws when the triangles come out different: the budget the
   probe reports is the budget that was drawn. */
const KIT_RUNS = { __KIT_RUNS__ };
const _kitE = new THREE.Euler(), _kitM = new THREE.Matrix4(), _kitP = new THREE.Matrix4();
// a box or a cylinder in the piece's own frame: centred on x, base at
// y = 0 on its datum, z = 0 at the wall it hangs on, +z pointing away
const kb = (w, h, d, x, y, z, rx = 0, ry = 0, rz = 0) => {
  const g = new THREE.BoxGeometry(w, h, d);
  g.applyMatrix4(_kitM.makeRotationFromEuler(_kitE.set(rx, ry, rz)).setPosition(x, y, z));
  return g;
};
const kc = (r, h, seg, capped, x, y, z, rx = 0, rz = 0) => {
  const g = new THREE.CylinderGeometry(r, r, h, seg, 1, !capped);
  g.applyMatrix4(_kitM.makeRotationFromEuler(_kitE.set(rx, 0, rz)).setPosition(x, y, z));
  return g;
};
const KIT_SHAPES = {
  'entry-stoop': ([w, h, d]) => [kb(w, .2, d, 0, h - .1, d / 2),            // the pad
    kb(w - .2, h - .2, d - .2, 0, (h - .2) / 2, d / 2),                    // the riser under it
    kb(.2, h, d, w / 2 - .1, h / 2, d / 2)],                               // one cheek wall
  'entry-step': ([w, h, d], K) => [kb(w, h, d, 0, h / 2, K['entry-stoop'].size_m[2] + d / 2 + .02)],
  'kerb-run': ([w, h, d]) => [kb(w, h, d, 0, h / 2, 0)],
  'parapet-coping': ([w, h, d]) => [kb(w, h, d, 0, h / 2, 0)],
  'parapet-corner': ([w, h, d]) => [kb(w, h, d, 0, h / 2, 0)],
  'eaves-gutter': ([w, h, d]) => [kb(w, h, d - .04, 0, h / 2, (d - .04) / 2),
    kc(.05, w, 6, false, 0, h * .4, d - .02, 0, Math.PI / 2)],            // the rolled bead
  'downpipe-run': ([w, h]) => [kc(w / 2, h, 8, false, 0, h / 2, w / 2 + .03),
    kb(.2, .1, .2, 0, h * .3, .06), kb(.2, .1, .2, 0, h * .78, .06)],      // two brackets
  'downpipe-shoe': ([w, h, d]) => [kc(w / 2, h, 6, true, 0, h / 2, d / 2, 1.1, 0)],
  'wall-vent': ([w, h, d]) => [kb(w, h, .06, 0, h / 2, .03),               // back plate
    kb(w, h / 2, d - .06, 0, h * .6, .03 + (d - .06) / 2),                 // the hood
    kc(.06, .2, 8, false, 0, h / 2, .1, Math.PI / 2, 0)],                  // the spigot
  'louvre-vent': ([w, h, d]) => [kb(w, h, d - .04, 0, h / 2, (d - .04) / 2),
    kb(w - .1, h - .1, .04, 0, h / 2, d - .02)],
  'door-awning': ([w, h, d]) => [kb(w, .1, d, 0, h - .05, d / 2),
    kb(.06, .06, d - .1, -(w / 2 - .1), h * .35, d / 2, -.5),
    kb(.06, .06, d - .1, w / 2 - .1, h * .35, d / 2, -.5)],
  'bollard': ([w, h]) => [kc(w / 2, h, 8, true, 0, h / 2, 0)],
  'wall-rail': ([w, h, d]) => [kc(h / 2, w, 6, false, 0, h / 2, d - .04, 0, Math.PI / 2),
    kb(.06, h, d, -(w / 2 - .2), h / 2, d / 2), kb(.06, h, d, w / 2 - .2, h / 2, d / 2)],
  'sign-bracket': ([w, h, d]) => [kb(.06, .06, w, 0, h - .03, w / 2),      // the arm
    kb(.06, .06, w * .9, 0, h * .5, w * .4, -.75),                         // the stay
    kb(d, h, .06, 0, h / 2, .03)],                                         // the wall plate
  'conduit-run': ([w, h]) => [kc(w / 2, h, 6, false, 0, h / 2, w / 2 + .02),
    kb(.12, .08, .1, 0, h * .25, .04), kb(.12, .08, .1, 0, h * .75, .04)], // two saddles
  'meter-box': ([w, h, d]) => [kb(w, h, d - .05, 0, h / 2, (d - .05) / 2),
    kb(w - .05, h - .05, .03, 0, h / 2, d - .03)],                         // its door
  'planter-tub': ([w, h, d]) => [kb(w, h, .08, 0, h / 2, -(d / 2 - .04)),
    kb(w, h, .08, 0, h / 2, d / 2 - .04),
    kb(.08, h, d - .16, -(w / 2 - .04), h / 2, 0), kb(.08, h, d - .16, w / 2 - .04, h / 2, 0)],
  'cage-ladder': ([w, h, d]) => [kb(.06, h, .06, -(w / 2 - .03), h / 2, d - .03),
    kb(.06, h, .06, w / 2 - .03, h / 2, d - .03),
    ...[0, 1, 2, 3].map((i) => kb(w - .06, .05, .05, 0, h * (.2 + .2 * i), d - .03))],
};
function kitMat(name, fab) {
  const m2 = name.startsWith('mat.') ? mat[name.slice(4)]
    : name.startsWith('fabric.') ? fab[name.slice(7)] : null;
  if (!m2 || !m2.isMaterial)
    throw new Error('kit material ' + name + ' names nothing this page builds');
  return m2;
}
// one piece's geometry, fresh and owned by whoever asked for it
function kitGeo(pid) {
  const p = D.kit.pieces[pid], shape = KIT_SHAPES[pid];
  if (!shape) throw new Error('kit piece ' + pid + ' has no shape in this page');
  const parts = shape(p.size_m, D.kit.pieces);
  const g = mergeGeometries(parts);
  parts.forEach((ge) => ge.dispose());
  const tris = g.index.count / 3;
  if (tris !== p.tri_budget)
    throw new Error('kit piece ' + pid + ' built ' + tris + ' triangles; the registry budgets ' + p.tri_budget);
  return g;
}
// a per-campus cache of the base geometry each pooled piece is cloned from
const kitGeoCache = new Map();
const kitBase = (pid) => {
  let g = kitGeoCache.get(pid);
  if (!g) { g = kitGeo(pid); kitGeoCache.set(pid, g); }
  return g;
};
let kitInst = new Map(), kitStat = null;
function kitReset() {
  kitInst = new Map();
  kitStat = { pieces: 0, tris: 0, byFamily: {}, newCalls: 0, pooled: new Set(),
              instanced: 0, instances: 0 };
}
/* Where the i-th of n pieces of a family stands on a hall of wid x dep,
   in the hall's own frame (door toward -z): [x, z, ry]. Side pieces
   alternate walls and spread along the depth; front and back pieces take
   a fixed station beside the door or the service wall and step sideways
   for any extra the count rule asks for; the parapet coping walks the roof
   perimeter at even spacing. */
function kitSpot(pid, fam, i, n, wid, dep) {
  const hw = wid / 2, hd = dep / 2;
  const side = i % 2 ? 1 : -1;                     // alternate the two side walls
  const k = (i - i % 2) / 2, nSide = i % 2 ? Math.floor(n / 2) : Math.ceil(n / 2);
  const along = -hd + (k + .5) * dep / nSide;      // spread along the depth
  const step = (i % 2 ? -1 : 1) * Math.ceil(i / 2); // 0, +1, -1, +2, -2 ...
  switch (fam) {
    case 'stoop': case 'step': return [step * 3, -hd, Math.PI];
    case 'awning': return [step * 2.8, -hd, Math.PI];
    case 'rail': return [1.9 + step * 2.8, -hd, Math.PI];
    case 'sign-bracket': return [-2.2 + step * 2.8, -hd, Math.PI];
    case 'kerb': return [side * 1.35, -hd - 2.5 - k * 4.2, Math.PI / 2];
    case 'bollard': return [side * 1.7, -hd - 1.4 - k * 1.5, 0];
    case 'planter': return [side * 3.2, -hd - 1.3 - k * 1.6, 0];
    case 'downpipe': return [side * hw, hd - .6 - k * 3, side * Math.PI / 2];
    case 'gutter': return [side * (hw + .12), along, side * Math.PI / 2];
    case 'vent': return pid === 'louvre-vent'
      ? [hw, -hd + dep * .25 + k * 2, Math.PI / 2]
      : [side * hw, along, side * Math.PI / 2];
    case 'conduit': return [-3 + step * 1.2, hd, 0];
    case 'meter-box': return [2.5 + step * 1.2, hd, 0];
    case 'cage-ladder': return [4.2 + step * 1.2, hd, 0];
    case 'parapet': {
      if (pid === 'parapet-corner') return [side * (hw - .35), -hd + .35, 0];
      const P = 2 * (wid + dep);
      let u = (i + .5) * P / n;                    // walk the roof edge
      if (u < wid) return [-hw + u, -hd + .3, 0];
      u -= wid; if (u < dep) return [hw - .3, -hd + u, Math.PI / 2];
      u -= dep; if (u < wid) return [hw - u, hd - .3, 0];
      u -= wid; return [-hw + .3, hd - u, Math.PI / 2];
    }
    default: throw new Error('kit family ' + fam + ' has no station on a hall');
  }
}
/* Dress one hall. Called from building() with the envelope it just drew,
   so the kit hangs on the wall that is there rather than on a restated
   one; pooled geometry lands in the district pool building() is filling,
   instanced pieces queue a matrix for flushKit(). */
function kitDress(h, style, fab, pool, ox, oz, wid, dep, hgt, bg) {
  const K = D.kit, facade = fab.spec.facade;
  // where the roof meets the wall: under the hue band on a gable, whose
  // pitched slabs come down past it; on top of the band otherwise
  const eaves = style === 'gable' ? hgt - .65 : hgt + .25;
  const cg = bg.parent;
  cg.updateWorldMatrix(true, false);
  for (const [pid, p] of Object.entries(K.pieces)) {
    const pl = K.placement[p.family];
    if (!pl.rooflines.includes(style) || !pl.facades.includes(facade)) continue;
    const c = K.counts_rules[pid];
    let n;
    if (c.mode === 'per_hall') n = c.n;
    else if (c.mode === 'per_run_m') n = Math.ceil(KIT_RUNS[pl.run](bg.userData.kitRun.wid, bg.userData.kitRun.dep) / c.every_m);
    else throw new Error('kit count mode ' + c.mode + ' is not one this page resolves');
    let y;
    if (pl.datum === 'grade') y = 0;
    else if (pl.datum === 'wall') y = pl.offset_m;
    else if (pl.datum === 'eaves') y = eaves + pl.offset_m;
    else throw new Error('kit datum ' + pl.datum + ' is not one this page resolves');
    const m2 = kitMat(p.material, fab);
    for (let i = 0; i < n; i++) {
      const [x, z, ry] = kitSpot(pid, p.family, i, n, wid, dep);
      _kitP.makeRotationY(ry).setPosition(x + ox, y, z + oz);
      if (p.merges === 'pooled') {
        if (!pool.has(m2)) { kitStat.newCalls++; }
        kitStat.pooled.add(p.material);
        (pool.get(m2) ?? pool.set(m2, []).get(m2)).push(kitBase(pid).clone().applyMatrix4(_kitP));
      } else if (p.merges === 'instanced') {
        (kitInst.get(pid) ?? kitInst.set(pid, []).get(pid))
          .push(cg.matrixWorld.clone().multiply(_kitP));
      } else throw new Error('kit piece ' + pid + ' asks to merge as ' + p.merges + ', which this page does not grant');
      kitStat.pieces++; kitStat.tris += p.tri_budget;
      kitStat.byFamily[p.family] = (kitStat.byFamily[p.family] ?? 0) + 1;
    }
  }
}
// the two instanced families: one InstancedMesh per piece per campus, its
// matrices written once at build. Owned by the campus group, freed with it;
// the material is a page-wide singleton disposeOf() already knows to keep.
function flushKit(g) {
  for (const [pid, mats] of kitInst) {
    const p = D.kit.pieces[pid];
    const im = new THREE.InstancedMesh(kitGeo(pid), kitMat(p.material, fabricOf(campusKey)), mats.length);
    mats.forEach((m, i) => im.setMatrixAt(i, m));
    im.instanceMatrix.needsUpdate = true;
    im.castShadow = true; im.receiveShadow = true;
    im.userData.kit = pid;
    g.add(im);
    kitStat.instanced++; kitStat.instances += mats.length;
  }
  kitInst.clear();
  for (const ge of kitGeoCache.values()) ge.dispose();   // the clones are merged already
  kitGeoCache.clear();
}
/* The campus layout as the scene built it, for the geo 3D globe (geo3d/
   mirrors it in Python and checks the two agree). Read back off the SAME
   objects buildCampus() made - each district's group, each hall's wall box
   - never recomputed here, so a change to the layout cannot leave this
   answering for the old one. Scene metres: north = -Z, east = +X, about
   the plaza centre. psi is the district group's rotation.y (local +z points
   outward, doors face the plaza). h is the wall box; top is the highest
   point of the hall's own envelope pieces (roofline, rooftop unit). */
window.__tc3dLayout = () => {
  const k = campusGroup && campusGroup.userData.key;
  if (!k) return null;
  campusGroup.updateMatrixWorld(true);
  const districts = campusGroup.children.filter((o) => o.userData.district)
    .map((cg) => ({ key: cg.userData.district, cx: cg.position.x,
                    cz: cg.position.z, psi: cg.rotation.y }));
  const p = new THREE.Vector3();
  const halls = buildings.map((b) => {
    const cg = b.parent.parent;
    if (!cg.userData.district) throw new Error('hall ' + b.userData.slug + ' is not inside a district group');
    campusGroup.worldToLocal(b.getWorldPosition(p));
    const g = b.geometry.parameters;
    return { slug: b.userData.slug, district: cg.userData.district,
             x: p.x, z: p.z, w: g.width, d: g.depth, h: g.height,
             top: b.userData.top, roof: b.userData.style, psi: cg.rotation.y,
             arch: b.userData.arch, sig: b.userData.sig, rot: b.userData.rot,
             door: b.userData.door ? { x: b.userData.door.x, z: b.userData.door.z } : null };
  });
  return { campus: k, frame: { north: '-Z', east: '+X', units: 'm' },
           districts, halls };
};
window.__tc3dKit = () => {
  const k = campusGroup && campusGroup.userData.key;
  if (!k || !kitStat) return null;
  const hub = !D.campuses[k].districts.length;      // a hub has no halls to dress
  const decl = D.kit.budget.campuses[k];
  if (!hub && !decl) throw new Error('kit budget has no row for campus ' + k);
  return { campus: k, pieces: kitStat.pieces, tris: kitStat.tris,
           byFamily: { ...kitStat.byFamily },
           pooledMaterials: [...kitStat.pooled].sort(),
           pooledCalls: kitStat.newCalls, instancedCalls: kitStat.instanced,
           instances: kitStat.instances,
           drawCallsAdded: kitStat.newCalls + kitStat.instanced,
           declared: hub ? { hub: true, pieces: 0, triangles: 0, draw_calls: 0 }
             : { pieces: decl.pieces, triangles: decl.triangles,
                 draw_calls: decl.draw_calls, by_family: decl.by_family },
           ceiling: { draw_calls: D.kit.budget.draw_call_ceiling,
                      triangles: D.kit.budget.triangle_ceiling } };
};

/* Roads and lane dashes accumulate in the district's own frame and merge
   into ONE mesh per material per campus build (the dashes were the largest
   single mesh swarm on the board; the road planes were the next). Each
   piece is carried into campus coordinates through the district group's
   world matrix as it is added - the dashes used to be merged straight into
   the campus group in district-local (u, v), which drew them across the
   plaza instead of along their streets. */
const roadAcc = new Map();          // material -> [world-space geometries]
let dashAcc = [], dashFrame = null;
const _rdM = new THREE.Matrix4();
function roadRect(u, v, w, len, m, g, y = .05) {
  const ge = new THREE.PlaneGeometry(w, len);
  _rdM.makeRotationX(-Math.PI / 2).setPosition(u, y, v);
  g.updateWorldMatrix(true, false);
  ge.applyMatrix4(_rdM).applyMatrix4(g.matrixWorld);
  (roadAcc.get(m) ?? roadAcc.set(m, []).get(m)).push(ge);
  return { u, v, w, h: len };
}
function flushRoads(g) {
  for (const [m, list] of roadAcc) {
    const merged = mergeGeometries(list);
    list.forEach((ge) => ge.dispose());
    const mesh = new THREE.Mesh(merged, m);
    mesh.receiveShadow = true;
    g.add(mesh);            // roadCount counts rectangles laid, not meshes drawn
  }
  roadAcc.clear();
}
function dashGeo(w, d2, x, z, ry = 0) {
  const ge = new THREE.BoxGeometry(w, .02, d2);
  ge.applyMatrix4(new THREE.Matrix4().makeRotationY(ry).setPosition(x, .09, z));
  if (dashFrame) { dashFrame.updateWorldMatrix(true, false); ge.applyMatrix4(dashFrame.matrixWorld); }
  dashAcc.push(ge);
}
function dashesU(u0, u1, v, g) {
  dashFrame = g;
  for (let u = u0 + 2; u < u1 - 2; u += 4) dashGeo(1.6, .16, u, v);
  dashFrame = null;
}
function dashesV(v0, v1, u, g) {
  dashFrame = g;
  for (let v = v0 + 2; v < v1 - 2; v += 4) dashGeo(.16, 1.6, u, v);
  dashFrame = null;
}
function flushDashes(g) {
  if (!dashAcc.length) return;
  const merged = mergeGeometries(dashAcc);
  dashAcc.forEach((ge) => ge.dispose());
  dashAcc = [];
  const mesh = new THREE.Mesh(merged, mat.paint);
  mesh.receiveShadow = true;
  g.add(mesh);
}

/* DRESSING BEGIN (wave 16 B2): THE CAMPUS FROM THE STREET - every hall named on its own front, and the
   site furnished the way a campus is: lights along its roads, seats around its plaza.

   HALL NAME BOARDS. eval_campuses found that no campus view names a single hall - a hall was named only
   from inside it - and that hanging one label SPRITE per hall could not survive the declutter (13 of 51
   names stood on the flagship, and the overlapping pairs went past their cap). These are not sprites. A
   name board is part of the building: fixed to its front wall over the window band, facing its own walk,
   readable as you approach and simply small from 461 m up, as a real one is. Being geometry, they take no
   part in the declutter and are not in __tc3dLabelRects(), so no legibility row moves. Every board of a
   campus is a cell of ONE canvas atlas and a quad of ONE merged geometry: one draw call for 51 boards. The
   board colours are the facades pack's AUTHORED sign palettes, picked per hall by a hash of its slug, so a
   campus reads as many buildings rather than one stamp; the words are the hall's own registry name and
   its district in this locale.

   STREET LIGHTS AND SEATS. Lamp standards along the inner edge of the ring road and down one side of
   every street the site plan lays, never on a road or a lot and never within a spacing of each other; and
   benches on the outer edge of the plaza walkway, facing in. Each family is ONE InstancedMesh per campus,
   in the city's own trim (lamps) and the shared timber (benches). AUTHORED placement rules on the
   AUTHORED site plan; schematic street furniture, not any manufacturer's product. Both are solid to the
   walker (campusSolid discs, B3). */
let bdCamp = null, bdCampStat = null;
const BD_LAMP_EVERY_M = 48, BD_BENCHES = 8;
function bdHash(str) { let x = 2166136261; for (const ch of str) { x ^= ch.charCodeAt(0); x = Math.imul(x, 16777619); } return x >>> 0; }
function bdBoxGeo(w, h, d, x, y, z) { const ge = new THREE.BoxGeometry(w, h, d); ge.translate(x, y, z); return ge; }
function bdNameBoards(g) {
  const list = bdCamp.boards;
  if (!list.length) return { boards: 0, tris: 0, atlas: null };
  const CW = TEX_TIER_PX[texTier] >= TEX_TIER_PX.high ? 1024 : 512, CH = CW / 8, COLS = 2;
  const rows = 1 << Math.ceil(Math.log2(Math.ceil(list.length / COLS)));
  const cv = document.createElement('canvas'); cv.width = CW * COLS; cv.height = rows * CH;
  const cx2 = cv.getContext('2d');
  const pals = D.facadeSigns.palettes;
  const geos = [];
  list.forEach((bd, i) => {
    const col = i % COLS, row = Math.floor(i / COLS), x0 = col * CW, y0 = row * CH;
    const [ground, ink] = pals[bdHash(bd.h.slug) % pals.length];
    cx2.fillStyle = ground; cx2.fillRect(x0, y0, CW, CH);
    cx2.fillStyle = `hsl(${D.districts[bd.h.district].hue} 58% 50%)`; cx2.fillRect(x0, y0 + CH - CH * .1, CW, CH * .1);
    cx2.fillStyle = ink; cx2.textAlign = 'center'; cx2.textBaseline = 'middle';
    const name = String(bd.h.name), sub = String(D.i18n[loc].districts[bd.h.district] ?? '');
    let fs = Math.round(CH * .46);
    cx2.font = `700 ${fs}px ${lblFace('display')}`;
    while (fs > 10 && cx2.measureText(name).width > CW * .92) { fs--; cx2.font = `700 ${fs}px ${lblFace('display')}`; }
    cx2.fillText(name, x0 + CW / 2, y0 + CH * .38);
    let ss = Math.round(CH * .2);
    cx2.font = `${ss}px ${lblFace('body')}`;
    while (ss > 8 && cx2.measureText(sub).width > CW * .9) { ss--; cx2.font = `${ss}px ${lblFace('body')}`; }
    cx2.fillText(sub, x0 + CW / 2, y0 + CH * .74);
    /* the board on the archetype's own front header (web/hallkit.py: the cladding from headY to the eaves,
       outer face 0.33 m proud of the wall), centred between headY and the cornice's underside, and no
       wider than 9 m - the front roll-up door at campus scale starts 4.68 m off the centre line at its
       widest - nor than eight times the height the header leaves it */
    if (typeof bd.headY !== 'number') throw new Error('hall ' + bd.h.slug + ': its archetype reported no header height');
    const room = bd.hgt - .7 - bd.headY;
    const BH = Math.min(9 / 8, room * .8), BW = BH * 8;
    const y = (bd.headY + bd.hgt - .7) / 2;
    const q = new THREE.PlaneGeometry(BW, BH);
    const uv = q.attributes.uv;
    const u0 = x0 / cv.width, u1 = (x0 + CW) / cv.width, v1 = 1 - y0 / cv.height, v0 = 1 - (y0 + CH) / cv.height;
    for (let k = 0; k < uv.count; k++) { uv.setX(k, uv.getX(k) > .5 ? u1 : u0); uv.setY(k, uv.getY(k) > .5 ? v1 : v0); }
    q.rotateY(Math.PI);                               // the front faces -z, and reads from there
    q.translate(0, y, -bd.d / 2 - .38);
    bd.bg.updateWorldMatrix(true, false);
    q.applyMatrix4(bd.bg.matrixWorld);
    geos.push(q);
  });
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace; texMip(tex);
  const m = new THREE.Mesh(mergeGeometries(geos), new THREE.MeshStandardMaterial({
    map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: .18, roughness: .6 }));
  geos.forEach((q) => q.dispose());
  m.name = 'bd-hall-boards'; m.castShadow = false; m.receiveShadow = false;
  g.add(m);
  return { boards: list.length, tris: m.geometry.index.count / 3, atlas: cv.width + 'x' + cv.height };
}
function bdLampGeo() {
  // a standard and an arm carrying its head, 24 triangles: +x is toward the road
  const parts = [bdBoxGeo(.16, 6, .16, 0, 3, 0), bdBoxGeo(1.3, .14, .24, .6, 5.9, 0)];
  const ge = mergeGeometries(parts); parts.forEach((p) => p.dispose()); return ge;
}
function bdBenchGeo() {
  // a seat, a back and two end frames: the sitter faces +z
  const parts = [bdBoxGeo(1.7, .06, .44, 0, .46, 0), bdBoxGeo(1.7, .38, .05, 0, .72, -.2),
                 bdBoxGeo(.07, .46, .42, -.78, .23, 0), bdBoxGeo(.07, .46, .42, .78, .23, 0)];
  const ge = mergeGeometries(parts); parts.forEach((p) => p.dispose()); return ge;
}
function bdFurniture(g, rr) {
  const lamps = [];                                    // [x, z, ry]
  const roads = bdCamp.roads, rects = bdCamp.rects;
  const onRoad = (x, z, m) => roads.some((r) => Math.abs(x - r.u) < r.w / 2 + m && Math.abs(z - r.v) < r.h / 2 + m);
  const onLot = (x, z, m) => rects.some((b) => Math.abs(x - b.u) < b.hw + m && Math.abs(z - b.v) < b.hd + m);
  const free = (x, z) => !onRoad(x, z, .4) && !onLot(x, z, 1) && Math.hypot(x, z) > 30
    && !lamps.some(([a, b]) => Math.hypot(x - a, z - b) < BD_LAMP_EVERY_M * .6);
  // the ring road, on its inner edge, the arm reaching out over the carriageway
  const ringR = rr - 2.4 - 1.1, nRing = Math.max(8, Math.round(2 * Math.PI * ringR / BD_LAMP_EVERY_M));
  for (let i = 0; i < nRing; i++) {
    const th = (i + .5) / nRing * Math.PI * 2, x = Math.cos(th) * ringR, z = Math.sin(th) * ringR;
    if (free(x, z)) lamps.push([x, z, -th]);
  }
  // one side of every street and walk the plan lays, the arm over it
  for (const r of bdCamp.lit.filter((q) => q.w >= 5 || q.h >= 5)) {
    const alongZ = r.h >= r.w, len = alongZ ? r.h : r.w;
    const n = Math.floor((len - 8) / BD_LAMP_EVERY_M) + 1;
    for (let i = 0; i < n; i++) {
      const t = -len / 2 + 4 + (n === 1 ? (len - 8) / 2 : i * (len - 8) / (n - 1));
      const x = alongZ ? r.u + r.w / 2 + 1.1 : r.u + t, z = alongZ ? r.v + t : r.v + r.h / 2 + 1.1;
      if (free(x, z)) lamps.push([x, z, alongZ ? Math.PI : Math.PI / 2]);
    }
  }
  const benches = [];
  for (let i = 0; i < BD_BENCHES; i++) {
    const th = (i + .5) / BD_BENCHES * Math.PI * 2, rad = 26.4;
    benches.push([Math.cos(th) * rad, Math.sin(th) * rad, Math.PI / 2 - th + Math.PI]);
  }
  const fab = fabricOf(campusKey);
  const out = [];
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), S = new THREE.Vector3(1, 1, 1), P = new THREE.Vector3();
  for (const [list, geo, m2, name] of [[lamps, bdLampGeo(), fab.trim, 'bd-lamps'], [benches, bdBenchGeo(), mat.wood, 'bd-benches']]) {
    if (!list.length) { geo.dispose(); continue; }
    const im = new THREE.InstancedMesh(geo, m2, list.length);
    list.forEach(([x, z, ry], i) => { Q.setFromAxisAngle(Y, ry); P.set(x, 0, z); M.compose(P, Q, S); im.setMatrixAt(i, M); });
    /* (B3) and they are SOLID, recorded where they are built through the grounds' own campusSolid(): a lamp
       standard is a disc its own width, a bench a disc that covers its seat, so the walker goes round them
       as it goes round the yard's mast */
    for (const [x, z] of list) campusSolid(x, z, name === 'bd-lamps' ? .12 : .6);
    im.instanceMatrix.needsUpdate = true; im.computeBoundingSphere();
    im.castShadow = true; im.receiveShadow = true; im.name = name;
    g.add(im);
    out.push({ name, count: list.length, tris: geo.index.count / 3 * list.length });
  }
  return out;
}
function bdDressCampus(g, rr) {
  const boards = bdNameBoards(g), furniture = bdFurniture(g, rr);
  return { key: bdCamp.key, boards, furniture,
           drawCalls: (boards.boards ? 1 : 0) + furniture.length,
           tris: boards.tris + furniture.reduce((a, f) => a + f.tris, 0) };
}
window.__tc3dCampusDressing = () => (campusGroup && bdCampStat ? JSON.parse(JSON.stringify(bdCampStat)) : null);
/* DRESSING END */
/* ------------------------------ campus dressing, keyed by campus slug --- */
function dressCampus(key, g, R) {
  if (key === 'treasure-island') {
    // the island: a bay ring beyond the ground's edge and a flag over the plaza
    const bay = new THREE.Mesh(new THREE.RingGeometry(GROUND_R - 2, GROUND_R + 760, 64), mat.water);
    bay.rotation.x = -Math.PI / 2; bay.position.y = -.08; g.add(bay);
    box(.14, 15, .14, mat.metal, 0, 7.5, -30, g);
    const flag = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 2.6),
      new THREE.MeshStandardMaterial({ color: 0xE8A33D, side: THREE.DoubleSide }));
    flag.position.set(2.4, 13.4, -30); g.add(flag);
  }
  if (key === 'oakland') {
    // container rows and a gantry crane on the estuary edge
    const cols = [0xB3462F, 0x3A5A78, 0x5B7A5A, 0x8a6a42, 0x41626b];
    for (let i = 0; i < 14; i++) {
      const cx = -46 + (i % 7) * 15, cz = R + 34 + Math.floor(i / 7) * 6;
      const stack = 1 + (i * 7) % 3;
      for (let sN = 0; sN < stack; sN++) {
        const c = box(12, 2.6, 2.5, new THREE.MeshStandardMaterial({
          color: cols[(i + sN) % cols.length], roughness: .8 }),
          cx, 1.3 + sN * 2.6, cz, g);
        c.castShadow = true;
      }
    }
    for (const lx of [-14, 14]) {
      box(1.2, 26, 1.2, mat.metal, lx, 13, R + 46, g);
      box(1.2, 26, 1.2, mat.metal, lx, 13, R + 52, g);
    }
    box(34, 1.6, 2, mat.post, 0, 26, R + 49, g);
    const quay = new THREE.Mesh(new THREE.PlaneGeometry(400, 160), mat.water);
    quay.rotation.x = -Math.PI / 2; quay.position.set(0, -.06, R + 140); g.add(quay);
  }
  if (key === 'new-orleans') {
    // the river: a broad channel, pilings, and a working barge
    const river = new THREE.Mesh(new THREE.PlaneGeometry(560, 130), mat.water);
    river.rotation.x = -Math.PI / 2; river.position.set(0, -.06, R + 105); g.add(river);
    box(440, 2.4, 5, mat.slab, 0, 1.2, R + 38, g);      // the levee
    for (let i = 0; i < 12; i++)
      box(.8, 3.6, .8, mat.wood, -110 + i * 20, 1.2, R + 50, g);
    box(30, 2, 10, mat.part, 26, .9, R + 78, g);        // barge hull
    box(6, 3, 4, mat.metal, 36, 3.4, R + 78, g);        // wheelhouse
  }
  if (key === 'houston') {
    // the hub has no district ring to dress a road frontage against, so
    // its skyline stands free on the green: a refinery silhouette on the
    // horizon (tanks, a flare stack) rather than anything at the plaza -
    // a hub campus is a real place to stand, not an empty green circle
    const tankMat = new THREE.MeshStandardMaterial({ color: 0x7a8288, roughness: .85 });
    for (let i = 0; i < 6; i++) {
      const ang = i / 6 * Math.PI * 2 + .3, rad = R + 60 + (i % 2) * 22;
      const h = 9 + (i % 3) * 4;
      const t = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, h, 16), tankMat);
      t.position.set(Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad);
      t.castShadow = true; g.add(t);
    }
    const stack = box(1.6, 34, 1.6, mat.metal, R + 92, 17, -R - 20, g);
    stack.castShadow = true;
    const flame = new THREE.Mesh(new THREE.ConeGeometry(1.4, 3.6, 8),
      new THREE.MeshBasicMaterial({ color: 0xff8a3c }));
    flame.position.set(R + 92, 35.6, -R - 20); g.add(flame);
    const chan = new THREE.Mesh(new THREE.PlaneGeometry(420, 90), mat.water);
    chan.rotation.x = -Math.PI / 2; chan.position.set(0, -.06, -(R + 130)); g.add(chan);
  }
  if (key === 'chicago') {
    // the second hub, dressed the same way as the first: a free skyline
    // on the green rather than anything at the plaza. Generic massing
    // only - no real building is modeled or named - plus an elevated
    // rail viaduct, schematic like every road on this network.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0x2b3038, roughness: .8 });
    for (let i = 0; i < 9; i++) {
      const ang = i / 9 * Math.PI * 2 + .5, rad = R + 55 + (i % 3) * 16;
      const h = 14 + (i * 5) % 26;
      const t = box(4.4, h, 4.4, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const pierMat = mat.metal;
    for (let i = 0; i < 10; i++) {
      const px = -108 + i * 24;
      box(1, 8, 1, pierMat, px, 4, R + 70, g);
      box(1, 8, 1, pierMat, px, 4, R + 78, g);
    }
    const track = box(240, .8, 10, mat.part, -0, 8.2, R + 74, g);
    track.castShadow = true;
    const lake = new THREE.Mesh(new THREE.PlaneGeometry(460, 140), mat.water);
    lake.rotation.x = -Math.PI / 2; lake.position.set(0, -.06, -(R + 140)); g.add(lake);
  }
  if (key === 'seattle') {
    // the third hub, dressed the same way as the first two: a free
    // skyline on the green rather than anything at the plaza. Generic
    // massing only - no real building is modeled or named - plus a
    // container-gantry crane for the working port and the Sound itself
    // as a schematic water band.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0x333c42, roughness: .82 });
    for (let i = 0; i < 8; i++) {
      const ang = i / 8 * Math.PI * 2 + .4, rad = R + 58 + (i % 2) * 18;
      const h = 10 + (i % 4) * 6;
      const t = box(5, h, 5, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const craneMat = mat.metal;
    const craneLeg1 = box(1.2, 20, 1.2, craneMat, R + 96, 10, -R - 16, g);
    const craneLeg2 = box(1.2, 20, 1.2, craneMat, R + 96, 10, -R - 30, g);
    craneLeg1.castShadow = craneLeg2.castShadow = true;
    const craneBoom = box(60, 1.4, 1.4, craneMat, R + 66, 20.6, -R - 23, g);
    craneBoom.castShadow = true;
    const sound = new THREE.Mesh(new THREE.PlaneGeometry(460, 140), mat.water);
    sound.rotation.x = -Math.PI / 2; sound.position.set(0, -.06, -(R + 130)); g.add(sound);
  }
  if (key === 'pittsburgh') {
    // the fourth hub, dressed the same way as the first three: a free
    // skyline on the green rather than anything at the plaza. Generic
    // massing only - no real building is modeled or named - plus a
    // schematic steel truss bridge, standing in for the bridge city's
    // best-known feature, and a river band behind it.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0x3a3630, roughness: .8 });
    for (let i = 0; i < 7; i++) {
      const ang = i / 7 * Math.PI * 2 + .35, rad = R + 56 + (i % 2) * 20;
      const h = 11 + (i % 3) * 7;
      const t = box(4.6, h, 4.6, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const steelMat = mat.metal;
    for (const bx of [-14, 14]) {
      const pier = box(1, 9, 1, steelMat, bx, 4.5, R + 60, g);
      pier.castShadow = true;
    }
    const deck = box(30, .8, 4, mat.road, 0, 9, R + 60, g);
    deck.castShadow = true;
    for (let i = 0; i < 6; i++) {
      const sx = -13 + i * 5.2;
      const strut = box(.7, 6.5, .7, steelMat, sx, 12.2, R + 60, g);
      strut.rotation.z = (i % 2 === 0) ? .5 : -.5;
      strut.castShadow = true;
    }
    const river = new THREE.Mesh(new THREE.PlaneGeometry(420, 120), mat.water);
    river.rotation.x = -Math.PI / 2; river.position.set(0, -.06, -(R + 120)); g.add(river);
  }
  if (key === 'denver') {
    // the fifth hub, dressed the same way as the first four: a free
    // skyline on the green rather than anything at the plaza, plus a
    // schematic mountain-range silhouette standing on the western
    // horizon for the Front Range/Rockies the campus is named for.
    // Generic massing only - no real building or peak is modeled or
    // named.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0x35383c, roughness: .8 });
    for (let i = 0; i < 8; i++) {
      const ang = i / 8 * Math.PI * 2 + .3, rad = R + 56 + (i % 2) * 18;
      const h = 10 + (i % 3) * 6;
      const t = box(4.6, h, 4.6, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const peakMat = new THREE.MeshStandardMaterial({ color: 0x565a5e, roughness: .95 });
    const snowMat = new THREE.MeshStandardMaterial({ color: 0xe8ecef, roughness: .7 });
    for (let i = 0; i < 9; i++) {
      const px = -180 + i * 46, ph = 26 + (i % 4) * 10;
      const peak = new THREE.Mesh(new THREE.ConeGeometry(22, ph, 4), peakMat);
      peak.rotation.y = Math.PI / 4;
      peak.position.set(px, ph / 2, -(R + 170));
      peak.castShadow = true; g.add(peak);
      const cap = new THREE.Mesh(new THREE.ConeGeometry(8, ph * .28, 4), snowMat);
      cap.rotation.y = Math.PI / 4;
      cap.position.set(px, ph - ph * .14, -(R + 170));
      g.add(cap);
    }
  }
  if (key === 'miami') {
    // the sixth hub, dressed the same way as the first five: a free
    // skyline on the green rather than anything at the plaza, plus a
    // schematic gantry crane standing in for the working seaport at
    // Dodge Island and a row of stylized palm silhouettes along the
    // shore. Generic massing only - no real building, crane or palm
    // species is modeled or named.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0xe4e0d4, roughness: .75 });
    for (let i = 0; i < 8; i++) {
      const ang = i / 8 * Math.PI * 2 + .25, rad = R + 56 + (i % 2) * 18;
      const h = 12 + (i % 4) * 8;
      const t = box(4.8, h, 4.8, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const craneMat = mat.metal;
    const craneLeg1 = box(1.2, 18, 1.2, craneMat, R + 92, 9, -R - 18, g);
    const craneLeg2 = box(1.2, 18, 1.2, craneMat, R + 92, 9, -R - 32, g);
    craneLeg1.castShadow = craneLeg2.castShadow = true;
    const craneBoom = box(56, 1.4, 1.4, craneMat, R + 64, 18.6, -R - 25, g);
    craneBoom.castShadow = true;
    const trunkMat = new THREE.MeshStandardMaterial({ color: 0x6b5238, roughness: .9 });
    const frondMat = new THREE.MeshStandardMaterial({ color: 0x2f6b3a, roughness: .8 });
    for (let i = 0; i < 7; i++) {
      const px = -160 + i * 50, pz = R + 96;
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(.55, .8, 9, 6), trunkMat);
      trunk.position.set(px, 4.5, pz);
      trunk.castShadow = true; g.add(trunk);
      for (let k = 0; k < 6; k++) {
        const frond = new THREE.Mesh(new THREE.ConeGeometry(.6, 5.5, 3), frondMat);
        frond.position.set(px, 9.6, pz);
        frond.rotation.z = Math.PI / 2.3;
        frond.rotation.y = k / 6 * Math.PI * 2;
        frond.castShadow = true; g.add(frond);
      }
    }
    const bay = new THREE.Mesh(new THREE.PlaneGeometry(480, 150), mat.water);
    bay.rotation.x = -Math.PI / 2; bay.position.set(0, -.06, -(R + 140)); g.add(bay);
  }
  if (key === 'detroit') {
    // the seventh and final hub, dressed the same way as the first six: a
    // free skyline on the green rather than anything at the plaza, plus a
    // row of schematic factory sheds and smokestacks standing in for a
    // century of automotive-industrial manufacturing, and the Detroit
    // River as schematic water along the campus's southern edge. Generic
    // massing only - no real plant, building or stack is modeled or named.
    const skyMat = new THREE.MeshStandardMaterial({ color: 0x4a4640, roughness: .8 });
    for (let i = 0; i < 8; i++) {
      const ang = i / 8 * Math.PI * 2 + .2, rad = R + 56 + (i % 2) * 18;
      const h = 11 + (i % 3) * 7;
      const t = box(4.6, h, 4.6, skyMat, Math.cos(ang) * rad, h / 2, Math.sin(ang) * rad, g);
      t.castShadow = true;
    }
    const shedMat = new THREE.MeshStandardMaterial({ color: 0x585048, roughness: .85 });
    const stackMat = new THREE.MeshStandardMaterial({ color: 0x3a3632, roughness: .7 });
    const bandMat = new THREE.MeshStandardMaterial({ color: 0xb3402a, roughness: .6 });
    for (let i = 0; i < 4; i++) {
      const sx = -150 + i * 44, sz = R + 96;
      const shed = box(30, 8, 14, shedMat, sx, 4, sz, g);
      shed.castShadow = true;
      for (let k = 0; k < 2; k++) {
        const stx = sx - 8 + k * 16;
        const stack = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.5, 16, 10), stackMat);
        stack.position.set(stx, 16, sz);
        stack.castShadow = true; g.add(stack);
        const band = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 1.2, 10), bandMat);
        band.position.set(stx, 22, sz); g.add(band);
      }
    }
    const river = new THREE.Mesh(new THREE.PlaneGeometry(480, 140), mat.water);
    river.rotation.x = -Math.PI / 2; river.position.set(0, -.06, -(R + 140)); g.add(river);
  }
}

/* ------------------------------------------------- the city layer -------- */
// A campus with a RECORDED city frame (New Orleans, from Locator.X's
// region record) grows into its real surroundings: each institution from
// the POI table stands at its true east/north offset (13 units per km,
// walkable), joined to the ring road by SCHEMATIC avenues; the river and
// lake bands are schematic too, and the labels say which is which.
let cityPois = 0, walkLim = 169, cityHits = [], chapterHit = [], restorationHits = [];

/* The regional chapter hall: one pavilion on each plaza carrying every
   union homed elsewhere - the 111-trade network made visible per campus.
   An Academy structure only; the panel repeats the no-local-named honesty. */
function openChapters() {
  // the guide answers about the panel you are reading, not the world
  // behind it; marked on the element so no block has to own the variable
  document.getElementById('panel').dataset.guidePlace = 'panel-chapters';

  const hosted = D.halls.filter((h) => D.chapters.of[h.slug] !== campusKey);
  const byHome = {};
  for (const h of hosted) (byHome[D.chapters.of[h.slug]] ??= []).push(h.name);
  document.getElementById('pbody').innerHTML = `
    <h2>${t('chapters.hall')}</h2>
    <span class="chip">${D.campuses[campusKey].name}</span>
    <span class="chip">${hosted.length} / 111</span>
    ${Object.entries(byHome).map(([ck, names]) => `
      <h3>${D.campuses[ck].name} · ${D.chapters.regions[ck]}</h3>
      <p style="color:var(--muted);font-size:13px;line-height:1.7">${names.join(' · ')}</p>`).join('')}
    <p style="color:var(--muted);font-size:12px">${D.chapters.honesty}</p>`;
  document.body.classList.add('open');
}
window.__tc3dChapters = openChapters;

/* ------------------------------------------------- the campus training yard --
   Simulation used to be something you reached through a PANEL: enter a
   hall, open its sim list, click a seat. The seats were never anywhere.
   This puts them on the ground, on the campus green between the plaza and
   the ring, as a fenced yard with a stand for each seat the campus can
   actually teach - walk up to one and it opens, exactly as a hall does.

   Which seats: the ones bound to halls THIS campus hosts, read from the
   sims registry's own bindings. A hub campus hosts no halls of its own, so
   it draws no yard - its chapter seats are a roster of trades, never a
   place, which is the same line the chapter hall panel already holds. */
// Each training stand's pad, where it stands and what it is made of. A
// stand wears its seat's own declared yard surface - crushed stone under
// the excavator, an asphalt apron under the crane, a sealed slab under the
// load-chart board - so stepping onto one off the campus concrete is a
// change you can hear. The rect is recorded where the pad is BUILT.
let yardPads = [];
let seatHits = [], nearSeat = null, yardSeatsAt = [];
function buildTrainingYard(g, R, at = null) {
  seatHits = []; yardPads = []; yardSeatsAt = [];
  const halls = new Set(D.campuses[campusKey]?.halls ?? []);
  if (!halls.size) return;                       // a hub: no home halls, no yard
  const seats = [...new Set([...halls]
    .flatMap((sg) => (D.sims.bindings[sg] ?? []).map((b) => b.sim)))]
    .filter((id) => D.sims.sims[id])
    .sort();
  if (!seats.length) return;
  const fab = fabricOf(campusKey);
  const yg = new THREE.Group();
  // on the green, off to one side of the plaza so it never fights the
  // dispatcher or the chapter hall for the same ground
  const YR = Math.min(46, Math.max(26, seats.length * 4.2));
  yg.position.set(-(R * .52), 0, R * .40);
  if (at) yg.position.set(at.x, 0, at.z);   // the square the campus site plan reserves for it
  g.add(yg);

  // the apron: the campus's own ground worked into a hard standing
  const apron = new THREE.Mesh(new THREE.CircleGeometry(YR * .62, 40),
    groundMat(D.world.atmos[campusKey]?.ground ?? 'concrete'));
  apron.rotation.x = -Math.PI / 2; apron.position.y = .04;
  apron.receiveShadow = true; yg.add(apron);

  // a stand per seat, ringed, each wearing the district hue of the first
  // hall that teaches it - so the yard reads as this campus's own trades
  seats.forEach((id, i) => {
    const def = D.sims.sims[id];
    const a = i / seats.length * Math.PI * 2;
    const sx = Math.cos(a) * YR * .40, sz = Math.sin(a) * YR * .40;
    const homeHall = def.halls.find((sg) => halls.has(sg));
    const hue = homeHall ? D.districts[D.halls.find((h) => h.slug === homeHall).district].hue : 40;
    const padFin = D.finCat[def.yard.surface];
    const pad = new THREE.Mesh(boxGeo(5.2, .18, 5.2),
      finishMat(padFin, 5.2 / U * 2, 5.2 / U * 2));
    pad.position.set(sx, .12, sz); pad.receiveShadow = true; yg.add(pad);
    yardPads.push({ x: yg.position.x + sx, z: yg.position.z + sz,
                    hw: 2.6, hd: 2.6, fam: famOfFinish(padFin) });
    const post = new THREE.Mesh(new THREE.CylinderGeometry(.16, .2, 2.5, 10),
      hueMatOf(hue));
    post.position.set(sx, 1.35, sz); post.castShadow = true;
    post.userData.seat = id; yg.add(post); seatHits.push(post);
    yardSeatsAt.push({ id, x: yg.position.x + sx, z: yg.position.z + sz });
    campusSolid(yg.position.x + sx, yg.position.z + sz, .24);
    const head = new THREE.Mesh(new THREE.OctahedronGeometry(.62), mat.post);
    head.position.set(sx, 3.1, sz); head.castShadow = true;
    head.userData.seat = id; yg.add(head); seatHits.push(head);
    const sl = label(def.name, def.yard.name, .82, { kind: 'station', hue });
    sl.position.set(sx, 4.6, sz); yg.add(sl);
  });

  // the gate sign, so the yard says what it is before you are in it
  const gs = label(t('yard.name'), seats.length + ' ' + t('yard.seats'), 1.25,
    { kind: 'district' });
  gs.position.set(0, 6.4, YR * .52); yg.add(gs);
  // a light mast, because this is a working yard like any other
  box(.3, 8, .3, mat.metal, 0, 4, -YR * .5, yg);
  box(1.4, .3, .5, mat.win, 0, 8.2, -YR * .5, yg, false);
  campusSolid(yg.position.x, yg.position.z - YR * .5, .3);
  const ml = new THREE.PointLight(0xffe9c8, lampCd(1.2, 7.7, 1.6), YR * 1.4, 1.6);
  ml.position.set(0, 7.7, -YR * .5); ml.visible = qLevel !== 'low';
  yg.add(ml); roomLights.push(ml);
  // and the yard's perimeter, in the campus's own trim
  for (let k = 0; k < 28; k++) {
    const a = k / 28 * Math.PI * 2;
    const px = Math.cos(a) * YR * .6, pz = Math.sin(a) * YR * .6;
    box(.13, 1.5, .13, fab.trim, px, .75, pz, yg, false);
    campusSolid(yg.position.x + px, yg.position.z + pz, .16);
  }
}

function buildChapterHall(g, key) {
  // Seven of the ten campuses are HUBS: no districts, no halls, and so no
  // buildings at all - the fabric above would have dressed nothing there.
  // The chapter hall is the one building a hub actually has, so it is
  // where that city's fabric has to show: its envelope, its trim band and
  // its roof, the same three materials the hall districts wear.
  const fab = fabricOf(key);
  const pav = new THREE.Group(); g.add(pav);
  const base = new THREE.Mesh(new THREE.CylinderGeometry(7, 7.6, .9, 8), mat.slab);
  base.position.y = .45; base.receiveShadow = true; pav.add(base);
  const walls = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 6, 4.2, 8), fab.wall);
  walls.position.y = 3; walls.castShadow = walls.receiveShadow = true; pav.add(walls);
  const band = new THREE.Mesh(new THREE.CylinderGeometry(5.75, 5.75, .5, 8), fab.trim);
  band.position.y = 4.6; pav.add(band);
  const roof = new THREE.Mesh(new THREE.ConeGeometry(7.2, 2.6, 8), fab.roof);
  roof.position.y = 6.5; roof.castShadow = true; pav.add(roof);
  walls.userData.chapters = true;
  chapterHit = [walls];
  // it is a building, and the walker used to go straight through it
  campusSolid(0, 0, 6);
  const cl = label(t('chapters.hall'), '+' + D.chapters.hosted[key], 2,
    { kind: 'district' });
  cl.position.y = 12; pav.add(cl);
}
const CITY_S = 13;   // units per real kilometre in the city layer

/* An institution's panel: the RECORDED coordinate with a live-map link
   built from it, the authored blurb labelled as authored, and the union
   honesty line - hall addresses are not recorded, no local is named. */
/* elevation (USGS EPQS) and aerial imagery (USGS National Map): the shared
   web/groundtruth.py module, so this page and web/build_geomap.py cannot
   drift into two different answers for the same coordinate. */
__GROUND_TRUTH_JS__
// this page's own D is always the first argument the shared module wants;
// elevationLookup keeps its old two-argument call shape for every existing
// call site below rather than touching each one.
function elevationLookup(lat, lng, cb) { gtElevationLookup(D, lat, lng, cb); }

function openCityPoi(name) {
  const p = (D.geo.cityPois?.[campusKey] ?? []).find((x) => x.name === name);
  if (!p) return;
  const osm = `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lng}`
    + `#map=16/${p.lat}/${p.lng}`;
  const recorded = p.prov === 'RECORDED';
  document.getElementById('pbody').innerHTML = `
    <h2>${p.name}</h2>
    <span class="chip" style="border-color:var(${recorded ? '--good' : '--mark'});color:var(${recorded ? '--good' : '--mark'})">${p.prov}</span>
    <span class="chip">${p.km} km · ${p.bearing}°</span>
    ${p.blurb ? `<p>${p.blurb}</p>` : ''}
    <p style="font-family:'IBM Plex Mono',monospace;font-size:13.5px">
      ${p.lat.toFixed(4)}, ${p.lng.toFixed(4)}
      <span style="color:var(--muted)">WGS84</span></p>
    <p><a href="${osm}" target="_blank" rel="noopener"
      style="color:var(--steel)">↗ OpenStreetMap</a>
      <span style="color:var(--muted)">· live map from the ${p.prov} coordinate</span></p>
    <p id="elevRow">
      <button class="opt" id="elevGo" style="display:inline-block;width:auto;padding:5px 12px">
        ↕ Look up ground elevation</button></p>
    <p style="color:var(--muted);font-size:12px">coordinate: ${p.src}${
      p.bp ? `<br>description: ${p.bp}` : ''}</p>
    <p style="color:var(--muted);font-size:12px">${t('honesty.taxonomy')}</p>`;
  document.body.classList.add('open');
  const go = document.getElementById('elevGo');
  go?.addEventListener('click', () => {
    go.textContent = 'Looking up…'; go.disabled = true;
    gtElevationInto(document.getElementById('elevRow'), D, p.lat, p.lng, false);
  });
}
window.__tc3dPoi = openCityPoi;   // test hook
window.__tc3dElev = elevationLookup;   // test hook

/* Bay Restoration site markers: a real, AUTHORED-FROM-PUBLIC-RECORD point
   (restoration/build.py), re-projected onto the SAME log-eased bay-scale
   ring the campus's own far city anchors use - decoupled from cityLog so
   a site lands in a walkable, rendered band regardless of how close this
   campus's institution layer happens to sit. Clicking one opens the same
   Bay Restoration panel the toolbar button does, focused on that site. */
function restoPos(p) {
  const km = Math.hypot(p.e, p.n) || .001;
  // within 15km, the same true linear km scale the institution layer uses;
  // beyond it, the log-eased ring (matching cityPos's own far-anchor
  // mode) keeps a distant site inside a walkable, rendered radius
  if (km <= 15) return [p.e * CITY_S, -p.n * CITY_S];
  const r = 96 + 95 * Math.log10(1 + km);
  return [p.e / km * r, -p.n / km * r];
}
// real ground truth at a restoration site's own coordinate, fetched only
// on click, from the SAME two sources the city layer's institution panels
// already use - never a second copy of either service's contract. This
// stays a flat 2D panel result, never blended into the walkable scene's
// own ground: that ground is deliberately schematic and non-real-scale
// (restoPos above compresses real distance onto a walkable 46-unit
// radius), so a real photo laid under it would misstate what is real.
function siteElevation(id, lat, lng) {
  gtElevationInto(document.getElementById('elevr-' + id), D, lat, lng, true);
}
function singleTileUrl(lat, lng, z) { return gtSingleTileUrl(D, lat, lng, z, SAT_TILES); }
function siteAerial(id, lat, lng) {
  gtAerialInto(document.getElementById('satr-' + id), D, lat, lng, SAT_TILES);
}
window.__tc3dSiteElev = siteElevation;   // test hook
window.__tc3dSiteAerial = siteAerial;    // test hook

function buildRestorationSites(g) {
  const sites = D.restoration.sites.filter((s) => s.campus === campusKey && s.e !== undefined);
  if (!sites.length) return;
  const pad = new THREE.MeshStandardMaterial({ color: 0x2f6b52, roughness: .92 });
  const post = new THREE.MeshStandardMaterial({ color: 0x6b5a3a, roughness: .8 });
  sites.forEach((s) => {
    const [x, z] = restoPos(s);
    const p = box(9, .12, 9, pad, x, .12, z, g, false);
    const m = box(.5, 2.6, .5, post, x, 1.4, z, g);
    p.userData.restorationSite = m.userData.restorationSite = s.id;
    restorationHits.push(p, m);
    const rl = label(s.name, (s.workforce ? 'workforce pathway \\u00b7 ' : '')
      + 'AUTHORED \\u00b7 real site', 1.4, { kind: 'schematic' });
    rl.position.set(x, 5, z); g.add(rl);
  });
}

// Two placement modes, both labelled with REAL kilometres: a compact city
// (New Orleans) lays its places at true linear offsets; a bay-scale region
// (the SF Bay, cities out to ~29 km) compresses distance the same way the
// network view does - true bearings, log-eased range - because a linear
// board that far would not be walkable. The i18n geo note states the deal.
let cityLog = false;
const CITY_SITE_CLEAR_M = 30, CITY_ANCHOR_GAP_M = 160, WAY_GAP_M = 90;
let cityOff = 0, cityExtra = new Map();
// where the city layer DRAWS a place: cityPos, moved out past a hall campus's site (see buildCity)
function cityPlace(p) {
  const [x, z] = cityPos(p);
  if (!cityOff && !cityExtra.size) return [x, z];
  const len = Math.hypot(x, z) || .001;
  const L = len + cityOff + (cityExtra.has(p.name) ? cityExtra.get(p.name) : 0);
  return [x / len * L, z / len * L];
}
function cityPos(p) {
  const km = Math.hypot(p.e, p.n) || .001;
  if (!cityLog) return [p.e * CITY_S, -p.n * CITY_S];
  const r = 96 + 95 * Math.log10(1 + p.km);
  return [p.e / km * r, -p.n / km * r];
}
/* ------------------------------------------- orthoimagery ground ------- */
// The campus city layer places its RECORDED anchors at true east/north
// offsets from the campus point. This lays the authority's own public-
// domain orthoimagery underneath them at the SAME scale, georeferenced
// off the same record, so the picture and the points agree. Fetched in
// this browser from the cited service - never bundled - and a tile that
// does not arrive leaves the SCHEMATIC ground exactly as it was.
let satPlane = null, satState = 'off';
// an operator may point this at their own mirror of the same service;
// the harness uses it to prove the drawing path without the public one
const SAT_TILES = params.get('imagery') || null;
const SAT_Z = 14, SAT_SPAN = 3;          // a 3x3 tile block on the campus
const tileLat = (y, n) =>
  Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI;
function satClear() {
  if (satPlane) { scene.remove(satPlane); satPlane.material.map?.dispose();
    satPlane.geometry.dispose(); satPlane = null; }
}
async function satGround() {
  if (satPlane) {                        // a second press puts it away
    satClear(); satState = 'off';
    document.getElementById('hint').textContent = t('hint.campus');
    return;
  }
  const pt = D.geo.campuses[campusKey];
  const n = 2 ** SAT_Z;
  const x0 = Math.floor((pt.lng + 180) / 360 * n) - 1;
  const la = pt.lat * Math.PI / 180;
  const y0 = Math.floor((1 - Math.log(Math.tan(la) + 1 / Math.cos(la))
    / Math.PI) / 2 * n) - 1;
  satState = 'loading';
  document.getElementById('hint').textContent =
    'Asking ' + D.imagery.authority + ' for orthoimagery...';
  const S = 256;
  const cv = document.createElement('canvas');
  cv.width = cv.height = S * SAT_SPAN;
  const cx2 = cv.getContext('2d');
  try {
    await Promise.all(Array.from({ length: SAT_SPAN * SAT_SPAN }, (_, i) => {
      const dx = i % SAT_SPAN, dy = (i - dx) / SAT_SPAN;
      const url = (SAT_TILES ?? D.imagery.tiles).replace('{z}', SAT_Z)
        .replace('{y}', y0 + dy).replace('{x}', x0 + dx);
      return new Promise((res, rej) => {
        const im = new Image();
        im.crossOrigin = 'anonymous';
        im.onload = () => { cx2.drawImage(im, dx * S, dy * S, S, S); res(); };
        im.onerror = () => rej(new Error('tile ' + (x0 + dx) + '/' + (y0 + dy)));
        im.src = url;
      });
    }));
  } catch (e) {
    satState = 'failed';
    document.getElementById('hint').textContent =
      'Orthoimagery did not answer from this network - the schematic ground '
      + 'stands. ' + D.recHonesty.availability;
    return;
  }
  // georeference the block onto the same km scale the anchors use
  const kmE = (d) => (d - pt.lng) * 111.32 * Math.cos(la);
  const kmN = (d) => (d - pt.lat) * 110.574;
  const west = x0 / n * 360 - 180, east = (x0 + SAT_SPAN) / n * 360 - 180;
  const north = tileLat(y0, n), south = tileLat(y0 + SAT_SPAN, n);
  const eW = kmE(west) * CITY_S, eE = kmE(east) * CITY_S;
  const nN = kmN(north) * CITY_S, nS = kmN(south) * CITY_S;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  satPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(Math.abs(eE - eW), Math.abs(nN - nS)),
    new THREE.MeshStandardMaterial({ map: tex, roughness: .95 }));
  satPlane.rotation.x = -Math.PI / 2;
  satPlane.position.set((eW + eE) / 2, .05, -(nN + nS) / 2);
  satPlane.receiveShadow = true;
  satPlane.name = 'orthoimagery-ground';
  scene.add(satPlane);
  satState = 'live';
  document.getElementById('hint').textContent =
    D.imagery.attribution + ' - ' + D.imagery.licence
    + ', georeferenced to the campus record. ' + D.recHonesty.fidelity;
}
document.getElementById('satBtn').addEventListener('click', satGround);

/* WAYFINDING SIGNS, PLACED FOR THE VIEW THAT OPENS ON THEM (wave 13, eval_scene campus row: 5 overlapping
   label pairs > 4, four of them a parking or yard sign a few pixels into the campus marquee, a district
   banner or each other). Which signs stand is decided exactly as before (wayPut, WAY_GAP_M, world metres);
   this only chooses WHERE on its own lot each one stands. It asks the page's own questions: the campus
   camera pose showCampus() opens on (300 cf up, 350 cf back, looking at the commons), this renderer's
   viewport, the clamp labelStep() puts on a plate's height (screen.min_frac .. max_frac) and lblOverlap().
   Nine points of the lot - the centre first, then its edges and corners at WAY_LOT_FRAC of the half-size -
   are scored against every sign already standing on the campus: a plate it would cover PARTLY (up to
   cover_hide, so both would stay up as an overlapping pair) costs WAY_PAIR_COST, one it would cover past
   cover_hide (the declutter steps the lower one back, as it always has) costs 1, a clear one nothing, with
   WAY_PAD_PX of air. The cheapest point wins, ties keep the centre. Nothing is dropped, hidden or re-ranked,
   and no threshold moves: a sign only walks inside its own AUTHORED lot. */
let waySigns = [];
const WAY_LOT_FRAC = .45, WAY_PAD_PX = 2, WAY_PAIR_COST = 4;
function wayPlace(g, R, plan) {
  if (!waySigns.length) return;
  const lots = plan.parking.concat(plan.lots.filter((l) => l.yard).map((l) => l.yard));
  const cf = Math.max(1, R / 330);            // showCampus's own pose, for the same campusR
  lblSettle(g, [0, 300 * cf, 350 * cf], [0, 0, 0], waySigns.map((sp) => {
    const lot = lots.find((l) => l.x === sp.position.x && l.z === sp.position.z);
    if (!lot) throw new Error('wayfinding sign "' + sp.userData.lbl.text + '" stands on no plan lot');
    return { sp, cands: [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]
      .map(([fx, fz]) => [lot.x + fx * WAY_LOT_FRAC * lot.w, sp.position.y, lot.z + fz * WAY_LOT_FRAC * lot.d]) };
  }));
}
/* The one settling pass both of those use (and the region board's route labels, below): for each mover in
   order, the cheapest of its own candidate points against every sign already standing in group g, seen from
   the pose the view opens on. A sign past its kind's hide_beyond_m from that eye is not on screen and is not
   an obstacle. Candidates are the caller's; this never hides, fades, drops or re-ranks anything. */
function lblSettle(g, eye, tgt, movers) {
  if (!movers.length) return;
  const el = renderer.domElement;
  const vw = el.clientWidth || el.width, vh = el.clientHeight || el.height;
  const cam = new THREE.PerspectiveCamera(camera.fov, vw / vh, camera.near, camera.far);
  cam.position.set(eye[0], eye[1], eye[2]); cam.lookAt(tgt[0], tgt[1], tgt[2]);
  cam.updateMatrixWorld(); cam.updateProjectionMatrix();
  const tanH = Math.tan(cam.fov * Math.PI / 360), v = new THREE.Vector3();
  const rectOf = (sp, p) => {
    const u = sp.userData.lbl, d = p.distanceTo(cam.position), span = 2 * d * tanH;
    if (u.hide && d > u.hide) return null;         // past its kind's reading distance: not on screen
    const hPx = Math.min(LFOCUS.screen.max_frac * vh, Math.max(LFOCUS.screen.min_frac * vh, u.base.y / span * vh));
    const wPx = hPx * u.base.x / u.base.y;
    v.copy(p).project(cam);
    if (v.z < -1 || v.z > 1) return null;          // behind the eye or past the far plane
    return { x: (v.x + 1) / 2 * vw - wPx / 2, y: (1 - v.y) / 2 * vh - hPx / 2, w: wPx, h: hPx };
  };
  g.updateMatrixWorld(true);
  const mine = new Set(movers.map((m) => m.sp)), stand = [];
  for (const sp of labelSet) {
    if (mine.has(sp)) continue;
    let o = sp.parent; while (o && o !== g) o = o.parent;
    if (!o) continue;                              // not a sign of this group
    const r = rectOf(sp, sp.getWorldPosition(new THREE.Vector3()));
    if (r) stand.push(r);
  }
  const cost = (r) => {
    const pad = { x: r.x - WAY_PAD_PX, y: r.y - WAY_PAD_PX, w: r.w + 2 * WAY_PAD_PX, h: r.h + 2 * WAY_PAD_PX };
    let c = 0;
    for (const q of stand) { const cv = lblOverlap(pad, q); if (cv > 0) c += cv > LDECL.cover_hide ? 1 : WAY_PAIR_COST; }
    return c;
  };
  for (const { sp, cands } of movers) {
    let best = null;
    for (const [x, y, z] of cands) {
      const p = new THREE.Vector3(x, y, z), r = rectOf(sp, p);
      if (!r) continue;
      const c = cost(r);
      if (!best || c < best.c) best = { c, p, r };
    }
    if (!best) continue;                           // off the opening view: stays where it was put
    sp.position.copy(best.p);
    stand.push(best.r);
  }
}
function buildCity(g, R) {
  const pois = D.geo.cityPois?.[campusKey] ?? [];
  cityOff = 0; cityExtra = new Map();
  if (!pois.length) return;
  cityLog = pois.some((p) => p.km > 15);
  /* THE CITY LAYER STANDS OUTSIDE THE SITE (wave 10, eval_scene regression).
     A hall campus is now laid out at the walkable interiors' real scale, so
     its site runs to radius_m (TI 573 m) - and the compressed city layer
     (SCHEMATIC: log-eased, 96 + 95 log10(1 + km)) put Albany, Berkeley and
     their neighbours at 200-250 m, INSIDE the site, their plates crowding
     each other over the halls. Bearings and order are kept; every anchor is
     moved out along its own bearing by the same offset until the nearest
     one clears the site by CITY_SITE_CLEAR_M, and one that would stand
     within CITY_ANCHOR_GAP_M of a nearer one steps further out. The places
     were never at true distance on this layer, and the note still says so. */
  const planC = D.campusplan[campusKey];
  if (planC && planC.lots.length) {
    const base = pois.map((p) => { const [x, z] = cityPos(p); return { p, x, z, len: Math.hypot(x, z) || .001 }; });
    cityOff = Math.max(0, planC.radius_m + CITY_SITE_CLEAR_M - Math.min(...base.map((b) => b.len)));
    const placed = [];
    base.sort((a, b) => a.len - b.len).forEach((b) => {
      const at = (e) => [b.x / b.len * (b.len + cityOff + e), b.z / b.len * (b.len + cityOff + e)];
      let extra = 0;
      while (placed.some(([qx, qz]) => Math.hypot(at(extra)[0] - qx, at(extra)[1] - qz) < CITY_ANCHOR_GAP_M))
        extra += CITY_ANCHOR_GAP_M / 2;
      cityExtra.set(b.p.name, extra); placed.push(at(extra));
    });
  }
  const grass = new THREE.MeshStandardMaterial({ color: 0x3d5238, roughness: .95 });
  /* The city blocks used to run a seven-step RAINBOW - hue 42, 152, 205,
     268, 20, 96, 330 - keyed on nothing but the index a place happened to
     sit at. It made every city layer look like the same bag of sweets, and
     the colour said nothing true about the place (these are real,
     RECORDED or SCHEMATIC locations; their colour is presentation only).
     They now vary in LIGHTNESS around the campus's own facade colour, so
     adjacent blocks still read apart and the city looks like that city. */
  const fabCity = fabricOf(campusKey);
  const baseHSL = new THREE.Color(fabCity.spec.facade_color).getHSL({ h: 0, s: 0, l: 0 });
  const ferryMat = new THREE.LineBasicMaterial({
    color: 0x41C4D4, transparent: true, opacity: .55 });
  /* The pads, greens, avenues, lane dashes and tower caps of every place
     used to be a mesh each - 51 meshes for the 17 places of the bay, 3
     draw calls per place for three flat slabs nothing raycasts and
     nothing moves. They pool into one mesh per material for the city,
     exactly as a district's decoration does. The block and the tower
     stay their own meshes: they are the click targets in cityHits. */
  const cityPool = new Map();
  const cityPut = (m2, w, h2, d2, x, y, z, ry = 0) => {
    const ge = new THREE.BoxGeometry(w, h2, d2);
    ge.rotateY(ry); ge.translate(x, y, z);
    (cityPool.get(m2) ?? cityPool.set(m2, []).get(m2)).push(ge);
  };
  pois.forEach((p, i) => {
    const [x, z] = cityPlace(p);
    const len = Math.hypot(x, z), ux = x / len, uz = z / len;
    if (!cityLog) {
      // the avenue: ring road out to the place's block
      const r0 = R - 22, aLen = len - r0 - 9;
      cityPut(fabricOf(campusKey).road, aLen, .06, 3.6,
        (r0 + aLen / 2) * ux, .03, (r0 + aLen / 2) * uz, -Math.atan2(uz, ux));
      for (let d = r0 + 4; d < len - 10; d += 7)
        cityPut(mat.paint, 1.7, .02, .16, d * ux, .08, d * uz, -Math.atan2(uz, ux));
    } else {
      // across open water: a schematic ferry line, not a road
      const geoL = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3((R + 42) * ux, .5, (R + 42) * uz),
        new THREE.Vector3((len - 14) * ux, .5, (len - 14) * uz)]);
      g.add(new THREE.Line(geoL, ferryMat));
      // and its own ground: a shoreline pad in the bay
      cityPut(mat.land, 24, .14, 24, x, .07, z);
    }
    // the place: green, main block, tower, and its name with real km
    cityPut(grass, 15, .12, 15, x, .13, z);
    const hgt = 7 + (i % 3) * 2.5;
    const step = [0, .09, -.07, .05, -.04, .12, -.10][i % 7];
    const bmat = new THREE.MeshStandardMaterial({
      color: new THREE.Color().setHSL(baseHSL.h,
        Math.min(.6, baseHSL.s + .06),
        Math.max(.14, Math.min(.62, baseHSL.l + step))),
      roughness: .78 });
    const bld = box(8, hgt, 6.5, bmat, x - 2, .15 + hgt / 2, z + 1.5, g);
    const twr = box(2.6, hgt + 5, 2.6, bmat, x + 4, .15 + (hgt + 5) / 2, z - 3.5, g);
    cityPut(mat.slab, 3, .5, 3, x + 4, hgt + 5.4, z - 3.5);
    bld.userData.poi = twr.userData.poi = p.name;
    cityHits.push(bld, twr);
    const pl = label(p.name, p.km + ' km \\u00b7 ' + p.prov, 1.7,
      { kind: p.prov === 'RECORDED' ? 'anchor' : 'schematic' });
    pl.position.set(x, hgt + 10, z); g.add(pl);
    cityPois++;
  });
  // flat slabs on the ground throw no shadow worth a pass
  for (const m of flushParts(cityPool, g)) m.castShadow = false;
  cityWater(g, campusKey, R, pois);
}

/* Schematic water and crossings per city - drawn, labelled SCHEMATIC. */
const BAY_TAG_ARC = 75 * Math.PI / 180;   // the arc about north the campus camera looks across
function cityWater(g, key, R, pois) {
  const tag = (name, x, z) => {
    const l = label(name, 'SCHEMATIC', 1.6, { kind: 'schematic' });
    l.position.set(x, 7, z); g.add(l);
  };
  if (key === 'new-orleans') {
    // the crescent south of the uptown institutions, the lake north
    const river = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-150, 0, 92), new THREE.Vector3(-15, 0, 70),
        new THREE.Vector3(110, 0, 24)), 48, 10, 8), mat.water);
    river.scale.y = .012; river.position.y = .09; g.add(river);
    tag('Mississippi River', -30, 76);
    const lake = new THREE.Mesh(new THREE.PlaneGeometry(340, 70), mat.water);
    lake.rotation.x = -Math.PI / 2; lake.position.set(10, .08, -168);
    g.add(lake);
    tag('Lake Pontchartrain', 10, -150);
    return;
  }
  if (key === 'treasure-island') {
    // the campus is an island: the Bay all around, spans east and west
    const bay = new THREE.Mesh(
      new THREE.RingGeometry(R + 52, 430, 72), mat.water);
    bay.rotation.x = -Math.PI / 2; bay.position.y = .06; g.add(bay);
    /* The Bay's name stands on OPEN WATER (wave 13, eval_scene campus row: at due north it sat on Richmond's
       plate, 14% of the smaller one). Same R + 110 ring; the bearing is the middle of the widest gap between
       the city anchors' drawn bearings (cityPlace) on the side the campus camera faces - north, within
       BAY_TAG_ARC of it - so no anchor can stand under it however the anchors are pushed out. */
    const bays = pois.map((p) => { const [px, pz] = cityPlace(p); return Math.atan2(px, -pz); })
      .filter((b) => Math.abs(b) <= BAY_TAG_ARC).sort((a, b) => a - b);
    const edges = [-BAY_TAG_ARC, ...bays, BAY_TAG_ARC];
    let bayGap = 0, bayAt = 0;
    for (let i = 1; i < edges.length; i++)
      if (edges[i] - edges[i - 1] > bayGap) { bayGap = edges[i] - edges[i - 1]; bayAt = (edges[i] + edges[i - 1]) / 2; }
    tag('San Francisco Bay', (R + 110) * Math.sin(bayAt), -(R + 110) * Math.cos(bayAt));
    const sf = pois.find((p) => p.name === 'San Francisco');
    const spans = [];
    if (sf) {
      const [sx, sz] = cityPos(sf), sl = Math.hypot(sx, sz);
      spans.push([sx / sl, sz / sl]);              // the west span, to SF
    }
    const rte = D.geo.routes.find((r) =>
      r.from === 'treasure-island' && r.to === 'oakland');
    if (rte) {
      const b = rte.bearing_deg * Math.PI / 180;
      spans.push([Math.sin(b), -Math.cos(b)]);     // the east span
    }
    for (const [ux, uz] of spans) {
      const r0 = R + 42, r1 = 205, mid = (r0 + r1) / 2, len = r1 - r0;
      const deck = box(len, .5, 5, mat.road, mid * ux, 2.6, mid * uz, g, false);
      deck.rotation.y = -Math.atan2(uz, ux);
      for (let d = r0 + 10; d < r1; d += 26)
        box(1, 2.6, 1, mat.metal, d * ux, 1.3, d * uz, g, false);
    }
    tag('Bay Bridge', spans.length ? 160 * spans[0][0] : 0, 8);
    return;
  }
  if (key === 'oakland') {
    // the waterfront: the Bay west of the campus grounds
    const bay = new THREE.Mesh(new THREE.PlaneGeometry(240, 560), mat.water);
    bay.rotation.x = -Math.PI / 2;
    bay.position.set(-(R + 60) - 120, .06, 0); g.add(bay);
    tag('San Francisco Bay', -(R + 90), 0);
    return;
  }
  if (key === 'houston') {
    // the real bayou this hub is named for - a winding schematic ribbon,
    // never claimed as more than that
    const bayou = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-160, 0, 60), new THREE.Vector3(-10, 0, 90),
        new THREE.Vector3(140, 0, 40)), 48, 8, 8), mat.water);
    bayou.scale.y = .012; bayou.position.y = .09; g.add(bayou);
    tag('Buffalo Bayou', -30, 92);
    return;
  }
  if (key === 'chicago') {
    // the real river the Loop sits on - the same schematic ribbon idiom
    const river = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-150, 0, 70), new THREE.Vector3(0, 0, 96),
        new THREE.Vector3(150, 0, 60)), 48, 8, 8), mat.water);
    river.scale.y = .012; river.position.y = .09; g.add(river);
    tag('Chicago River', 0, 98);
    const lake = new THREE.Mesh(new THREE.PlaneGeometry(260, 90), mat.water);
    lake.rotation.x = -Math.PI / 2; lake.position.set(0, .07, -(R + 145));
    g.add(lake);
    tag('Lake Michigan', 0, -(R + 140));
    return;
  }
  if (key === 'seattle') {
    // the real Sound this hub is named for - the same schematic water
    // band idiom, never claimed as more than that
    const sound = new THREE.Mesh(new THREE.PlaneGeometry(260, 120), mat.water);
    sound.rotation.x = -Math.PI / 2; sound.position.set(0, .07, -(R + 140));
    g.add(sound);
    tag('Puget Sound', 0, -(R + 135));
    return;
  }
  if (key === 'pittsburgh') {
    // the real confluence this hub is named for - three schematic river
    // ribbons meeting at the Point, never claimed as more than that
    const allegheny = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(150, 0, -30), new THREE.Vector3(40, 0, 20),
        new THREE.Vector3(-10, 0, 70)), 40, 8, 8), mat.water);
    allegheny.scale.y = .012; allegheny.position.y = .09; g.add(allegheny);
    tag('Allegheny River', 70, -14);
    const monongahela = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-150, 0, 100), new THREE.Vector3(-60, 0, 85),
        new THREE.Vector3(-10, 0, 70)), 40, 8, 8), mat.water);
    monongahela.scale.y = .012; monongahela.position.y = .09; g.add(monongahela);
    tag('Monongahela River', -90, 92);
    const ohio = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-10, 0, 70), new THREE.Vector3(-70, 0, 40),
        new THREE.Vector3(-150, 0, 10)), 40, 9, 8), mat.water);
    ohio.scale.y = .012; ohio.position.y = .09; g.add(ohio);
    tag('Ohio River', -100, 28);
    return;
  }
  if (key === 'denver') {
    // the real river this hub sits beside - the same schematic ribbon
    // idiom, never claimed as more than that
    const platte = new THREE.Mesh(new THREE.TubeGeometry(
      new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(-140, 0, -60), new THREE.Vector3(-20, 0, 10),
        new THREE.Vector3(80, 0, 100)), 48, 8, 8), mat.water);
    platte.scale.y = .012; platte.position.y = .09; g.add(platte);
    tag('South Platte River', -20, 14);
  }
  if (key === 'miami') {
    // Biscayne Bay, the water PortMiami sits on - a schematic water
    // plane east of the campus grounds, the same idiom Oakland's Bay
    // already uses
    const bay = new THREE.Mesh(new THREE.PlaneGeometry(260, 560), mat.water);
    bay.rotation.x = -Math.PI / 2;
    bay.position.set((R + 60) + 120, .06, 0); g.add(bay);
    tag('Biscayne Bay', R + 90, 0);
  }
  if (key === 'detroit') {
    // the real river the Detroit/Wayne County Port Authority sits on -
    // the same schematic water-band idiom Puget Sound and Biscayne Bay
    // already use, never claimed as more than that
    const river = new THREE.Mesh(new THREE.PlaneGeometry(260, 140), mat.water);
    river.rotation.x = -Math.PI / 2; river.position.set(0, .07, -(R + 140));
    g.add(river);
    tag('Detroit River', 0, -(R + 135));
  }
}

function buildCampus(key) {
  // the previous campus's fabric goes with it: these are per-campus
  // materials, not page-wide, so they are not marked shared and the
  // teardown below frees them along with everything they clothed
  fabMats = null; fabKey = null;
  // the old campus is FREED, not just detached: every rebuild used to leak
  // its merged building meshes, roads, ring geometry and every label
  // texture (+284 geometries per campus<->hall trip, +568 per resto walk)
  if (campusGroup) { scene.remove(campusGroup); disposeOf(campusGroup); }
  campusGroup = new THREE.Group(); buildings = []; beaconAt = []; solids = [];
  campusGroup.userData.key = key; campusGroup.userData.loc = loc;
  kitReset();
  /* DRESSING BEGIN (wave 16 B2) */ bdCamp = { key, boards: [], roads: [], rects: [], lit: [] }; /* DRESSING END */
  roadFaults = 0; roadCount = 0; cityPois = 0; cityHits = []; restorationHits = [];
  const camp = D.campuses[key];
  const dk = camp.districts;
  const R = dk.length === 2 ? 124 : 168;   // the campus scale: districts this far out
  // a hall campus is as big as its site plan says (real-scale lots): the
  // ring road runs just outside the plan's farthest corner
  const plan = dk.length ? D.campusplan[key] : null;
  if (dk.length && !plan) throw new Error('no campus site plan for ' + key);
  const RS = plan ? Math.max(R, Math.ceil(plan.radius_m) + 30) : R;
  campusR = RS;
  const rr = RS - 24;
  // the ring road, dashed, and the plaza walkway
  const ring = new THREE.Mesh(new THREE.RingGeometry(rr - 2.4, rr + 2.4, 96),
    fabricOf(campusKey).road);
  ring.rotation.x = -Math.PI / 2; ring.position.y = .05;
  ring.receiveShadow = true; campusGroup.add(ring); roadCount++;
  for (let a = 0; a < 64; a++) {         // the ring road's dashes, into the one dash mesh
    const th = a / 64 * Math.PI * 2;
    dashGeo(.16, 1.6, Math.cos(th) * rr, Math.sin(th) * rr, -th);
  }
  // the green: rough grass between the plaza walkway and the ring road,
  // which is what a campus actually has there and what makes the ring
  // read as a road rather than a line on a slab
  const green = new THREE.Mesh(new THREE.RingGeometry(27, rr - 3, 72),
    mat.grass);
  green.rotation.x = -Math.PI / 2; green.position.y = .035;
  green.receiveShadow = true; campusGroup.add(green);
  const wlk = new THREE.Mesh(new THREE.RingGeometry(24, 27, 64), mat.walkway);
  wlk.rotation.x = -Math.PI / 2; wlk.position.y = .04;
  wlk.receiveShadow = true; campusGroup.add(wlk);

  /* THE SITE PLAN (wave 7b). The districts used to be three rings of 12 m
     schematic sheds, a third of the size of the hall you then walked into.
     Every hall now stands as its own building on its own lot from
     campusplan/ (SITES: AUTHORED positions, setbacks, streets, walks and
     parking; footprint and eaves DERIVED from the hall's own interior),
     at the walkable interior's real 36 m x 3d m, turned to face its walk,
     and wearing its own archetype (web/hallkit.py). */
  const allRects = [];
  dk.forEach((k, di) => {
    const d = D.districts[k];
    const cg = new THREE.Group();      // the plan is laid out in campus axes
    cg.userData.district = k;          // read back by window.__tc3dLayout()
    campusGroup.add(cg);
    const style = STYLE_OF[k];
    if (!style) throw new Error('no roofline style for district ' + k);
    const lots = plan.lots.filter((l) => l.district === k);
    if (lots.length !== d.halls.length)
      throw new Error('campus plan for ' + key + ' places ' + lots.length + ' of the '
        + d.halls.length + ' halls of district ' + k);
    const rects = [], pool = new Map();
    lots.forEach((lot) => {
      const h = D.halls.find(x => x.slug === lot.hall);
      if (!h) throw new Error('campus plan lot for an unknown hall ' + lot.hall);
      const B = lot.b;
      const bg = new THREE.Group();
      bg.position.set(B.x, 0, B.z); bg.rotation.y = B.rot_y;
      cg.add(bg);
      const mark = new Map([...pool].map(([m2, l]) => [m2, l.length]));
      const kmark = new Map([...kitInst].map(([pid, l]) => [pid, l.length]));
      bg.userData.real = { w: B.w_m, d: B.d_m, h: B.height_m + .35 };
      const b = building(h, style, bg, pool, B.x, B.z);
      if (B.rot_y) {
        // building() lays its pooled pieces out door-to--z about (ox, oz);
        // the lot turns the building to face its walk, so they turn with it
        _siteT.makeTranslation(B.x, 0, B.z).multiply(_siteR.makeRotationY(B.rot_y))
          .multiply(_siteB.makeTranslation(-B.x, 0, -B.z));
        for (const [m2, l] of pool)
          for (let i = mark.has(m2) ? mark.get(m2) : 0; i < l.length; i++) l[i].applyMatrix4(_siteT);
        for (const [pid, l] of kitInst)
          for (let i = kmark.has(pid) ? kmark.get(pid) : 0; i < l.length; i++) l[i].premultiply(_siteT);
      }
      const spot = beaconAt[beaconAt.length - 1];
      if (spot) { bg.updateWorldMatrix(true, false); bg.localToWorld(spot); }
      b.mesh.userData.door = new THREE.Vector3(B.door.x, 0, B.door.z);
      b.mesh.userData.rot = B.rot_y;
      buildings.push(b.mesh);
      rects.push({ u: B.aabb.x, v: B.aabb.z, hw: B.aabb.w / 2 + .2, hd: B.aabb.d / 2 + .2 });
      /* DRESSING BEGIN (wave 16 B2) */ bdCamp.boards.push({ h, bg, w: b.w, d: b.d, hgt: bg.userData.real.h, headY: bg.userData.headY }); /* DRESSING END */
    });
    allRects.push(...rects);
    // the walker is kept out of every building: one reach per district
    solids.push({ cx: 0, cz: 0, cos: 1, sin: 0,
                  reach: Math.max(...rects.map((b) =>
                    Math.hypot(Math.abs(b.u) + b.hw, Math.abs(b.v) + b.hd))) + 2,
                  rects });
    flushParts(pool, cg);
    const blk = plan.blocks[k];
    if (!blk) throw new Error('campus plan has no block for district ' + k);
    const dl = label(D.i18n[loc].districts[k], null, 3,
      { kind: 'district', hue: d.hue });
    dl.position.set(blk.x, 15, blk.z);
    campusGroup.add(dl);
  });
  // the plan's circulation: streets, walks and parking, merged per material
  if (plan) {
    const roads = [];
    for (const r of plan.streets) roads.push(roadRect(r.x, r.z, r.w, r.d, fabricOf(campusKey).road, campusGroup));
    for (const r of plan.walkways) roads.push(roadRect(r.x, r.z, r.w, r.d, mat.walkway, campusGroup, .045));
    for (const r of plan.parking) roads.push(roadRect(r.x, r.z, r.w, r.d, mat.drive, campusGroup, .045));
    roadCount += roads.length;
    /* DRESSING BEGIN (wave 16 B2) */ bdCamp.roads = roads; bdCamp.rects = allRects;
    bdCamp.lit = roads.slice(0, plan.streets.length + plan.walkways.length);   // streets and walks; parking is not lit here
    /* DRESSING END */
    /* SITE-PLAN WAYFINDING (wave 10). The plan's parking lots and outdoor
       training yards are real places on this AUTHORED site that nothing
       named: a sign on each, tagged AUTHORED, in the reader's language -
       but never within WAY_GAP_M of the campus sign, a district name, the
       sims yard or another such sign (measured: unspaced, seven of them
       made seven overlapping pairs in the campus view). */
    const cpS = D.i18n[loc].strings;
    waySigns = [];
    const wayAt = [[0, 0], [plan.sims_yard.x, plan.sims_yard.z]]
      .concat(Object.values(plan.blocks).map((b) => [b.x, b.z]));
    const wayPut = (text, x, z) => {
      if (wayAt.some(([qx, qz]) => Math.hypot(x - qx, z - qz) < WAY_GAP_M)) return;
      const l = label(text, 'AUTHORED', 1.4, { kind: 'schematic' });
      l.position.set(x, 6, z); campusGroup.add(l); wayAt.push([x, z]);
      waySigns.push(l);
    };
    for (const r of plan.parking) wayPut(cpS['campusplan.parking'], r.x, r.z);
    for (const lot of plan.lots) if (lot.yard) wayPut(cpS['campusplan.yard'], lot.yard.x, lot.yard.z);
    // the guarantee: no road rectangle overlaps a building rectangle
    for (const r of roads) for (const b of allRects) {
      if (Math.abs(r.u - b.u) < r.w / 2 + b.hw - .2
        && Math.abs(r.v - b.v) < r.h / 2 + b.hd - .2) {
        roadFaults++;
        (window.__faults ??= []).push({ r, b });
      }
    }
  }
  flushRoads(campusGroup);
  flushBeacons(beaconAt.filter(Boolean), campusGroup);
  flushKit(campusGroup);
  /* DRESSING BEGIN (wave 16 B2) */ bdCampStat = bdDressCampus(campusGroup, rr); /* DRESSING END */
  /* EXTERIOR-KIT BEGIN (wave 17) */ ekDressCampus(campusGroup, bdCamp.boards); /* EXTERIOR-KIT END */
  /* SCENE-KIT BEGIN (wave 17) */ skDressCampus(campusGroup, bdCamp.roads, bdCamp.rects, bdCamp.lit); /* SCENE-KIT END */
  const plaza = new THREE.Mesh(new THREE.CylinderGeometry(24, 24, .3, 48),
    new THREE.MeshStandardMaterial({ map: concreteTex, color: 0xb8bdbd, roughness: .95 }));
  plaza.position.y = .15; plaza.receiveShadow = true; campusGroup.add(plaza);
  const sign = label(camp.name, camp.city + ', ' + camp.region, 3.2,
    { kind: 'campus' });
  sign.position.set(0, 18, 0); campusGroup.add(sign);
  dressCampus(key, campusGroup, RS + 42);
  buildChapterHall(campusGroup, key);
  buildTrainingYard(campusGroup, RS, plan ? plan.sims_yard : null);
  buildCity(campusGroup, RS);
  buildRestorationSites(campusGroup);
  if (plan) wayPlace(campusGroup, RS, plan);
  flushDashes(campusGroup);
  walkLim = cityPois ? (cityLog ? 536 : 350) : campusR + 85;
  if (plan) walkLim = Math.max(walkLim, RS + 20);   // every lot, and the ring, on foot
  campusGroup.userData.walkLim = walkLim;
  /* Fog banks: the island's weather, drifting flat haze sheets.
     They used to be built purely from the campus's own count, which meant
     fog WEATHER over a campus that keeps no banks put no fog in the air at
     all - the weather record said fog and the sky said nothing. The
     weather now carries a multiplier and a floor, so the most any weather
     could ask for is built once here and the rest is visibility. */
  fogBanks = [];
  const bankBase = ATMOS[key]?.banks ?? 0;
  campusGroup.userData.banksBase = bankBase;
  const nb = Math.max(Math.ceil(bankBase * BANK_MUL_MAX), BANK_FLOOR_MAX);
  for (let i = 0; i < nb; i++) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(150 + i * 22, 34),
      new THREE.MeshBasicMaterial({ color: 0xcfd8dc, transparent: true,
        opacity: .09 + (i % 3) * .025, depthWrite: false }));
    m.rotation.x = -Math.PI / 2;
    const ang = i / Math.max(1, nb) * Math.PI * 2, rad = 70 + (i % 3) * 45;
    m.position.set(Math.cos(ang) * rad, 7 + (i % 4) * 5, Math.sin(ang) * rad);
    campusGroup.add(m);
    fogBanks.push({ m, ang, rad, sp: .015 + (i % 3) * .008 });
  }
  setGroundSurface(key);
  buildTerrain(key, campusGroup);
  tintTerrain(skyHorizonHex);
  clearAdvisors();
  spawnCampusAdvisors();
  spawnFauna(key, RS);
  scene.add(campusGroup);
  buildMinimap(key, RS);
}

/* ------------------------------------------------------------ minimap --- */
// The walkable campus, from above: roads, buildings in district hues,
// the city places, and you. Drawn once per campus; the player arrow
// rides the render loop.
let mmBase = null, mmInfo = { n: 0, s: 1 };
function buildMinimap(key, R) {
  const ext = Math.max(walkLim, R + 60);
  const S2 = 66 / ext;
  mmInfo = { n: 0, s: S2, done: 0 };
  const c = document.createElement('canvas'); c.width = c.height = 150;
  const g2 = c.getContext('2d');
  g2.fillStyle = 'rgba(12,17,19,.88)'; g2.fillRect(0, 0, 150, 150);
  const X = (x) => 75 + x * S2, Y = (z) => 75 + z * S2;
  // water backdrop where the city layers put it
  if (key === 'treasure-island') {
    g2.fillStyle = 'rgba(20,40,58,.8)'; g2.fillRect(0, 0, 150, 150);
    g2.fillStyle = 'rgba(12,17,19,.95)';
    g2.beginPath(); g2.arc(75, 75, (R + 52) * S2, 0, 7); g2.fill();
  } else if (key === 'oakland') {
    g2.fillStyle = 'rgba(20,40,58,.8)';
    g2.fillRect(0, 0, X(-(R + 60)), 150);
  }
  // the ring road
  g2.strokeStyle = '#565c60'; g2.lineWidth = 3;
  g2.beginPath(); g2.arc(75, 75, (R - 24) * S2, 0, 7); g2.stroke();
  // buildings, axis-aligned, in their district hue
  const bb = new THREE.Box3();
  for (const b of buildings) {
    bb.setFromObject(b);
    const h = D.halls.find((x) => x.slug === b.userData.slug);
    const hue = D.districts[h.district].hue;
    g2.fillStyle = `hsl(${hue},45%,52%)`;
    g2.fillRect(X(bb.min.x), Y(bb.min.z),
      Math.max(2, (bb.max.x - bb.min.x) * S2),
      Math.max(2, (bb.max.z - bb.min.z) * S2));
    mmInfo.n++;
    // a fully-worked hall (stations done, every bound seat passed) rings amber
    const bound = D.sims.bindings[h.slug] ?? [];
    if ((h.stations.length || bound.length)
      && h.stations.every((id) => doneStations.has(id))
      && bound.every((x) => prog.sims[x.sim]?.passed)) {
      g2.strokeStyle = '#E8A33D'; g2.lineWidth = 1.5;
      g2.beginPath();
      g2.arc(X((bb.min.x + bb.max.x) / 2), Y((bb.min.z + bb.max.z) / 2),
        Math.max(4, (bb.max.x - bb.min.x) * S2), 0, 7);
      g2.stroke();
      mmInfo.done++;
    }
  }
  // the chapter hall and the city places
  g2.fillStyle = '#E8A33D';
  g2.beginPath(); g2.arc(75, 75, 3, 0, 7); g2.fill();
  g2.fillStyle = '#41C4D4';
  for (const p of (D.geo.cityPois?.[key] ?? [])) {
    const [px, pz] = cityPlace(p);
    g2.beginPath(); g2.arc(X(px), Y(pz), 2.5, 0, 7); g2.fill();
  }
  mmBase = c; mmDirty = true;
}
// the arrow only moves while walking: an orbiting campus draws the base
// once (mmDirty, set by buildMinimap) and then leaves the canvas alone -
// and once more when a walk ends, so no arrow is left standing
let mmDirty = true, mmCtx = null, mmArrow = false;
const _mmDir = new THREE.Vector3();
function mmDraw() {
  const cv = document.getElementById('mm');
  if (!mmBase || cv.style.display === 'none') return;
  if (!walkActive && !mmDirty && !mmArrow) return;
  mmDirty = false; mmArrow = walkActive;
  const g2 = mmCtx ??= cv.getContext('2d');
  g2.clearRect(0, 0, 150, 150);
  g2.drawImage(mmBase, 0, 0);
  if (walkActive) {
    const touchWalk = isTouch && !xrWalk;
    const px = touchWalk ? walkAvatar.position.x : eyePos().x;
    const pz = touchWalk ? walkAvatar.position.z : eyePos().z;
    let yaw;
    if (touchWalk) yaw = tYaw + Math.PI;
    else { camera.getWorldDirection(_mmDir);
      yaw = Math.atan2(_mmDir.x, _mmDir.z); }
    const x = 75 + px * mmInfo.s, y = 75 + pz * mmInfo.s;
    g2.save(); g2.translate(x, y); g2.rotate(yaw + Math.PI);
    g2.fillStyle = '#E8A33D';
    g2.beginPath(); g2.moveTo(0, -6); g2.lineTo(4, 5); g2.lineTo(-4, 5);
    g2.closePath(); g2.fill(); g2.restore();
  }
}

/* ---------------------------------------------------------- region view --- */
// Plate positions from the geo registry: TRUE bearings between the real
// coordinates; distances log-compressed so 9 km of bay and 3,000 km of
// gulf share one board. The route labels carry the real kilometres.
const PLATE_POS = (() => {
  const range = (km) => 34 + 50 * Math.log10(1 + km);
  const pos = { 'treasure-island': [0, 0] };
  for (const r of D.geo.routes) {
    if (r.from !== 'treasure-island') continue;
    const b = r.bearing_deg * Math.PI / 180, d = range(r.km);
    pos[r.to] = [Math.sin(b) * d, -Math.cos(b) * d];
  }
  const ks = Object.keys(pos);
  const cx = ks.reduce((a, k) => a + pos[k][0], 0) / ks.length;
  const cz = ks.reduce((a, k) => a + pos[k][1], 0) / ks.length;
  for (const k of ks) { pos[k][0] -= cx; pos[k][1] -= cz; }
  return pos;
})();

// Whatever roadmap candidates remain, placed by the same true bearing/log-range
// scheme as the built plates above, from the same flagship reference
// point (treasure-island) - honest position, not a decorative ring. The
// centroid shift is recomputed from the built plates' own RAW positions
// (before their centering) so both sets share exactly one frame - PLATE_POS
// only exposes its already-centered result, not that intermediate value.
const CAND_POS = (() => {
  const range = (km) => 34 + 50 * Math.log10(1 + km);
  const raw = { 'treasure-island': [0, 0] };
  for (const r of D.geo.routes) {
    if (r.from !== 'treasure-island') continue;
    const b = r.bearing_deg * Math.PI / 180, d = range(r.km);
    raw[r.to] = [Math.sin(b) * d, -Math.cos(b) * d];
  }
  const rk = Object.keys(raw);
  const cx = rk.reduce((a, k) => a + raw[k][0], 0) / rk.length;
  const cz = rk.reduce((a, k) => a + raw[k][1], 0) / rk.length;
  const pos = {};
  for (const [k, c] of Object.entries(D.roadmap.candidates)) {
    const b = c.bearing_from_flagship_deg * Math.PI / 180,
      d = range(c.km_from_flagship);
    pos[k] = [Math.sin(b) * d - cx, -Math.cos(b) * d - cz];
  }
  return pos;
})();

function buildRegion() {
  if (regionGroup) { scene.remove(regionGroup); disposeOf(regionGroup); }
  regionGroup = new THREE.Group(); plates = []; anchorPins = 0;
  // the gulf-to-bay board: water underneath everything
  const sea = new THREE.Mesh(new THREE.PlaneGeometry(1600, 1600), mat.water);
  sea.rotation.x = -Math.PI / 2; sea.position.y = -.12; sea.receiveShadow = true;
  regionGroup.add(sea);
  const centers = {};
  for (const [key, camp] of Object.entries(D.campuses)) {
    const [px, pz] = PLATE_POS[key];
    centers[key] = new THREE.Vector3(px, 0, pz);
    /* The board is the first thing anybody sees, and every plate on it was
       the same pale disc of mat.land - ten places drawn identically, with
       seven of them (the hubs, which host no districts) completely bare.
       A plate now wears its OWN campus's ground recipe on top and its own
       fabric trim on the rim, both already declared in the world registry
       and used by the campus view, so the board reads as ten different
       places from the first frame rather than after you fly into one. */
    const atm = D.world.atmos[key];
    const fabR = D.world.fabric?.[key];
    const plate = new THREE.Mesh(new THREE.CylinderGeometry(36, 40, 2.2, 48), [
      new THREE.MeshStandardMaterial({                       // the rim
        color: new THREE.Color(fabR?.trim ?? '#9db2b8'), roughness: .85 }),
      groundMat(atm?.ground ?? 'concrete', undefined, 10),   // the top
      groundMat(atm?.verge ?? 'grass', undefined, 10),       // the underside
    ]);
    plate.position.set(px, 1.1, pz); plate.receiveShadow = plate.castShadow = true;
    plate.userData.campus = key;
    regionGroup.add(plate); plates.push(plate);
    /* A hub hosts no districts, so its plate had nothing standing on it at
       all. It does have one building - the chapter hall every campus has -
       and the count of trades seated there is already in the plate label.
       Drawing that one building, in the hub's own fabric, is what a hub
       actually is: a seat for the whole network and no home district. */
    if (!camp.districts.length) {
      // same rule as fabricOf(): every campus has a fabric row, so a
      // missing one means the payload and the registry disagree
      if (!fabR) throw new Error('no built fabric for hub ' + key);
      const f2 = fabR;
      const drum = new THREE.Mesh(new THREE.CylinderGeometry(6, 6.6, 7, 8),
        new THREE.MeshStandardMaterial({
          color: new THREE.Color(f2.facade_color), roughness: .8 }));
      drum.position.set(px, 5.7, pz);
      drum.castShadow = drum.receiveShadow = true;
      drum.userData.campus = key;
      regionGroup.add(drum); plates.push(drum);
      const cone = new THREE.Mesh(new THREE.ConeGeometry(7.6, 3.4, 8),
        new THREE.MeshStandardMaterial({
          color: new THREE.Color(f2.roof_color), roughness: .7, metalness: .2 }));
      cone.position.set(px, 10.9, pz); cone.castShadow = true;
      cone.userData.campus = key;
      regionGroup.add(cone); plates.push(cone);
    }
    // one block per hosted district, sized by its hall count
    camp.districts.forEach((dkey, i) => {
      const d = D.districts[dkey];
      const ang = i / camp.districts.length * Math.PI * 2;
      const bx = px + Math.cos(ang) * 19, bz = pz + Math.sin(ang) * 19;
      const hgt = 4 + d.halls.length * .55;
      const blk = box(11, hgt, 11, new THREE.MeshStandardMaterial({
        color: new THREE.Color().setHSL(d.hue / 360, .45, .4), roughness: .7 }),
        bx, 2.2 + hgt / 2, bz, regionGroup);
      blk.userData.campus = key; plates.push(blk);
      const cl = label(String(d.halls.length), null, 1.4,
        { kind: 'station', hue: d.hue });
      cl.position.set(bx, hgt + 6, bz); regionGroup.add(cl);
    });
    const pl = label(camp.name,
      camp.city + ', ' + camp.region + ' · +' + D.chapters.hosted[key], 3.4,
      { kind: 'campus' });
    pl.position.set(px, 30, pz); regionGroup.add(pl);
    // RECORDED anchors from the geo registry: real cities and institutions
    // around each campus, marked at their true bearing on the plate rim.
    // The rim radius is log-eased so a 4 km and a 40 km anchor both read;
    // the label carries the real kilometres, like the route labels do.
    for (const a of (D.geo.anchors[key] ?? [])) {
      const b = a.bearing_deg * Math.PI / 180;
      const rr = 28 + 8 * Math.log10(1 + a.km);
      const ax = px + Math.sin(b) * rr, az = pz - Math.cos(b) * rr;
      const pin = new THREE.Mesh(new THREE.CylinderGeometry(.55, .9, 4.6, 10),
        new THREE.MeshStandardMaterial({ color: 0xE8A33D, roughness: .5,
          emissive: 0x7a4d08 }));
      pin.position.set(ax, 3.4, az); regionGroup.add(pin);
      anchorPins++;
      const al = label(a.name, a.km + ' km', 1.15, { kind: 'anchor' });
      al.position.set(ax, 9.6, az); regionGroup.add(al);
    }
  }
  // whatever roadmap candidates remain: a dashed schematic ring, not a plate -
  // the shape itself is the claim (labels/registry: 'the dashed outline
  // is the claim'), placed at the real bearing/distance CAND_POS computed,
  // never a hall, union or curriculum content standing there to walk into
  for (const [ck, c] of Object.entries(D.roadmap.candidates)) {
    const [px, pz] = CAND_POS[ck];
    const ring = new THREE.Mesh(new THREE.RingGeometry(30, 32, 48, 1, 0, Math.PI * 1.7),
      new THREE.MeshBasicMaterial({ color: 0x93A3A6, transparent: true,
        opacity: .55, side: THREE.DoubleSide }));
    ring.rotation.x = -Math.PI / 2; ring.position.set(px, .3, pz);
    ring.userData.candidate = ck; regionGroup.add(ring); plates.push(ring);
    const cl = label(c.name, c.city + ', ' + c.region, 2.6, { kind: 'schematic' });
    cl.position.set(px, 14, pz); regionGroup.add(cl);
  }
  // glowing routes between the campuses
  const lineMat = new THREE.LineBasicMaterial({ color: 0xE8A33D, transparent: true, opacity: .65 });
  const pairs = [], routeMovers = [];
  const pkeys = Object.keys(D.campuses);
  for (let i = 0; i < pkeys.length; i++)
    for (let j = i + 1; j < pkeys.length; j++) pairs.push([pkeys[i], pkeys[j]]);
  for (const [a, b] of pairs) {
    const pa = centers[a], pb = centers[b];
    const mid = pa.clone().add(pb).multiplyScalar(.5); mid.y = 26;
    const curve = new THREE.QuadraticBezierCurve3(
      pa.clone().setY(3), mid, pb.clone().setY(3));
    const geo = new THREE.BufferGeometry().setFromPoints(curve.getPoints(40));
    regionGroup.add(new THREE.Line(geo, lineMat));
    const km = D.geo.routes.find((r) =>
      (r.from === a && r.to === b) || (r.from === b && r.to === a))?.km;
    if (km !== undefined) {
      const kl = label(`${km.toLocaleString('en-US')} km`, null, 2.2,
      { kind: 'route' });
      kl.position.copy(mid).setY(mid.y + 5);
      regionGroup.add(kl);
      // wave 13 (REVIEW13 row 3): a route's distance may stand anywhere on the middle of its OWN arc
      routeMovers.push({ sp: kl, cands: [.5, .42, .58, .34, .66].map((tt) => {
        const q = curve.getPoint(tt); return [q.x, mid.y + 5, q.z]; }) });   // t .5 IS the old spot
    }
  }
  const sign = label('SmartCiti.X : Trade Craft Academy', 'powered by AGI Corp',
    3.6, { kind: 'brand' });
  sign.position.set(0, 44, 10); regionGroup.add(sign);
  // the route distances settle last, against every other sign on the board, for showRegion's own pose
  lblSettle(regionGroup, [0, 225, 235], [10, 0, 0], routeMovers);
  scene.add(regionGroup);
}

function showRegion() {
  if (sim) teardownSim();
  if (curRestoSite) teardownRestoWalk();
  view = 'region';
  renderHallLessons();
  walkLeave();
  if (avatarGroup) avatarGroup.visible = false;
  wheelShow(false);
  if (hallGroup) hallGroup.visible = false;
  if (campusGroup) campusGroup.visible = false;
  ground.visible = false;
  applyAtmos(null);
  // the board is static (real coordinates, real names, no locale in it):
  // built once, shown again - it used to be rebuilt on every return, 111
  // label textures and every plate and pin each time, none of it freed
  if (!regionGroup) buildRegion();
  regionGroup.visible = true;
  scene.fog.near = 380; scene.fog.far = 1300;
  document.getElementById('mm').style.display = 'none';
  controls.maxDistance = 700; controls.minDistance = 60;
  camera.position.set(0, 225, 235); controls.target.set(10, 0, 0);
  document.getElementById('hname').textContent = t('view.region');
  document.getElementById('hfocus').textContent =
    t('figures.campuses').replace('{n}', Object.keys(D.campuses).length) + ' · ' +
    t('figures.halls').replace('{n}', D.halls.length) + ' · ' +
    t('figures.districts').replace('{n}', Object.keys(D.districts).length);
  document.getElementById('hint').textContent =
    t('hint.campus') + ' \u00b7 ' + t('geo.note');
  document.getElementById('walkBtn').style.display = 'none';
  document.getElementById('avaBtn').style.display = '';
  document.getElementById('campusBtn').style.display = 'none';
  document.getElementById('simBtn').style.display = 'none';
  document.getElementById('glbBtn').style.display = 'none';
  document.getElementById('glbInBtn').style.display = 'none';
  document.getElementById('satBtn').style.display = 'none';
  satClear(); satState = 'off';
  syncURL();
}

// the campus rollup: the whole training loop summed over the campus's
// halls - stations, bound seats, and the districts' crib checks
function campusRollup(key) {
  const halls = D.campuses[key].halls.map((sg) => D.halls.find((x) => x.slug === sg));
  let sd = 0, stot = 0, sp = 0, sb = 0;
  for (const h of halls) {
    stot += h.stations.length;
    sd += h.stations.filter((id) => doneStations.has(id)).length;
    const b = D.sims.bindings[h.slug] ?? [];
    sb += b.length;
    sp += b.filter((x) => prog.sims[x.sim]?.passed).length;
  }
  const dists = D.campuses[key].districts;
  const cd = dists.filter((dk) => prog.tools[dk]?.passed).length;
  return `✓ ${sd}/${stot} · ▶ ${sp}/${sb} · \U0001f9f0 ${cd}/${dists.length}`;
}

function showCampus(key) {
  if (sim) teardownSim();
  if (curRestoSite) teardownRestoWalk();
  campusKey = key; view = 'campus';
  renderHallLessons();
  if (!hallExitKeep) walkLeave();       // walking out of a hall's door keeps walking
  if (avatarGroup) avatarGroup.visible = false;
  wheelShow(false);
  if (hallGroup) hallGroup.visible = false;
  if (regionGroup) regionGroup.visible = false;
  ground.visible = true;
  applyAtmos(key);
  if (campusGroup && campusGroup.userData.key === key
      && campusGroup.userData.loc === loc) {
    // the same campus in the same language is shown again, not rebuilt:
    // leaving the restoration walk (and a hall) used to rebuild it whole.
    // What a hall or a walk can change is re-laid: the fauna the walk
    // replaced, the advisors the hall cleared, the minimap's done-rings
    campusGroup.visible = true;
    walkLim = campusGroup.userData.walkLim;
    setGroundSurface(key);
    clearAdvisors(); spawnCampusAdvisors();
    spawnFauna(key, campusR);
    buildMinimap(key, campusR);
  } else buildCampus(key);
  setCampusFog();
  document.getElementById('mm').style.display = '';
  // a real-scale site plan is up to ~770 m across: stand back in proportion
  const cf = Math.max(1, campusR / 330);
  controls.maxDistance = 760 * cf; controls.minDistance = 20;
  camera.position.set(0, 300 * cf, 350 * cf); controls.target.set(0, 0, 0);
  const camp = D.campuses[key];
  document.getElementById('hname').textContent =
    camp.name + '  ' + campusRollup(key);
  document.getElementById('hfocus').textContent =
    camp.city + ', ' + camp.region + ' — ' + camp.tagline
    + (camp.districts.length ? ' · ' + t('campus3d.siteplan') : '')   // the site plan is AUTHORED, and says so
    + (D.geo.cityPois?.[key] ? ' · ' + t('city.note') : '');
  document.getElementById('hint').textContent = t('hint.campus');
  document.getElementById('walkBtn').style.display = '';
  document.getElementById('avaBtn').style.display = '';
  document.getElementById('campusBtn').style.display = 'none';
  document.getElementById('simBtn').style.display = 'none';
  document.getElementById('glbBtn').style.display = 'none';
  document.getElementById('glbInBtn').style.display = 'none';
  document.getElementById('satBtn').style.display = '';
  syncURL();
}

function showHall(sg) {
  if (sim) teardownSim();
  if (curRestoSite) teardownRestoWalk();
  slug = sg; view = 'hall'; campusKey = campusOfHall(sg);
  /* THE BAR FOLLOWS THE BUILDING.

     This is the mirror image of the bug already fixed one layer up. That
     one was `showHall(which ?? D.halls[0].slug)`: the content ignored the
     selector, so the bar said Welding Trades over an ironworkers building.
     The selector was only ever written by renderChrome(), which runs at
     boot and on a locale change - so every OTHER way into a hall (the
     campus click, a ?hall= link, the lessons cross-link, a seat entered
     from the yard, the harness hook) moved the building and left the bar
     reading whatever it read before. Same class, opposite direction, same
     consequence: the bar and the building disagree, which is exactly how
     the draw-call breach went unseen for as long as it did.

     Setting .value to a name the list does not carry silently leaves the
     select blank, so the result is read back: a hall with no option is a
     broken build and says so rather than showing an empty bar. */
  const sel = document.getElementById('hall');
  sel.value = sg;
  if (sel.value !== sg)
    throw new Error('the hall selector carries no option for ' + sg
      + ', so the bar and the building would disagree');
  hallRec = D.halls.find(x => x.slug === sg);
  if (avatarGroup) avatarGroup.visible = false;
  if (!(isTouch && walkActive)) wheelShow(false);
  if (regionGroup) regionGroup.visible = false;
  if (campusGroup) campusGroup.visible = false;
  ground.visible = true;
  applyAtmos(campusKey);
  buildHall(sg);
  scene.fog.near = 70 * fogMul; scene.fog.far = 170 * fogMul;
  document.getElementById('mm').style.display = 'none';
  controls.maxDistance = 120; controls.minDistance = 8;
  camera.position.set(30, 26, 42); controls.target.set(0, 2, 0);
  document.getElementById('hint').textContent =
    '\u25cf ' + t('hall.stations') + ' \u00b7 ' + t('hall.rooms') + ' \u2192 ' + t('map.layer.modules');
  document.getElementById('walkBtn').style.display = '';
  document.getElementById('avaBtn').style.display = '';
  const cb = document.getElementById('campusBtn');
  cb.style.display = ''; cb.textContent = '\u2191 ' + D.campuses[campusKey].name;
  document.getElementById('simBtn').style.display =
    (D.sims.bindings[sg] && !isTouch) ? '' : 'none';
  document.getElementById('glbBtn').style.display = '';
  document.getElementById('glbInBtn').style.display = 'none';
  document.getElementById('satBtn').style.display = 'none';
  satClear(); satState = 'off';
  syncURL();
}

/* ----------------------------------------------------------- walk mode --- */
const plc = new PointerLockControls(camera, renderer.domElement);
let walkActive = false;
const keys = {};
document.addEventListener('keydown', (e) => {
  keys[e.code] = true;
  if (sim && e.code === 'Escape' && !document.body.classList.contains('open'))
    exitSim();
  if (curRestoSite && e.code === 'Escape' && !document.body.classList.contains('open'))
    exitRestoWalk();
  // while the scripted reference operator has the seat, the seat is its:
  // Space is its verb (the policy calls sim.action() itself), Esc still exits
  if (sim && e.code === 'Space') { e.preventDefault(); if (!opRun) sim.action?.(); }
  if (walkActive && view === 'campus' && nearSeat
      && (e.code === 'Enter' || e.code === 'KeyE')) {
    plc.unlock(); enterSeatFromYard(nearSeat);
  }
  if (walkActive && view === 'campus' && nearSlug && !nearSeat
      && (e.code === 'Enter' || e.code === 'KeyE')) enterHallWalking(nearSlug);
  else if (walkActive && view === 'hall' && hallExitNear && !sim
      && (e.code === 'Enter' || e.code === 'KeyE')) exitHallWalking();
  if (walkActive && view === 'campus' && nearPoi
      && (e.code === 'Enter' || e.code === 'KeyE')) {
    plc.unlock(); openCityPoi(nearPoi);
  }
  if (walkActive && view === 'restoration' && nearTrack
      && (e.code === 'Enter' || e.code === 'KeyE')) {
    plc.unlock(); openRestoTrack(nearTrack);
  }
});
document.addEventListener('keyup', (e) => { keys[e.code] = false; });

let campusR = 168, nearSlug = null, nearPoi = null, nearTrack = null;
function enterWalk() {
  if (view === 'region' || view === 'avatar') return;
  if (isTouch) {
    if (walkActive) return exitWalkMode();
    return enterTouchWalk();
  }
  if (renderer.xr.isPresenting) return;      // in a headset you are already on foot
  controls.autoRotate = false; controls.enabled = false;
  // the walker is the RIG: it stands at eye height, the camera sits at its
  // origin and the pointer lock turns only the camera. On unlock the rig
  // collapses back into the camera, so orbit math never sees the rig.
  const [sx, sz] = walkSpawn();
  xrRig.position.set(sx, 1.7, sz); xrRig.rotation.set(0, 0, 0);
  camera.position.set(0, 0, 0); xrRig.updateMatrixWorld(true);
  camera.lookAt(0, 1.7, 0);
  // A refused pointer lock used to be an uncaught exception, and a silent
  // dead end: `controls.enabled` is already false and the camera is already
  // parked inside the rig by this line, and neither `lock` nor `unlock`
  // fires when the request is refused - so nothing ever put the orbit
  // controls back. The browser refuses for ordinary reasons (the user
  // denies it, the page is framed without pointer-lock permission, there
  // was no fresh user gesture), and `requestPointerLock` can throw
  // SYNCHRONOUSLY as well as fire `pointerlockerror`, so both paths land on
  // the same recovery. A refused session degrades to a HUD line, never an
  // error - the same rule WebXR entry already follows.
  try { plc.lock(); } catch (err) { walkRefused(err); }
}

/* The lock was refused. Put back exactly what enterWalk() took away, and
   say so, because a walk button that does nothing at all reads as a bug. */
function walkRefused(err) {
  walkActive = false; xrWalk = false;
  document.getElementById('cross').style.display = 'none';
  rigCollapse();
  controls.enabled = true;
  const fwd = new THREE.Vector3(); camera.getWorldDirection(fwd);
  controls.target.copy(camera.position).addScaledVector(fwd, 6);
  walkRefusedAt = Date.now();
  document.getElementById('hint').textContent = t('hint.walkRefused');
  console.warn('walk mode: the browser refused the pointer lock', err ?? '');
}
let walkRefusedAt = 0;
// where a walker stands when a view is entered on foot: outside a hall's
// door, or on the campus green
function walkSpawn() {
  if (view === 'hall') {
    const h = D.halls.find(x => x.slug === slug);
    return [0, -(h.depth * U) / 2 - 8];
  }
  return [0, 30];
}

/* Walking into a seat. A simulator is entered FROM ITS HALL everywhere else
   in this app, and that stays true: the seat is started against the hall on
   this campus that actually teaches it, so the run is recorded against a
   real binding rather than against the plaza. If a seat somehow has no hall
   here, it refuses and says so rather than starting an unbound run. */
function enterSeatFromYard(id) {
  const def = D.sims.sims[id];
  if (!def) return refusePanel('There is no seat by that name in the registry.');
  const here = new Set(D.campuses[campusKey]?.halls ?? []);
  const hall = def.halls.find((sg) => here.has(sg));
  if (!hall) {
    return refusePanel(`${def.name} is not taught at `
      + `${D.campuses[campusKey].name} \u2014 no hall homed here teaches it, `
      + 'and a run has to be recorded against a hall that does.');
  }
  slug = hall;
  startSim(id, null);
}

/* Out of a hall on foot, through its door: the campus is shown again and
   the walker stands outside THAT hall's door on the site plan, still
   walking - the way in, reversed. */
let hallExitNear = false, hallExitKeep = false;
function exitHallWalking() {
  const sg = slug;
  hallExitNear = false;
  hallExitKeep = true;
  try { showCampus(campusKey); } finally { hallExitKeep = false; }
  const b = buildings.find((m) => m.userData.slug === sg);
  if (!b || !b.userData.door) throw new Error('hall ' + sg + ' has no door on its campus site plan');
  const c = b.getWorldPosition(new THREE.Vector3()), dr = b.userData.door;
  const n = Math.hypot(dr.x - c.x, dr.z - c.z);
  xrRig.position.x = dr.x + (dr.x - c.x) / n * 5;
  xrRig.position.z = dr.z + (dr.z - c.z) / n * 5;
  camera.position.set(0, 0, 0);
  document.getElementById('hint').textContent = t('hint.walk');
}
function enterHallWalking(sg) {
  showHall(sg);                     // ...which writes the hall's ORBIT frame into the camera
  const [sx, sz] = walkSpawn();
  xrRig.position.x = sx; xrRig.position.z = sz;
  // a walker's eye is the rig: the camera sits back at the rig's origin,
  // keeping only the way it was looking, exactly as enterWalk() seats it
  camera.position.set(0, 0, 0);
  document.getElementById('hint').textContent = t('hint.walk');
}
plc.addEventListener('lock', () => {
  walkActive = true;
  document.getElementById('cross').style.display = 'block';
  document.getElementById('hint').textContent = t('hint.walk');
});
// the end of a walk, on a desktop (pointer unlock) or in a headset (the
// session ends, or the B/Y button): the rig folds back into the camera and
// the orbit controls pick up looking the way the walker was looking
function walkEnded() {
  walkActive = false; xrWalk = false;
  document.getElementById('cross').style.display = 'none';
  rigCollapse();
  controls.enabled = true;
  const fwd = new THREE.Vector3(); camera.getWorldDirection(fwd);
  controls.target.copy(camera.position).addScaledVector(fwd, 6);
  if (view === 'hall') document.getElementById('hint').textContent =
    '● ' + t('hall.stations') + ' · ' + t('hall.rooms') + ' → ' + t('map.layer.modules');
  else if (view === 'campus') document.getElementById('hint').textContent = t('hint.campus');
  nearSlug = null;
}
plc.addEventListener('unlock', () => { if (!xrWalk && walkActive) walkEnded(); });
// the asynchronous half of the same refusal: some browsers fire this rather
// than throwing, and a few do both, so the recovery is idempotent
document.addEventListener('pointerlockerror', () => {
  if (!walkActive && !renderer.xr.isPresenting) walkRefused('pointerlockerror');
});
// leaving a desktop walk for a view that writes its own camera frame (a seat,
// the campus, a restoration site): the pointer-lock 'unlock' event lands a
// task LATER, and walkEnded() folding the rig into the camera then would
// bake the walker's offset into the frame the new view has just written -
// so the walk ends here, now, and the late event finds nothing left to end
function walkLeave() {
  if (!walkActive || xrWalk) return;
  if (isTouch) { exitWalkMode(); return; }
  plc.unlock(); walkEnded();
}

/* A hall is a solid thing. The campus stroll used to walk straight through
   the buildings, which is the single loudest way a walkable world tells you
   it is not one. The walker is pushed out of the same footprints the road
   layout is already checked against - no second copy of where a building
   is - along whichever axis it is least far into, which is what keeps a
   wall a wall rather than a trap: you slide along it instead of sticking.
   The plaza, the chapter hall and the yard dressing are NOT in this set;
   what a stroller actually walks into is the halls. */
function pushOutOfSolids(rig, list = solids) {
  for (const d of list) {
    const dx = rig.x - d.cx, dz = rig.z - d.cz;
    if (dx * dx + dz * dz > d.reach * d.reach) continue;      // nowhere near
    // world -> the district's own frame (it is turned to face the plaza)
    let u = dx * d.cos - dz * d.sin;
    let v = dx * d.sin + dz * d.cos;
    let hit = false;
    for (const b of d.rects) {
      // a round thing is round: a mast, a post, the chapter hall's drum.
      // Pushing one out along an axis would square it off.
      if (b.r !== undefined) {
        const du = u - b.u, dv = v - b.v, rr = b.r + BODY_R;
        const dd = Math.hypot(du, dv);
        if (dd >= rr) continue;
        hit = true;
        if (dd < 1e-4) u = b.u + rr;                 // dead centre: any way out
        else { u = b.u + du / dd * rr; v = b.v + dv / dd * rr; }
        continue;
      }
      const ou = (b.hw + BODY_R) - Math.abs(u - b.u);
      const ov = (b.hd + BODY_R) - Math.abs(v - b.v);
      if (ou <= 0 || ov <= 0) continue;                       // outside this one
      hit = true;
      // out along the shallower axis, so a wall is slid along, not stuck to
      if (ou < ov) u = b.u + (u >= b.u ? 1 : -1) * (b.hw + BODY_R);
      else v = b.v + (v >= b.v ? 1 : -1) * (b.hd + BODY_R);
    }
    if (hit) {                                                // and back again
      rig.x = d.cx + u * d.cos + v * d.sin;
      rig.z = d.cz - u * d.sin + v * d.cos;
    }
  }
}

/* Partitions with a way through them. The rooms tile the envelope wall to
   wall - there is no corridor in this plan - so a partition that runs solid
   all the way across seals the room it encloses.

   The first try cut a centred doorway into each of a room's four runs, and
   sealed most of the building: two rooms sharing a boundary each drew their
   own partition on it, and because the rooms are different widths the two
   doorways landed at different places, so the pair blocked everything.

   A doorway therefore belongs to the BOUNDARY BETWEEN TWO ROOMS, not to a
   room: one door per shared edge, centred on the overlap the two rooms
   actually share, plus one in each room's frontage onto the open front of
   the building, which is how a walker gets in at all. Every room then has a
   way through to each of its neighbours by construction, and the hall test
   proves it rather than trusting it. */
const DOOR_W = 1.8;                  // clear opening, before a body is in it
const _DEPS = .05;                   // two edges this close are the same edge
function planDoors(rects, frontZ) {
  // doors, keyed by the line they sit on: 'x@<pos>' or 'z@<pos>'
  const doors = new Map();
  const cut = (key, s, e) => {
    const L = e - s;
    if (L <= .05) return;
    const w = Math.min(DOOR_W, L * .9), m = (s + e) / 2;
    (doors.get(key) ?? doors.set(key, []).get(key)).push([m - w / 2, m + w / 2]);
  };
  const ov = (a0, a1, b0, b1) => [Math.max(a0, b0), Math.min(a1, b1)];
  for (let i = 0; i < rects.length; i++) {
    const a = rects[i];
    // the building's open front is a way in, so the frontage is a doorway too
    if (Math.abs(a.z0 - frontZ) < _DEPS) cut('z@' + a.z0.toFixed(2), a.x0, a.x1);
    for (let j = i + 1; j < rects.length; j++) {
      const b = rects[j];
      for (const [pa, pb] of [[a.x1, b.x0], [b.x1, a.x0]])
        if (Math.abs(pa - pb) < _DEPS) {
          const [s, e] = ov(a.z0, a.z1, b.z0, b.z1);
          if (e > s) cut('x@' + pa.toFixed(2), s, e);
        }
      for (const [pa, pb] of [[a.z1, b.z0], [b.z1, a.z0]])
        if (Math.abs(pa - pb) < _DEPS) {
          const [s, e] = ov(a.x0, a.x1, b.x0, b.x1);
          if (e > s) cut('z@' + pa.toFixed(2), s, e);
        }
    }
  }
  return doors;
}
/* One run of partition, minus the doorways cut into its line. Returns the
   solid pieces as [centre, length] along the run. */
function runSegments(doors, key, s, e) {
  let parts = [[s, e]];
  for (const [d0, d1] of doors.get(key) ?? []) {
    const next = [];
    for (const [a, b] of parts) {
      if (d1 <= a || d0 >= b) { next.push([a, b]); continue; }
      if (d0 > a) next.push([a, d0]);
      if (d1 < b) next.push([d1, b]);
    }
    parts = next;
  }
  return parts.filter(([a, b]) => b - a > .05)
              .map(([a, b]) => [(a + b) / 2, b - a]);
}
/* Record a piece of hall fabric where it is DRAWN, in the one shape the
   push-out reads. The hall is not turned, so it is its own frame. */
/* The things on the grounds that are not halls: the chapter hall's drum,
   the yard's light mast and its perimeter, the stand posts. They live in
   one campus-level entry, recorded where they are BUILT, and they are
   discs because they are round. */
function campusSolid(x, z, r) {
  if (!solids.length || !solids[0].props)
    solids.unshift({ cx: 0, cz: 0, cos: 1, sin: 0, reach: 0,
                     props: true, rects: [] });
  const e = solids[0];
  e.rects.push({ u: x, v: z, r });
  // one reach over the lot, so a stroll on the far side of the grounds
  // tests one number instead of forty
  e.reach = Math.max(e.reach, Math.hypot(x, z) + r + 1);
}
function wallRect(x, z, hw, hd) {
  // one entry holding every rect: a hall is one frame, and the walker is
  // always inside it, so there is nothing for a per-entry reach to skip
  if (!hallSolids.length)
    hallSolids.push({ cx: 0, cz: 0, cos: 1, sin: 0, reach: Infinity, rects: [] });
  hallSolids[0].rects.push({ u: x, v: z, hw, hd });
}

/* ------------------------------------------------------------- the walk ---
   Speeds a person actually moves at. 1.7 m/s is a brisk walk; 5.0 m/s on
   Shift is a real run, not the 10 m/s this used to do. The grounds are
   large on purpose - a city layer is a real city - so crossing one takes
   the time crossing one takes; the minimap, the door prompts and the deep
   links are how you skip it, not an impossible sprint. */
const WALK_MS = 1.7, RUN_MS = 5.0, EYE_H = 1.7, BACK_FRAC = .62;
const WALK_SPOOL = { up: 6.5, down: 9.5 };   // a body, not a hydraulic drive
let wkF = 0, wkS = 0;                        // spooled walk / strafe levels

/* The stride. Cadence is speed over step length, and step length grows with
   speed the way a real one does, so a walk lands near 105 steps/min and a
   run near 180 - which is why the bob and the footfalls read as a gait
   rather than a metronome. The head rises and falls on the same phase.
   SCHEMATIC: the shape of a gait, not a gait analysis. */
let wkPhase = 0, wkFoot = 0;
// a probe drives the walker hundreds of thousands of steps: it must not
// move the page it is measuring, and it must not make it scream either
let wkSilent = false;
function strideStep(speed, dt) {
  if (speed < .12) { wkPhase = 0; return 0; }
  const stepM = .62 + speed * .21;           // longer stride, faster gait
  wkPhase += (speed / stepM) * Math.PI * dt; // one PI of phase is one foot
  const foot = Math.floor(wkPhase / Math.PI);
  if (foot !== wkFoot) { wkFoot = foot; if (!wkSilent) footfall(speed / RUN_MS); }
  return Math.sin(wkPhase * 2) * (.011 + speed * .006);
}

/* What is underfoot, as the registries know it: inside a hall it is the
   room's own floor finish, and outdoors it is the campus or site ground
   recipe. Both resolve to one of the six step families declared in the
   build, which is where the timbre lives - nothing is restated here. */
// one place turns a built finish into a step family, so a room's floor and
// a training stand's pad cannot come to disagree about what a slab sounds like
const famOfFinish = (fin) => D.step.floor[fin?.pattern] ?? 'hard';
function stepFamily() {
  if (view === 'hall' && curRoom)
    return famOfFinish(D.finCat[D.finishes[slug][curRoom.strand].surface]);
  // on the grounds, a training stand is its own surface underfoot
  if (view === 'campus')
    for (const p of yardPads)
      if (Math.abs(xrRig.position.x - p.x) < p.hw
        && Math.abs(xrRig.position.z - p.z) < p.hd) return p.fam;
  /* Otherwise the same record that laid the ground says what it is: the
     site's own recipe at a restoration site, the campus atmosphere's on the
     grounds.

     The ROADS are deliberately not sampled, and that is a finding rather
     than an omission - though the reasoning has had to be restated once.
     It used to be that all ten campuses were laid on concrete or asphalt,
     so a road and the ground around it were the same step family and the
     branch could not change the answer. They now stand on ten different
     regional surfaces - shell, ballast, slag, caliche - and a road still
     cannot differ, because a roadway TAKES the campus's own ground recipe
     unless that ground is grass or sand, and none of the ten is. The
     conclusion survives; the reason it holds is a different one. If a
     campus is ever laid on grass, moss or marsh, this is the place. */
  const g = view === 'restoration'
    ? (curRestoSite?.ground ?? 'grass')
    : (ATMOS[campusKey] ?? DEF_ATMOS).ground;
  return D.step.ground[g] ?? 'hard';
}

/* A footstep, synthesised: a short noise burst through a bandpass the
   family tunes, plus a ring for the families that ring. No recording of a
   real floor is loaded, here or anywhere else in this page. */
function footfall(effort) {
  if (!ac) return;
  const k = D.step.fam[stepFamily()];
  if (!k) return;
  const t = ac.currentTime;
  const n = Math.max(1, Math.floor(ac.sampleRate * k.dur));
  const buf = ac.createBuffer(1, n, ac.sampleRate);
  const d = buf.getChannelData(0);
  // the grit term decides how much of the burst survives past the impact:
  // a hard floor is all attack, loose aggregate keeps rustling
  for (let i = 0; i < n; i++) {
    const x = i / n;
    d[i] = (Math.random() * 2 - 1) * Math.pow(1 - x, 1 + (1 - k.grit) * 7);
  }
  const src = ac.createBufferSource(), f = ac.createBiquadFilter();
  const g = ac.createGain();
  src.buffer = buf;
  f.type = 'bandpass'; f.frequency.value = k.f; f.Q.value = k.q;
  // heavier on the boot when running, and never two identical steps
  const vol = (.05 + effort * .05) * (.86 + Math.random() * .28);
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(.0008, t + k.dur);
  src.connect(f); f.connect(g); g.connect(master); src.start(t);
  if (k.ring > 0) {
    const o = ac.createOscillator(), rg = ac.createGain();
    o.type = 'triangle';
    o.frequency.setValueAtTime(k.f * (.94 + Math.random() * .12), t);
    rg.gain.setValueAtTime(vol * k.ring, t);
    rg.gain.exponentialRampToValueAtTime(.0008, t + k.dur * 1.6);
    o.connect(rg); rg.connect(master); o.start(t); o.stop(t + k.dur * 1.7);
  }
}

const _wf = new THREE.Vector3(), _wr = new THREE.Vector3();
// scratch vectors for the walk (module scope, like _wf/_wr/_lblPos): the
// loop allocated five to eight Vector3s per frame in the campus stroll
const _wp = new THREE.Vector3(), _twWas = new THREE.Vector3(), _twF = new THREE.Vector3();
const _twR = new THREE.Vector3(), _twEye = new THREE.Vector3();
function walkStep(dt) {
  const rig = xrRig.position, inXR = renderer.xr.isPresenting;
  {
    // forward is where the camera looks, flattened; right is its x axis -
    // the same vectors PointerLockControls.moveForward/moveRight use, on
    // the rig instead of the camera
    /* The walker used to be a hovercraft: full speed on the first frame, a
       dead stop on the last, and 41% faster on the diagonal, because two
       full-speed vectors were added together. And "walking" was 5 m/s -
       18 km/h, which is a sprint. A body leans into a stride and settles
       out of one, does not gain speed by facing a corner, and moves at a
       speed a person moves at. Same doctrine as the machine drives, with a
       body's rates rather than a hydraulic drive's. */
    let fwd = axis(keys.KeyS || keys.ArrowDown, keys.KeyW || keys.ArrowUp);
    let str = axis(keys.KeyA || keys.ArrowLeft, keys.KeyD || keys.ArrowRight);
    if (inXR) {
      // a headset: the left stick's command (or a pointing hand's, which
      // writes xrPad.l) goes through the SAME drive below - no second speed
      const [xf, xs] = xrMove(dt);
      fwd = xf || fwd; str = xs || str;
    }
    // a corner is not a speed-up: the command lands on the unit circle (a
    // stick inside it keeps its partial deflection)
    const m = Math.hypot(fwd, str);
    wkF = drive(wkF, m > 1 ? fwd / m : fwd, dt, WALK_SPOOL);
    wkS = drive(wkS, m > 1 ? str / m : str, dt, WALK_SPOOL);
    const top = (keys.ShiftLeft || keys.ShiftRight) ? RUN_MS : WALK_MS;
    // nobody walks backwards as fast as forwards, and nobody runs backwards:
    // the reverse component is held to a back-pedal off the WALK speed, so
    // Shift buys nothing going that way
    const fTop = wkF >= 0 ? top : WALK_MS * BACK_FRAC;
    camera.getWorldDirection(_wf); _wf.y = 0; _wf.normalize();
    _wr.set(-_wf.z, 0, _wf.x);
    rig.addScaledVector(_wf, wkF * fTop * dt);
    rig.addScaledVector(_wr, wkS * top * dt);
    // a local-floor space puts the floor at the rig; a plain local space
    // reports the head near zero, so the rig itself stands at eye height;
    // on a desktop the rig is the eye, and it strides
    if (inXR) rig.y = xrFloor ? 0 : XR_LOCAL_EYE;
    else rig.y = EYE_H + strideStep(Math.hypot(wkF * fTop, wkS * top), dt);
  }
  if (view === 'hall') {
    // the shell and the partitions are solid; the box below is the backstop
    pushOutOfSolids(rig, hallSolids);
    const DEP = hallRec.depth * U;
    rig.x = Math.min(21, Math.max(-21, rig.x));
    rig.z = Math.min(DEP/2 - .8, Math.max(-DEP/2 - 26, rig.z));
    const px = rig.x, pz = rig.z;
    let room = null;
    for (const r of roomRects)
      if (px >= r.x0 && px <= r.x1 && pz >= r.z0 && pz <= r.z1) { room = r; break; }
    if (room !== curRoom) {
      curRoom = room;
      markActiveLesson(room ? room.strand : null);
      if (room) {
        /* STEP-EPISODE BEGIN */ stepWalkEntered(room); /* STEP-EPISODE END */
        const fin = D.finCat[D.finishes[slug][room.strand].surface];
        document.getElementById('hfocus').textContent =
          room.label + ' \u2014 ' + fin.name;
        document.getElementById('hint').textContent =
          condLine(condOf(slug, room.strand)) + stepPlacardHint(room.strand);
      } else {
        document.getElementById('hfocus').textContent = hallRec.focus;
        document.getElementById('hint').textContent = t('hint.walk');
      }
    }
    // out past the apron, through the front: the hall's door to its campus
    const ex = !room && pz < -DEP / 2 - 18;
    if (ex !== hallExitNear) {
      hallExitNear = ex;
      document.getElementById('hint').textContent = ex
        ? '\u23ce \u2191 ' + D.campuses[campusKey].name : t('hint.walk');
    }
    return;
  }
  if (view === 'restoration') {
    const rlen = Math.hypot(rig.x, rig.z);
    if (rlen > RESTO_R) {
      rig.x *= RESTO_R / rlen; rig.z *= RESTO_R / rlen;
    }
    let rbest = null, rbd = 1e9;
    const rwp = _wp;
    for (const b of restoBeacons) {
      b.getWorldPosition(rwp);
      const d = Math.hypot(rwp.x - rig.x, rwp.z - rig.z);
      if (d < rbd) { rbd = d; rbest = b; }
    }
    if (rbest && rbd < 6) {
      nearTrack = rbest.userData.restoTrack;
      document.getElementById('hint').textContent =
        '⏎ ' + D.restoration.tracks.find((x) => x.id === nearTrack).title;
    } else if (nearTrack) {
      nearTrack = null;
      document.getElementById('hint').textContent = t('hint.walk');
    }
    return;
  }
  // campus stroll: out of the buildings, on the grounds, nearest door offered
  pushOutOfSolids(rig);
  const len = Math.hypot(rig.x, rig.z);
  const lim = walkLim;
  if (len > lim) {
    rig.x *= lim / len; rig.z *= lim / len;
  }
  let best = null, bd = 1e9;
  const wp = _wp;
  for (const b of buildings) {
    // a real-scale hall is entered at its DOOR, not at its middle
    if (b.userData.door) wp.copy(b.userData.door); else b.getWorldPosition(wp);
    const d = Math.hypot(wp.x - rig.x, wp.z - rig.z);
    if (d < bd) { bd = d; best = b; }
  }
  if (best && bd < 11) {
    if (nearPoi) nearPoi = null;
    nearSlug = best.userData.slug;
    const h = D.halls.find(x => x.slug === nearSlug);
    document.getElementById('hint').textContent = '\u23ce ' + h.name;
    return;
  }
  // strolling the city layer: the nearest institution offers its panel
  let pbest = null, pd = 1e9;
  for (const b of cityHits) {
    b.getWorldPosition(wp);
    const d = Math.hypot(wp.x - rig.x, wp.z - rig.z);
    if (d < pd) { pd = d; pbest = b; }
  }
  if (pbest && pd < 14) {
    nearSlug = null;
    nearPoi = pbest.userData.poi;
    document.getElementById('hint').textContent = '\u23ce ' + nearPoi;
  } else if (nearSlug || nearPoi) {
    nearSlug = null; nearPoi = null;
    document.getElementById('hint').textContent = t('hint.walk');
  }
}

__SIM_JS__

__AVATAR_JS__
__ADVISOR_JS__

/* ---------------------------------------------------------------- UI ---- */
function renderChrome() {
  const i = D.i18n[loc];
  document.documentElement.lang = loc;
  document.documentElement.dir = i.dir;
  document.getElementById('back').textContent = '← ' + t('nav.campus');
  // AUDIT row 8 (wave 13): the h1 names the PAGE, in the reader's language; the brand is the kicker line above it
  document.getElementById('ptitle').textContent = t('nav.page.campus');
  const hall = document.getElementById('hall');
  // ✓ stations complete · ▶ every bound seat passed · 🧰 district crib passed
  const mark = (h) => {
    let m = !h.stations.length ? ''
      : h.stations.every((id) => doneStations.has(id)) ? ' ✓' : ' ●';
    const bound = D.sims.bindings[h.slug] ?? [];
    if (bound.length && bound.every((b) => prog.sims[b.sim]?.passed)) m += ' ▶';
    if (prog.tools[h.district]?.passed) m += ' \U0001f9f0';
    return m;
  };
  hall.innerHTML = Object.entries(D.districts).map(([k, d]) =>
    `<optgroup label="${i.districts[k]}">` +
    d.halls.map(sg => `<option value="${sg}" ${sg===slug?'selected':''}>` +
      `${D.halls.find(x=>x.slug===sg).name}${mark(D.halls.find(x=>x.slug===sg))}</option>`).join('') +
    `</optgroup>`).join('');
  const lang = document.getElementById('lang');
  lang.setAttribute('aria-label', t('language.select'));
  lang.innerHTML = Object.entries(D.i18n).map(([c, v]) =>
    `<option value="${c}" ${c===loc?'selected':''}>${v.language}</option>`).join('');
  document.getElementById('regionBtn').textContent = '⌂ ' + t('view.region');
  document.getElementById('walkBtn').textContent = '⤞ ' + t('ui.walk');
  document.getElementById('simBtn').textContent = '▶ ' + t('sim.start');
  document.getElementById('avaBtn').textContent = '👤 ' + t('avatar.title');
  document.getElementById('honesty').textContent =
    t('honesty.taxonomy') + ' ' + t('honesty.content') + ' ' + t('progress.local');
  document.getElementById('pclose').textContent = t('ui.close');
}

/* ------------------------------------------------ training-data recorder
   Three interaction shapes, one per episode: a completed sim run (the
   scenario, the declared control scheme, the measured rubric outcome), an
   advisor exchange (which fixed topic, whether the answer was read from a
   record or written in the advisor registry), a walkaround point checked.
   Episode-level, not frame-by-frame - see D.training.honesty. Device-local,
   like tc-progress, under its OWN key so the two records never collide;
   on by default with a visible toggle; never read by any grader. */
const TR_KEY = D.training.storage.key, TR_ON_KEY = D.training.storage.toggle_key;
function trLoad() {
  try { const a = JSON.parse(localStorage.getItem(TR_KEY)); return Array.isArray(a) ? a : []; }
  catch (e) { return []; }
}
let trainingLog = trLoad();
let trainingOn = (() => {
  try { const v = localStorage.getItem(TR_ON_KEY); return v === null ? true : v === '1'; }
  catch (e) { return true; }
})();
function trainingToggle(on) {
  trainingOn = on;
  try { localStorage.setItem(TR_ON_KEY, on ? '1' : '0'); } catch (e) { /* blocked store */ }
}
function recordEpisode(ep) {
  if (!trainingOn) return;
  trainingLog.push({ t: new Date().toISOString(), ...ep });
  if (trainingLog.length > D.training.storage.cap) trainingLog.shift();
  try { localStorage.setItem(TR_KEY, JSON.stringify(trainingLog)); }
  catch (e) { /* private mode / blocked store: session-only */ }
}

/* TRACE: the finer-grained recorder D.training.honesty.granularity
   describes - off by default (heavier than an episode), its own toggle,
   separate from trainingOn. While on, a running sim's own gauges()
   readout - the exact numbers the dashboard already shows, nothing
   computed anew - is sampled once a second and folded into that sim's
   own episode as outcome.trace when the run ends. Not a per-tick
   physics or joint trajectory: see D.training.trace and D.training.honesty
   for exactly what it is. */
const TRACE_KEY = D.training.trace.toggle_key;
// the sample interval and cap are READ from the embedded registry - the
// one declared pair; training/build.py checks the page reads them here
const TRACE_MS = Math.round(1000 / D.training.trace.sample_hz);
const TRACE_MAX = D.training.trace.max_samples;
let traceOn = (() => {
  try { return localStorage.getItem(TRACE_KEY) === '1'; } catch (e) { return false; }
})();
function traceToggle(on) {
  traceOn = on;
  try { localStorage.setItem(TRACE_KEY, on ? '1' : '0'); } catch (e) { /* blocked store */ }
}
let simTicks = [], traceClock = 0;
function traceStep(dt) {
  if (!traceOn || !sim || !sim.gauges || simTicks.length >= TRACE_MAX) return;
  traceClock += dt * 1000;
  if (traceClock < TRACE_MS) return;
  traceClock = 0;
  simTicks.push({ t: Math.round(simTicks.length * TRACE_MS), gauges: sim.gauges() });
}
function clearTraining() {
  trainingLog = [];
  try { localStorage.removeItem(TR_KEY); } catch (e) { /* blocked store */ }
}
function exportTraining() {
  return JSON.stringify({ pack: 'smartcitix-trade-craft-academy-training-data',
    exported: new Date().toISOString(), episodes: trainingLog });
}

/* STEP-EPISODE BEGIN (wave 20): the walk and placard episodes.
   A lesson's walk and placard steps recorded nothing, so no lesson could be
   completed from evidence. Two small events fix that without a new
   storage key, toggle or cap:
     walk    - the walker's own position enters the rectangle of a room that
               a lesson step of kind walk names, in the hall being walked;
     placard - that room's placard panel is opened (a click on the board, or
               E in the room) and stays open, with the walker still in the
               room, for D.training.step_episodes.placard.dwell_ms.
   Which rooms count is READ from D.lessons for this hall - no other room is
   recorded, so the rolling cap is not spent on footsteps. A probe stepping
   the walker (wkSilent) records nothing, and an episode already in the log
   for the same (kind, hall, room) is not added again. An episode proves a
   device saw a position or an open panel; it does not prove anyone read or
   understood anything (D.training.step_episodes.does_not_prove). */
const PLACARD_DWELL_MS = D.training.step_episodes.placard.dwell_ms;
function stepTargetStrands(kind) {
  const out = new Set();
  for (const L of Object.values(D.lessons.lessons))
    if (L.hall === slug) for (const st of L.steps) if (st.kind === kind) out.add(st.where);
  return out;
}
function stepLogged(kind, strand) {
  return trainingLog.some((e) => e && e.kind === kind && e.hall === slug && e.where === strand);
}
function stepWalkEntered(room) {
  if (wkSilent) return;
  if (!stepTargetStrands('walk').has(room.strand) || stepLogged('walk', room.strand)) return;
  recordEpisode({ kind: 'walk', campus: campusKey, hall: slug,
    where: room.strand, room: room.label });
}
function stepPlacardHint(strand) {
  return placardBoards.some((b) => b.userData.placardStrand === strand) ? ' \u00b7 E: placard' : '';
}
function openPlacard(strand) {
  if (view !== 'hall' || !curRoom || curRoom.strand !== strand) return false;
  const board = placardBoards.find((b) => b.userData.placardStrand === strand);
  if (!board) return false;
  board.getWorldPosition(_wp);
  const rp = xrRig.position;
  if (Math.hypot(_wp.x - rp.x, _wp.z - rp.z) > LKIND.placard.hide_beyond_m) return false;
  const c = condOf(slug, strand), i = D.i18n[loc];
  const esc = (x) => String(x).replace(/[&<>]/g,
    (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[ch]));
  document.getElementById('pbody').innerHTML = '<div data-placard="' + strand + '">'
    + '<h2>' + esc(curRoom.label) + ' \u2014 door placard</h2>'
    + '<span class="chip">' + esc(i.strands[strand]) + '</span>'
    + '<h3>What this room is held to</h3><ul>'
    + c.ppe.map((x) => '<li>' + esc(x) + '</li>').join('') + '</ul>'
    + '<p style="color:var(--muted);font-size:13px">' + esc(condLine(c)) + '</p>'
    + '<p class="src">conditions: DERIVED \u00b7 geometry: SCHEMATIC</p>'
    + '<p class="src">' + esc(D.training.step_episodes.proves) + '</p>'
    + '<p class="src">' + esc(D.training.step_episodes.does_not_prove) + '</p></div>';
  placardOpen = { strand, ms: 0, done: false };
  if (walkActive && plc.isLocked) plc.unlock();
  document.body.classList.add('open');
  return true;
}
function stepEpisodeTick(dt) {
  if (!placardOpen) return;
  const still = document.body.classList.contains('open') && view === 'hall'
    && curRoom && curRoom.strand === placardOpen.strand
    && document.querySelector('#pbody [data-placard="' + placardOpen.strand + '"]');
  if (!still) { placardOpen = null; return; }
  // a stalled frame or a hidden tab is not reading time: one frame counts at most a second (a device slow enough to
  // render under one frame a second still accrues its dwell, because every frame it does render counts in full)
  placardOpen.ms += Math.min(dt, 1) * 1000;
  if (!placardOpen.done && placardOpen.ms >= PLACARD_DWELL_MS) {
    placardOpen.done = true;
    const strand = placardOpen.strand;
    if (stepTargetStrands('placard').has(strand) && !stepLogged('placard', strand))
      recordEpisode({ kind: 'placard', campus: campusKey, hall: slug,
        where: strand, room: curRoom.label, dwell_ms: Math.round(placardOpen.ms) });
  }
}
document.addEventListener('keydown', (e) => {
  if (e.code === 'KeyE' && walkActive && view === 'hall' && curRoom && !sim
      && !document.body.classList.contains('open')) openPlacard(curRoom.strand);
});
/* a harness hook, like __tc3dRooms: stand the walker in a room's middle and let the page's own room-entry step run, open a
   room's placard through the page's own opener, and read what the recorder holds. It records nothing itself. */
window.__tc3dStepEpisode = {
  place: (strand) => {
    const r = roomRects.find((q) => q.strand === strand);
    if (!r) return null;
    xrRig.position.x = (r.x0 + r.x1) / 2; xrRig.position.z = (r.z0 + r.z1) / 2;
    walkStep(1 / 60);
    return curRoom ? curRoom.strand : null;
  },
  open: (strand) => openPlacard(strand),
  targets: () => ({ walk: [...stepTargetStrands('walk')], placard: [...stepTargetStrands('placard')] }),
  boards: () => placardBoards.map((b) => b.userData.placardStrand),
  log: () => trainingLog.map((e) => ({ ...e })),
};
/* STEP-EPISODE END */

/* STATION-EPISODE BEGIN (wave 21): the station and crib episodes.
   A lesson's station and crib steps left only a mark in the device-local progress record (tc-progress.stations and
   tc-progress.tools), which is a mark and not an episode, so a lesson that held one could not be verified by episode.
   Two small events fix that, written at the moment the page already writes that mark and with no new storage key,
   toggle or cap:
     station - the quiz of a training station, opened at its bench, is answered with its correct option;
     crib    - the district crib check ends with every pick right.
   Which stations and cribs count is READ from D.lessons for this hall - no other is recorded, so the rolling cap is not
   spent on stations nobody's lesson asks for. A wrong pick or a failed check records nothing, and an episode already in
   the log for the same station (or the same hall's crib) is not added again. An episode proves a device recorded a
   correct pick or a passed check; it does not prove anyone read the checklist, understood it, or did not find the
   answer by trying every option (D.training.step_episodes.does_not_prove). */
function stationTargets() {
  const out = new Set();
  for (const L of Object.values(D.lessons.lessons))
    if (L.hall === slug) for (const st of L.steps) if (st.kind === 'station') out.add(st.station);
  return out;
}
function cribTargets() {
  const out = new Set();
  for (const L of Object.values(D.lessons.lessons))
    if (L.hall === slug) for (const st of L.steps) if (st.kind === 'crib') out.add(st.crib);
  return out;
}
function stationLogged(id) {
  return trainingLog.some((e) => e && e.kind === 'station' && e.hall === slug && e.station === id);
}
function cribLogged(dk) {
  return trainingLog.some((e) => e && e.kind === 'crib' && e.hall === slug && e.crib === dk);
}
function stationPicked(id) {
  if (view !== 'hall') return;
  const s = D.stations[id];
  if (!s || !stationTargets().has(id) || stationLogged(id)) return;
  recordEpisode({ kind: 'station', campus: campusKey, hall: slug,
    where: s.strand, station: id, station_name: s.name });
}
function cribPassed(dk, picks) {
  if (view !== 'hall') return;
  const c = D.tools.cribs[dk];
  if (!c || !cribTargets().has(dk) || cribLogged(dk)) return;
  recordEpisode({ kind: 'crib', campus: campusKey, hall: slug,
    where: 'tools', crib: dk, crib_name: c.name, picks: picks });
}
/* a harness hook, like __tc3dStepEpisode: open a station's panel or a crib's panel through the page's own openers (the
   quiz and the drill are then answered by real clicks), and read what the recorder holds. It records nothing itself. */
window.__tc3dStationEpisode = {
  targets: () => ({ station: [...stationTargets()], crib: [...cribTargets()] }),
  openStation: (id) => openStation(id),
  openCrib: (dk) => openCrib(dk),
  stationsHere: () => D.halls.find((x) => x.slug === slug).stations.slice(),
  district: () => D.halls.find((x) => x.slug === slug).district,
  log: () => trainingLog.map((e) => ({ ...e })),
};
/* STATION-EPISODE END */

/* ---------------------------------------------- Orbis synthetic-training
   prompts. Text only, built locally from the union registry this page
   already ships - no key, no fetch, no socket, ever. A clip made from one
   of these outside this page is AI-SYNTHESIZED synthetic video for
   robotics-training augmentation, not the real episode log above and not
   footage of any real trade, worker or site. See D.orbis.honesty and
   orbis/build.py for the full contract. */
function orbisPrompt(sg) {
  const h = D.halls.find((x) => x.slug === sg);
  if (!h) return '';
  const district = D.districts[h.district].name;
  return D.orbis.template.replace('{district}', district)
    .replace('{hall}', h.name).replace('{focus}', h.focus);
}
function exportOrbisPrompts() {
  return D.halls.map((h) => `# ${h.slug} \\u2014 ${h.name}\\n${orbisPrompt(h.slug)}`)
    .join('\\n\\n');
}
function openOrbis() {
  // the guide answers about the panel you are reading, not the world
  // behind it; marked on the element so no block has to own the variable
  document.getElementById('panel').dataset.guidePlace = 'panel-orbis';

  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const h = D.halls.find((x) => x.slug === slug);
  // this panel only ever builds text (below); the two real apps that
  // actually generate a clip are a separate, deliberate step an operator
  // takes on their own machine, with their own key - named here so this
  // is the one place a learner or operator finds both, not an orphaned
  // text tool next to two runners nothing on this page ever mentions
  const runnerRows = D.orbis.runners.map((r) => `<li><code>${esc(r.path)}/</code>
    \\u2014 <code>${esc(r.model)}</code><br>
    <span style="font-size:10.5px">its own README has the exact install/run steps</span></li>`).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>\U0001f3ac ${esc(D.orbis.model)}</h2>
    <span class="chip">synthetic training video \\u2014 generated outside this page</span>
    <h3>${esc(h.name)}</h3>
    <textarea id="orbisTa" readonly style="width:100%;height:90px;background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:7px;font:12px 'IBM Plex Mono',monospace;padding:7px"></textarea>
    <p><button class="barbtn" id="orbisExpBtn">\\u21aa export all 111</button></p>
    <div id="orbisBox"></div>
    <p style="color:var(--muted);font-size:12px">${esc(D.orbis.honesty.synthetic_not_real)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.orbis.honesty.no_network_here)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.orbis.honesty.every_module_covered)}
       <button class="barbtn" id="orbisRecBtn" style="font-size:11px;padding:2px 8px">\\u23f1 open training-data records</button></p>
    <h3>Want to actually generate a clip?</h3>
    <p style="color:var(--muted);font-size:12px">This panel only ever builds the text above. Two real, separately-runnable apps checked into this repo do the actual generation \\u2014 install and run either yourself, with your own Reactor API key, on your own machine:</p>
    <ul style="color:var(--muted);font-size:12px;padding-left:18px">${runnerRows}</ul>
    <p style="color:var(--muted);font-size:12px">Neither is installed, started, or given a key by this page or this repo\\u2019s own build \\u2014 that stays true everywhere else in this bundle too.</p>`;
  document.body.classList.add('open');
  const ta = document.getElementById('orbisTa');
  ta.value = orbisPrompt(slug); ta.select();
  // writeText returns a promise: a denied permission rejects it, which a
  // synchronous try/catch never sees - so the promise is caught as well
  try { navigator.clipboard?.writeText(ta.value)?.catch(() => {}); } catch (e) { /* manual copy */ }
  document.getElementById('orbisRecBtn')?.addEventListener('click', openRecords);
}
window.__tc3dOrbis = openOrbis;

// the schools panel: the flipped-classroom model, grade bands and the
// proposed district records, plus a click-through from each flipped
// unit straight to the hall that runs it - nothing here duplicates a
// hall panel's own stations/seat/crib content, it only links to it
function openSchools(focusHall) {
  // the guide answers about the panel you are reading, not the world
  // behind it; marked on the element so no block has to own the variable
  document.getElementById('panel').dataset.guidePlace = 'panel-schools';

  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const stageRows = D.schools.stages.map((s) => `<li style="margin:7px 0">
    <b>${esc(s.title)}</b><br>
    <span style="font-size:12px">${esc(s.what)}</span><br>
    <span style="font-size:11px;color:var(--muted)">${esc(s.implemented_by)}</span></li>`).join('');
  const bandRows = D.schools.bands.map((b) => `<li style="margin:5px 0">
    <b>${esc(b.band)}</b> \\u00b7 ${esc(b.level)}<br>
    <span style="font-size:12px">${esc(b.offer)}</span></li>`).join('');
  const distRows = D.schools.districts.map((d) => `<li style="margin:5px 0">
    <b>${esc(d.district)}</b>, ${esc(d.city)} (${esc(D.campuses[d.campus].name)})<br>
    <span style="font-size:11px;color:var(--muted)">${esc(d.status)}</span></li>`).join('');
  const unitRows = D.schools.units.map((u) => {
    const h = D.halls.find((x) => x.slug === u.hall);
    const sims = u.floor_sims.map((id) => D.sims.sims[id].name).join(', ');
    const here = u.hall === focusHall;
    return `<li id="unit-${esc(u.hall)}" style="margin:6px 0;${here
        ? 'border:1px solid var(--mark);border-radius:8px;padding:6px' : ''}">
      <button class="barbtn" data-hall-goto="${esc(u.hall)}" style="font-size:12px;padding:2px 8px">\\u2192 ${esc(h ? h.name : u.hall)}</button><br>
      <span style="font-size:11px;color:var(--muted)">${esc(sims)}</span></li>`;
  }).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>\U0001f393 Schools \\u00b7 flipped classroom</h2>
    <span class="chip">${D.schools.units.length} flipped units</span>
    <span class="chip">${D.schools.districts.length} proposed districts</span>
    <p style="color:var(--muted);font-size:12px">${esc(D.schools.loop)}</p>
    <h3>The loop</h3>
    <ul style="list-style:none;padding:0">${stageRows}</ul>
    <h3>Grade bands</h3>
    <ul style="list-style:none;padding:0">${bandRows}</ul>
    <h3>Proposed district partners</h3>
    <ul style="list-style:none;padding:0">${distRows}</ul>
    <p style="color:var(--muted);font-size:12px">${esc(D.schools.honesty.districts)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.schools.honesty.certification)}</p>
    <h3>Flipped units \\u2014 jump to a hall</h3>
    <ul style="list-style:none;padding:0">${unitRows}</ul>`;
  if (focusHall) document.getElementById('unit-' + focusHall)
    ?.scrollIntoView({ block: 'center' });
  document.body.classList.add('open');
}
window.__tc3dSchools = openSchools;

__RESPOND_JS__

// a roadmap candidate's own card: no hall stands here to enter, so this
// panel never offers one - a name, a real bearing/distance, the proposed
// district emphasis and the honesty text, nothing more
/* A panel that says why it has nothing to show. Every other refusal in this
   bundle names its reason (ACP-08's safeguards, the hint ladder, the
   rollout lanes); a panel that throws instead is the one place that did
   not, and a stack trace is not a reason a learner can read. */
function refusePanel(why) {
  document.getElementById('panel').dataset.guidePlace = '';
  document.getElementById('pbody').innerHTML =
    '<h2>\u2014</h2><p>' + String(why).replace(/[&<>]/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])) + '</p>';
  document.body.classList.add('open');
  return null;
}

function openCandidate(ck) {
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  // The candidate list empties as candidates are BUILT - it is empty now,
  // with the ten-campus target met - so every id this panel ever knew is
  // eventually a stale id. Reading .districts off undefined threw; a
  // promoted city should say it was promoted.
  const c = D.roadmap.candidates[ck];
  if (!c) {
    // D.campuses IS the built set (build_3d.py says so where it trims the
    // roadmap), so a promoted id is recognised there rather than in a
    // second list that could disagree with it.
    const built = D.campuses[ck];
    return refusePanel(built
      ? `${built.name} is no longer a candidate \u2014 it is built, and it is `
        + 'on the network board with the rest of them.'
      : `There is no candidate campus called \u201c${esc(ck)}\u201d. `
        + `${Object.keys(D.roadmap.candidates).length} candidates remain: the `
        + `${D.roadmap.target}-campus target is met.`);
  }
  const distRows = c.districts.map((dk) =>
    `<li>${esc(D.districts[dk].name)}</li>`).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>\U0001f4cd ${esc(c.name)}</h2>
    <span class="chip">proposed · not built</span>
    <span class="chip">${c.km_from_flagship.toLocaleString('en-US')} km, bearing ${Math.round(c.bearing_from_flagship_deg)}° from the flagship campus</span>
    <p style="color:var(--muted);font-size:12px">${esc(c.city)}, ${esc(c.region)}</p>
    <p>${esc(c.why)}</p>
    <h3>Proposed district emphasis</h3>
    <ul style="list-style:none;padding:0">${distRows}</ul>
    <p style="color:var(--muted);font-size:12px">${esc(D.roadmap.honesty.not_a_claim_of_content)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.roadmap.honesty.provenance_tiers)}</p>`;
  document.body.classList.add('open');
}
window.__tc3dCandidate = openCandidate;

// the Bay Restoration panel: real, independently-run restoration sites
// plus the real skills in this bundle's own graph their field work
// draws on - each track links straight to the hall that teaches it
function openRestoration(focusHall, focusSite) {
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const siteRows = D.restoration.sites.map((s) => {
    const wf = s.workforce
      ? `<br><span style="font-size:11px;color:var(--good)">▶ real workforce pathway: ${esc(s.workforce_note)}</span>` : '';
    // environmental-monitoring sites (Hunters Point, Treasure Island
    // NSTI) point at a real monitoring / oversight participation body
    // instead - explicitly not job training, so it never reads as a
    // workforce pathway (NSTI also carries a real workforce note, One
    // Treasure Island's program, which its own text says is not the
    // cleanup)
    const pt = s.participation
      ? `<br><span style="font-size:11px;color:var(--steel)">▶ real monitoring participation: ${esc(s.participation_note)}</span>` : '';
    const camp = s.campus ? `<span class="chip" style="font-size:10.5px">near ${esc(D.campuses[s.campus].name)}</span>` : '';
    const cat = `<span class="chip" style="font-size:10.5px">${s.category === 'environmental-monitoring'
      ? '\U0001f9ea environmental monitoring' : '\U0001f331 habitat restoration'}</span>`;
    const trades = s.trade_needs && s.trade_needs.length
      ? `<br><span style="font-size:11px;color:var(--muted)">real trade fit: ${s.trade_needs.map((tn) => esc(tn)).join(', ')}</span>` : '';
    // the one site that needs it (Treasure Island NSTI) states in its own
    // voice that it is NOT NPL-listed, and which EPA ID is the other place
    const dis = s.disambiguation
      ? `<br><span style="font-size:11px;color:var(--steel)">\u26a0 ${esc(s.disambiguation)}</span>` : '';
    const walk = s.e !== undefined
      ? `<span class="chip" style="font-size:10.5px">\U0001f6b6 ${t('xr.walkableCity')}</span>
         <button class="barbtn" data-resto-walk="${esc(s.id)}"
           style="font-size:11px;padding:2px 8px;margin:2px 0 2px 6px">\U0001f6b6 Walk this site</button>`
      : (s.walkable === false && s.walkable_reason
        ? `<span class="chip" style="font-size:10.5px;color:var(--muted)">${t('xr.notWalkable')}${esc(s.walkable_reason)}</span>` : '');
    // real data at the site's own RECORDED-by-org coordinate, fetched live
    // in the learner's own browser only on request - the same two sources
    // (USGS 3DEP elevation, USGS National Map imagery) the city layer's
    // own institution panels already use, never a second copy of either
    const real = s.pin ? `<p style="margin:4px 0 0">
        <button class="opt" data-elev-go="${esc(s.id)}" style="display:inline-block;width:auto;padding:3px 10px;font-size:11px">↕ Elevation</button>
        <button class="opt" data-sat-go="${esc(s.id)}" style="display:inline-block;width:auto;padding:3px 10px;font-size:11px;margin-left:4px">\U0001f6f0 Real aerial view</button>
        <span id="elevr-${esc(s.id)}"></span>
        <span id="satr-${esc(s.id)}" style="display:block"></span></p>` : '';
    // the environmental-monitoring sites' own multi-fact citation lists
    // (Hunters Point, Treasure Island NSTI) - flat, never blended into a
    // walkable scene. Each fact cites its own real source, a September
    // 2026 snapshot of public record, not a live feed.
    const facts = (s.facts && s.facts.length) ? `<ul style="margin:6px 0 0;padding-left:16px;font-size:11.5px">${
      s.facts.map((f) => `<li style="margin:3px 0">${esc(f.text)} <a href="${esc(f.source_url)}" target="_blank" rel="noopener" style="font-size:11px">source</a></li>`).join('')
    }</ul>` : '';
    return `<li id="site-${esc(s.id)}" style="margin:9px 0;${s.id === focusSite
        ? 'border:1px solid var(--mark);border-radius:8px;padding:6px' : ''}">
      <b>${esc(s.name)}</b> ${camp} ${cat}<br>
      <span style="font-size:11.5px;color:var(--muted)">${esc(s.org)} · ${esc(s.city)}, ${esc(s.county)}</span><br>
      <span style="font-size:12px">${esc(s.habitat)} — ${esc(s.scale)}</span>${dis}${wf}${pt}${trades}<br>
      <a href="${esc(s.source_url)}" target="_blank" rel="noopener" style="font-size:11px">${esc(s.source_url)}</a>
      ${walk}${real}${facts}</li>`;
  }).join('');
  const trackRows = D.restoration.tracks.map((t) => {
    const here = focusHall && t.skills.some((sk) => sk.split('.')[0] === focusHall);
    const skillBtns = t.skills.map((sk) => {
      const hall = sk.split('.')[0];
      const h = D.halls.find((x) => x.slug === hall);
      return `<button class="barbtn" data-hall-goto="${esc(hall)}" style="font-size:11px;padding:2px 8px;margin:2px 4px 2px 0">→ ${esc(h ? h.name : hall)}</button>`;
    }).join('');
    return `<li id="track-${esc(t.id)}" style="margin:9px 0;${here
        ? 'border:1px solid var(--mark);border-radius:8px;padding:6px' : ''}">
      <b>${esc(t.title)}</b><br>
      <span style="font-size:12px;color:var(--muted)">${esc(t.what)}</span><br>
      ${skillBtns}</li>`;
  }).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>\U0001f30a Bay Restoration</h2>
    <span class="chip">${D.restoration.sites.length} real sites</span>
    <span class="chip">${D.restoration.tracks.length} field-skill tracks</span>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.not_affiliated)}</p>
    <h3>Real restoration sites</h3>
    <ul style="list-style:none;padding:0">${siteRows}</ul>
    <h3>Field-skill tracks — jump to the hall that teaches it</h3>
    <ul style="list-style:none;padding:0">${trackRows}</ul>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.provenance)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.no_new_skills)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.not_certification)}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.environmental_monitoring_category)}</p>`;
  document.body.classList.add('open');
  if (focusSite) {
    document.getElementById('site-' + focusSite)?.scrollIntoView({ block: 'center' });
  } else if (focusHall) {
    const t = D.restoration.tracks.find((x) =>
      x.skills.some((sk) => sk.split('.')[0] === focusHall));
    if (t) document.getElementById('track-' + t.id)?.scrollIntoView({ block: 'center' });
  }
}
window.__tc3dRestoration = openRestoration;

/* ---------------------------------------- the walkable site scene -------- */
// A standalone, ground-level scene for ONE real restoration site - not one
// shared template stamped eight times. Each site's terrain is composed
// from THAT site's own real, registry-sourced habitat/scale/org facts
// (restoration/build.py), the same way dressCampus() customizes each real
// campus by name below. It is schematic ground, not a survey or aerial
// scan of the actual site - the on-screen honesty line says so every time
// a learner enters one, and every prop here (a levee, a nursery bed, a
// monitoring transect) is a fair schematic reading of that site's own
// published description, never an invented detail.
let restoGroup = null, restoBeacons = [], curRestoSite = null;
const RESTO_R = 46;

function stakeLine(n, x0, z0, x1, z1, g, tall) {
  for (let i = 0; i < n; i++) {
    const u = n > 1 ? i / (n - 1) : 0;
    box(.1, tall ?? .9, .1, mat.post, x0 + (x1 - x0) * u, (tall ?? .9) / 2,
      z0 + (z1 - z0) * u, g);
  }
}
function flagAt(x, z, g, color) {
  box(.06, .8, .06, mat.post, x, .4, z, g);
  const f = new THREE.Mesh(new THREE.PlaneGeometry(.4, .26),
    new THREE.MeshStandardMaterial({ color: color ?? 0xE8A33D, side: THREE.DoubleSide }));
  f.position.set(x + .2, .68, z); g.add(f);
}
function vegClump(x, z, g, n, spread) {
  for (let i = 0; i < n; i++) {
    const a = i / n * Math.PI * 2, r = spread * (.3 + .7 * ((i * 53) % 100) / 100);
    // snapped to a coarse step so repeated clumps across a site (up to
    // ~100 spheres) share one of a handful of cached geometries instead
    // of each getting its own BufferGeometry
    const s = Math.round((.35 + ((i * 29) % 100) / 220) * 20) / 20;
    const c = new THREE.Mesh(sphereGeo(s, 6, 5), mat.veg);
    c.position.set(x + Math.cos(a) * r, s * .7, z + Math.sin(a) * r);
    c.castShadow = true; g.add(c);
  }
}
function fieldCanopy(x, z, g) {
  box(2.6, .08, 2.6, mat.slab, x, .04, z, g, false);
  for (const [dx, dz] of [[-1.1, -1.1], [1.1, -1.1], [-1.1, 1.1], [1.1, 1.1]])
    box(.08, 1.8, .08, mat.metal, x + dx, .9, z + dz, g);
  const roof = new THREE.Mesh(new THREE.PlaneGeometry(3, 3),
    new THREE.MeshStandardMaterial({ color: 0xE8A33D, side: THREE.DoubleSide }));
  roof.rotation.x = -Math.PI / 2; roof.position.set(x, 1.84, z); g.add(roof);
  box(.7, .6, .5, mat.part, x + 1.6, .3, z - 1.6, g);
  box(.7, .5, .5, mat.part, x + 1.9, .25, z - 1.3, g);
}
function berm(w, h, d, x, z, rot, g) {
  const b = box(w, h, d, mat.grass, x, h / 2, z, g);
  if (rot) b.rotation.y = rot;
  return b;
}
function waterAt(w, d, x, z, g, rot) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat.water);
  m.rotation.x = -Math.PI / 2; if (rot) m.rotation.z = rot;
  m.position.set(x, -.05, z); g.add(m);
  return m;
}

function buildRestoGround(g, site) {
  /* The pad used to be mat.grass at every site, so a tidal marsh, an
     intertidal flat and a dry upland all read as the campus green. Each
     walkable site names its own ground in the restoration registry - by a
     recipe id from the world pack, with the words in its own habitat line
     that chose it - and it is laid here with the relief that recipe
     declares. Schematic, like everything standing on it. */
  const gid = site.ground ?? 'grass';
  const pad = new THREE.Mesh(new THREE.CircleGeometry(RESTO_R + 6, 48),
    groundMat(gid));
  pad.rotation.x = -Math.PI / 2; pad.receiveShadow = true;
  pad.userData.restoGround = gid;
  g.add(pad);

  /* The site's own entry sign. A real restoration site has one at the gate:
     whose project it is, and what kind of work this is. Both are already in
     the registry and were readable only by opening the panel, so a learner
     could walk a site without ever being told whose ground they were on.
     The organisation is named because it is THEIRS - none of these is our
     programme, and the honesty line in the panel says so in words. */
  /* A placard is a BOARD - a list read one item to a line, with the
     caption saying whose board it is - and a board with no items is a
     broken build that throws. This sign was still written as a name-plate
     after the placard kind was restacked, so entering any walkable site
     threw here, half-way through standing the scene up: the campus was
     already hidden and the ground never added, and a learner who walked
     through the gate got a black screen at one draw call. Nothing in the
     source suite could see it; eval_scene's first `restoration` row did.
     The organisations are the lines (the registry joins them with "; "),
     the kind of work is the caption. */
  const entry = label(site.org, site.category.replace(/-/g, ' '), .62,
    { kind: 'placard', items: site.org.split(/;\s*/) });
  entry.position.set(0, 2.4, RESTO_R - 2);
  g.add(entry);

  if (site.id === 'herons-head') {
    // shoreline resilience + green infrastructure, an Eco-Apprentice crew
    // actually working the ground here - riprap shoreline meeting the
    // bay, shallow rain-garden swales set back from it, and the crew's
    // own field canopy since this is a real, active paid-training site
    waterAt(140, 60, 0, -46, g);
    box(120, .08, 18, mat.sand, 0, .05, -22, g, false);
    for (let i = 0; i < 3; i++)
      box(46, .3, 4, mat.grass, -20 + i * 20, .18, 2 + i * 9, g, false);
    vegClump(24, 12, g, 10, 8);
    fieldCanopy(-18, 16, g);
  } else if (site.id === 'candlestick-point') {
    // rocky shoreline stewardship: clean-up bins along the tideline, a
    // native-plant propagation bed, and a numbered monitoring transect -
    // the site's own three named activities, nothing added
    waterAt(150, 50, 0, -50, g);
    for (let i = -2; i <= 2; i++)
      box(1.6 + Math.abs(i) * .2, .7, 1.6, mat.steel, i * 9, .35, -34, g);
    vegClump(-22, 10, g, 14, 7);
    stakeLine(6, -30, 0, 30, 0, g, 1.1);
  } else if (site.id === 'east-oakland-youth') {
    // Planting Justice: shoreline and upland restoration, a youth nursery
    // laid out in rows, and a stump-seat circle for the service-learning
    // cohort the site's own program actually trains
    waterAt(130, 46, 0, -44, g);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 8; c++)
      vegClump(-24 + c * 6.4, 8 + r * 6, g, 3, 1.6);
    for (let i = 0; i < 8; i++) {
      const a = i / 8 * Math.PI * 2;
      box(.7, .4, .7, mat.wood, Math.cos(a) * 4 + 16, .2, Math.sin(a) * 4 - 6, g);
    }
  } else if (site.id === 'alviso-shoreline') {
    // the smallest funded footprint in the pack ("approximately 2 acres")
    // - a modest marsh-adjacent wet edge, not a bay frontage, with its
    // own restored-area boundary flagged at the corners
    waterAt(50, 20, 20, -18, g, .15);
    vegClump(6, -8, g, 16, 14);
    for (const [x, z] of [[-16, -16], [16, -16], [-16, 16], [16, 16]])
      flagAt(x, z, g, 0xE8A33D);
  } else if (site.id === 'south-bay-salt-ponds') {
    // a real ecotone levee dividing the managed former salt pond (still
    // water) from the tidal marsh it is being restored into (broken,
    // channelled water) - the actual before/after this project performs
    berm(90, 1.6, 5, 0, 0, 0, g);
    waterAt(80, 30, 0, -22, g);
    waterAt(70, 10, -30, 24, g, .3);
    waterAt(70, 8, 26, 30, g, -.25);
    vegClump(30, 22, g, 12, 10);
  } else if (site.id === 'montezuma-wetlands') {
    // diked baylands along the real, named Montezuma Slough, with duller,
    // shallower seasonal-wetland pools set apart from the slough itself
    berm(120, 1.3, 4, 0, -8, 0, g);
    waterAt(140, 16, 0, -30, g);
    const seasonal = new THREE.MeshStandardMaterial({ color: 0x6a7a5e, roughness: .5 });
    for (const [x, z, w, d] of [[-22, 14, 16, 10], [10, 20, 20, 8], [28, 8, 10, 12]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), seasonal);
      m.rotation.x = -Math.PI / 2; m.position.set(x, -.04, z); g.add(m);
    }
  } else if (site.id === 'american-canyon') {
    // honestly what the registry itself says this is: a PLAN summarizing
    // restoration opportunities, not built work yet - so the ground here
    // reads proposed and dashed, the same visual language the roadmap
    // board already uses for AUTHORED-but-not-built content
    for (let i = 0; i < 28; i += 2) {
      const a = i / 28 * Math.PI * 2;
      box(1.4, .04, .12, mat.paint, Math.cos(a) * 30, .03, Math.sin(a) * 30, g, false)
        .rotation.y = -a;
    }
    waterAt(120, 40, 0, -50, g);
    const l = label('proposed · not yet built', 'AUTHORED', 1.3, { kind: 'schematic' });
    l.position.set(0, 6, 0); g.add(l);
  } else if (site.id === 'straw-north-bay') {
    // STRAW (Students and Teachers Restoring a Watershed): a long, narrow
    // transition-zone corridor - real to the registry's own "1.3 linear
    // miles across four sites" - marked with small student-group flags
    // rather than one crew canopy
    waterAt(160, 14, 0, -6, g, .08);
    for (let i = -3; i <= 3; i++) vegClump(i * 11, 8 + Math.abs(i), g, 6, 5);
    for (let i = -2; i <= 2; i++) flagAt(i * 15, 20, g, 0x41C4D4);
  }
}

function buildRestoTrackBeacons(g) {
  restoBeacons = [];
  D.restoration.tracks.forEach((tr, i) => {
    const ang = i / D.restoration.tracks.length * Math.PI * 2 + Math.PI / 2;
    const x = Math.cos(ang) * 14, z = Math.sin(ang) * 14 + 6;
    box(.4, 2.2, .4, mat.post, x, 1.1, z, g);
    const sign = box(1.5, .9, .08, mat.paint, x, 2.1, z, g);
    sign.userData.restoTrack = tr.id;
    restoBeacons.push(sign);
    const l = label(tr.title, 'field-skill track', 1.1, { kind: 'station' });
    l.position.set(x, 3.3, z); g.add(l);
  });
}

function openRestoTrack(trackId) {
  const esc = (s) => String(s).replace(/[&<>]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const tr = D.restoration.tracks.find((x) => x.id === trackId);
  if (!tr || !curRestoSite) return;
  const tabs = D.restoration.tracks.map((x) =>
    `<button class="barbtn" data-resto-track="${esc(x.id)}"
      style="font-size:11px;padding:2px 8px;margin:2px 4px 2px 0;${x.id === trackId
        ? 'border-color:var(--mark);color:var(--mark)' : ''}">${esc(x.title)}</button>`).join('');
  const skillBtns = tr.skills.map((sk) => {
    const hall = sk.split('.')[0];
    const h = D.halls.find((x) => x.slug === hall);
    return `<button class="barbtn" data-hall-goto="${esc(hall)}" style="font-size:11px;padding:2px 8px;margin:2px 4px 2px 0">→ ${esc(h ? h.name : hall)}</button>`;
  }).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>${esc(tr.title)}</h2>
    <span class="chip">at ${esc(curRestoSite.name)}</span>
    <p style="color:var(--muted);font-size:12px">${esc(tr.what)}</p>
    <p style="font-size:12px">${esc(curRestoSite.habitat)} — ${esc(curRestoSite.scale)}</p>
    <h3>Train this at the real hall that teaches it</h3>
    <p>${skillBtns}</p>
    <h3>Other tracks at this site</h3>
    <p>${tabs}</p>
    <p style="color:var(--muted);font-size:12px">${esc(D.restoration.honesty.no_new_skills)}</p>`;
  document.body.classList.add('open');
}
window.__tc3dRestoTrack = openRestoTrack;

function teardownRestoWalk() {
  if (!curRestoSite) return;
  if (restoGroup) { scene.remove(restoGroup); disposeOf(restoGroup); restoGroup = null; }
  restoBeacons = []; nearTrack = null; curRestoSite = null;
  clearFauna();
}
function exitRestoWalk() {
  const ck = curRestoSite?.campus ?? campusKey;
  teardownRestoWalk();
  showCampus(ck);
}
function startRestorationWalk(siteId) {
  const site = D.restoration.sites.find((s) => s.id === siteId && s.e !== undefined);
  if (!site) return;
  walkLeave();
  if (sim) teardownSim();
  if (curRestoSite) teardownRestoWalk();
  view = 'restoration'; curRestoSite = site; campusKey = site.campus;
  renderHallLessons();
  if (hallGroup) hallGroup.visible = false;
  if (campusGroup) campusGroup.visible = false;
  if (regionGroup) regionGroup.visible = false;
  if (avatarGroup) avatarGroup.visible = false;
  ground.visible = false;
  applyAtmos(site.campus);
  restoGroup = new THREE.Group();
  buildRestoGround(restoGroup, site);
  buildRestoTrackBeacons(restoGroup);
  scene.add(restoGroup);
  spawnFauna(site.campus, RESTO_R);
  scene.fog.near = 30 * fogMul; scene.fog.far = 130 * fogMul;
  controls.maxDistance = 90; controls.minDistance = 8;
  camera.position.set(0, 13, 40); controls.target.set(0, 1, -10);
  document.getElementById('mm').style.display = 'none';
  document.getElementById('hname').textContent = site.name;
  document.getElementById('hfocus').textContent = site.org + ' · ' + site.habitat;
  document.getElementById('hint').textContent =
    'Schematic ground, composed from this site’s own real habitat '
    + 'description — not a survey or aerial scan of the actual site.';
  document.getElementById('walkBtn').style.display = '';
  document.getElementById('avaBtn').style.display = 'none';
  const cb = document.getElementById('campusBtn');
  cb.style.display = ''; cb.textContent = '↑ ' + D.campuses[site.campus].name;
  document.getElementById('simBtn').style.display = 'none';
  document.getElementById('glbBtn').style.display = 'none';
  document.getElementById('glbInBtn').style.display = 'none';
  document.getElementById('satBtn').style.display = 'none';
}
/* A fixed-step drive of the walker, for the same reason opRunHeadless
   exists for the seats: a desktop walk is entered through pointer lock,
   which no headless browser grants, so the kinematics are exercised
   directly here. It leaves the rig, the keys and the spooled levels exactly
   as it found them, so a probe cannot move the page it is measuring. */
/* The companion to the walk probe: strolls out from the plaza on N
   headings and reports how many fixed steps ended up INSIDE a building.
   It reads the footprints the collision itself uses, so the two cannot
   disagree about where a hall is - only about whether the push-out worked.
   Leaves the rig where it found it, like the walk probe. */
/* The hall's contract, proven rather than hoped for. Giving the partitions
   substance without giving them doorways would seal every room, so the two
   facts are tested together on a grid over the hall's own footprint:

     - no cell a body fits in is inside a wall (the push-out's job), and
     - EVERY room still holds a cell reachable on foot from the doorway,

   the second being the failure mode that matters. The flood is over the
   same rectangles the collision reads, so the test and the walls cannot
   disagree about where a wall is. */
window.__tc3dHallTest = (cell = .3) => {
  if (view !== 'hall' || !hallSolids.length) return { skipped: 'not in a hall' };
  const DEP = hallRec.depth * U, W = 12 * U;
  const rects = hallSolids[0].rects;
  const blocked = (x, z) => {
    for (const b of rects)
      if (Math.abs(x - b.u) < b.hw + BODY_R && Math.abs(z - b.v) < b.hd + BODY_R)
        return true;
    return false;
  };
  const nx = Math.floor(W / cell), nz = Math.floor((DEP + 2) / cell);
  const at = (i, j) => [-W / 2 + (i + .5) * cell, -DEP / 2 - 1 + (j + .5) * cell];
  const open = new Uint8Array(nx * nz), seen = new Uint8Array(nx * nz);
  let free = 0;
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const [x, z] = at(i, j);
    if (!blocked(x, z)) { open[j * nx + i] = 1; free++; }
  }
  // flood from the open front, which is how a walker gets in
  const q = [];
  for (let i = 0; i < nx; i++) if (open[i]) { seen[i] = 1; q.push(i); }
  for (let h = 0; h < q.length; h++) {
    const k = q[h], i = k % nx, j = (k - i) / nx;
    for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const i2 = i + di, j2 = j + dj;
      if (i2 < 0 || j2 < 0 || i2 >= nx || j2 >= nz) continue;
      const k2 = j2 * nx + i2;
      if (open[k2] && !seen[k2]) { seen[k2] = 1; q.push(k2); }
    }
  }
  const unreachable = [];
  for (const r of roomRects) {
    let ok = false;
    for (let j = 0; j < nz && !ok; j++) for (let i = 0; i < nx && !ok; i++) {
      if (!seen[j * nx + i]) continue;
      const [x, z] = at(i, j);
      if (x >= r.x0 && x <= r.x1 && z >= r.z0 && z <= r.z1) ok = true;
    }
    if (!ok) unreachable.push(r.label);
  }
  // and the walker itself: out of the doorway on many headings, counting
  // the steps that ended up inside a wall. The grid above proves the rooms
  // can be reached; this proves the walls cannot be crossed.
  const p0 = xrRig.position.clone(), r0 = xrRig.rotation.y;
  const wasKeys = { ...keys }, wasF = wkF, wasS = wkS;
  const wasSilent = wkSilent; wkSilent = true;
  const dt = 1 / 60, n = Math.round(24 / dt);
  let steps = 0, breaches = 0, contacts = 0;
  for (let hh = 0; hh < 36; hh++) {
    xrRig.position.set(0, EYE_H, -DEP / 2 + 1.2);
    camera.rotation.set(0, 0, 0);
    xrRig.rotation.y = (hh / 36) * Math.PI * 2;
    xrRig.updateMatrixWorld(true);
    wkF = wkS = 0;
    for (const k of Object.keys(keys)) delete keys[k];
    keys.KeyW = true;
    for (let i = 0; i < n; i++) {
      walkStep(dt); steps++;
      const x = xrRig.position.x, z = xrRig.position.z;
      for (const b of rects) {
        if (Math.abs(x - b.u) < b.hw && Math.abs(z - b.v) < b.hd) { breaches++; break; }
      }
      if (blocked(x, z)) contacts++;
    }
  }
  for (const k of Object.keys(keys)) delete keys[k];
  Object.assign(keys, wasKeys);
  xrRig.position.copy(p0); xrRig.rotation.y = r0;
  wkF = wasF; wkS = wasS; wkSilent = wasSilent;
  return { slug, rooms: roomRects.length, walls: rects.length,
           cells: nx * nz, free, reached: q.length, unreachable,
           steps, breaches, contacts };
};
window.__tc3dSolidTest = (headings = 72, seconds = 200, dt = 1 / 60) => {
  const p0 = xrRig.position.clone(), r0 = xrRig.rotation.y;
  const wasSilent = wkSilent; wkSilent = true;
  const wasKeys = { ...keys }, wasF = wkF, wasS = wkS;
  // inside the building itself, and inside the body-width boundary the
  // push-out holds: the first must never happen, the second is the contact
  // that proves this walk actually met a wall
  const probe = (x, z, pad) => {
    for (const d of solids) {
      const dx = x - d.cx, dz = z - d.cz;
      if (dx * dx + dz * dz > (d.reach + pad) * (d.reach + pad)) continue;
      const u = dx * d.cos - dz * d.sin, v = dx * d.sin + dz * d.cos;
      for (const b of d.rects) {
        // discs and rectangles both live in this list, and a probe that
        // only understood rectangles would report nothing at all about the
        // round things - which is how a test comes to prove nothing
        if (b.r !== undefined) {
          if (Math.hypot(u - b.u, v - b.v) < b.r + pad) return true;
        } else if (Math.abs(u - b.u) < b.hw + pad
                   && Math.abs(v - b.v) < b.hd + pad) return true;
      }
    }
    return false;
  };
  let steps = 0, breaches = 0, contacts = 0, met = 0, worst = 0;
  const n = Math.max(1, Math.round(seconds / dt));
  for (let h = 0; h < headings; h++) {
    const a = (h / headings) * Math.PI * 2;
    xrRig.position.set(0, EYE_H, 0);
    camera.rotation.set(0, 0, 0);
    xrRig.rotation.y = a;
    // the heading only exists once the matrix carries it: walkStep asks the
    // camera for its WORLD direction, and nothing has rendered since
    xrRig.updateMatrixWorld(true);
    wkF = wkS = 0;
    for (const k of Object.keys(keys)) delete keys[k];
    keys.KeyW = true;
    let touchedHere = false;
    for (let i = 0; i < n; i++) {
      walkStep(dt); steps++;
      const x = xrRig.position.x, z = xrRig.position.z;
      if (probe(x, z, 0)) breaches++;
      if (probe(x, z, BODY_R + 1e-3)) { contacts++; touchedHere = true; }
    }
    if (touchedHere) met++;
    worst = Math.max(worst, Math.hypot(xrRig.position.x, xrRig.position.z));
  }
  for (const k of Object.keys(keys)) delete keys[k];
  Object.assign(keys, wasKeys);
  xrRig.position.copy(p0); xrRig.rotation.y = r0; wkF = wasF; wkS = wasS;
  wkSilent = wasSilent;
  return { headings, seconds: n * dt, steps, breaches, contacts,
           headingsThatMetAWall: met, solids: solids.length,
           rects: solids.reduce((a, d) => a + d.rects.length, 0),
           farthest: +worst.toFixed(1) };
};
/* What the walker is standing on, and what each training stand is made of.
   Reads the live rects - not a second list - and with a point given it
   samples there and puts the walker back where it was. */
// what the weather has done to the ground underfoot, for the harness
window.__tc3dGroundTone = () => ({
  rough: +ground.material.roughness.toFixed(3),
  hex: '#' + ground.material.color.getHexString() });
/* The hall's rooms with their own lux figures and where to stand in
   each, so the harness can put the eye in the brightest and the dimmest
   and read what the frame actually shows. */
/* Stand the eye somewhere and look at something, for the harness. The
   camera and the controls are module-scoped, so a probe that reaches for
   them as globals silently measures the view it was already looking at -
   which is exactly the mistake this hook exists to stop. */
window.__tc3dLook = (x, y, z, tx, ty, tz) => {
  controls.enabled = false;
  camera.position.set(x, y, z);
  camera.lookAt(tx, ty, tz);
  camera.updateMatrixWorld(true);
  return { at: [+x.toFixed(1), +y.toFixed(1), +z.toFixed(1)] };
};
// What the sun can actually cast into. A directional light's shadow map is
// an orthographic box, and anything outside it is simply unshadowed - not
// softly, but at a hard line where the box ends. This reports the box in
// world space, the extent of everything that casts into it, and whether the
// walker is standing inside it, so the question "do the shadows reach the
// far side of the campus" has a number rather than an impression.
window.__tc3dShadowBox = () => {
  key.updateMatrixWorld(true);
  key.target.updateMatrixWorld(true);
  const sc = key.shadow.camera;
  sc.updateProjectionMatrix();
  sc.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().multiplyMatrices(
    sc.matrixWorld, new THREE.Matrix4().copy(sc.projectionMatrix).invert());
  const box = new THREE.Box3();
  for (let i = 0; i < 8; i++)
    box.expandByPoint(new THREE.Vector3(
      (i & 1) ? 1 : -1, (i & 2) ? 1 : -1, (i & 4) ? 1 : -1)
      .applyMatrix4(inv));
  const casters = new THREE.Box3();
  scene.traverse((o) => {
    if (o.isMesh && o.castShadow && o.visible) casters.expandByObject(o);
  });
  const eye = new THREE.Vector3();
  (walkActive ? xrRig : camera).getWorldPosition(eye);
  const r3 = (v) => [+v.x.toFixed(1), +v.y.toFixed(1), +v.z.toFixed(1)];
  // How much of what casts a shadow stands inside the box, measured on the
  // ground plan rather than in the air: the box is a tilted volume, so its
  // world AABB is much larger than its half-extent and quoting that as
  // "reach" would flatter it. This is the honest overlap.
  const ov = (a0, a1, b0, b1) =>
    Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  const cover = casters.isEmpty() ? null : +(
    ov(box.min.x, box.max.x, casters.min.x, casters.max.x) *
    ov(box.min.z, box.max.z, casters.min.z, casters.max.z) /
    ((casters.max.x - casters.min.x) * (casters.max.z - casters.min.z))
  ).toFixed(3);
  return {
    on: renderer.shadowMap.enabled,
    map: key.shadow.mapSize.x,
    // the ortho half-extent the sun actually renders with, and what one
    // shadow texel is worth in centimetres at that size
    r: sunR, texelCm: +((sunR * 2 / key.shadow.mapSize.x) * 100).toFixed(1),
    // where the box is aimed - the ground under the view, not the eye
    focus: r3(_sunFocus),
    box: { min: r3(box.min), max: r3(box.max) },
    casters: casters.isEmpty() ? null
      : { min: r3(casters.min), max: r3(casters.max) },
    cover,
    at: r3(eye),
    // the two questions worth asking: does the ground being looked at take
    // shadow, and (walking) does the viewer's own body still cast one
    focusCovered: box.containsPoint(_sunFocus.clone()),
    eyeCovered: box.containsPoint(eye),
  };
};
window.__tc3dRooms = () => roomRects.map((r) => {
  const c = condOf(slug, r.strand);
  return { strand: r.strand, lux: c?.lux ?? null,
           at: [(r.x0 + r.x1) / 2, (r.z0 + r.z1) / 2] };
}).filter((r) => r.lux !== null).sort((a, b2) => a.lux - b2.lux);
window.__tc3dUnderfoot = (x, z) => {
  if (x === undefined)
    return { here: stepFamily(),
             pads: yardPads.map((p) => ({ x: +p.x.toFixed(1),
                                          z: +p.z.toFixed(1), fam: p.fam })) };
  const ax = xrRig.position.x, az = xrRig.position.z;
  xrRig.position.x = x; xrRig.position.z = z;
  const here = stepFamily();
  xrRig.position.x = ax; xrRig.position.z = az;
  return { here };
};
window.__tc3dWalkProbe = (keyList, seconds, dt = 1 / 60) => {
  const wasKeys = { ...keys };
  const wasSilent = wkSilent; wkSilent = true;
  const p0 = xrRig.position.clone();
  const wasF = wkF, wasS = wkS, wasPhase = wkPhase, wasFoot = wkFoot;
  wkF = wkS = 0;
  for (const k of Object.keys(keys)) delete keys[k];
  for (const k of keyList) keys[k] = true;
  const n = Math.max(1, Math.round(seconds / dt));
  for (let i = 0; i < n; i++) walkStep(dt);
  const dx = xrRig.position.x - p0.x, dz = xrRig.position.z - p0.z;
  const dist = Math.hypot(dx, dz);
  for (const k of Object.keys(keys)) delete keys[k];
  Object.assign(keys, wasKeys);
  xrRig.position.copy(p0);
  wkF = wasF; wkS = wasS; wkPhase = wasPhase; wkFoot = wasFoot;
  wkSilent = wasSilent;
  return { dist: +dist.toFixed(3), seconds: n * dt,
           mps: +(dist / (n * dt)).toFixed(3), family: stepFamily() };
};
window.__tc3dRestoWalk = startRestorationWalk;
window.__tc3dRestoExit = exitRestoWalk;

/* The learner record is device-local only - localStorage, every access
   wrapped so a blocked store never breaks the page - and the honesty line
   in the corner says exactly that. Not a transcript, not certification. */
const PROG_KEY = 'tc-progress';
function loadProg() {
  try { return JSON.parse(localStorage.getItem(PROG_KEY)) ?? {}; }
  catch (e) { return {}; }
}
function saveProg() {
  prog.stations = [...doneStations];
  try { localStorage.setItem(PROG_KEY, JSON.stringify(prog)); }
  catch (e) { /* private mode / blocked store: session-only progress */ }
}
const prog = loadProg();
const doneStations = new Set(Array.isArray(prog.stations) ? prog.stations : []);
prog.sims = typeof prog.sims === 'object' && prog.sims ? prog.sims : {};
prog.tools = typeof prog.tools === 'object' && prog.tools ? prog.tools : {};
prog.walk = typeof prog.walk === 'object' && prog.walk ? prog.walk : {};
let curStation = null;
function scoreChip() {
  const h = D.halls.find(x => x.slug === slug);
  if (view !== 'hall' || !h) return '';
  // the hall's whole training loop reads out here: stations, seats, crib
  const parts = [];
  if (h.stations.length) {
    const d = h.stations.filter((id) => doneStations.has(id)).length;
    parts.push(`\u2713 ${d}/${h.stations.length}`);
  }
  const bound = D.sims.bindings[slug] ?? [];
  if (bound.length)
    parts.push(`\u25b6 ${bound.filter((b) => prog.sims[b.sim]?.passed).length}/${bound.length}`);
  if (prog.tools[h.district]?.passed) parts.push('\U0001f9f0 \u2713');
  return parts.length ? '  ' + parts.join(' \u00b7 ') : '';
}
function openStation(id) {
  curStation = id;
  const s = D.stations[id]; const i = D.i18n[loc];
  document.getElementById('pbody').innerHTML = `
    <h2>${s.name}</h2>
    <span class="chip">${s.room}</span><span class="chip">${i.strands[s.strand]} · ${i.tiers[s.tier]}</span>
    <p>${s.lesson}</p><p style="color:var(--muted)">${s.doctrine}</p>
    <h3>${t('station.checklist')}</h3><ul>${s.checklist.map(c=>`<li>${c}</li>`).join('')}</ul>
    <h3>${t('station.quiz')}</h3><div class="q">${s.quiz.question}
      ${s.quiz.options.map(o=>`<button class="opt" data-ok="${o.correct?1:0}">${o.label}</button>`).join('')}</div>`;
  document.body.classList.add('open');
}

__PIPELINE_JS__

function condOf(hallSlug, strand) {
  return D.condOver[hallSlug]?.[strand] ?? D.baseCond[strand];
}
function condLine(c) {
  return `${c.lux} lx \u00b7 ${c.ach} ACH \u00b7 ${c.noise_db} dB \u00b7 `
    + `${c.temp_c[0]}\u2013${c.temp_c[1]} \u00b0C \u00b7 PPE: `
    + (c.ppe.length ? c.ppe.join(', ') : '\u2014');
}

function openRoom(roomLabel) {
  const h = D.halls.find(x => x.slug === slug);
  const r = h.rooms.find(x => x.label === roomLabel);
  const i = D.i18n[loc];
  const sm = D.strandmods[r.strand];
  const F = (n) => n.toLocaleString('en-US');
  const rows = sm.samples.map(x => {
    const id = 'u' + String(h.index).padStart(3, '0') + '.' + x.suffix;
    const st = pipeline(h.index, x.level);
    return `
    <tr><td style="font-family:'IBM Plex Mono',monospace;font-size:12px">${id}</td>
    <td>${i.tiers[x.tier]}</td><td>${x.form}</td>
    <td style="text-align:end">${x.d}</td><td>${i.states[st]}</td></tr>`; }).join('');
  document.getElementById('pbody').innerHTML = `
    <h2>${r.label}</h2>
    <span class="chip">${i.strands[r.strand]}</span>
    <span class="chip">${r.w*3}×${r.h*3} m</span>
    <p style="color:var(--muted)">${r.purpose}</p>
    ${r.fixtures?.length ? `<ul>${r.fixtures.map(f=>`<li>${f}</li>`).join('')}</ul>` : ''}
    ${r.strand === 'tools' ? `<p><button class="barbtn" data-crib="${h.district}">🧰 ${D.tools.cribs[h.district].name}</button></p>` : ''}
    ${(() => { const pf = D.finishes[h.slug][r.strand];
      const fin = D.finCat[pf.surface];
      return `<h3>${t('room.finish')}</h3>
        <p><b>${fin.name}</b>` +
        /* A floor is chosen by a hazard, by the craft the trade works, or
           by what the room is for. Only the first ever said so here, so
           194 craft-placed floors showed a name and no reason - the new
           tier was invisible in the one panel that exists to explain the
           choice. */
        (pf.placed_by === 'hazard'
          ? ` <span class="chip">${pf.hazard}</span>`
          : pf.placed_by === 'craft'
            ? ` <span class="chip">${pf.craft}</span>` : '') +
        `<br><span style="color:var(--muted)">${fin.why}.</span></p>` +
        (() => { const c = condOf(h.slug, r.strand);
          return `<p style="color:var(--muted);font-size:13px">${condLine(c)}` +
            (c.hazards?.length
              ? '<br>' + c.hazards.map(z=>`<span class="chip">${z}</span>`).join(' ')
              : '') + `</p>
            <p style="font-size:11px;color:var(--muted);opacity:.8">geometry: SCHEMATIC \u00b7 finish: DERIVED \u00b7 conditions: DERIVED</p>`; })(); })()}
    <h3>${t('map.layer.modules')}</h3>
    <p style="color:var(--muted);font-size:13px">
      ${t('figures.lessons').replace('{n}', F(sm.lessons))} ·
      ${t('figures.modules').replace('{n}', F(sm.modules))} ·
      θ ${sm.d_from}–${sm.d_to}</p>
    <table style="width:100%;border-collapse:collapse;font-size:13px">
      <tbody>${rows}</tbody></table>
    <style>#pbody td{border-top:1px solid var(--rule);padding:6px 8px;color:var(--muted)}</style>`;
  document.body.classList.add('open');
}

/* -------------------------------------------------- the crib + drill ---- */
// The crib drill keeps the registry's own contract: a pick is right or
// wrong against the crib record, the option order is index arithmetic,
// not chance, and the result lands in the same device-local record.
/* The walkaround panel: one clipboard, the whole card's state, and the
   mark. Non-gating by registry rule - nothing reads waDone but the HUD. */
function openWa(i) {
  // A walkaround point belongs to the seat you are sitting in, so there has
  // to BE one. Called with no seat active (the __tc3dDo harness hook can do
  // that, and so could a stale button left over from a torn-down sim) this
  // used to read .walkaround off undefined and throw a raw TypeError. A
  // refusal is explained, never silent, and never a stack trace.
  const def = D.sims.sims[curSimId];
  if (!def) return refusePanel('There is no simulator running, and a '
    + 'walkaround is a check on the machine you are about to operate.');
  const w = def.walkaround[i];
  if (!w) return refusePanel(`That seat has ${def.walkaround.length} `
    + `walkaround points; there is no point ${i}.`);
  document.getElementById('pbody').innerHTML = `
    <h2>📋 ${w.point}</h2>
    <span class="chip">${def.name}</span>
    <span class="chip">${waDone.size}/${waTotal}</span>
    <p>${w.check}.</p>
    ${waDone.has(i) ? `<p style="color:var(--good)">✓</p>`
      : `<p><button class="barbtn" data-wa="${i}">✓ ${w.point}</button></p>`}
    <ul style="color:var(--muted);font-size:12.5px">${def.walkaround.map((x, j) =>
      `<li>${waDone.has(j) ? '✓' : '·'} ${x.point}</li>`).join('')}</ul>
    <p style="color:var(--muted);font-size:12px">${D.sims.walkHonesty}</p>`;
  document.body.classList.add('open');
}

let curCrib = null, drill = null;
function openCrib(dk) {
  curCrib = dk; curStation = null; drill = null;
  const c = D.tools.cribs[dk];
  const rec = prog.tools[dk];
  document.getElementById('pbody').innerHTML = `
    <h2>${c.name}</h2>
    <span class="chip">${D.i18n[loc].districts[dk]}</span>
    <span class="chip">${c.tools.length}</span>
    ${rec?.passed ? `<span class="chip" style="border-color:var(--good);color:var(--good)">✓ ${D.tools.drill.name}</span>` : ''}
    <ul style="list-style:none;padding:0">${c.tools.map((tl) =>
      `<li style="margin:7px 0">${tl.glyph} <b>${tl.name}</b><br>
       <span style="color:var(--muted);font-size:12.5px">${tl.use}</span></li>`).join('')}</ul>
    <p><button class="barbtn" id="drillGo">▶ ${D.tools.drill.name}</button></p>
    <p style="color:var(--muted);font-size:12px">${D.tools.honesty} ${t('progress.local')}</p>`;
  document.body.classList.add('open');
}
function drillStart() {
  drill = { i: 0, right: 0, t0: performance.now() };
  drillQ();
}
function drillQ() {
  const tasks = D.tools.drills[curCrib];
  if (drill.i >= tasks.length) return drillEnd();
  const c = D.tools.cribs[curCrib], task = tasks[drill.i];
  const ti = c.tools.findIndex((x) => x.id === task.tool);
  // options by index arithmetic - the registry's own contract, no chance
  const picks = [0, 3, 6, 9].map((o) => c.tools[(ti + o) % c.tools.length]);
  const rot = drill.i % 4;
  const order = picks.map((_, j) => picks[(j + rot) % 4]);
  document.getElementById('pbody').innerHTML = `
    <h2>${c.name}</h2>
    <span class="chip">${D.tools.drill.name} ${drill.i + 1}/${tasks.length}</span>
    <div class="q"><p>${task.ask}.</p>
    ${order.map((x) => `<button class="opt" data-drill="1" data-ok="${x.id === task.tool ? 1 : 0}">${x.glyph} ${x.name}</button>`).join('')}</div>`;
}
function drillEnd() {
  const tasks = D.tools.drills[curCrib];
  const secs = (performance.now() - drill.t0) / 1000;
  const passed = drill.right === tasks.length;
  const rec = prog.tools[curCrib] ?? {};
  rec.runs = (rec.runs ?? 0) + 1;
  if (passed) { rec.passed = true; rec.best = Math.min(rec.best ?? Infinity, secs); }
  prog.tools[curCrib] = rec; saveProg(); renderChrome();
  /* STATION-EPISODE BEGIN */ if (passed) cribPassed(curCrib, drill.right); /* STATION-EPISODE END */
  if (view === 'hall') document.getElementById('hname').textContent =
    D.halls.find((x) => x.slug === slug).name + scoreChip();
  chime(passed); buzz(passed ? 160 : 80, .5);
  document.getElementById('pbody').innerHTML = `
    <h2>${D.tools.cribs[curCrib].name}</h2>
    <span class="chip" style="${passed ? 'border-color:var(--good);color:var(--good)' : 'border-color:var(--crit);color:var(--crit)'}">
      ${passed ? t('sim.pass') : t('sim.retry')}</span>
    <h3>${t('sim.results')}</h3>
    <table style="width:100%;border-collapse:collapse;font-size:13.5px"><tbody>
      <tr><td>picks</td><td style="text-align:end;font-family:'IBM Plex Mono',monospace">${drill.right}/${tasks.length}</td>
        <td style="text-align:end">${passed ? '✓' : '✗'}</td></tr>
      <tr><td>time</td><td style="text-align:end;font-family:'IBM Plex Mono',monospace">${secs.toFixed(1)} s</td><td></td></tr>
    </tbody></table>
    ${rec.passed && isFinite(rec.best) ? `<p style="color:var(--muted);font-size:12.5px">✓ ${rec.runs}× · best ${rec.best.toFixed(1)} s</p>` : ''}
    <p style="color:var(--muted);font-size:12px;margin-top:12px">${D.tools.honesty} ${t('progress.local')}</p>
    <p><button class="barbtn" id="drillRetry">↻ ${t('sim.retry')}</button>
       <button class="barbtn" id="drillExit">${t('ui.close')}</button></p>
    <style>#pbody td{border-top:1px solid var(--rule);padding:6px 8px;color:var(--muted)}</style>`;
  drill = null;
}

const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
renderer.domElement.addEventListener('pointerdown', (e) => {
  if (renderer.xr.isPresenting) return;     // the left-hand ray picks in-session
  if (walkActive) ptr.set(0, 0);
  else ptr.set(e.clientX/innerWidth*2-1, -(e.clientY/innerHeight)*2+1);
  ray.setFromCamera(ptr, camera);
  pickWith(ray);
});
// one dispatch for whatever a ray hits - the pointer's ray on a desktop,
// the left controller's ray in a headset - so in-session picking opens
// exactly what a click would
function pickWith(ray) {
  // a quest marker, treasure or egg gem answers before anything behind it
  if ((view === 'hall' || view === 'campus') && questPick(ray)) return;
  if (view === 'region') {
    const phit = ray.intersectObjects(plates, false)[0];
    if (phit?.object.userData.campus) showCampus(phit.object.userData.campus);
    else if (phit?.object.userData.candidate) openCandidate(phit.object.userData.candidate);
    return;
  }
  if (view === 'campus') {
    const phit = ray.intersectObjects(chapterHit, false)[0];
    if (phit?.object.userData.chapters) {
      if (walkActive) plc.unlock();
      return openChapters();
    }
    const chit = ray.intersectObjects(cityHits, false)[0];
    if (chit?.object.userData.poi) {
      if (walkActive) plc.unlock();
      return openCityPoi(chit.object.userData.poi);
    }
    const rhit = ray.intersectObjects(restorationHits, false)[0];
    if (rhit?.object.userData.restorationSite) {
      if (walkActive) plc.unlock();
      return openRestoration(null, rhit.object.userData.restorationSite);
    }
    const bhit = ray.intersectObjects(buildings, false)[0];
    if (bhit?.object.userData.slug) showHall(bhit.object.userData.slug);
    return;
  }
  if (view === 'sim' && waBeacons.length) {
    const wh = ray.intersectObjects(waBeacons, false)[0];
    if (wh?.object.userData.wapt !== undefined)
      return openWa(wh.object.userData.wapt);
  }
  /* STEP-EPISODE BEGIN: a door placard answers a click, but only from a walker standing in its room */
  if (view === 'hall' && placardBoards.length) {
    const pbh = ray.intersectObjects(placardBoards, false)[0];
    if (pbh && openPlacard(pbh.object.userData.placardStrand)) return;
  }
  /* STEP-EPISODE END */
  const ahit = ray.intersectObjects(advisorMeshes, true)[0];
  if (ahit) {
    let o = ahit.object;
    while (o && !o.userData.advisor) o = o.parent;
    if (o) {
      if (walkActive && plc.isLocked) plc.unlock();
      return openAdvisor(o.userData.advisor);
    }
  }
  const hit = ray.intersectObjects(beacons, false)[0];
  if (hit?.object.userData.station) {
    if (walkActive) plc.unlock();
    return openStation(hit.object.userData.station);
  }
  if (hit?.object.userData.crib) {
    if (walkActive) plc.unlock();
    return openCrib(hit.object.userData.crib);
  }
  if (walkActive) return;
  const fhit = ray.intersectObjects(floors, false)[0];
  if (fhit?.object.userData.room) openRoom(fhit.object.userData.room);
}
let hoverPending = false;
renderer.domElement.addEventListener('pointermove', (e) => {
  if (view === 'hall' || hoverPending) return;
  hoverPending = true;
  requestAnimationFrame(() => {
    hoverPending = false;
    ptr.set(e.clientX/innerWidth*2-1, -(e.clientY/innerHeight)*2+1);
    ray.setFromCamera(ptr, camera);
    if (view === 'campus') {
      const chit = ray.intersectObjects(cityHits, false)[0];
      if (chit?.object.userData.poi) {
        const p = D.geo.cityPois[campusKey].find((x) => x.name === chit.object.userData.poi);
        document.getElementById('hname').textContent = p.name;
        document.getElementById('hfocus').textContent =
          p.km + ' km · ' + p.prov + ' — ' + (p.blurb || '');
        renderer.domElement.style.cursor = 'pointer';
        return;
      }
      const rhit = ray.intersectObjects(restorationHits, false)[0];
      if (rhit?.object.userData.restorationSite) {
        const s = D.restoration.sites.find((x) => x.id === rhit.object.userData.restorationSite);
        document.getElementById('hname').textContent = s.name;
        document.getElementById('hfocus').textContent =
          'Bay Restoration · AUTHORED — ' + s.habitat + ', ' + s.org;
        renderer.domElement.style.cursor = 'pointer';
        return;
      }
      const bhit = ray.intersectObjects(buildings, false)[0];
      if (bhit?.object.userData.slug) {
        const h = D.halls.find(x => x.slug === bhit.object.userData.slug);
        document.getElementById('hname').textContent = h.name;
        document.getElementById('hfocus').textContent = h.focus;
        renderer.domElement.style.cursor = 'pointer';
      } else renderer.domElement.style.cursor = '';
    } else {
      const phit = ray.intersectObjects(plates, false)[0];
      if (phit?.object.userData.campus) {
        const c = D.campuses[phit.object.userData.campus];
        document.getElementById('hname').textContent = c.name;
        document.getElementById('hfocus').textContent =
          c.city + ', ' + c.region + ' — ' + c.tagline;
        renderer.domElement.style.cursor = 'pointer';
      } else if (phit?.object.userData.candidate) {
        const c = D.roadmap.candidates[phit.object.userData.candidate];
        document.getElementById('hname').textContent = c.name + ' (proposed)';
        document.getElementById('hfocus').textContent =
          c.city + ', ' + c.region + ' — ' + c.km_from_flagship + ' km away';
        renderer.domElement.style.cursor = 'pointer';
      } else renderer.domElement.style.cursor = '';
    }
  });
});
document.addEventListener('click', (e) => {
  if (e.target.closest('#pclose') || e.target.id === 'ov')
    document.body.classList.remove('open');
  const ss = e.target.closest('[data-sim-start]');
  if (ss) {
    document.body.classList.remove('open');
    startSim(ss.dataset.simStart); return;
  }
  const hg = e.target.closest('[data-hall-goto]');
  if (hg) {
    document.body.classList.remove('open');
    showHall(hg.dataset.hallGoto); return;
  }
  const sh = e.target.closest('[data-schools-hall]');
  if (sh) { openSchools(sh.dataset.schoolsHall); return; }
  const rh = e.target.closest('[data-restoration-hall]');
  if (rh) { openRestoration(rh.dataset.restorationHall); return; }
  const rw = e.target.closest('[data-resto-walk]');
  if (rw) {
    document.body.classList.remove('open');
    startRestorationWalk(rw.dataset.restoWalk); return;
  }
  const rt = e.target.closest('[data-resto-track]');
  if (rt) { openRestoTrack(rt.dataset.restoTrack); return; }
  const eg = e.target.closest('[data-elev-go]');
  if (eg) {
    const s = D.restoration.sites.find((x) => x.id === eg.dataset.elevGo);
    if (s) siteElevation(s.id, s.lat, s.lng);
    return;
  }
  const sg = e.target.closest('[data-sat-go]');
  if (sg) {
    const s = D.restoration.sites.find((x) => x.id === sg.dataset.satGo);
    if (s) siteAerial(s.id, s.lat, s.lng);
    return;
  }
  if (e.target.id === 'simRetry') {
    document.body.classList.remove('open');
    // the same seat in the same yard, back in the learner's own hands
    const id = curSimId, sc = curScenario?.id;
    teardownSim(); view = 'hall'; startSim(id, sc); return;
  }
  if (e.target.id === 'simExit') {
    document.body.classList.remove('open'); exitSim(); return;
  }
  if (e.target.id === 'cardBtn') return drawCard();
  /* portable saves: the record as JSON, exported and imported by the
     learner alone - it never leaves the device unless they carry it */
  if (e.target.id === 'expBtn') {
    saveProg();
    const j = JSON.stringify(prog);
    document.getElementById('saveBox').innerHTML =
      `<textarea id="saveTa" readonly style="width:100%;height:90px;background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:7px;font:11px 'IBM Plex Mono',monospace;padding:7px"></textarea>
       <p style="color:var(--muted);font-size:11.5px;margin:4px 0 0">${t('progress.local')}</p>`;
    const ta = document.getElementById('saveTa');
    ta.value = j; ta.select();
    try { navigator.clipboard?.writeText(j)?.catch(() => {}); } catch (err) { /* manual copy */ }
    return;
  }
  if (e.target.id === 'impBtn') {
    document.getElementById('saveBox').innerHTML =
      `<textarea id="saveTa" style="width:100%;height:90px;background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:7px;font:11px 'IBM Plex Mono',monospace;padding:7px"></textarea>
       <p><button class="barbtn" id="impGo">⇲ ✓</button>
       <span id="impMsg" style="color:var(--muted);font-size:12px"></span></p>`;
    return;
  }
  if (e.target.id === 'impGo') {
    try {
      const p = JSON.parse(document.getElementById('saveTa').value);
      if (typeof p !== 'object' || p === null || Array.isArray(p))
        throw new Error('not a record');
      localStorage.setItem(PROG_KEY, JSON.stringify(p));
      location.reload();
    } catch (err) {
      document.getElementById('impMsg').textContent = '✗ ' + (err?.message ?? err);
    }
    return;
  }
  if (e.target.id === 'trExpBtn') {
    const j = exportTraining();
    document.getElementById('trBox').innerHTML =
      `<textarea id="trTa" readonly style="width:100%;height:90px;background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:7px;font:11px 'IBM Plex Mono',monospace;padding:7px"></textarea>`;
    const ta = document.getElementById('trTa');
    ta.value = j; ta.select();
    try { navigator.clipboard?.writeText(j)?.catch(() => {}); } catch (err) { /* manual copy */ }
    return;
  }
  if (e.target.id === 'trClearBtn') {
    clearTraining();
    openRecords();
    return;
  }
  if (e.target.id === 'orbisExpBtn') {
    const txt = exportOrbisPrompts();
    document.getElementById('orbisBox').innerHTML =
      `<textarea id="orbisAllTa" readonly style="width:100%;height:140px;background:var(--sunk);color:var(--ink);border:1px solid var(--rule);border-radius:7px;font:11px 'IBM Plex Mono',monospace;padding:7px"></textarea>`;
    const ta = document.getElementById('orbisAllTa');
    ta.value = txt; ta.select();
    try { navigator.clipboard?.writeText(txt)?.catch(() => {}); } catch (err) { /* manual copy */ }
    return;
  }
  const wa = e.target.closest('[data-wa]');
  if (wa && sim) {
    const i = +wa.dataset.wa;
    waDone.add(i);
    recordEpisode({ kind: 'walkaround', campus: campusKey, hall: slug,
      sim: curSimId, point: D.sims.sims[curSimId].walkaround[i].id });
    waBeacons[i].material = mat.steel;
    blip(900, 1300, .1, 'triangle', .1);
    if (waDone.size === waTotal) {
      chime(true);
      prog.walk[curSimId] = (prog.walk[curSimId] ?? 0) + 1;
      saveProg();
    }
    openWa(i);
    return;
  }
  const cb = e.target.closest('[data-crib]');
  if (cb) return openCrib(cb.dataset.crib);
  if (e.target.id === 'drillGo' || e.target.id === 'drillRetry')
    return drillStart();
  if (e.target.id === 'drillExit') {
    document.body.classList.remove('open'); return;
  }
  const dp = e.target.closest('.opt[data-drill]');
  if (dp && drill) {
    dp.parentElement.querySelectorAll('.opt').forEach((o) => {
      o.classList.toggle('ok', o.dataset.ok === '1'); o.disabled = true; });
    if (dp.dataset.ok === '1') drill.right++;
    else dp.classList.add('bad');
    drill.i++;
    setTimeout(drillQ, 500);
    return;
  }
  const opt = e.target.closest('.opt');
  if (opt) { opt.parentElement.querySelectorAll('.opt').forEach(o =>
      o.classList.toggle('ok', o.dataset.ok === '1'));
    if (opt.dataset.ok !== '1') opt.classList.add('bad');
    else if (curStation) { doneStations.add(curStation); saveProg();
      /* STATION-EPISODE BEGIN */ stationPicked(curStation); /* STATION-EPISODE END */
      const el = document.getElementById('hname');
      const h = D.halls.find(x => x.slug === slug);
      if (view === 'hall') el.textContent = h.name + scoreChip(); } }
});
document.getElementById('hall').addEventListener('change', (e) => {
  showHall(e.target.value);
});
// the weather cycle: every state the world registry declares, in its own
// declared order, each one a set of multipliers on this campus's own
// atmosphere rather than a separate look
function setWeather(id) {
  if (!WX[id]) return;
  wx = id;
  const nxt = WX_CYCLE[(WX_CYCLE.indexOf(wx) + 1) % WX_CYCLE.length];
  const b = document.getElementById('dnBtn');
  b.textContent = WX[nxt].glyph;
  b.title = WX[wx].name + ' \u2014 ' + WX[wx].blurb
    + '. Next: ' + WX[nxt].name;
  b.setAttribute('aria-label', 'weather: ' + WX[wx].name
    + '; next ' + WX[nxt].name);
  reAtmos();
}
document.getElementById('dnBtn').addEventListener('click', () => {
  setWeather(WX_CYCLE[(WX_CYCLE.indexOf(wx) + 1) % WX_CYCLE.length]);
});
setWeather(WX[params.get('wx')] ? params.get('wx') : 'clear');

/* The hour, as a control. Fourteen phases in the registry's own order, each
   labelled with its name and the sun's actual elevation at it, because "6
   degrees up" is the fact that explains why golden hour looks like golden
   hour and a label alone is not.

   The hour is a VIEW setting: it changes no score, unlocks nothing, and
   nothing about which one a learner picked is recorded anywhere. */
{
  const sel = document.getElementById('hour');
  sel.innerHTML = PHASES.map((ph) => {
    const e = ph.elevation_deg;
    const at = e >= 0 ? `${e.toFixed(0)}\u00b0 up` : `${(-e).toFixed(0)}\u00b0 down`;
    return `<option value="${ph.id}"${ph.id === phaseId ? ' selected' : ''}>`
      + `${ph.name} \u00b7 ${at}</option>`;
  }).join('');
  sel.addEventListener('change', () => setPhase(sel.value));
  // ?hour=sunset opens there, and an id the registry does not know is
  // ignored rather than throwing: a bad query string is a visitor's typo,
  // not a broken build.
  const want = params.get('hour');
  if (want && PHASE_OF[want]) { phaseId = want; sel.value = want; }
}
// the records panel: every seat and drill from the device-local record
function openRecords() {
  // the guide answers about the panel you are reading, not the world
  // behind it; marked on the element so no block has to own the variable
  document.getElementById('panel').dataset.guidePlace = 'panel-records';

  const td = "style=\\"text-align:end\\"";
  const mono = "style=\\"text-align:end;font-family:'IBM Plex Mono',monospace\\"";
  const row = (name, r) => `<tr><td>${name}</td>
    <td ${td}>${r?.runs ?? 0}</td>
    <td ${td}>${r?.passed ? '✓' : '·'}</td>
    <td ${mono}>${isFinite(r?.best) ? r.best.toFixed(1) + ' s' : '\\u2013'}</td></tr>`;
  const head = `<tr><th></th><th ${td}>\\u00d7</th><th ${td}>✓</th><th ${td}>best</th></tr>`;
  document.getElementById('pbody').innerHTML = `
    <h2>⏱ ${t('sim.results')}</h2>
    <span class="chip">✓ ${doneStations.size}/${Object.keys(D.stations).length}</span>
    <span class="chip">▶ ${Object.values(prog.sims).filter((r) => r.passed).length}/${Object.keys(D.sims.sims).length}</span>
    <span class="chip">\U0001f9f0 ${Object.values(prog.tools).filter((r) => r.passed).length}/${Object.keys(D.tools.cribs).length}</span>
    <span class="chip">📋 ${Object.values(prog.walk).reduce((a, b) => a + b, 0)}</span>
    <h3>${t('sim.start')}</h3>
    <table style="width:100%;border-collapse:collapse;font-size:13px"><tbody>
      ${head}${Object.entries(D.sims.sims).map(([id, def]) => row(def.name, prog.sims[id])).join('')}
    </tbody></table>
    <h3>${D.tools.drill.name}</h3>
    <table style="width:100%;border-collapse:collapse;font-size:13px"><tbody>
      ${head}${Object.entries(D.tools.cribs).map(([dk, c]) => row(c.name, prog.tools[dk])).join('')}
    </tbody></table>
    <p><button class="barbtn" id="cardBtn">🪪 ${t('sim.results')}</button>
       <button class="barbtn" id="expBtn">⇪ JSON</button>
       <button class="barbtn" id="impBtn">⇲ JSON</button></p>
    <div id="saveBox"></div>
    <div id="cardBox"></div>
    <h3>🤖 Training-data episodes</h3>
    <span class="chip">${trainingLog.length} / ${D.training.storage.cap} kept</span>
    <p style="margin:6px 0">
      <label style="display:inline-flex;align-items:center;gap:6px;cursor:pointer">
        <input type="checkbox" id="trOn" ${trainingOn ? 'checked' : ''}>
        <span style="font-size:12.5px;color:var(--muted)">record episodes as I train</span>
      </label></p>
    <p style="margin:6px 0">
      <label style="display:inline-flex;align-items:center;gap:6px;cursor:pointer">
        <input type="checkbox" id="traceOn" ${traceOn ? 'checked' : ''}>
        <span style="font-size:12.5px;color:var(--muted)">also capture a per-second gauge trace during sim runs (off by default, heavier)</span>
      </label></p>
    <p><button class="barbtn" id="trExpBtn">⇪ export</button>
       <button class="barbtn" id="trClearBtn">🗑 clear</button></p>
    <div id="trBox"></div>
    <p style="margin:10px 0 6px">
      <button class="barbtn" id="trSweepBtn">🤖 generate scripted episodes</button>
      <select id="trSweepLvl" aria-label="operator level" style="max-width:none">
        ${Object.keys(D.sims.operatorLevels).map((l) => `<option value="${l}">${l}</option>`).join('')}
      </select></p>
    <p style="color:var(--muted);font-size:12px;margin:0 0 6px">every seat \\u00d7 every regional scenario, driven headlessly at a fixed step by the scripted reference operator at that level - kept as SCRIPTED episodes through the same recorder, under the same toggle and cap; a human episode is never touched</p>
    <div id="trSweepBox"></div>
    <p style="color:var(--muted);font-size:12px">${D.sims.operatorHonesty}</p>
    <p style="color:var(--muted);font-size:12px">${D.training.honesty.schematic}</p>
    <p style="color:var(--muted);font-size:12px">${D.training.honesty.not_scored}</p>
    <p style="color:var(--muted);font-size:12px">${D.training.honesty.orbis_pairing}
       <button class="barbtn" id="trOrbisBtn" style="font-size:11px;padding:2px 8px">\U0001f3ac open Orbis</button></p>
    <p style="color:var(--muted);font-size:12px;margin-top:12px">${t('progress.local')} ${D.sims.honesty}</p>
    <style>#pbody td,#pbody th{border-top:1px solid var(--rule);padding:5px 8px;color:var(--muted);font-weight:400}</style>`;
  document.body.classList.add('open');
  document.getElementById('trOn')?.addEventListener('change', (e) => trainingToggle(e.target.checked));
  document.getElementById('traceOn')?.addEventListener('change', (e) => traceToggle(e.target.checked));
  document.getElementById('trOrbisBtn')?.addEventListener('click', openOrbis);
  document.getElementById('trSweepBtn')?.addEventListener('click', async (e) => {
    const btn = e.target, box = document.getElementById('trSweepBox');
    const level = document.getElementById('trSweepLvl').value;
    btn.disabled = true; btn.textContent = '\\u2026 running';
    try {
      const out = await window.__tc3dSim.sweep({ levels: [level] });
      const n = out.rows.length, np = out.rows.filter((r) => r.passed).length;
      const cell = (r) => Object.entries(r.axes ?? {}).map(([a, v]) =>
        `${a} ${v}${r.ok?.[a] === undefined ? '' : r.ok[a] ? ' \\u2713' : ' \\u2717'}`).join(' \\u00b7 ');
      box.innerHTML = `<p style="font-size:12.5px">${np}/${n} passed at <b>${level}</b> \\u00b7 `
        + (out.recorded ? `${n} SCRIPTED episodes kept (${trainingLog.length} / ${D.training.storage.cap})`
          : 'recorder is off \\u2014 the runs happened, nothing was kept') + `</p>
        <table style="width:100%;border-collapse:collapse;font-size:12px"><tbody>
        ${out.rows.map((r) => `<tr><td>${D.sims.sims[r.sim].name}</td><td>${r.scenario}</td>
          <td>${r.timedOut ? 'timed out' : r.passed ? '\\u2713' : '\\u2717'}</td>
          <td style="color:var(--muted)">${cell(r)}</td></tr>`).join('')}
        </tbody></table>`;
      document.querySelector('#pbody .chip').textContent = `${trainingLog.length} / ${D.training.storage.cap} kept`;
    } finally { btn.disabled = false; btn.textContent = '\U0001f916 generate scripted episodes'; }
  });
}
/* The progress card: the record drawn as one image the learner can save
   (long-press / right-click - the page never uploads it anywhere). */
function drawCard() {
  const c = document.createElement('canvas');
  c.width = 640; c.height = 460; c.id = 'pcard';
  c.style.cssText = 'width:100%;border:1px solid var(--rule);border-radius:10px;margin-top:8px';
  const g2 = c.getContext('2d');
  g2.fillStyle = '#12181B'; g2.fillRect(0, 0, 640, 460);
  g2.fillStyle = '#E8A33D'; g2.fillRect(0, 0, 640, 5);
  g2.fillStyle = '#E8EDEC'; g2.font = '700 30px "Barlow Condensed", sans-serif';
  g2.fillText('SmartCiti.X : Trade Craft Academy', 28, 48);
  g2.fillStyle = '#93A3A6'; g2.font = '15px "IBM Plex Sans", sans-serif';
  g2.fillText('Training record · ' + new Date().toISOString().slice(0, 10), 28, 74);
  const chips = [
    ['✓', doneStations.size + '/' + Object.keys(D.stations).length + ' stations'],
    ['▶', Object.values(prog.sims).filter((r) => r.passed).length + '/'
      + Object.keys(D.sims.sims).length + ' seats'],
    ['\U0001f9f0', Object.values(prog.tools).filter((r) => r.passed).length + '/'
      + Object.keys(D.tools.cribs).length + ' cribs'],
    ['📋', Object.values(prog.walk).reduce((a, b) => a + b, 0) + ' walkarounds'],
  ];
  chips.forEach(([ic, txt], i) => {
    const x = 28 + i * 150;
    g2.strokeStyle = '#28353A'; g2.lineWidth = 1.5;
    g2.beginPath(); g2.roundRect(x, 92, 140, 34, 17); g2.stroke();
    g2.fillStyle = '#E8EDEC'; g2.font = '14px "IBM Plex Sans", sans-serif';
    g2.fillText(ic + ' ' + txt, x + 12, 114);
  });
  g2.font = '15px "IBM Plex Mono", monospace';
  Object.entries(D.sims.sims).forEach(([id, def], i) => {
    const y = 168 + i * 32, r = prog.sims[id];
    g2.fillStyle = '#93A3A6'; g2.fillText(def.name, 28, y);
    g2.fillStyle = r?.passed ? '#5CB584' : '#41505a';
    g2.fillText(r?.passed ? '✓' : '·', 420, y);
    g2.fillStyle = '#E8EDEC';
    g2.fillText(isFinite(r?.best) ? r.best.toFixed(1) + ' s' : '\\u2013', 470, y);
  });
  g2.fillStyle = '#68787c'; g2.font = '12px "IBM Plex Sans", sans-serif';
  g2.fillText('Device-local record · cosmetic only · not equipment certification', 28, 436);
  const bx = document.getElementById('cardBox');
  bx.innerHTML = '<p style="color:var(--muted);font-size:11.5px;margin:8px 0 0">'
    + t('progress.local') + '</p>';
  bx.prepend(c);
}
document.getElementById('recBtn').addEventListener('click', () => {
  if (walkActive) plc.unlock();
  openRecords();
});
document.getElementById('orbisBtn').addEventListener('click', () => {
  if (walkActive) plc.unlock();
  openOrbis();
});
document.getElementById('schoolsBtn').addEventListener('click', () => {
  if (walkActive) plc.unlock();
  openSchools();
});
document.getElementById('restorationBtn').addEventListener('click', () => {
  if (walkActive) plc.unlock();
  openRestoration();
});
document.getElementById('regionBtn').addEventListener('click', showRegion);
document.getElementById('campusBtn').addEventListener('click',
  () => showCampus(campusKey));
document.getElementById('walkBtn').addEventListener('click', enterWalk);
document.getElementById('simBtn').addEventListener('click', () => {
  const b = D.sims.bindings[slug];
  if (!b?.length) return;
  if (b.length === 1) return startSim(b[0].sim);
  // more than one machine trains here: the learner picks the seat
  document.getElementById('pbody').innerHTML = `<h2>${t('sim.choose')}</h2>`
    + b.map((x) => {
      const d = D.sims.sims[x.sim];
      const done = prog.sims[x.sim]?.passed ? ' ✓' : '';
      return `<p><button class="barbtn" data-sim-start="${x.sim}">▶ ${d.name}${done}</button><br>
        <span style="color:var(--muted);font-size:12.5px">${d.task}</span></p>`;
    }).join('');
  document.body.classList.add('open');
});
document.getElementById('lang').addEventListener('change', (e) => {
  loc = e.target.value; renderChrome();
  if (view === 'avatar') showAvatar();
  else if (view === 'region') showRegion();
  else if (view === 'campus') showCampus(campusKey);
  else showHall(slug);
});
function syncURL() {
  history.replaceState(null, '', view === 'region' ? `?lang=${loc}`
    : view === 'campus' ? `?campus=${campusKey}&lang=${loc}`
    : `?hall=${slug}&lang=${loc}` /* CUSTOM-SPACE-WALK BEGIN */ + (spaceActive && spaceActive.hall === slug ? `&space=${spaceActive.id}` : '') /* CUSTOM-SPACE-WALK END */);
}
addEventListener('resize', () => {
  camera.aspect = innerWidth/innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

bootMark('surfaces');
cfgInit();
renderChrome();
bootMark('chrome');
if (D.halls.some(h => h.slug === params.get('hall'))) showHall(params.get('hall'));
else if (D.campuses[params.get('campus')]) showCampus(params.get('campus'));
else showRegion();
bootMark('view');
{ const ask = skyBoot.ask; BOOT.skyAsks = skyBoot.n; skyBoot = null;
  if (!ask) throw new Error('boot: no view asked for a sky'); setSky(ask[0], ask[1]); }
bootMark('skyDrawn');
/* CUSTOM-SPACE-WALK BEGIN */ if (spaceDeep) spaceFocus(); /* CUSTOM-SPACE-WALK END */
/* ...and then, if the link named a seat, take it. This runs AFTER the view
   above so the seat opens onto a world that is already standing: startSim()
   hides whichever group that call built and reads campusKey for the
   scenario, both of which only exist once one of the three has run.

   Opening a seat REQUIRES being in a hall that teaches it. startSim()
   records the run against `slug`, so a seat entered from the region board
   would be recorded against whatever hall the URL happened to leave behind
   - which is why enterSeatFromYard() sets `slug` before it starts a seat
   and why the test hook does the same. This drives that transition itself,
   through the one door the rest of the app uses: showHall() to the first
   hall the registry says teaches this seat, and then startSim(), the same
   opener the hall's own seat chooser calls. No second way in. */
if (simDeep) queueMicrotask(() => {
  /* Deferred one microtask, and not for tidiness: this block sits about
     six hundred lines above where `xrWalk` is declared, and startSim()
     reads it on its first line. Called inline it threw
     `Cannot access 'xrWalk' before initialization` in a real browser - the
     scene stood up, the hall opened, and the seat silently did not. The
     module body is synchronous, so a microtask is the first moment every
     module-level binding below here is initialized: the world is standing
     AND the seat's own dependencies exist. */
  const simDef = D.sims.sims[simDeep];
  if (!simDef.halls.includes(slug)) showHall(simDef.halls[0]);
  startSim(simDeep, scenarioDeep);
});
// test hooks: state for assertions, and the two panel openers the toolroom
// harness drives (module scope hides them from the page's own globals)
// The scene graph itself. renderer.info counts what was DRAWN, which is
// what a budget cares about; this is for the other question - how many
// separate things are standing in front of you - and only a walk of the
// graph can answer that, because a merged mesh of forty pieces is one
// mesh and reads as one place, not forty.
window.__tc3dScene = () => scene;

window.__tc3dDo = (fn, arg) => {
  if (fn === 'room') openRoom(arg ?? D.halls.find((x) => x.slug === slug)
    .rooms.find((r) => r.strand === 'tools').label);
  else if (fn === 'crib') openCrib(arg);
  else if (fn === 'wa') openWa(arg);
  else if (fn === 'quality') { qAuto = false; setQuality(arg); }
  else if (fn === 'emote') playEmote(arg);
  else if (fn === 'advisor') openAdvisor(...String(arg).split(':'));
  else if (fn === 'wx') setWeather(arg);
  // move between views. The eval harness needs this to score each view's
  // real cost, and a harness that clicks its way there scores whatever the
  // click happened to hit instead. "region", "campus:<key>", "hall:<slug>".
  else if (fn === 'view') {
    const [what, which] = String(arg).split(':');
    if (what === 'region') showRegion();
    else if (what === 'campus') showCampus(which ?? campusKey);
    else if (what === 'hall') showHall(which ?? slug);
    /* The three views a harness could not reach without a click or a
       drag, and so had never been scored: eval_scene.mjs measured three
       orbit views out of the six the page can show, and every budget in
       the bundle was an argument about those three. Each opens through
       the page's own entry - the locker button's handler, the seat opener
       the hall's chooser calls, the walk the campus marker starts - and
       each defaults the way `hall` and `campus` do above: to the FIRST of
       its roster, which is what the page itself opens when nothing is
       named, not to a slug typed into the harness. */
    else if (what === 'avatar') showAvatar();
    else if (what === 'sim') window.__tc3dSim.start(which ?? Object.keys(D.sims.sims)[0]);
    else if (what === 'restoration') startRestorationWalk(which
      ?? D.restoration.sites.find((s) => s.e !== undefined).id);
    // `slug`, NOT D.halls[0].slug. This read D.halls[0] - ironworkers -
    // which threw away the hall the learner had actually selected: the
    // bar still said Welding Trades while the building drawn underneath
    // it was the ironworkers'. The campus branch one line up already
    // does the right thing with `campusKey`, and this is the same rule.
    // It also meant every hall screenshot and every eval_scene hall
    // measurement taken through this hook scored ironworkers rather than
    // the hall under test, because both drive the view through here.
    else throw new Error('no such view: ' + arg);
  }
  // place the camera: "eyeX,eyeY,eyeZ|atX,atY,atZ" - used by the harnesses
  // and, later, by anything that wants to drive the view
  else if (fn === 'cam') {
    const [eye, at] = String(arg).split('|').map((v) => v.split(',').map(Number));
    camera.position.set(...eye);
    if (at) { controls.target.set(...at); camera.lookAt(...at); }
    controls.autoRotate = false; controls.update();
  }
  // test hooks: stand the walker beside an advisor, or well away from one
  else if (fn === 'walkTo' || fn === 'walkAway') {
    const m = advisorMeshes.find((x) => x.userData.advisor === arg);
    if (m && walkAvatar) {
      const v = m.getWorldPosition(new THREE.Vector3());
      const off = fn === 'walkTo' ? 1.4 : 40;
      walkAvatar.position.set(v.x + off, walkAvatar.position.y, v.z + off);
    }
  }
  /* DRESSING BEGIN (wave 16 B1): the surface textures' device tier, set from a harness */
  else if (fn === 'tex') { texSet(arg); texDrain(); }
  /* DRESSING END */
};
// the scripted reference operator's driver surface: what a test harness or
// a robotics pipeline sharing this page context can drive. In-page and
// deterministic - no network, no model - see OPERATORS in the sim layer
// harness only: light N of the room lights and douse the rest, so the cost
// of the room-light count can be measured rather than guessed at
window.__tc3dSetLit = (n) => {
  roomLights.forEach((l, i) => { l.visible = i < n; });
};
window.__tc3dSim = {
  keys,
  levels: () => Object.keys(D.sims.operatorLevels),
  operators: () => Object.keys(OPERATORS),
  action() { sim?.action?.(); },
  gauges() { return sim?.gauges ? sim.gauges() : null; },
  // start a seat in a named yard; with a level, the operator drives it at
  // real time in the frame loop (what the HUD's watch button does)
  start(simId, scenarioId, opts = {}) {
    const def = D.sims.sims[simId];
    if (!def) throw new Error('no such seat: ' + simId);
    if (!def.halls.includes(slug)) showHall(def.halls[0]);
    startSim(simId, scenarioId);
    if (opts.level) opAttach(opts.level, opts.seed ?? 1, false);
    return { sim: simId, scenario: curScenario?.id ?? null, level: opts.level ?? null };
  },
  stop() { if (sim) exitSim(); },
  // one headless run to completion at a fixed step; returns its outcome,
  // and hands the launching view back exactly as the sweep does
  run(simId, scenarioId, o = {}) {
    const before = opViewMark();
    try {
      return opRunHeadless(simId, scenarioId, o.level ?? 'optimal', o.seed ?? 1,
        o.dt ?? 1 / 60, o.maxSec ?? 400, o.every ?? 0);
    } finally { opViewRestore(before); }
  },
  sweep: opSweep,
  /* FIXED-STEP BEGIN */ frame: (dt) => fsSeatFrame(dt),
  // read-only views for a harness: the slow notice's state, the seat's own gauges, the drawn pose (with or without the blend)
  slow: () => slowState(), gauges: () => (sim && sim.gauges ? sim.gauges() : null), pose: (on) => siPose(on),
  interp: (v) => { if (v !== undefined) siOn = !!v; return siOn; }, /* FIXED-STEP END */   // one frame of the live seat, as the render loop steps it
  state: () => opRun ? { sim: opRun.sim, scenario: opRun.scenario, level: opRun.level,
    seed: opRun.seed, step: opRun.step, phase: opRun.id, sweep: opRun.sweep,
    result: opRun.result } : null,
};
bootMark('ready');
window.__tc3d = () => ({ view, buildings: buildings.length, plates: plates.length,
  // Every hall's slug, so a harness can measure ALL of them instead of
  // whichever one happens to be first. eval_scene scored only D.halls[0]
  // and reported comfortable headroom while 11 halls were over the ceiling.
  hallSlugs: D.halls.map((h) => h.slug),
  beacons: beacons.length, floors: floors.length, slug, campusKey, loc, walkActive,
  sim: curSimId && sim ? curSimId : null, roadFaults, roadCount,
  anchors: anchorPins, simCam: simView, audio: !!ac, city: cityPois,
  restoSites: restorationHits.length / 2,
  scenario: curScenario?.id ?? null,
  chHosted: D.chapters.hosted[campusKey] ?? null,
  // `shadowMap.enabled` is always true now, so it is no longer the fact
  // worth reporting. What varies is whether the quality ladder is currently
  // paying for shadows, and how many texels the device was given.
  isTouch, shadows: key.castShadow, shadowPx: SHADOW_PX,
  // orbit is the fallback control scheme, so whether it is enabled is the
  // fact that says the view is still steerable. enterWalk() disables it
  // before it asks for the pointer lock; a refused lock used to leave it
  // disabled with nothing able to turn it back on, and a frame-difference
  // check cannot see that, because this scene animates every frame anyway.
  orbit: controls.enabled, walkRefusedAt,
  // the campus training yard: how many seats stand on it, and which one the
  // walker is close enough to enter
  yardSeats: seatHits.length / 2, nearSeat,
  // the length of the list the quality ladder walks. It is a leak check:
  // every torn-down hall and sim yard must take its lights OUT of it, not
  // merely out of the scene, or a long session ends up walking hundreds of
  // dead lights every time the ladder steps
  litList: roomLights.length,
  // the walkable restoration site's own ground, read off the scene graph
  restoGround: restoGroup ? (() => { let v = null;
    restoGroup.traverse((o) => { if (o.userData?.restoGround) v = o.userData.restoGround; });
    return v; })() : null,
  // what the running seat's yard is actually floored and lit with, read off
  // the scene graph rather than off the registry it was built from
  yardSurface: sim ? (() => { let v = null;
    sim.group.traverse((o) => { if (o.userData?.yardSurface) v = o.userData.yardSurface; });
    return v; })() : null,
  yardLights: sim ? (() => { let n2 = 0;
    sim.group.traverse((o) => { if (o.isLight) n2++; }); return n2; })() : null,
  avatar: avatarCfg ? { ...avatarCfg } : null, emote: lastEmote,
  apeSpan: (avatarMesh ?? walkAvatar)?.userData?.apeSpanRatio ?? null,
  atmos: atmosKey, fogNear: Math.round(scene.fog.near),
  fogFar: Math.round(scene.fog.far), camFar: camera.far,
  // BUILT and VISIBLE are two facts: the banks are built once per campus
  // for the thickest weather, and this weather shows the first few
  banks: fogBanks.length, banksLit: fogBanks.filter((b) => b.m.visible).length,
  mmN: mmInfo.n,
  mmVis: document.getElementById('mm').style.display !== 'none',
  simRider: !!simRider, ambN: ambNodes.length,
  cribs: cribCount, curCrib, drillN: drill ? drill.i : null,
  // the environment summary: what the hall actually BUILT, counted off the
  // scene graph rather than off the intent. A harness that only checked the
  // source would have passed on an emissive box that lit nothing, so the
  // numbers here are read from the objects themselves.
  env: hallGroup ? (() => {
    let mapped = 0, normals = 0, wainscot = 0, placards = 0;
    const lux = roomLights.map((l) => +l.intensity.toFixed(3));
    hallGroup.traverse((o) => {
      if (o.isSprite && o.userData.lbl?.kind === 'placard') placards++;
      if (o.userData?.wainscot) wainscot++;
      const m = o.material;
      if (!m || m.isSpriteMaterial) return;
      if (m.map) mapped++;
      if (m.normalMap) normals++;
    });
    return { roomLights: roomLights.length, lit: roomLights.filter((l) => l.visible).length,
             luxI: { min: Math.min(...lux), max: Math.max(...lux) },
             mapped, normals, wainscot, placards,
             surfTex: surfCache.size };
  })() : null,
  gau: sim?.gauges ? sim.gauges() : null,
  rollup: view === 'campus' ? campusRollup(campusKey) : null,
  mmDone: mmInfo.done ?? 0, night, wx, rain: rain.visible,
  wa: waTotal ? { done: waDone.size, total: waTotal } : null,
  xr: { vr: document.getElementById('vrBtn').style.display !== 'none',
        ar: document.getElementById('arBtn').style.display !== 'none',
        mode: xrMode, presenting: renderer.xr.isPresenting, walk: xrWalk,
        note: xrProbeNote },
  meta: { exp: lastExport,
    imp: importedGlb ? { nodes: importedGlb.nodes, name: importedGlb.name } : null },
  quality: qLevel, px: renderer.getPixelRatio(),
  advisors: { here: advisorMeshes.map((m) => m.userData.advisor),
              near: nearAdvisor, open: curAdvisor, topic: curTopic },
  training: { on: trainingOn, count: trainingLog.length,
    trace: { on: traceOn, ticks: simTicks.length },
              kinds: trainingLog.map((e) => e.kind),
              actors: trainingLog.map((e) => e.actor ?? null),
              last: trainingLog[trainingLog.length - 1] ?? null },
  operator: window.__tc3dSim.state(),
  orbis: { model: D.orbis.model, prompt: orbisPrompt(slug) },
  labels: { live: labelSet.filter((x) => x.parent).length,
            kinds: [...new Set(labelSet.filter((x) => x.parent)
              .map((x) => x.userData.lbl.kind))].sort(),
            shown: labelSet.filter((x) => x.parent && x.visible).length,
            focus: labelFocus ? { kind: labelFocus.userData.lbl.kind,
              at: labelFocus.getWorldPosition(new THREE.Vector3())
                .toArray().map((v) => Math.round(v)) } : null,
            lit: labelSet.filter((x) => x.parent)
              .map((x) => Math.round(x.userData.lbl.focus * 100)),
            // what the eye actually gets: each visible sign's height as a
            // fraction of the viewport, and its opacity - the two numbers
            // the design makes a promise about
            frac: (() => {
              const tan = Math.tan(camera.fov * Math.PI / 360);
              const v = new THREE.Vector3();
              return labelSet.filter((x) => x.parent && x.visible).map((x) => {
                const d = x.getWorldPosition(v).distanceTo(eyePos());
                return Math.round(x.scale.y / (2 * d * tan) * 1000) / 1000;
              }).filter((r) => isFinite(r) && r > 0);
            })(),
            op: labelSet.filter((x) => x.parent && x.visible)
              .map((x) => Math.round(x.material.opacity * 100)),
            band: LFOCUS.screen },
  world: { wx, cycle: WX_CYCLE, rain: rainRate,
           fauna: faunaBodies.map((b) => b.userData.kind),
           // rounded so a harness can watch them move without floating noise
           faunaAt: faunaBodies.map((b) => b.position.toArray()
             .map((v) => Math.round(v * 10) / 10).join(',')),
           faunaOut: !!(faunaGroup && faunaGroup.visible),
           ground: Object.keys(GROUND_RECIPES),
           maps: groundMapCache.size, genMs: Math.round(genMs) },
  rig: (() => {                       // the VRM skeleton, as it really is
    const av = avatarMesh ?? walkAvatar ?? simRider;
    if (!av?.userData?.bones) return null;
    av.updateMatrixWorld(true);
    const v = new THREE.Vector3(), out = {};
    for (const [n, b] of Object.entries(av.userData.bones))
      out[n] = Math.round(b.getWorldPosition(v).y * 100) / 100;
    return out;
  })(),
  rigTree: (() => {                   // and how those bones hang together
    const av = avatarMesh ?? walkAvatar ?? simRider;
    if (!av?.userData?.bones) return null;
    const out = {};
    av.traverse((o) => { if (o.name) out[o.name] = o.parent?.name ?? null; });
    return out;
  })(),
  pose: (() => {                      // the joints a gait actually drives
    const av = avatarMesh ?? walkAvatar ?? simRider;
    const b = av?.userData?.bones;
    if (!b) return null;
    const r = (x) => Math.round(x * 1000) / 1000;
    return { leg: r(b.leftUpperLeg.rotation.x), knee: r(b.leftLowerLeg.rotation.x),
      legR: r(b.rightUpperLeg.rotation.x), arm: r(b.rightUpperArm.rotation.x),
      elbow: r(b.rightLowerArm.rotation.x), hipY: r(b.hips.position.y),
      neckY: r(b.neck.rotation.y), headY: r(b.head.rotation.y),
      headX: r(b.head.rotation.x), dist: r(av.userData.dist ?? 0) };
  })(),
  sat: { state: satState, plane: !!satPlane,
         tiles: SAT_TILES ?? D.imagery.tiles, z: SAT_Z,
         span: satPlane ? [Math.round(satPlane.geometry.parameters.width),
                           Math.round(satPlane.geometry.parameters.height)] : null,
         at: satPlane ? satPlane.position.toArray()
                          .map((v) => Math.round(v * 10) / 10) : null },
  perf: { calls: renderer.info.render.calls,
    tris: renderer.info.render.triangles,
    geoms: renderer.info.memory.geometries,
    tex: renderer.info.memory.textures,
    cached: geoCache.size, lblTex: lblTexCache.size,
    labelSet: labelSet.length,
    campusBeacons: beaconInst ? beaconInst.count : 0,
    // Shader programs and live lights: the two costs a draw-call count
    // cannot see. A forward renderer compiles a program per material per
    // light-count, so adding lights to a scene makes every material in it
    // more expensive AND can force a recompile storm on the frame the
    // count changes - which is exactly what a hall full of room lights
    // does if nothing is watching.
    programs: renderer.info.programs?.length ?? 0,
    // Lights, counted two ways, because they are not the same number and
    // the difference is the whole point. `lightsInScene` is a census of the
    // graph, including the hall you left behind with its group hidden.
    // `lightsLit` is what the renderer will actually collect: three.js's
    // projectObject returns early on an invisible object, so a light under
    // a hidden group costs nothing. Reporting only the census would have
    // made a hidden hall look like a running cost it is not.
    lightsInScene: (() => { let n2 = 0; scene.traverse((o) => { if (o.isLight) n2++; }); return n2; })(),
    // what they are and where, when the two numbers disagree
    lightList: (() => {
      const out = [];
      const walk = (o, path) => { if (!o.visible) return;
        if (o.isLight) out.push(o.type + '@' + path);
        for (const c of o.children) walk(c, path + '/' + (o.name || o.type)); };
      walk(scene, ''); return out;
    })(),
    lightsLit: (() => {
      let n2 = 0;
      const walk = (o) => { if (!o.visible) return; if (o.isLight) n2++;
        for (const c of o.children) walk(c); };
      walk(scene); return n2;
    })(),
    surfTex: surfCache.size, groundTex: groundCache.size },
  wheel: document.querySelectorAll('#wheel path').length,
  progress: { stations: doneStations.size, sims: Object.keys(prog.sims).length,
    tools: Object.keys(prog.tools).length },
  dash: document.querySelectorAll('#dash .g').length,
  cam: eyePos().toArray().map((v) => Math.round(v * 10) / 10),
  rigAt: xrRig.position.toArray().map((v) => Math.round(v * 100) / 100),
  rigYaw: Math.round(xrRig.rotation.y * 1000) / 1000,
  probe: (() => { const r = new THREE.Raycaster();
    r.setFromCamera(new THREE.Vector2(-.4, .4), camera);
    const h = r.intersectObjects(scene.children, true)[0];
    return h ? [h.object.material?.color?.getHexString?.(),
      Math.round(h.distance * 10) / 10, h.object.geometry?.type] : null; })() });
__GUIDE_JS__
__XR_JS__

__QUEST3D_JS__
/* FIXED-STEP BEGIN (wave 23)
   The seat's physics and the scripted operator are tuned at a fixed 1/60 s: the
   reference runs and the headless sweep (opRunHeadless, dt = 1/60) step exactly
   that. The frame loop used to hand them the raw frame time, so a device at 5 to
   18 frames a second ran the same seat on a step up to twelve times longer, and
   a stall of a second or two ran it in one lump: the seat's verdict then
   depended on the device. Now the frame time goes into an accumulator and the
   seat takes whole steps of FS_STEP out of it. The input read once per frame
   (keys, a controller's thumbstick, the trigger) holds for every step of that
   frame. The fraction of a step left over is carried to the next frame. A frame
   never runs more than FS_MAX steps (half a second of seat time): a longer
   stall - a tab put to sleep, a shader compile - drops the whole steps that do
   not fit, so a slow device does not fall further behind with every frame. */
const FS_STEP = 1 / 60;
const FS_MAX = 30;
let fsAcc = 0, fsSeat = null, fsDropped = false;
function fsAdvance(dt, stepFn) {
  fsAcc += dt > 0 && isFinite(dt) ? dt : 0;
  let n = 0, gone = false;
  while (fsAcc >= FS_STEP - 1e-9 && n < FS_MAX) {
    fsAcc -= FS_STEP; n++;
    // the second argument says whether this is the last step the frame will take
    if (stepFn(FS_STEP, fsAcc < FS_STEP - 1e-9 || n >= FS_MAX) === false) { gone = true; break; }
  }
  if (fsAcc < 0) fsAcc = 0;
  // whole steps that did not fit under the cap are dropped: the seat has fallen behind real time
  fsDropped = !gone && fsAcc >= FS_STEP - 1e-9;
  if (fsAcc >= FS_STEP - 1e-9) fsAcc %= FS_STEP;
  return n;
}
function fsSeatFrame(dt) {
  if (!sim) return 0;
  if (sim !== fsSeat) { fsSeat = sim; fsAcc = 0; siReset(); slowReset(); }       // a new seat starts with an empty accumulator
  const n = fsAdvance(dt, (h, last) => {
    if (!sim) return false;
    if (last) siBefore();                                // read-only: the state the last step starts from
    if (opRun) opStep(h);
    sim.update(h);
    traceStep(h);
    if (last && sim) siAfter();                          // read-only: the state it leaves
    return true;
  });
  slowTick(dt, fsDropped);
  if (sim && sim.gauges) {
    const gv = sim.gauges();
    setDash(D.sims.sims[curSimId], gv);
    setXRDash(D.sims.sims[curSimId], gv);
  }
  return n;
}
/* FIXED-STEP END */

/* SLOW-NOTICE BEGIN (wave 24)
   The accumulator above drops whole steps when one frame brings more than FS_MAX of them. That is the one
   moment the seat falls behind real time, and the learner is told so in words, calmly: a short sentence in the
   seat HUD (a polite status region, so a screen reader reads it once) and on the wrist panel in a headset.
   Nothing here is read by the physics, the operator or a rubric: the notice changes what is shown and nothing
   else. A lone stall - a tab put to sleep, a shader compile - must not raise it, so it takes two capped frames
   within SLOW_WINDOW_S. It stays SLOW_HOLD_S after the last capped frame and is gone when the device has caught
   up. The close button is a real button (Tab reaches it, Enter or Space presses it) and holds the notice
   back until it has cleared on its own. */
const SLOW_HITS = 2, SLOW_WINDOW_S = 5, SLOW_HOLD_S = 3;
let slowLeft = 0, slowWin = 0, slowHits = 0, slowShown = false, slowDismissed = false;
function slowSet(on) {
  slowShown = on;
  const box = document.getElementById('slowBox'), txt = document.getElementById('slowTxt');
  if (!box || !txt) return;
  if (!on) { slowDismissed = false; box.hidden = true; txt.textContent = ''; return; }
  const x = document.getElementById('slowX');
  x.setAttribute('aria-label', t('ui.close'));
  txt.textContent = t('sim.slowNotice');
  box.hidden = slowDismissed;
}
function slowTick(dt, dropped) {
  const d = dt > 0 && isFinite(dt) ? dt : 0;
  if (slowWin > 0) { slowWin -= d; if (slowWin <= 0) { slowWin = 0; slowHits = 0; } }
  if (dropped) {
    if (slowWin <= 0) { slowWin = SLOW_WINDOW_S; slowHits = 0; }
    if (++slowHits >= SLOW_HITS) slowLeft = SLOW_HOLD_S;
  } else if (slowLeft > 0) slowLeft = Math.max(0, slowLeft - d);
  if ((slowLeft > 0) !== slowShown) slowSet(slowLeft > 0);
}
function slowReset() { slowLeft = 0; slowWin = 0; slowHits = 0; if (slowShown) slowSet(false); }
function slowIdle() { if (slowShown || slowLeft || slowHits) slowReset(); }
function slowState() {
  const txt = document.getElementById('slowTxt'), box = document.getElementById('slowBox');
  return { shown: slowShown, dismissed: slowDismissed, visible: !!box && !box.hidden, hits: slowHits,
    left: +slowLeft.toFixed(3), text: txt ? txt.textContent : null };
}
document.getElementById('slowX')?.addEventListener('click', () => {
  slowDismissed = true;
  const box = document.getElementById('slowBox'); if (box) box.hidden = true;
});
/* SLOW-NOTICE END */

/* SEAT-INTERP BEGIN (wave 24)
   The seat steps at 60 Hz whatever the display runs at, so on a 72, 90 or 120 Hz headset some frames
   carry a physics step and some do not, and anything that moves would judder. The draw therefore shows the
   BLEND of the state before the frame's last step and the state after it, by alpha = the accumulator's
   remainder over the step. The physics never sees the blend:
   - the blend is written only into each moving object's local MATRIX, for the draw call alone, with the
     object's matrixAutoUpdate switched off and restored in the same loop turn; position, quaternion, rotation
     and scale - everything the seat reads back - are never written here, and the world matrices are
     recomputed from them as soon as the draw is done;
   - the line buffers of a rope or cable are blended the same way and put back from the saved copy;
   - the two snapshots are READ-ONLY copies taken around the frame's last step.
   Blended: the local transform of every object in the seat's group, the line vertices, and the pose that
   carries the eye (the camera on a desktop, the XR rig in a headset). Not blended: visibility, colour,
   materials, geometry rewritten by a seat, anything spawned during the step - those show the latest state. A
   jump of more than a metre or a radian in one step is a placement, not a motion, and is shown at once. The
   cost is one step (at most 16.7 ms) of display lag. If the snapshot code ever throws, it switches itself
   off and the seat runs as it did before. */
let siOn = true, siReady = false, siApplied = false, siDead = null;
const SI_JUMP_M = 1.0, SI_JUMP_RAD = 1.0;
const siList = [], siMoved = [], siSaved = [], siLines = [];
let siPrev = new Float64Array(0), siCur = new Float64Array(0);
const _siP = new THREE.Vector3(), _siS = new THREE.Vector3(), _siQa = new THREE.Quaternion(), _siQb = new THREE.Quaternion();
function siReset() { siReady = false; siMoved.length = 0; siList.length = 0; siLines.length = 0; }
function siSnap(buf) {
  const n = siList.length;
  if (buf.length < n * 10) buf = new Float64Array(n * 10 + 512);
  for (let i = 0, j = 0; i < n; i++, j += 10) {
    const o = siList[i], p = o.position, q = o.quaternion, s = o.scale;
    buf[j] = p.x; buf[j + 1] = p.y; buf[j + 2] = p.z;
    buf[j + 3] = q.x; buf[j + 4] = q.y; buf[j + 5] = q.z; buf[j + 6] = q.w;
    buf[j + 7] = s.x; buf[j + 8] = s.y; buf[j + 9] = s.z;
  }
  return buf;
}
function siBefore() {
  if (siDead) return;
  try {
    siReady = false; siList.length = 0; siLines.length = 0;
    sim.group.traverse((o) => {
      siList.push(o);
      const a = o.isLine && o.geometry && o.geometry.attributes && o.geometry.attributes.position;
      if (a && a.array.length <= 1024) siLines.push({ attr: a, prev: Float32Array.from(a.array), cur: null, moved: false });
    });
    siList.push(renderer.xr.isPresenting ? xrRig : camera);
    siPrev = siSnap(siPrev);
  } catch (e) { siDead = String(e && e.message || e); siReady = false; }
}
function siAfter() {
  if (siDead) return;
  try {
    siCur = siSnap(siCur); siMoved.length = 0;
    for (let i = 0, j = 0; i < siList.length; i++, j += 10) {
      let d = false;
      for (let k = 0; k < 10; k++) if (siPrev[j + k] !== siCur[j + k]) { d = true; break; }
      if (!d) continue;
      const dx = siCur[j] - siPrev[j], dy = siCur[j + 1] - siPrev[j + 1], dz = siCur[j + 2] - siPrev[j + 2];
      if (dx * dx + dy * dy + dz * dz > SI_JUMP_M * SI_JUMP_M) continue;
      const dot = Math.abs(siPrev[j + 3] * siCur[j + 3] + siPrev[j + 4] * siCur[j + 4] + siPrev[j + 5] * siCur[j + 5] + siPrev[j + 6] * siCur[j + 6]);
      if (2 * Math.acos(Math.min(1, dot)) > SI_JUMP_RAD) continue;
      siMoved.push(i);
    }
    for (const L of siLines) {
      const ar = L.attr.array;
      L.moved = ar.length === L.prev.length; L.cur = Float32Array.from(ar);
      if (L.moved) { let d = false; for (let k = 0; k < ar.length; k++) if (ar[k] !== L.prev[k]) { d = true; break; } L.moved = d; }
    }
    siReady = true;
  } catch (e) { siDead = String(e && e.message || e); siReady = false; }
}
function siApply(on = siOn) {
  if (!on || !siReady || siApplied || siDead || !sim || sim !== fsSeat) return false;
  try {
    const a = Math.min(1, Math.max(0, fsAcc / FS_STEP));
    siApplied = true; siSaved.length = 0;
    for (let m = 0; m < siMoved.length; m++) {
      const i = siMoved[m], j = i * 10, o = siList[i];
      _siP.set(siPrev[j] + (siCur[j] - siPrev[j]) * a, siPrev[j + 1] + (siCur[j + 1] - siPrev[j + 1]) * a, siPrev[j + 2] + (siCur[j + 2] - siPrev[j + 2]) * a);
      _siS.set(siPrev[j + 7] + (siCur[j + 7] - siPrev[j + 7]) * a, siPrev[j + 8] + (siCur[j + 8] - siPrev[j + 8]) * a, siPrev[j + 9] + (siCur[j + 9] - siPrev[j + 9]) * a);
      _siQa.set(siPrev[j + 3], siPrev[j + 4], siPrev[j + 5], siPrev[j + 6]);
      _siQb.set(siCur[j + 3], siCur[j + 4], siCur[j + 5], siCur[j + 6]);
      _siQa.slerp(_siQb, a);
      siSaved.push(o.matrixAutoUpdate);
      o.matrixAutoUpdate = false;
      o.matrix.compose(_siP, _siQa, _siS);
      o.matrixWorldNeedsUpdate = true;
    }
    for (const L of siLines) if (L.moved && L.attr.array.length === L.prev.length) {
      const ar = L.attr.array;
      for (let k = 0; k < ar.length; k++) ar[k] = L.prev[k] + (L.cur[k] - L.prev[k]) * a;
      L.attr.needsUpdate = true;
    }
    return true;
  } catch (e) { siDead = String(e && e.message || e); siRestore(); return false; }
}
function siRestore() {
  if (!siApplied) return;
  siApplied = false;
  for (let m = 0; m < siSaved.length; m++) siList[siMoved[m]].matrixAutoUpdate = siSaved[m];
  for (const L of siLines) if (L.moved && L.cur && L.attr.array.length === L.cur.length) { L.attr.array.set(L.cur); L.attr.needsUpdate = true; }
  if (sim) sim.group.updateMatrixWorld(true);
  (renderer.xr.isPresenting ? xrRig : camera).updateMatrixWorld(true);
}
// the drawn pose, with or without the blend, for a harness: world positions of what moved in the last step and of the eye
function siPose(on = siOn) {
  if (!sim || sim !== fsSeat) return null;
  const used = siApply(on);
  sim.group.updateMatrixWorld(true);
  const eyeObj = renderer.xr.isPresenting ? xrRig : camera;
  eyeObj.updateMatrixWorld(true);
  const pts = siMoved.map((i) => { const e = siList[i].matrixWorld.elements; return [siList[i].id, e[12], e[13], e[14]]; });
  const e = eyeObj.matrixWorld.elements;
  const out = { alpha: fsAcc / FS_STEP, applied: used, moved: siMoved.length, dead: siDead, eye: [e[12], e[13], e[14]], pts };
  if (used) siRestore();
  return out;
}
/* SEAT-INTERP END */
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = clock.getDelta();
  { const tqOff = !(view === 'hall' && tqSt && hallGroup && hallGroup.visible), tqD = document.getElementById('tqDock');
    if (tqD.hidden !== tqOff) tqD.hidden = tqOff; }     // the station's panel only inside its hall
  // the controller adapter runs first: thumbsticks, trigger, grip and
  // buttons land in the same `keys` a keyboard fills (and the same
  // sim.action() a Space press calls), so nothing below can tell them apart
  if (renderer.xr.isPresenting) xrInput(dt);
  if (!reduced) {
    for (const b of beacons) if (b.userData.spin) b.rotation.y += dt * 1.4;
    if (view === 'campus') spinBeacons(dt);
  }
  // a seat the headless sweep is stepping at its own fixed dt is never
  // also stepped here; a seat the scripted operator drives at real time
  // gets its inputs from opStep() before the physics step, exactly where
  // a keypress would already be waiting in `keys`
  /* FIXED-STEP BEGIN (wave 23): the seat and the operator step on a fixed 1/60 s, never on the frame time */
  if (sim && !opHeadless) fsSeatFrame(dt); else slowIdle();
  /* FIXED-STEP END */
  /* STEP-EPISODE BEGIN */ stepEpisodeTick(dt); /* STEP-EPISODE END */
  stepEmote(dt);
  if (view === 'avatar' && !emo) idleBreath(avatarMesh, clock.elapsedTime, dt);
  if (!reduced) for (const b of fogBanks) {
    b.ang += dt * b.sp;
    b.m.position.x = Math.cos(b.ang) * b.rad;
    b.m.position.z = Math.sin(b.ang) * b.rad;
  }
  rainStep(dt); qStep(dt); xrQStep(dt);
  if (view === 'campus') mmDraw();
  if (renderer.xr.isPresenting) xrFrame(dt);
  if (walkActive) (isTouch && !xrWalk ? touchWalkStep : walkStep)(dt);
  // in a sim's operator view the sim owns the camera - the orbit controls
  // must not re-clamp it to their own distance limits. A presenting XR
  // session owns the camera even harder: the headset's own pose IS the
  // camera transform, and orbit controls updating on top of that is the
  // classic WebXR bug where the view fights itself every frame
  else if ((!sim || controls.enabled) && !renderer.xr.isPresenting)
    controls.update();
  advisorProximity(dt);
  /* INTERIOR-KIT BEGIN (wave 17) */ ikStep(); /* INTERIOR-KIT END */
  /* EXTERIOR-KIT BEGIN (wave 17) */ ekStep(); /* EXTERIOR-KIT END */
  faunaStep(clock.elapsedTime, dt);
  labelStep(dt);
  questStep(dt);
  roomLitStep();
  if (hkRoof) hkRoof.visible = view !== 'hall' || eyePos().y < hkRoof.userData.cut;
  // The sun's shadow box rides with the view, so it is placed after
  // everything that can move the camera this frame and before the frame is
  // drawn. Placed at the top of the loop it would read last frame's camera
  // and the box would lag the view by one frame at every turn.
  trackSun();
  /* SEAT-INTERP BEGIN (wave 24): the draw sees the blend of the last two physics states; nothing else does */
  siApply();
  try { xrRender(); } finally { siRestore(); }
  /* SEAT-INTERP END */
  if (!('frame1' in BOOT)) { bootMark('frame1'); BOOT.programs = renderer.info.programs.length; }
  // and the next few frames, each with the programs compiled so far: a slow second frame is a compile, not a draw
  else if (BOOT.frames.length < 12) BOOT.frames.push([Math.round(performance.now()), renderer.info.programs.length, qLevel]);
});
</script>
</body>
</html>
'''

QUEST3D_JS = r"""/* ------------------------------------------ side quests, treasures, eggs ---

   Play laid over the campus: side-quest markers at the yard's simulator
   seats and in each hall's lesson room, gated by that hall's own lesson
   ids; a treasure in each hall that reads back the PPE placard the
   compliance ledger records as hung there; a treasure on every campus
   green quoting the curriculum eval, the measured venue or the ledger
   itself, verbatim; and six easter eggs. None of it is recorded as
   learning - campus3d.play says so in every panel it opens.

   ONE DRAW CALL, WHATEVER IS STANDING. Every marker, treasure, egg gem and
   meteor is an instance of a single InstancedMesh (QPOOL) with one
   geometry and one material, rewritten whenever the view changes. A
   treasure that added a mesh per instance would add a draw call per
   instance, and the hall budget in web/eval_scene.mjs is draw calls. The
   pool casts no shadow (a shadow pass is a second call) and carries no
   label (the legibility limits count signs, and a gem is found, not read).

   INTEGRATION HOOK (QUEST_CONTRACT v1): every gate and every find goes
   through questCheck()/questFind(), which call window.TCQuests when the
   quest engine is on the page (quest_js("campus"), included AFTER this
   module). Until then a gate is LOCKED - fail closed, nothing is guessed
   from storage this page does not own - and a find is listed for the
   visit only. */
const Q3 = D.quest3d;
const T3 = D.tasks3d;                 // TASK_CONTRACT v1, this page's share of tasks/registry
const QCAP = 128;                     // held to seats + green + task places + meteors at build
const QCOL = { locked: 0x8a8f98, open: 0x4cd964, treasure: 0xffc83d,
               found: 0x6b5a2a, egg: 0xb07cff, meteor: 0xfff3c4, task: 0x3fa9f5 };
const qGeo = new THREE.OctahedronGeometry(1, 0);
const qMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .35,
  metalness: .25, emissive: 0x2a2410 });
qGeo.userData.shared = true; qMat.userData.shared = true;
const QPOOL = new THREE.InstancedMesh(qGeo, qMat, QCAP);
QPOOL.name = 'quest-pool';
QPOOL.castShadow = false; QPOOL.receiveShadow = false;
QPOOL.frustumCulled = false;          // instances span the whole campus
QPOOL.count = 0; QPOOL.visible = false;
QPOOL.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
QPOOL.setColorAt(0, new THREE.Color(0xffffff));
scene.add(QPOOL);
let qItems = [], qKey = '', qLoc = '', qMeteorT = 0, qMeteorEnd = 0, qSub = false;
const qSeen = new Set();              // this visit's finds, when no engine is wired
const _qDummy = new THREE.Object3D(), _qCol = new THREE.Color();
const qApi = () => window.TCQuests || null;
function questCheck(id) {
  const api = qApi();
  return api ? api.check(id) : { ok: false, missing: null };
}
const qEsc = (s) => String(s).replace(/[&<>"]/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function questPanel(head, body) {
  if (walkActive && plc.isLocked) plc.unlock();
  document.getElementById('pbody').innerHTML = '<h2>' + qEsc(head) + '</h2>' + body
    + '<p class="src">' + qEsc(t('campus3d.play')) + '</p>'
    + (qApi() ? '' : '<p class="src">' + qEsc(t('campus3d.hooks')) + '</p>');
  document.getElementById('panel').scrollTop = 0;
  document.body.classList.add('open');
}
const qPending = new Set(Q3.pending);
function questFind(id, kind, body) {
  const api = qApi();
  // the engine gates, records and toasts - but only an id the registry
  // carries; a pending one is shown for this visit and recorded nowhere
  if (api && !qPending.has(id)) api.find(id);
  qSeen.add(id);
  questPanel(t(kind === 'egg' ? 'campus3d.egg' : 'campus3d.treasure'), body
    + (qPending.has(id) ? '<p class="src">' + qEsc(id)
       + ': pending entry in quests/registry/quests.json, so nothing is recorded</p>' : ''));
  qKey = '';                          // re-tint: a found treasure dims
}
function lessonList(ids) {
  return '<ul>' + ids.map((lid) => {
    const L = LESSONS[lid];
    if (!L) throw new Error('quest layer: lesson ' + lid + ' is not in D.lessons');
    return '<li><a href="trade_craft_lessons.html#lesson-' + qEsc(lid) + '">'
      + qEsc(L.title) + '</a> <span class="src">' + qEsc(lid) + '</span></li>';
  }).join('') + '</ul>';
}
function questMarker(q, title) {
  const c = questCheck(q.id);
  if (c.ok) {
    const api = qApi(); if (api) api.complete(q.id);
    return questPanel(title, '<p class="focus">' + qEsc(t('campus3d.open')) + '</p>'
      + lessonList(q.lessons) + '<p class="src">' + qEsc(q.id) + '</p>');
  }
  questPanel(title, '<p class="focus">' + qEsc(t('campus3d.locked')) + '</p>'
    + lessonList(q.lessons) + '<p class="src">' + qEsc(q.id) + '</p>');
}
function treasureBody(tr) {
  return '<blockquote>' + qEsc(tr.text) + '</blockquote><p class="src">' + qEsc(tr.src) + '</p>';
}
function placardBody(tr) {
  return '<p class="focus">' + qEsc(D.roomDefs[tr.strand].label) + '</p>'
    + '<blockquote>' + tr.items.map(qEsc).join(' · ') + '</blockquote>'
    + '<p class="src">' + qEsc(tr.src) + (tr.hazard_room ? ' · hazard room' : '') + '</p>';
}
function qRoomAt(strand) {
  const r = roomRects.find((x) => x.strand === strand);
  if (!r) throw new Error('quest layer: hall ' + slug + ' lays out no ' + strand + ' room');
  return r;
}
/* What stands where, for the view on screen. Rebuilt only when the view,
   the hall, the campus or the locale changes, or a find re-tints it. */
function questLayout() {
  const items = [];
  if (view === 'hall' && Q3.hall[slug]) {
    const q = Q3.hall[slug], r = qRoomAt(q.strand);
    items.push({ id: q.id, kind: 'marker', x: (r.x0 + r.x1) / 2, y: 2.6,
      z: (r.z0 + r.z1) / 2, s: [.34, .7, .34], q, title: q.title });
    const tr = Q3.treasure[slug], tr0 = qRoomAt(tr.strand);
    items.push({ id: tr.id, kind: 'treasure', x: tr0.x1 - .9, y: .35, z: tr0.z1 - .9,
      s: [.22, .28, .22], tr });
    if (slug === Q3.eggHall) {
      // behind the back partition: past the deepest room, where nobody
      // walking the rooms looks - the secret room of this campus
      const zb = Math.max(...roomRects.map((x) => x.z1)), xb = Math.max(...roomRects.map((x) => x.x1));
      items.push({ id: Q3.eggs.partition, kind: 'egg', x: xb - 1.2, y: .4, z: zb + 1.1,
        s: [.2, .26, .2] });
    }
  } else if (view === 'campus') {
    for (const st of yardSeatsAt) {
      const q = Q3.seat[st.id];
      if (!q) continue;                // a seat no lesson gates carries no marker
      items.push({ id: q.id, kind: 'marker', x: st.x + 1.7, y: 1.6, z: st.z,
        s: [.3, .6, .3], q, title: q.title });
    }
    const gr = Q3.green[campusKey];
    if (!gr) throw new Error('quest layer: no green treasure for campus ' + campusKey);
    items.push({ id: gr.id, kind: 'treasure', x: 9, y: .5, z: 41, s: [.3, .38, .3], tr: gr });
    // a blue gem over every place on this campus that has simulated tasks:
    // above a hall's own roofline (read off the wall box it stands on), at
    // a restoration site's post, and on the green for the campus itself
    const p = new THREE.Vector3();
    for (const pl of taskPlaces()) {
      let x, y, z;
      if (pl.kind === 'hall') {
        const b = buildings.find((o) => o.userData.slug === pl.id);
        if (!b) throw new Error('task layer: hall ' + pl.id + ' has tasks on ' + campusKey + ' but no building here');
        b.getWorldPosition(p); x = p.x; y = b.userData.top + 3.2; z = p.z;
      } else if (pl.kind === 'campus') {
        x = -9; y = 1.6; z = 41;
      } else if (pl.kind === 'restoration-site') {
        const post = restorationHits.find((o) => o.userData.restorationSite === pl.id
          && o.geometry.parameters.height > 1);
        if (!post) continue;         // a site this campus does not pin is listed in the panel only
        post.getWorldPosition(p); x = p.x; y = 4.2; z = p.z;
      } else throw new Error('task layer: no place of kind ' + pl.kind + ' is drawn in the campus');
      items.push({ id: 'tasks:' + pl.kind + ':' + pl.id, kind: 'task', x, y, z, s: [.55, .9, .55], place: pl });
    }
  }
  if (view === 'hall') {
    const n = tasksHere().filter((tk) => tk.place.kind === 'hall' && tk.place.id === slug).length;
    if (n) {
      // in the tool crib when the hall lays one out (the crib drills live
      // there), beside the lesson room's marker if they share the room
      const crib = roomRects.find((x) => x.strand === 'tools');
      const r = crib ? crib : roomRects[0];
      const shared = Q3.hall[slug] && Q3.hall[slug].strand === r.strand;
      items.push({ id: 'tasks:hall:' + slug, kind: 'task', x: (r.x0 + r.x1) / 2 + (shared ? 1.4 : 0),
        y: 2.2, z: (r.z0 + r.z1) / 2, s: [.3, .5, .3], place: { kind: 'hall', id: slug, n } });
    }
  }
  return items;
}
function questTint(it) {
  if (it.kind === 'marker') return questCheck(it.id).ok ? QCOL.open : QCOL.locked;
  if (it.kind === 'treasure') return qSeen.has(it.id) ? QCOL.found : QCOL.treasure;
  if (it.kind === 'meteor') return QCOL.meteor;
  if (it.kind === 'task') return QCOL.task;
  return QCOL.egg;
}
function questWrite(time) {
  const all = qItems.concat(qMeteorT > 0 ? qMeteors : []);
  const n = Math.min(QCAP, all.length);
  for (let i = 0; i < n; i++) {
    const it = all[i];
    if (it.kind === 'meteor') {
      const k = 1 - qMeteorT / 5;
      _qDummy.position.set(it.x + it.vx * k, it.y + it.vy * k, it.z);
      _qDummy.rotation.set(0, 0, Math.atan2(it.vy, it.vx) + Math.PI / 2);
    } else {
      const bob = it.kind === 'marker' ? Math.sin(time * 2 + i) * .12 : 0;
      _qDummy.position.set(it.x, it.y + bob, it.z);
      _qDummy.rotation.set(0, time * (it.kind === 'marker' ? 1.2 : .6), 0);
    }
    _qDummy.scale.set(it.s[0], it.s[1], it.s[2]);
    _qDummy.updateMatrix();
    QPOOL.setMatrixAt(i, _qDummy.matrix);
    QPOOL.setColorAt(i, _qCol.setHex(it.kind === 'meteor' ? QCOL.meteor : it.col));
  }
  QPOOL.count = n;
  QPOOL.visible = n > 0;
  QPOOL.instanceMatrix.needsUpdate = true;
  if (QPOOL.instanceColor) QPOOL.instanceColor.needsUpdate = true;
}
let qMeteors = [];
function questStep(dt) {
  const key = view + '|' + slug + '|' + campusKey + '|' + loc + '|' + yardSeatsAt.length;
  if (key !== qKey) {
    qKey = key;
    qItems = (view === 'hall' || view === 'campus') ? questLayout() : [];
    for (const it of qItems) it.col = questTint(it);
    const api = qApi();
    if (api && !qSub) {             // the engine's own finds re-tint the pool
      qSub = true;
      for (const ev of ['found', 'done']) api.on(ev, () => { qKey = ''; });
    }
    if (loc !== qLoc) {
      qLoc = loc;
      document.getElementById('questBtn').setAttribute('aria-label', t('campus3d.questlog'));
      document.getElementById('tasksBtn').setAttribute('aria-label', t('campus3d.tasks'));
    }
  }
  // the shower runs on the wall clock, not the loop's dt: a slow or
  // throttled frame must neither stretch nor swallow its five seconds
  if (qMeteorEnd) { qMeteorT = Math.max(0, (qMeteorEnd - performance.now()) / 1000); if (!(qMeteorT > 0)) qMeteorEnd = 0; }
  if (!qItems.length && !(qMeteorT > 0)) { if (QPOOL.visible) { QPOOL.count = 0; QPOOL.visible = false; } return; }
  questWrite(clock.elapsedTime);
  // walking up to a treasure or an egg finds it, like clicking it would
  if (walkActive && !document.body.classList.contains('open')) {
    const e = eyePos();
    for (const it of qItems) {
      if (it.kind === 'marker' || it.kind === 'task' || qSeen.has(it.id)) continue;
      if (Math.hypot(e.x - it.x, e.z - it.z) < 1.8) { questActivate(it); break; }
    }
  }
}
function questActivate(it) {
  if (it.kind === 'marker') return questMarker(it.q, it.title);
  if (it.kind === 'task') return openTasks(it.place);
  if (it.kind === 'treasure') return questFind(it.id, 'treasure', it.tr.items ? placardBody(it.tr) : treasureBody(it.tr));
  if (it.kind === 'egg') return questFind(it.id, 'egg',
    '<p class="focus">A room behind the partition that no lesson sends you to.</p>'
    + '<p class="src">AUTHORED · ' + qEsc(it.id) + '</p>');
}
function questPick(ray) {
  if (!QPOOL.visible || !qItems.length) return false;
  // the instances move with the view, so the pool's bounds are re-read
  // before a ray is tested against them, never a stale sphere
  QPOOL.computeBoundingSphere(); QPOOL.computeBoundingBox?.();
  const hit = ray.intersectObject(QPOOL, false)[0];
  if (!hit || hit.instanceId === undefined || hit.instanceId >= qItems.length) return false;
  // a gem behind a wall is not in reach: the click belongs to the wall
  if (questOccluded(ray, hit.distance)) return false;
  questActivate(qItems[hit.instanceId]);
  return true;
}
/* Is anything solid between the ray's origin and `dist`? The pool used to
   be raycast on its own, so a gem answered a click THROUGH a partition -
   the wave-2 probe clicked a treasure it could not see. The solid is what
   the view built (the hall's group in a hall, the campus group outside):
   visible, opaque meshes only. Sprites (labels), lines, transparent sheets
   (glass, water, fog) and anything under a hidden parent do not stop a
   ray. The list is gathered and tested flat, so no sprite is raycast (a
   controller ray carries no camera to raycast one with). A surface within
   GEM_EMBED of the gem's own face is what the gem stands in, not a wall
   in front of it: the hall treasures sit half-sunk in the room floor, and
   the first cut, with a 5 cm margin, refused every one of them on the
   floor slab they rest on. */
const GEM_EMBED = .35;
function questOccluded(ray, dist) {
  const root = view === 'hall' ? hallGroup : campusGroup;
  if (!root) return false;
  const solid = [];
  root.traverseVisible((o) => {
    if (!o.isMesh || o === QPOOL) return;
    const m = Array.isArray(o.material) ? o.material[0] : o.material;
    if (m.transparent && m.opacity < .98) return;
    solid.push(o);
  });
  const first = ray.intersectObjects(solid, false)[0];
  return !!first && first.distance < dist - GEM_EMBED;
}
/* ---- the eggs that are not gems ---- */
function questEgg(name, body) {
  const id = Q3.eggs[name];
  if (!id) throw new Error('quest layer: no egg named ' + name);
  questFind(id, 'egg', body + '<p class="src">AUTHORED · ' + qEsc(id) + '</p>');
}
const KONAMI = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft',
  'ArrowRight', 'ArrowLeft', 'ArrowRight', 'KeyB', 'KeyA'];
let qKon = 0, qTyped = '';
function questMeteorShower() {
  qMeteors = [];
  const rnd = seeded(1337);
  for (let i = 0; i < 16; i++)
    qMeteors.push({ kind: 'meteor', x: (rnd() - .5) * 260, y: 90 + rnd() * 60,
      z: -120 - rnd() * 80, vx: 60 + rnd() * 40, vy: -30 - rnd() * 20, s: [1.1, 12, 1.1] });
  qMeteorEnd = performance.now() + 5000;
  qMeteorT = 5;
}
document.addEventListener('keydown', (e) => {
  const tag = (e.target && e.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return;
  qKon = e.code === KONAMI[qKon] ? qKon + 1 : (e.code === KONAMI[0] ? 1 : 0);
  if (qKon === KONAMI.length) {
    qKon = 0; questMeteorShower();
    questEgg('konami', '<p class="focus">A meteor shower crosses the sky for five seconds.</p>');
  }
  if (e.key && e.key.length === 1) {
    qTyped = (qTyped + e.key.toLowerCase()).slice(-Q3.typedWord.length);
    if (qTyped === Q3.typedWord) {
      qTyped = '';
      questEgg('typed', '<p class="focus">' + qEsc(Q3.typedWord) + '.</p>');
    }
  }
});
{
  let n = 0;
  const brand = document.querySelector('#bar .brand');
  brand.addEventListener('click', () => {
    n += 1;
    if (n === Q3.placardClicks) {
      n = 0;
      questEgg('placard', '<p class="focus">The name plate, clicked '
        + Q3.placardClicks + ' times.</p>');
    }
  });
}
let qAdvLast = null, qAdvN = 0;
function questAdvisorEgg(aid, topicId) {
  if (topicId) { qAdvLast = null; qAdvN = 0; return; }
  qAdvN = aid === qAdvLast ? qAdvN + 1 : 1; qAdvLast = aid;
  if (qAdvN < 3) return;
  qAdvN = 0;
  const api = qApi();
  if (api && !qPending.has(Q3.eggs.advisor)) api.find(Q3.eggs.advisor);
  qSeen.add(Q3.eggs.advisor);
  // the hidden line is added to the advisor's own panel, marked for what it is
  document.getElementById('pbody').insertAdjacentHTML('beforeend',
    '<p class="src" data-egg-line="1">' + qEsc(Q3.advisorLine) + '</p>');
}
function questPhase(id) {
  if (view === 'hall' && PHASE_OF[id].elevation_deg < -18)
    questEgg('night', '<p class="focus">Night in the hall. The room lamps are the only light left.</p>');
}
const questLogEl = document.createElement('div');
questLogEl.setAttribute('data-tc-questlog', '');
questLogEl.id = 'questlog';
function openQuestLog() {
  const found = [...qSeen];
  questPanel(t('campus3d.questlog'), '');
  const pb = document.getElementById('pbody');
  pb.insertBefore(questLogEl, pb.children[1] || null);
  const api = qApi();
  if (api) api.render();              // the engine's own log: found, done, locked, badges
  else questLogEl.innerHTML = found.length
    ? '<ul>' + found.map((x) => '<li>' + qEsc(x) + '</li>').join('') + '</ul>'
    : '<p class="focus">—</p>';
}
document.getElementById('questBtn').addEventListener('click', openQuestLog);

/* ---- simulated tasks (TASK_CONTRACT v1) ----
   Practice, not play: the panel says so once in the registry's own words
   and carries none of the quest layer's play line. Every number shown is
   the length of a list read out of D.tasks3d, which the build held to the
   registry's counts. */
let tFilter = 'all', tPlace = null;
function tasksHere() {
  const list = T3.campuses[campusKey];
  if (!list) throw new Error('task layer: no task list built for campus ' + campusKey);
  return list;
}
function taskPlaces() {             // the places a gem stands at; a wilds site is the wilds page's
  const m = new Map();
  for (const tk of tasksHere()) {
    if (tk.place.kind === 'wilds-site') continue;
    const k = tk.place.kind + ':' + tk.place.id;
    if (!m.has(k)) m.set(k, { kind: tk.place.kind, id: tk.place.id, n: 0 });
    m.get(k).n++;
  }
  return [...m.values()];
}
function taskPlaceName(pl) {
  if (pl.kind === 'hall') return D.halls.find((h) => h.slug === pl.id).name;
  if (pl.kind === 'campus') return D.campuses[pl.id].name;
  if (pl.kind === 'restoration-site') return D.restoration.sites.find((x) => x.id === pl.id).name;
  return pl.kind + ' · ' + pl.id;
}
function taskCard(tk) {
  return '<li class="t3-card" data-task="' + qEsc(tk.id) + '" data-kind="' + qEsc(tk.kind) + '">'
    + '<b>' + qEsc(tk.title) + '</b>'
    + '<div><span class="tc-badge tc-badge-info">' + qEsc(t('tasks.kind.' + tk.kind)) + '</span>'
    + '<span class="tc-badge tc-badge-muted">' + qEsc(tk.provenance) + '</span>'
    + (tPlace ? '' : '<span class="tc-badge tc-badge-muted">' + qEsc(taskPlaceName(tk.place)) + '</span>') + '</div>'
    + (tk.via
      ? '<p class="src t3-via" data-via-hall="' + qEsc(tk.via.hall) + '" data-via-campus="' + qEsc(tk.via.campus) + '">'
        + qEsc(t('tasks.via').replace('{hall}', tk.via.hall_name).replace('{campus}', tk.via.campus_name)) + '</p>'
      : '')
    + (tk.href
      ? '<p><a class="tc-btn tc-btn-primary t3-go" href="' + qEsc(tk.href) + '">▶ ' + qEsc(t('campus3d.tasks.launch'))
        + '</a> <span class="src">' + qEsc(t('tasks.lands.' + tk.lands)) + '</span></p>'
      : '<p class="src">' + qEsc(t('tasks.nolink')) + ': ' + qEsc(tk.why) + '</p>')
    + (tk.requires.length ? '<p class="src">' + qEsc(t('campus3d.tasks.lessons')) + '</p>' + lessonList(tk.requires) : '')
    + '<p class="src">' + qEsc(tk.source) + '</p></li>';
}
function openTasks(place, keepFilter = false) {
  tPlace = place;
  if (!keepFilter) tFilter = 'all';    // a new place opens on every kind
  const all = tasksHere();
  const list = place ? all.filter((tk) => tk.place.kind === place.kind && tk.place.id === place.id) : all;
  const kinds = T3.kinds.filter((k) => list.some((tk) => tk.kind === k));
  if (tFilter !== 'all' && !kinds.includes(tFilter)) tFilter = 'all';
  const shown = tFilter === 'all' ? list : list.filter((tk) => tk.kind === tFilter);
  const chip = (k, n) => '<button type="button" class="t3-chip" data-t3kind="' + qEsc(k) + '" aria-pressed="'
    + (k === tFilter) + '">' + qEsc(k === 'all' ? t('campus3d.tasks.all') : t('tasks.kind.' + k))
    + ' <span>' + n + '</span></button>';
  if (walkActive && plc.isLocked) plc.unlock();
  document.getElementById('pbody').innerHTML =
    '<h2>' + qEsc(place ? t('campus3d.tasks.here') : t('campus3d.tasks')) + '</h2>'
    + '<p class="focus">' + qEsc(place ? taskPlaceName(place) : D.campuses[campusKey].name)
    + ' · ' + list.length + '</p>'
    + (place ? '<p><button type="button" class="tc-btn tc-btn-ghost" id="t3All">' + qEsc(t('campus3d.tasks.showall')) + '</button></p>' : '')
    + (list.length
      ? '<div class="t3-chips" role="group">' + chip('all', list.length)
        + kinds.map((k) => chip(k, list.filter((tk) => tk.kind === k).length)).join('') + '</div>'
        + '<ul class="t3-list">' + shown.map(taskCard).join('') + '</ul>'
      : '<p class="focus">' + qEsc(t('campus3d.tasks.none')) + '</p>')
    + '<p class="src">' + qEsc(T3.practice) + ' ' + qEsc(T3.requires) + '</p>';
  document.getElementById('panel').scrollTop = 0;
  document.body.classList.add('open');
  for (const b of document.querySelectorAll('#pbody .t3-chip'))
    b.addEventListener('click', () => { tFilter = b.dataset.t3kind; openTasks(tPlace, true); });
  const ab = document.getElementById('t3All');
  if (ab) ab.addEventListener('click', () => openTasks(null));
}
document.getElementById('tasksBtn').addEventListener('click', () => openTasks(null));
window.__tc3dTasks = () => ({
  campus: campusKey, total: tasksHere().length, filter: tFilter, place: tPlace,
  places: qItems.filter((it) => it.kind === 'task')
    .map((it) => ({ kind: it.place.kind, id: it.place.id, n: it.place.n, i: qItems.indexOf(it),
                    at: [+it.x.toFixed(2), +it.y.toFixed(2), +it.z.toFixed(2)] })),
  cards: document.querySelectorAll('#pbody .t3-card').length,
});
window.__tc3dQuest = () => ({
  wired: !!qApi(), view, slug, campus: campusKey,
  pool: { count: QPOOL.count, visible: QPOOL.visible, capacity: QCAP,
          meshes: scene.children.filter((o) => o.name === 'quest-pool').length },
  items: qItems.map((it, i) => ({ i, id: it.id, kind: it.kind,
    locked: it.kind === 'marker' ? !questCheck(it.id).ok : null,
    at: [+it.x.toFixed(2), +it.y.toFixed(2), +it.z.toFixed(2)] })),
  seen: [...qSeen], meteors: qMeteorT > 0,
});
window.__tc3dQuestPick = (i) => { questStep(0); questActivate(qItems[i]); };
/* Aim the eye at quest item i so a REAL click lands on it. __tc3dLook
   alone is undone next frame by controls.update(), which turns the camera
   back to the orbit target - so this sets controls.target to the gem too,
   and returns the gem's pixel for the probe to click. */
window.__tc3dQuestAim = (i, dist = 4) => {
  questStep(0);
  const it = qItems[i];
  if (!it) throw new Error('no quest item ' + i);
  const tgt = new THREE.Vector3(it.x, it.y, it.z);
  // walk round the gem for a side nothing solid stands in front of: a click
  // through a wall is refused now (questOccluded), so aiming through one
  // would prove nothing. `occluded` says when no side was clear.
  const aimRay = new THREE.Raycaster();
  let occluded = true;
  for (let k = 0; k < 8 && occluded; k++) {
    const a = k / 8 * Math.PI * 2;
    camera.position.set(it.x + Math.sin(a) * dist, it.y + dist * .3, it.z + Math.cos(a) * dist);
    controls.target.copy(tgt);
    camera.lookAt(tgt);
    controls.update();
    camera.updateMatrixWorld(true);
    aimRay.set(camera.position, tgt.clone().sub(camera.position).normalize());
    occluded = questOccluded(aimRay, camera.position.distanceTo(tgt) - it.s[1]);
  }
  const p = tgt.clone().project(camera), r = renderer.domElement.getBoundingClientRect();
  return { id: it.id, occluded, x: r.left + (p.x + 1) / 2 * r.width, y: r.top + (1 - p.y) / 2 * r.height };
};
"""

page = page.replace('__DATA__', DATA).replace('__PIPELINE_JS__', PIPELINE_JS)
page = page.replace('__KIT_RUNS__', KIT_RUNS_JS)
page = page.replace('__SIM_JS__', SIM_JS).replace('__XR_JS__', XR_JS)
page = page.replace('__GUIDE_JS__', GUIDE_JS)
page = page.replace('__HALLKIT_JS__', HALLKIT_JS)
page = page.replace('__TQKIT_JS__', tqkit_inline())
page = page.replace('__TQKIT_CSS__', TQKIT_CSS)
page = page.replace('__QUEST3D_JS__', QUEST3D_JS)
page = page.replace('__QUESTLOG_LABEL__', I18N['en']['strings']['campus3d.questlog'])
page = page.replace('__TASKS_LABEL__', I18N['en']['strings']['campus3d.tasks'])
assert f'const QCAP = {QCAP3D};' in QUEST3D_JS, 'task layer: the pool capacity in QUEST3D_JS is not the one the build checked'
page = page.replace('__RESPOND_JS__', RESPOND_JS)
page = page.replace('__AVATAR_JS__', AVATAR_JS)
# SCENES BEGIN (wave 17 A)
page = page.replace('__INTERIOR_KIT_JS__', INTERIOR_KIT_JS, 1)
page = page.replace('__EXTERIOR_KIT_JS__', EXTERIOR_KIT_JS, 1)
page = page.replace('__SCENE_KIT_JS__', SCENE_KIT_JS, 1)
# SCENES END
# CUSTOM-SPACE-WALK BEGIN
page = page.replace('__SPACES_JS__', SPACES_JS, 1)
# CUSTOM-SPACE-WALK END
page = page.replace('__ADVISOR_JS__', ADVISOR_JS)
page = page.replace('__GROUND_TRUTH_JS__', GROUND_TRUTH_JS)
page = page.replace('__QUEST_CSS__', QUEST_CSS)
page = page.replace('__NAV_CSS__', NAV_CSS).replace('__NAV__', NAV)
page = page.replace('__THEME_CSS__', THEME_CSS)
page = page.replace('__STYLE_HEAD_JS__', STYLE_HEAD_JS).replace('__STYLE_JS__', STYLE_JS)
page = page.replace('__H1_TEXT__', I18N['en']['strings']['nav.page.campus'])
# GAMES_CONTRACT v1 (wave 13): BAYOU's two campus eggs are typed triggers with no scene object, so the page
# carries them as hidden hooks handed out by questkit.egg_attr (which fails the build on an unknown id or a
# world outside this page's scope); quest_js('campus') below binds them. Each must be a campus egg with a
# typed trigger in the registry - read off it, never retyped here.
from questkit import egg_attr   # noqa: E402 - the quest contract's hook helper
CAMPUS_EGG_HOOKS = ('egg-bayou-campus-hardhatbird', 'egg-bayou-campus-swale')
for _eid in CAMPUS_EGG_HOOKS:
    _eq = _qreg[_eid]
    assert _eq['kind'] == 'egg' and _eq['world'] == 'campus', f'campus egg hook: {_eid} is not a campus egg'
    assert re.fullmatch(r'typed:[a-z]{3,24}', _eq['trigger']), f'campus egg hook: {_eid} has no typed trigger'
page = page.replace('__EGG_HOOKS__', '<div class="tc-hooks" hidden data-egg-hooks="campus">'
                    + ''.join(f'<span hidden {egg_attr(_eid)}></span>' for _eid in CAMPUS_EGG_HOOKS) + '</div>', 1)
assert '__EGG_HOOKS__' not in page, 'the campus egg hooks slot is left in the page'
# the bar's controls carry their English names in the markup, so every link
# and button has an accessible name before the script runs; renderChrome()
# and the view code then rewrite them in the reader's language. A key the
# wire does not carry is a KeyError here, not a blank button.
# BEGIN UX (AUDIT rows 6 and 7): the build status and "More" chip words, en catalog, strict (a missing key stops the build)
_UX_EN = json.load(open(ROOT / 'i18n/locales/en.json'))['strings']
page = re.sub(r'__UXL_([a-z.]+)__', lambda m: _UX_EN[m.group(1)], page)
assert '__UXL_' not in page, 'an unfilled UX label is left in the page'
# END UX
page = re.sub(r'__L_([a-zA-Z.]+)__', lambda m: I18N['en']['strings'][m.group(1)], page)
assert '__L_' not in page, 'an unfilled control label is left in the page'
# QUEST_CONTRACT v1: the quest engine comes AFTER this page's own main
# module, so no suite that reads the page's first <script> is disturbed.
# INTEGRATION HOOK: live the moment QUESTS publishes its registry and
# web/questkit.py; until then the page's quest layer runs on its own glue.
if QUESTS_WIRED:
    _head, _sep, _tail = page.rpartition('</script>\n</body>')
    assert _sep, 'the page no longer ends its main module before </body>'
    page = _head + '</script>\n' + quest_js('campus') + '\n</body>' + _tail

# ---------------------------------------------------------- guide gate ---
# The guide answers about wherever you are standing, and it routes by the
# page's own `view` value. A view the guide has no place for gets a panel
# that says so - honest, but the wrong place to find out. This reads every
# `view = '...'` assignment out of the page source and holds the guide to
# covering all of them, so a new view cannot ship without its entry.
_views = set(re.findall(r"\bview = '([a-z]+)'", page))
_guide_views = {pl['view'] for pl in guide_reg['places'].values() if pl['view']}
assert _views, 'no view assignments found - the extractor has stopped matching'
assert not (_views - _guide_views), (
    'the page sets these views that the guide has no place for: '
    + ', '.join(sorted(_views - _guide_views)))
assert not (_guide_views - _views), (
    'the guide has places for views this page never sets: '
    + ', '.join(sorted(_guide_views - _views)))

# Every gesture the recogniser can be asked about is one the registry
# declares, and every one of them carries a hysteresis band in the right
# direction. A gesture whose release equals its threshold has no band, and
# one whose release is TIGHTER than its threshold has it backwards - which
# reads as working right up until a hand sits on the boundary.
for _gid, _g in guide_reg['hands']['gestures'].items():
    _tight = _gid == 'pinch-select'      # a pinch fires BELOW its threshold
    assert (_g['release_m'] > _g['threshold_m']) if _tight else (
        _g['release_m'] < _g['threshold_m']), (
        f"{_gid}: the release distance is on the wrong side of the threshold")


# ---------------------------------------------------- fabric/style gate ---
# Two defects the kit/ pack found by reading this file, both fixed above and
# both gated here so they cannot come back quietly.
#
# 1. STYLE_OF carried a `?? fabric.roof ?? 'flat'` chain that could not fire,
#    because it already names every district the union registry declares. The
#    page throws on a missing style now; this makes that throw unreachable.
_styled = set(re.findall(r"(\w+):\s*'", re.search(
    r'const STYLE_OF = \{(.*?)\};', page, re.S).group(1)))
assert _styled == set(districts_reg), (
    'STYLE_OF and the district roster disagree: '
    f'styled-but-not-a-district {sorted(_styled - set(districts_reg))}, '
    f'district-with-no-style {sorted(set(districts_reg) - _styled)}')

# 2. FABRIC_FALLBACK was byte-for-byte the five drawn fields of
#    world.fabric['treasure-island'] - five facts with two owners - and it
#    failed OPEN: a campus whose row went missing wore the flagship's livery
#    and looked fine. Ten campuses told apart by their built fabric is the
#    point of that registry, so a missing row is a broken build, not a
#    default. The page throws; this is what stops it ever being reached.
_fab = world_reg['fabric']
_nofab = sorted(set(campuses_reg) - set(_fab))
assert not _nofab, (
    'world/registry/world.json ships no built fabric for: '
    + ', '.join(_nofab) + ' - every campus needs its own, because the page '
    'no longer substitutes the flagship\'s')
# ---- terrain gates -------------------------------------------------------
# Every campus the page can open has ground under it. buildTerrain THROWS
# on a missing key rather than drawing a disc, so a campus added without
# terrain would fail in the browser; this fails at build instead.
_t_shipped = set(terrain_reg['campuses'])
_t_viewable = set(campuses_reg)
assert _t_viewable <= _t_shipped, (
    'these campuses can be opened but have no terrain: %s. Run '
    'terrain/build.py.' % sorted(_t_viewable - _t_shipped))

# The mask is never consulted inside the apron. terrain/ measures why this
# matters: the mask puts two of the ten campus ANCHORS on water, and
# Miami's first disagreeing cell is 441.9 m out - inside GROUND_R. If the
# inner radius ever stopped being passed, the ground would open under two
# campuses and nothing else here would notice.
# Matching the call site as a STRING would be a check that edits itself:
# the literal lives in this same file, so one global rename rewrites the
# assertion along with the code, and the gate passes while the ground
# opens. (That is not hypothetical - this gate was written that way first
# and a mutation walked straight through it.) So the call site is PARSED:
# the inner radius must be an identifier, that identifier must be declared
# as a number in the page, and that number must be positive.
_m_call = re.search(r'terrainRuns\(T\.mask, half, ([A-Za-z_$][\w$]*)\)', page)
assert _m_call, (
    'the terrain runs must be clipped to a NAMED apron radius; the mask '
    'is wrong under two of the ten campuses and an unclipped run would '
    'cut the ground away beneath them')
_m_decl = re.search(r'const %s = (\d+(?:\.\d+)?)\b' % _m_call.group(1), page)
assert _m_decl, (
    'the apron radius passed to terrainRuns (%s) is not declared as a '
    'number anywhere in the page' % _m_call.group(1))
assert float(_m_decl.group(1)) > 0, (
    'the apron radius is %s, so nothing is clipped and the mask reaches '
    'the campus' % _m_decl.group(1))
_wet = [k for k, v in terrain_reg['campuses'].items()
        if not v['facts']['anchor_on_land']]
_tight = [k for k in _wet
          if terrain_reg['campuses'][k]['facts']['anchor_to_mask_boundary_m']
          is not None
          and terrain_reg['campuses'][k]['facts'][
              'anchor_to_mask_boundary_m'] < 520]
assert _tight, (
    'this gate exists because at least one campus anchor sits on water '
    'with the disagreement INSIDE the apron; if that is no longer true '
    'the gate is guarding nothing and the comment above is stale')

# The water's colour is solved once, from the sky that is up. Two solves
# would drift the first time either the phase table or the weather tint
# changed - which is exactly how the sky and the stars fell out of step
# earlier in this file's history.
assert page.count('const WATER_ABSORB') == 1, (
    'the water absorption weight is declared once and used everywhere')
assert page.count("tintTerrain(parseInt(gStops[gStops.length - 1]") == 1, (
    'the water takes the composed gradient\'s own horizon stop, not a '
    'second solve of the same colour')

# The campus fog far plane is derived from the terrain window, never typed.
assert '1280 * fogMul' not in page, (
    'a literal campus fog distance is back: it would hide the bay again, '
    'which is the whole reason setCampusFog() reads the terrain window')
assert 'function setCampusFog' in page

assert 'const FABRIC_FALLBACK' not in page, (
    'a fabric fallback constant is back in the page: it would be a second '
    'copy of a campus row and it would fail open')

# ---- kit and props gates -------------------------------------------------
# Both packs are drawn from their registries at run time, and the page
# resolves every material BY NAME and THROWS on a name with nothing behind
# it, on a merge mode it does not grant, on a datum, run or anchor it
# cannot resolve, and on a recipe whose triangles differ from the count the
# registry states. A thrown error in a learner's browser is the wrong place
# to learn any of that, so the same resolutions are made here first, against
# the same tables, and the build stops instead.
_mat_tbl = re.search(r'\nconst mat = \{(.*?)\n\};', page, re.S)
assert _mat_tbl, 'the page no longer declares the shared material table'
_page_mats = {f'mat.{k}' for k in re.findall(r'^\s{2}(\w+):', _mat_tbl.group(1), re.M)}
_fab_tbl = re.search(r'\n  fabMats = \{(.*?)\n  \};', page, re.S)
assert _fab_tbl, 'the page no longer builds the per-campus fabric materials'
_page_mats |= {f'fabric.{k}' for k in
               re.findall(r'^\s{4}(\w+):', _fab_tbl.group(1), re.M)} - {'fabric.spec'}
_kit_unbuilt = sorted({p['material'] for p in kit_reg['pieces'].values()} - _page_mats)
assert not _kit_unbuilt, (
    'kit/registry/kit.json names a material the page does not build: '
    f'{_kit_unbuilt} - kitMat() resolves by name and would throw')
_prop_unbuilt = sorted({'mat.' + p['material'] for p in props_reg['props']} - _page_mats)
assert not _prop_unbuilt, (
    'props/registry/props.json names a material the page does not build: '
    f'{_prop_unbuilt} - propMat() resolves by name and would throw')
_kit_own = sorted(k for k, v in kit_reg['pieces'].items()
                  if v['merges'] not in ('pooled', 'instanced'))
assert not _kit_own, (
    f'kit pieces asking for a merge mode the page does not grant: {_kit_own} '
    '- an own-mesh piece is a draw call per piece, the failure this kit is '
    'arithmetic against')
_prop_own = sorted(v['id'] for v in props_reg['props']
                   if v['merges'] not in ('pooled', 'instanced'))
assert not _prop_own, (
    f'props asking for a merge mode the page does not grant: {_prop_own}')
# every kit piece has a shape recipe in the page, and every shape is a piece
_shapes_blk = re.search(r'\nconst KIT_SHAPES = \{(.*?)\n\};', page, re.S)
assert _shapes_blk, 'the page no longer declares KIT_SHAPES'
_kit_shapes = set(re.findall(r"^  '([a-z-]+)': \(", _shapes_blk.group(1), re.M))
assert _kit_shapes == set(kit_reg['pieces']), (
    'KIT_SHAPES and kit.json disagree about which pieces exist: '
    f'shape-without-piece {sorted(_kit_shapes - set(kit_reg["pieces"]))}, '
    f'piece-without-shape {sorted(set(kit_reg["pieces"]) - _kit_shapes)}')
# the placement vocabulary is the page's to resolve: a roofline the page
# never draws, a run it cannot measure, a datum or a wall it has no station
# for, a count mode it does not know, would each be a thrown error
_style_vals = set(re.findall(r":\s*'([a-z]+)'", re.search(
    r'const STYLE_OF = \{(.*?)\};', page, re.S).group(1)))
assert {v['family'] for v in kit_reg['pieces'].values()} <= set(kit_reg['placement']), (
    'a kit piece belongs to a family with no placement row')
for _fam, _pl in kit_reg['placement'].items():
    assert set(_pl['rooflines']) <= _style_vals, (
        f'kit family {_fam} is admitted by a roofline the page never draws: '
        f'{sorted(set(_pl["rooflines"]) - _style_vals)}')
    assert _pl['run'] in KIT_RUNS, (
        f'kit family {_fam} hangs on a run the page cannot measure: {_pl["run"]}')
    assert _pl['datum'] in ('grade', 'wall', 'eaves'), (
        f'kit family {_fam} sits on a datum the page does not resolve: {_pl["datum"]}')
    assert _pl['wall'] in ('front', 'back', 'side', 'roofline', 'ground'), (
        f'kit family {_fam} hangs on a wall the page has no station for: {_pl["wall"]}')
assert set(kit_reg['counts_rules']) == set(kit_reg['pieces']), (
    'kit counts_rules and pieces disagree about which pieces exist')
for _pid, _c in kit_reg['counts_rules'].items():
    assert _c['mode'] in ('per_hall', 'per_run_m'), (
        f'kit piece {_pid} is counted by a mode the page does not resolve: {_c["mode"]}')
# the probe reads a budget row per campus with districts and throws on a
# missing one; a hub has no halls to dress and gets none
_dist_campuses = {k for k, c in campuses_reg.items() if c['districts']}
assert _dist_campuses <= set(kit_reg['budget']['campuses']), (
    'the kit budgets no row for these campuses with districts: '
    f'{sorted(_dist_campuses - set(kit_reg["budget"]["campuses"]))}')
# props: every strand the page inflates rooms for has a row, every placed
# prop exists, every anchor and wall is one the page has a station for,
# every part is a primitive it builds, and every PPE trigger is a word
# some room record actually uses - a fixture triggered by a word no record
# carries would never stand anywhere and nobody would notice
assert set(props_reg['by_strand']) == set(ROOM_DEFS), (
    'props/registry/props.json and the room table disagree about the strands: '
    f'{sorted(set(props_reg["by_strand"]) ^ set(ROOM_DEFS))}')
_prop_ids = {v['id'] for v in props_reg['props']}
for _s, _v in props_reg['by_strand'].items():
    for _m in _v['props']:
        assert _m['prop'] in _prop_ids, f'{_s} places {_m["prop"]}, which no prop declares'
_ppe_words = {w for h in finishes_reg['halls'].values()
              for r in h['conditions'].values() for w in r['ppe']}
for _v in props_reg['props']:
    _lay = _v['layout']
    assert _lay['anchor'] in ('side-wall', 'back-corner', 'wall-mounted'), (
        f'prop {_v["id"]} anchors as {_lay["anchor"]}, which the page does not resolve')
    assert _lay['walls'] and set(_lay['walls']) <= {'left', 'right'}, (
        f'prop {_v["id"]} names a wall the page has no station for: {_lay["walls"]}')
    assert _v['derive']['from'] in ('room.purpose', 'room.conditions.ppe'), (
        f'prop {_v["id"]} is derived from {_v["derive"]["from"]}, which the page does not read')
    for _q in _v['recipe']['parts']:
        assert _q['prim'] in ('box', 'cylinder'), (
            f'prop {_v["id"]} has a {_q["prim"]} part; the page builds boxes and cylinders')
    if _v['derive']['from'] == 'room.conditions.ppe':
        _any = _v['derive']['ppe_any']
        assert _any == ['*any*'] or set(_any) & _ppe_words, (
            f'prop {_v["id"]} is triggered by PPE no room record names: {_any}')

# BEGIN HIVE w16 (HIVE·Omega Hive Agents): the hall advisors and crew roles standing in the rooms and yards speak - on a
# click only - with the voice the Omega Hive (hive/registry/hive.json) gives them. openAdvisor() ends by adding a Speak
# and a Mute button under the figure's name; Speak says the `say` line of the topic being shown, or the figure's
# greeting, both quoted from agents/ (web/hivekit.py HIVE_CAMPUS_JS). Nothing speaks on its own; classroom mode starts
# muted and speaks only play-safe figures' unheld lines. Every advisor and crew role must have a hive voice, or the build
# stops by name. The Speak / Mute words travel in the hive block (hive.* keys, 8 locales); this page's catalogue is unchanged.
if (ROOT / 'hive/registry/hive.json').exists():
    sys.path.insert(0, str(HERE))
    from hivekit import hive_data as _hive_data, HIVE_CAMPUS_JS, world_embed, world_labels  # noqa: E402
    _hive = _hive_data(kinds=['advisor', 'crew-role'], with_cfg=False)
    _hive_want = {'advisor:' + k for k in agents_reg['advisors']} | {
        'crew:' + r['key'] for c in json.load(open(ROOT / 'agents/registry/crews.json'))['crews'].values() for r in c['roles'].values()}
    assert {a['id'] for a in _hive['agents']} == _hive_want, (
        f'HIVE w16: advisors / crew roles with no hive voice: {sorted(_hive_want ^ {a["id"] for a in _hive["agents"]})[:3]}')
    _hive['labels'] = world_labels()
    _HA = '  questAdvisorEgg(aid, topicId);\n}\n'
    assert page.count(_HA) == 1, 'HIVE w16: the openAdvisor() tail `questAdvisorEgg(aid, topicId);` must occur exactly once'
    page = page.replace(_HA, '  questAdvisorEgg(aid, topicId);\n  if (hiveCampus) hiveCampus.decorate(aid, topicId);\n}\n'
                        + HIVE_CAMPUS_JS + 'window.__hiveCampus = hiveCampus;\n', 1)
    assert page.count('</body>') == 1, 'HIVE w16: the page must have exactly one </body>'
    page = page.replace('</body>', world_embed(_hive) + '\n</body>', 1)
# END HIVE w16
# POLISH w16 BEGIN - crew roles through the harness hook (the marker that ships in the page is HOOK-CREW)
# __tc3dDo('advisor', key) spread String(key).split(':') into openAdvisor(), so a crew role - keyed "<crew>:<role>" -
# arrived as advisor "<crew>" with topic "<role>" and opened nothing. A key whose first two parts name a crew role now
# opens that role (a third part is its topic); every other key splits exactly as before, so advisors are unchanged.
_HOOK_OLD = "  else if (fn === 'advisor') openAdvisor(...String(arg).split(':'));\n"
_HOOK_NEW = "  else if (fn === 'advisor') openAdvisor(...advisorHookArgs(arg));\n"
_HOOK_AT = "  return { ...r, role: r.job, crew: r.wears, inCrew: cid };\n}\n"
_HOOK_FN = ("/* HOOK-CREW: the harness hook's advisor key. \"<crew>:<role>[:<topic>]\" opens that crew role; any other\n"
            "   key splits as it always has, \"<advisor>[:<topic>]\". */\n"
            "function advisorHookArgs(arg) {\n"
            "  const parts = String(arg).split(':');\n"
            "  const role = parts.length >= 2 ? parts[0] + ':' + parts[1] : null;\n"
            "  if (role && figureOf(role)) return parts.length > 2 ? [role, parts[2]] : [role];\n"
            "  return parts;\n"
            "}\n")
assert page.count(_HOOK_OLD) == 1, 'HOOK-CREW: the advisor branch of __tc3dDo must occur exactly once'
assert page.count(_HOOK_AT) == 1, 'HOOK-CREW: the tail of figureOf() must occur exactly once'
_hook_crews = set(json.load(open(ROOT / 'agents/registry/crews.json'))['crews'])
assert not set(agents_reg['advisors']) & _hook_crews, (
    f'HOOK-CREW: an advisor id is also a crew id, so "<id>:<x>" would be ambiguous: {sorted(set(agents_reg["advisors"]) & _hook_crews)}')
page = page.replace(_HOOK_OLD, _HOOK_NEW, 1).replace(_HOOK_AT, _HOOK_AT + _HOOK_FN, 1)
# POLISH w16 END
# AVATAR BEGIN (wave 17, AVATAR·Agents Embodied): the hall advisors and crew roles wear their own Omega Hive outfit (the
# locker cfg in hive/registry/hive.json - character, colours, accessories - the same proxy hexes the Hive page portraits
# are drawn from), open their dialogue with the quoted line the AUTHORED-trait rule picks (web/hivekit.py behaviour()),
# and make one idle gesture (wave / nod / point) on the rig's bones. The walkTo / walkAway test hooks take crew-role and
# roster keys. A Hive council point on the flagship campus plaza opens the Hive page's deterministic council (voice on a
# click only, Mute; classroom mode play-safe and muted). SCRIPTED: no line is written here; the page markers are neutral (AGENT-AVATAR). Fails closed by name.
if (ROOT / 'hive/registry/hive.json').exists():
    sys.path.insert(0, str(HERE))
    from hivekit import avatar_rows as _av_rows, AVATAR_3D_JS, js_json as _av_json, council_data as _av_council, AVATAR_COUNCIL_JS  # noqa: E402
    _av = _av_rows(['advisor', 'crew-role'])
    _av_crews = json.load(open(ROOT / 'agents/registry/crews.json'))['crews']
    _av_want = set(agents_reg['advisors']) | {c + ':' + r for c, cr in _av_crews.items() for r in cr['roles']}
    assert {r['key'] for r in _av['agents']} == _av_want, (
        f'AGENT-AVATAR: advisors / crew roles with no roster outfit: {sorted(_av_want ^ {r["key"] for r in _av["agents"]})[:3]}')
    for _r in _av['agents']:
        _fig = (agents_reg['advisors'][_r['key']] if ':' not in _r['key']
                else _av_crews[_r['key'].split(':')[0]]['roles'][_r['key'].split(':')[1]])
        for _oid in (_r['oid'], _r['oid12']):
            assert _oid == 'greeting' or any(t['id'] == _oid and t['kind'] == 'say' for t in _fig['topics']), (
                f'AGENT-AVATAR: {_r["id"]} opens with {_oid}, which is not its greeting or one of its say topics')
        for _sec in ('build', 'skin', 'haircolor', 'topcolor', 'pantscolor', 'headcolor', 'crew'):
            assert _r['cfg'].get(_sec), f'AGENT-AVATAR: {_r["id"]} outfit has no {_sec}'
    _AV_SUBS = [
        ("  return { ...D.avatars.defaults, ...(figureOf(aid)?.crew ?? {}),\n",
         "  /* AGENT-AVATAR: the roster outfit when the figure has one; it keeps the crew mark of the hall it stands in */\n"
         "  const own = agentOutfit(aid);\n"
         "  if (own) return { ...own.cfg, crew: crewSlug || own.cfg.crew };\n"
         "  return { ...D.avatars.defaults, ...(figureOf(aid)?.crew ?? {}),\n"),
        ("  const body = buildAvatarMesh(advisorCfg(aid, crewSlug));\n  const proxy = proxyFigure();\n",
         "  const body = agentBody(advisorCfg(aid, crewSlug));\n  const proxy = agentProxy(aid) ?? proxyFigure();\n"),
        ("    if (near) idleBreath(m.userData.body, t + m.position.x, dt);\n",
         "    if (near) idleBreath(m.userData.body, t + m.position.x, dt);\n    if (near) agentGesture(m, t);\n"),
        ("  const answer = !t ? '<p class=\"focus\">' + esc(a.greeting) + '</p>'\n",
         "  const answer = !t ? agentOpener(aid, a, esc)\n"),
        ("    const m = advisorMeshes.find((x) => x.userData.advisor === arg);\n",
         "    const m = advisorMeshes.find((x) => x.userData.advisor === agentHookKey(arg));\n"),
    ]
    for _o, _n in _AV_SUBS:
        assert page.count(_o) == 1, f'AGENT-AVATAR: anchor must occur exactly once: {_o.strip()[:70]!r}'
        page = page.replace(_o, _n, 1)
    _av_cd = _av_council()
    assert ": 'treasure-island');" in page and _av_cd['flagship'] == 'treasure-island', (
        'AGENT-AVATAR: the council point stands on the flagship campus, which must be the page\'s default campus')
    _AV_SUBS2 = [
        ("  spawnCampusAdvisors();\n  spawnFauna(key, RS);\n",
         "  spawnCampusAdvisors();\n  agentCouncilPoint(key);   // AGENT-AVATAR: the council point (flagship plaza only)\n  spawnFauna(key, RS);\n"),
        ("  if (view === 'campus') {\n    const phit = ray.intersectObjects(chapterHit, false)[0];\n",
         "  if (view === 'campus' && agentCouncilPick(ray)) return;   // AGENT-AVATAR: the council point\n"
         "  if (view === 'campus') {\n    const phit = ray.intersectObjects(chapterHit, false)[0];\n"),
    ]
    for _o, _n in _AV_SUBS2:
        assert page.count(_o) == 1, f'AGENT-AVATAR: anchor must occur exactly once: {_o.strip()[:70]!r}'
        page = page.replace(_o, _n, 1)
    _AV_AT = "function clearAdvisors() {\n"
    assert page.count(_AV_AT) == 1, 'AGENT-AVATAR: `function clearAdvisors() {` must occur exactly once'
    page = page.replace(_AV_AT, AVATAR_3D_JS.lstrip('\n') + AVATAR_COUNCIL_JS.lstrip('\n') + _AV_AT, 1)
    assert page.count('</body>') == 1, 'AGENT-AVATAR: the page must have exactly one </body>'
    page = page.replace('</body>', f'<script type="application/json" id="agent-avatar">{_av_json(_av)}</script>\n'
                        f'<script type="application/json" id="agent-council">{_av_json(_av_cd)}</script>\n</body>', 1)
# AVATAR END
# ACCESS BEGIN door-back (wave 19, ACCESS·Internal & External Access): the 3D side of the world doors.
# (1) ?resto=<site> opens that restoration site's ground walk through the page's own entry, startRestorationWalk(),
#     validated against D.restoration.sites exactly as ?hall= is validated against D.halls (only a site carrying the
#     e/n offset - pin, campus, walkable - can be walked; any other value opens nothing extra).
# (2) from=<world>&at=<x>,<z>[,<yaw>]&place=<name>, set by a world's DOOR-LINK marker, puts ONE "Back to <place>" link
#     on the page that returns to that world point (the world page reads ?at=). The world is a closed list (parishes,
#     bay); the point must be finite numbers; the place text is reduced to letters, digits and plain punctuation, at
#     most 60 characters, and written with textContent. Captured at module time: syncURL() drops these params.
# Page marker: DOOR-BACK.
_DB_JS = r"""/* DOOR-BACK BEGIN: ?resto= deep link and the "Back to <world place>" link of a world door */
const DOOR_WORLDS = { parishes: 'trade_craft_parishes.html', bay: 'trade_craft_bay.html' };
const restoDeep = D.restoration.sites.some((s) => s.id === params.get('resto') && s.e !== undefined) ? params.get('resto') : null;
if (restoDeep) startRestorationWalk(restoDeep);
const doorBack = (() => {
  const w = params.get('from'), at = params.get('at');
  if (!Object.hasOwn(DOOR_WORLDS, w) || !at) return null;
  const v = at.split(',').map(Number);
  if (v.length < 2 || v.length > 3 || !v.every(Number.isFinite)) return null;
  const place = (params.get('place') || '').replace(/[^\p{L}\p{N} .,'()\-]/gu, '').replace(/\s+/g, ' ').trim().slice(0, 60)
    || (w === 'bay' ? 'the Bay world' : 'the parish world');
  return { world: w, at: v, place, href: DOOR_WORLDS[w] + '?at=' + v.join(',') };
})();
if (doorBack) {
  const st = document.createElement('style');
  st.textContent = '.door-back{position:fixed;left:12px;bottom:12px;z-index:60;font:14px/1.3 system-ui,sans-serif;padding:8px 12px;border-radius:8px;background:#10161e;color:#fff;border:1px solid #9fd3ff;text-decoration:none;min-block-size:44px;box-sizing:border-box;display:inline-flex;align-items:center}'
    + '.door-back:hover{text-decoration:underline}.door-back:focus-visible{outline:3px solid #ffd54a;outline-offset:2px}';
  document.head.appendChild(st);
  const a = document.createElement('a');
  a.className = 'door-back'; a.id = 'door-back'; a.dataset.doorBack = doorBack.world;
  a.href = doorBack.href; a.textContent = '← Back to ' + doorBack.place;
  a.addEventListener('click', () => { a.href = doorBack.href + '&lang=' + loc; });
  a.addEventListener('keydown', (e) => { if (e.key === ' ') { e.preventDefault(); a.click(); } e.stopPropagation(); });
  document.body.appendChild(a);
}
window.__doorBack = { state: () => ({ back: doorBack, resto: restoDeep, view, hall: slug, campus: campusKey }) };
/* DOOR-BACK END */
"""
_DB_AT = "bootMark('skyDrawn');\n"
assert page.count(_DB_AT) == 1, 'DOOR-BACK: `bootMark(\'skyDrawn\');` must occur exactly once'
assert page.count('function startRestorationWalk(siteId) {') == 1, 'DOOR-BACK: startRestorationWalk must exist exactly once'
assert page.count('const params = new URLSearchParams(location.search);') == 1, 'DOOR-BACK: the module params line must exist once'
# (3) the Bay Restoration panel: each site whose staged task (restoration/registry/scenarios.json staged_tasks, place
#     kind restoration-site) launches a scenario runner gets a link to it (trade_craft_bay.html#resto=<site>, the Bay
#     world's own runner). A site whose task has no launch (Treasure Island NSTI) gets none. Page marker: data-resto-runner.
_DB_SC = json.load(open(ROOT / 'restoration/registry/scenarios.json'))
_DB_RUN = {}
for _t in _DB_SC['staged_tasks']:
    if _t['place']['kind'] == 'restoration-site' and _t['launch']['href'] is not None:
        assert _t['launch']['href'] == f'web/trade_craft_bay.html#resto={_t["place"]["id"]}', f'DOOR-BACK: runner href of {_t["id"]}'
        _DB_RUN[_t['place']['id']] = _t['launch']['href'][len('web/'):]
_DB_RUN_JS = ('function restoRunLink(id) {   /* DOOR-BACK: the Bay world scenario runner of a restoration site */\n'
              f'  const R = {json.dumps(_DB_RUN, sort_keys=True)};\n'
              "  return Object.hasOwn(R, id) ? `<br><a class=\"door-run\" data-resto-runner=\"${id}\" href=\"${R[id]}\" style=\"font-size:11px\">"
              "Run this site's training scenario in the Bay world</a>` : '';\n}\n")
_DB_PANEL = '${walk}${real}${facts}</li>`;'
assert page.count(_DB_PANEL) == 1, 'DOOR-BACK: the restoration panel row end must occur exactly once'
page = page.replace(_DB_PANEL, '${walk}${real}${facts}${restoRunLink(s.id)}</li>`;', 1)
page = page.replace(_DB_AT, _DB_AT + _DB_JS + _DB_RUN_JS, 1)
# ACCESS END door-back
# REALISM BEGIN (wave 19, REALISM·Realistic Look): ONE physically based look from web/lookkit.py - ACES Filmic,
# sRGB output and the stated exposure (1.12, the number this page already used, so the frame does not shift), and
# roughness / metalness per surface class on the shared material table (glass, metal, masonry, paving, foliage,
# water). The sun and sky stay on the hour/weather registry (sky/), which is this page's stated rule. Only uniforms
# change: 0 draw calls and 0 triangles added. Page JS carries only the neutral LOOK-KIT.
from lookkit import look_js as _look_js, LookError as _LookError  # noqa: E402
try:
    _LOOK_JS = _look_js('campus3d')
except _LookError as _e:
    raise SystemExit(f'build_3d: {_e}')
_LK_SUBS = [
    ('renderer.toneMapping = THREE.ACESFilmicToneMapping;\nrenderer.toneMappingExposure = 1.12;\n',
     _LOOK_JS + 'renderer.toneMapping = THREE.ACESFilmicToneMapping;\nrenderer.toneMappingExposure = 1.12;\n'
     'lookRenderer(renderer);   // LOOK-KIT\n'),
    ('for (const m of Object.values(mat)) m.userData.shared = true;\n',
     'for (const m of Object.values(mat)) m.userData.shared = true;\nlookMats(mat);   // LOOK-KIT\n'),
    # wave 20: the per-view exposure (the network view is metered up; every other view keeps the page's number)
    ('function xrRender() {\n', 'function xrRender() {\n  lookView(view);   // LOOK-KIT: the exposure of the view being drawn\n'),
]
for _o, _n in _LK_SUBS:
    if page.count(_o) != 1:
        raise SystemExit(f'build_3d: LOOK-KIT anchor must occur exactly once, found {page.count(_o)}: {_o.strip()[:60]!r}')
    page = page.replace(_o, _n, 1)
# REALISM END
page = apply_seo(page, 'web/trade_craft_3d.html', 'SmartCiti.X : Trade Craft Academy \u2014 3D hall environment',
    'A walkable 3D campus of the academy\'s union training halls, their rooms and sim seats, with optional play quests that certify nothing.', 'page')
out = HERE / 'trade_craft_3d.html'
emit(out, page, f"{len(HALLS)} halls | {stations_reg['count']} stations | {len(I18N)} locales")
