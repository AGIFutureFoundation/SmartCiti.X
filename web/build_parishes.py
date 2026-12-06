#!/usr/bin/env python3
"""The parishes page: a large walkable world of New Orleans parishes.

Rendered from parishes/registry/parishes.json (PARISH owns it) through ONE
adapter, `normalise()`, that reads only the fields the PARISH contract names
and stops the build by name when one is missing. Until that registry exists
the page is built from STUB, a placeholder of the same shape whose outlines
are squares and whose names say "Stub": it is labelled STUB everywhere and is
never presented as a parish.

How it is drawn (the wilds doctrine, web/build_wilds.py, at true metre scale):
  - ground is FLAT AUTHORED ground at 0 m inside each parish outline and water
    outside it: New Orleans elevation is not held here, so there is no real
    elevation and the page says so;
  - one land mesh per LOADED parish; the parish you stand in plus every
    neighbour whose shared border is within STREAM_M of you. Walking or
    driving over a border streams the neighbour in, and a border marker names
    both parishes;
  - the AUTHORED fabric (blocks, trees) streams in CHUNK_M chunks around the
    eye, scattered by the wilds core's own hash (wilds/core.mjs, carried
    byte-for-byte), and each family is ONE InstancedMesh: one draw call;
  - landmarks are generic procedural assets (a bell tower silhouette, not a
    replica), one InstancedMesh per asset family, with the registry's
    provenance note on hover or focus.
Satellite imagery is a VIEW-TIME layer in the learner's browser only (USGS
orthoimagery as declared in parcels/registry; Mapbox only with an operator
token supplied at deploy time). Nothing fetched is stored or baked.
"""
import html
import json
import math
import re
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from staleness import emit  # noqa: E402
import sitenav  # noqa: E402
from sitenav import nav_html, labels as nav_labels, NAV_CSS, STYLE_JS  # noqa: E402
from design_kit import STYLE_HEAD_JS  # noqa: E402
from seo import apply_seo  # noqa: E402
from pagehero import theme  # noqa: E402
THEME_CSS, THEME_JS = theme('canvas')
if THEME_JS:
    raise SystemExit('build_parishes: the canvas theme is CSS only; pagehero.theme("canvas") returned script')

PAGE = 'web/trade_craft_parishes.html'
CORE_SRC = (ROOT / 'wilds/core.mjs').read_text()
B, E = '/* WILDS_CORE:BEGIN */', '/* WILDS_CORE:END */'
if CORE_SRC.count(B) != 1 or CORE_SRC.count(E) != 1:
    raise SystemExit('build_parishes: wilds/core.mjs must hold exactly one WILDS_CORE block')
CORE = CORE_SRC[CORE_SRC.index(B):CORE_SRC.index(E) + len(E)]


def esc(s):
    return html.escape(str(s), quote=True)


class BuildError(SystemExit):
    pass


def need(d, k, where):
    """fail closed: a missing field stops the build, named"""
    if not isinstance(d, dict) or k not in d:
        raise BuildError(f'build_parishes: {where} has no field {k!r}')
    return d[k]


# ------------------------------------------------------------------ i18n --
_CAT = json.loads((ROOT / 'i18n/locales/en.json').read_text(encoding='utf-8'))['strings']
_USED = set()


def T(k):
    if k not in _CAT or not isinstance(_CAT[k], str) or not _CAT[k].strip():
        raise BuildError(f'build_parishes: i18n/locales/en.json has no parishes chrome key {k!r}')
    return html.escape(_CAT[k], quote=True)


def TS(k):
    _USED.add(k)
    return f'<span data-i18n="{k}">{T(k)}</span>'


def TA(k):
    _USED.add(k)
    return T(k)


# ------------------------------------------------------------------- nav --
# the site nav, declared once in web/sitenav.py (Play group, nav.page.parishes);
# no fallback: an undeclared page stops the build (nav_html asserts)
if PAGE not in sitenav.PAGES:
    raise BuildError(f'build_parishes: web/sitenav.py does not declare {PAGE} (NEEDS nav: lead)')
NAV = nav_html(PAGE, nav_labels('en'))

# --------------------------------------------------------------- parishes --
REG_PATH = ROOT / 'parishes/registry/parishes.json'
if not REG_PATH.exists():
    raise BuildError('build_parishes: parishes/registry/parishes.json is not built (python3 parishes/build.py)')
REG = json.loads(REG_PATH.read_text())

# asset family per registry kind (generic silhouettes; the first matching word wins)
FAMILY_OF = [('bridge', 'bridge'), ('stadium', 'dome'), ('government', 'hall'), ('university', 'hall'),
             ('research', 'hall'), ('airport', 'hall'), ('port', 'hall'), ('square', 'tower'), ('fort', 'tower'),
             ('battlefield', 'tower'), ('park', 'other'), ('refuge', 'other'), ('flood', 'other')]


def family(kind):
    for word, fam in FAMILY_OF:
        if word in kind:
            return fam
    raise BuildError(f'build_parishes: landmark kind {kind!r} has no asset family (add it to FAMILY_OF)')


def ground_of(mp, w):
    """PARISH v1.3 label-free ground tiles: 4x4 tiles whose union is map.extent_local_m (row 0 north, col 0 west)."""
    gt = need(mp, 'ground_tiles', w + '.map')
    grid = need(gt, 'grid', w + '.map.ground_tiles')
    tiles = need(gt, 'tiles', w + '.map.ground_tiles')
    if len(tiles) != grid * grid:
        raise BuildError(f'build_parishes: {w}.map.ground_tiles holds {len(tiles)} tiles, not grid^2 = {grid * grid}')
    cells = sorted((need(t, 'row', w + '.ground_tiles[]'), need(t, 'col', w + '.ground_tiles[]')) for t in tiles)
    if cells != [(r, c) for r in range(grid) for c in range(grid)]:
        raise BuildError(f'build_parishes: {w}.map.ground_tiles does not cover the {grid}x{grid} grid exactly once')
    # BEGIN WORLDS w11 atlas: the page fetches ONE 2048 px atlas per region (parishes/build_atlas.py composes the
    # grid x grid tiles exactly as the page used to), not grid^2 tiles - the published site holds at most 511 files
    stem = need(tiles[0], 'path', w + '.ground_tiles[]').rsplit('-r', 1)[0]
    at = need(need(ground_atlas(), 'atlases', 'parishes/registry/ground_atlas.json'), stem, 'ground_atlas.json#atlases')
    shas = [need(t, 'sha256', w + '.ground_tiles[]') for t in sorted(tiles, key=lambda t: (t['row'], t['col']))]
    if need(at, 'tiles_sha256', stem) != shas:
        raise BuildError(f'build_parishes: the ground atlas for {stem} is stale (its tiles changed): python3 parishes/build_atlas.py')
    if need(at, 'px', stem) != 2048 or need(at, 'grid', stem) != grid or not (ROOT / need(at, 'path', stem)).is_file():
        raise BuildError(f'build_parishes: the ground atlas for {stem} is not a {grid}x{grid} 2048 px file on disk')
    return {'label': need(gt, 'label', w + '.map.ground_tiles'), 'grid': grid, 'atlas': at['path'], 'stem': stem}
    # END WORLDS w11 atlas


_ATLAS = []


def ground_atlas():
    if not _ATLAS:
        ap = ROOT / 'parishes/registry/ground_atlas.json'
        if not ap.exists():
            raise BuildError('build_parishes: parishes/registry/ground_atlas.json is not built (python3 parishes/build_atlas.py)')
        _ATLAS.append(json.loads(ap.read_text()))
    return _ATLAS[0]


def normalise(reg):
    """The one place the PARISH contract ($SP/PARISH_CONTRACT.md v1) is read.
    Output: the shape the page script uses, in the contract's WORLD frame
    (scene x = east_m, z = -north_m). Every field is required; nothing is
    defaulted. Outlines are laid into the world frame with the contract's own
    ltp formula so shared borders coincide."""
    frames = need(reg, 'frames', 'registry')
    R = need(frames, 'R_m', 'registry.frames')
    wo = need(need(frames, 'world', 'registry.frames'), 'origin', 'registry.frames.world')
    lat0, lng0 = need(wo, 'lat', 'frames.world.origin'), need(wo, 'lng', 'frames.world.origin')
    k_e, k_n = R * math.cos(math.radians(lat0)) * math.pi / 180, R * math.pi / 180

    def xz(lng, lat):
        return [round(k_e * (lng - lng0), 2), round(-k_n * (lat - lat0), 2)]

    sel = need(need(reg, 'selection', 'registry'), 'selected', 'registry.selection')
    P = need(reg, 'parishes', 'registry')
    out = {'region': {'lat0': lat0, 'lon0': lng0, 'm_per_deg_lat': k_n, 'm_per_deg_lon': k_e,
                      'provenance': need(frames, 'ltp_formula', 'registry.frames')}, 'parishes': []}
    for fips in sel:
        p = need(P, fips, 'registry.parishes')
        w = f'parishes[{fips}]'
        outline = need(p, 'outline', w)
        rings = [[xz(lng, lat) for lng, lat in ring] for poly in need(outline, 'polygons', w + '.outline') for ring in poly]
        if not rings or any(len(r) < 3 for r in rings):
            raise BuildError(f'build_parishes: {w} has an outline ring with fewer than 3 points')
        fr = need(p, 'frame', w)
        ox, on = need(fr, 'origin_in_world_m', w + '.frame')
        mp = need(p, 'map', w)
        ext = need(mp, 'extent_local_m', w + '.map')
        lms = []
        for j, lm in enumerate(need(p, 'landmarks', w)):
            e, n = need(lm, 'world_m', f'{w}.landmarks[{j}]')
            lms.append({'id': f'{fips}-lm{j}', 'name': need(lm, 'name', f'{w}.landmarks[{j}]'), 'kind': need(lm, 'kind', f'{w}.landmarks[{j}]'),
                        'family': family(lm['kind']), 'x': e, 'z': -n,
                        'provenance': need(lm, 'provenance', f'{w}.landmarks[{j}]'), 'note': need(lm, 'note', f'{w}.landmarks[{j}]')})
        for j, an in enumerate(need(p, 'anchors', w)):
            e, n = need(an, 'world_m', f'{w}.anchors[{j}]')
            lms.append({'id': f'{fips}-an{j}', 'name': need(an, 'name', f'{w}.anchors[{j}]'), 'kind': need(an, 'kind', f'{w}.anchors[{j}]'),
                        'family': family(an['kind']), 'x': e, 'z': -n,
                        'provenance': need(an, 'provenance', f'{w}.anchors[{j}]'), 'note': need(an, 'source', f'{w}.anchors[{j}]')})
        nbs = []
        for j, bd in enumerate(need(p, 'borders', w)):
            segs = [[[e, -n] for e, n in need(sg, 'world_m', f'{w}.borders[{j}]')] for sg in need(bd, 'segments', f'{w}.borders[{j}]')]
            if not segs or any(len(sg) < 2 for sg in segs):
                raise BuildError(f'build_parishes: border {fips}|{bd["with"]} has a segment with fewer than 2 points')
            nbs.append({'id': need(bd, 'with', f'{w}.borders[{j}]'), 'segments': segs})
        out['parishes'].append({
            'id': fips, 'fips': fips, 'name': need(p, 'full_name', w), 'rings_m': rings, 'origin_m': [ox, -on],
            'map_preview': need(mp, 'preview', w + '.map'), 'map_4k': need(mp, 'path', w + '.map'),
            'map_label': need(mp, 'label', w + '.map'), 'map_fabric': need(mp, 'fabric', w + '.map'),
            'map_world': [ox + ext['left'], -(on + ext['top']), ox + ext['right'], -(on + ext['bottom'])],
            'ground': ground_of(mp, w),
            'landmarks': lms, 'neighbours': nbs, 'area_km2': need(p, 'area_km2', w)})
    ids = {p['id'] for p in out['parishes']}
    for p in out['parishes']:
        for n in p['neighbours']:
            if n['id'] not in ids:
                raise BuildError(f'build_parishes: {p["id"]} names neighbour {n["id"]!r}, not selected')
    if not out['parishes']:
        raise BuildError('build_parishes: the registry selects no parish')
    sat = need(reg, 'satellite', 'registry')
    if need(sat, 'fetched_at_build', 'registry.satellite') is not False or need(sat, 'stored', 'registry.satellite') is not False:
        raise BuildError('build_parishes: registry.satellite must say fetched_at_build false and stored false')
    usgs, mb = need(sat, 'usgs', 'registry.satellite'), need(sat, 'mapbox', 'registry.satellite')
    out['satellite'] = {'usgs': {k: need(usgs, k, 'satellite.usgs') for k in ('tiles', 'attribution', 'when_unavailable')},
                        'mapbox': {k: need(mb, k, 'satellite.mapbox') for k in ('tiles', 'attribution', 'refusal_text')},
                        'rule': need(sat, 'rule', 'registry.satellite')}
    out['honesty'] = {'outline': need(need(reg, 'provenance', 'registry'), 'outline', 'registry.provenance'),
                      'water': need(need(reg, 'water', 'registry'), 'statement', 'registry.water'),
                      'elevation': need(reg, 'elevation', 'registry'),
                      'landmarks': need(reg, 'landmarks_method', 'registry'),
                      'satellite': out['satellite']['rule']}
    labels = {p['ground']['label'] for p in out['parishes']}
    if len(labels) != 1:
        raise BuildError(f'build_parishes: parishes carry {len(labels)} different ground_tiles labels; the page shows one')
    out['honesty']['ground'] = labels.pop()
    out['source_stamp'] = need(reg, 'source_stamp', 'registry')
    return out


DATA = normalise(REG)
PARISH_STATE = 'wired'
if DATA['satellite']['mapbox']['refusal_text'] != 'Mapbox satellite: off - no token configured':
    raise BuildError('build_parishes: the Mapbox refusal text is not the contract text')

# ------------------------------------------------------ other contracts --
# INTEGRATION POINTS: FLEET (vehicles), NPC (guides), LAYERS (paths and
# stations). Each is read only when its registry exists; until then the page
# runs a named stub and says which contract is missing.
CONTRACTS = {
    'fleet': ('fleet/registry/fleet.json', 'FLEET_CONTRACT'),
    'npcs': ('npcs/registry/npcs.json', 'NPC_CONTRACT'),
    'layers': ('layers/registry/layers.json', 'LAYERS_CONTRACT'),
    'world': ('parishes/registry/world.json', 'PARISH_CONTRACT v1.4'),
    'physics': ('physics/registry/physics.json', 'PHYS_CONTRACT v1'),
    'ambient': ('ambient/registry/ambient.json', 'AMBIENT_CONTRACT v1'),
    'economy': ('economy/registry/economy.json', 'ECON_CONTRACT v1'),
}
STATES, WHY = {}, {}
# WORLD (PARISH v1.4): AUTHORED water + road cross-sections per class; the per-parish files are fetched at view time
# (each <= 600,000 B) - the page embeds only their paths and the road profiles. Fail closed on every field.
if (ROOT / 'parishes/registry/world.json').exists():
    _w = json.loads((ROOT / 'parishes/registry/world.json').read_text())
    if need(_w, 'version', 'world.json') != '1.4':
        raise BuildError(f'build_parishes: world.json version {_w["version"]} is not 1.4')
    _classes = {}
    for _c, _pf in need(need(_w, 'roads', 'world.json'), 'classes', 'world.json.roads').items():
        _sw = need(_pf, 'sidewalk_m', f'world.json.roads.classes.{_c}')
        if len(_sw) != 2:
            raise BuildError(f'build_parishes: world.json.roads.classes.{_c}.sidewalk_m is not [left, right]')
        if need(_pf, 'provenance', f'world.json.roads.classes.{_c}') != 'AUTHORED':
            raise BuildError(f'build_parishes: road profile {_c} is not AUTHORED')
        _classes[_c] = {'carriageway_m': need(_pf, 'carriageway_m', f'world.json.roads.classes.{_c}'), 'sidewalk_m': _sw,
                        'curb_height_m': need(_pf, 'curb_height_m', f'world.json.roads.classes.{_c}')}
    if sorted(_classes) != ['arterial', 'collector', 'local']:
        raise BuildError(f'build_parishes: world.json road classes are {sorted(_classes)}, not arterial/collector/local')
    _lv = need(_w, 'water_levels', 'world.json')
    WORLD = {'surface_y': need(_lv, 'surface_y_m', 'world.json.water_levels'), 'wade_max': need(_lv, 'wade_max_depth_m', 'world.json.water_levels'),
             'water_note': need(_w, 'water_note', 'world.json'), 'water_source': need(_w, 'water_source', 'world.json'),
             'roads_note': need(need(_w, 'roads', 'world.json'), 'note', 'world.json.roads'), 'stamp': need(_w, 'source_stamp', 'world.json')[:16]}
    if 'AUTHORED' not in WORLD['water_note'] or 'RECORDED' in WORLD['water_note']:
        raise BuildError('build_parishes: the world water note must legend the water AUTHORED')
    _wp = need(_w, 'parishes', 'world.json')
    for _p in DATA['parishes']:
        _e = need(_wp, _p['id'], 'world.json.parishes')
        _st = need(need(REG['parishes'][_p['id']], 'map', _p['id']), 'streets', _p['id'] + '.map')
        _p['world'] = need(_e, 'path', f'world.json.parishes.{_p["id"]}')
        _p['roads'] = {'path': need(_st, 'path', _p['id'] + '.map.streets'), 'classes': _classes}
    DATA['honesty']['water_world'] = WORLD['water_note']
    DATA['honesty']['roads'] = WORLD['roads_note']
    DATA['world'] = {'surface_y': WORLD['surface_y'], 'wade_max': WORLD['wade_max']}
    STATES['world'] = 'wired'
else:
    WORLD = None
    DATA['world'] = None
    STATES['world'], WHY['world'] = 'stub', 'parishes/registry/world.json is not built (PARISH v1.4)'
# BEGIN WORLDS w13 plots: FIELDS' AUTHORED plots (seasons/registry/seasons.json) of this page's region stay free of
# generated buildings, trees and lamps - the page's buildChunk drops fabric whose footprint meets a plot bed. Fail closed:
# the registry, every plot field and every plot's region on this page are required (named errors, no defaults).
_SEA = ROOT / 'seasons/registry/seasons.json'
if not _SEA.exists():
    raise BuildError('build_parishes: seasons/registry/seasons.json is missing (WORLDS keeps FIELDS plot cells free of generated buildings)')
_sea_region = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'louisiana'
_ids = {p['id'] for p in DATA['parishes']}
DATA['plots_clear'] = []
for _f, _w in sorted(need(json.loads(_SEA.read_text()), 'plots', 'seasons.json').items()):
    if need(_w, 'region', f'seasons.json plots.{_f}') != _sea_region:
        continue
    if _f not in _ids:
        raise BuildError(f'build_parishes: seasons.json plots.{_f} ({_sea_region}) names a region this page does not hold')
    for _q in need(_w, 'plots', f'seasons.json plots.{_f}'):
        _sz = need(_q, 'size_m', f'seasons.json plot in {_f}')
        if len(_sz) != 2 or min(_sz) <= 0:
            raise BuildError(f'build_parishes: seasons.json plot {_q.get("id")} size_m must be two positive metres')
        DATA['plots_clear'].append([need(_q, 'id', f'seasons.json plot in {_f}'), _f, need(_q, 'x', _q['id']), need(_q, 'z', _q['id']), _sz[0], _sz[1]])
if not DATA['plots_clear']:
    raise BuildError(f'build_parishes: seasons.json holds no {_sea_region} plots for this page')
# END WORLDS w13 plots
# PHYS (PHYS_CONTRACT v1): physics/registry/physics.json embedded verbatim, physkit pasted into the module
if (ROOT / 'physics/registry/physics.json').exists() and (HERE / 'physkit.py').exists():
    from physkit import phys_inline  # noqa: E402
    PHYS_REG_TEXT = (ROOT / 'physics/registry/physics.json').read_text()
    _ph = json.loads(PHYS_REG_TEXT)
    if need(_ph, 'pack', 'physics.json') != 'physics':
        raise BuildError('build_parishes: physics.json is not the physics pack')
    if need(need(need(_ph, 'coeffs', 'physics.json'), 'world', 'physics.json.coeffs'), 'gravity', 'physics.json.coeffs.world')['value'] != 9.81:
        raise BuildError('build_parishes: physics gravity is not 9.81 m/s^2')
    DATA['honesty']['physics'] = need(_ph, 'honesty', 'physics.json')
    PHYS_BLOCK = phys_inline() + '\nconst PHYS_ON = true;\n'
    PHYS_EMBED = '<script type="application/json" id="physics-registry">' + PHYS_REG_TEXT.replace('</', '<\\/') + '</script>'
    STATES['physics'] = 'wired'
else:
    PHYS_BLOCK, PHYS_EMBED = 'const PHYS_ON = false;\n', ''
# BEGIN ELEV w14 relief (ELEV·Terrain & Elevation): web/terrainkit.py pasted after physkit; AUTHORED ground relief
# (knolls in park districts, levee banks beside AUTHORED channels) on a 10 m lattice that the land mesh, the walker
# (physkit ground), vehicles (fleet ground adapter) and building/tree/lamp bases all read - nothing floats or sinks,
# the water keeps its level. No elevation dataset is held for these worlds, so the relief is AUTHORED, never "real
# elevation". Page switch: ?relief=off draws the flat 0 m world.
from terrainkit import terrain_inline  # noqa: E402
ELEV_WORLD = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
# RECORDED (ELEV_CONTRACT v1, GEO): USGS 3DEP 1 arc-second cell means from elevation/ (public domain), FETCHED by the
# page (never embedded) and sampled with terrainDem - the JS twin of elevation/sample.py (tested against its pins).
# LEAD decision 09:37: heights shown RELATIVE to the median RECORDED land height of this world's outlines, water planes
# unchanged, land never drawn below its water plane; None cells fall back to AUTHORED relief and are counted.
_EREG = json.loads((ROOT / 'elevation/registry/elevation.json').read_text())
_ER = 'bayarea' if ELEV_WORLD == 'bay' else 'parishes'
_EG = need(need(_EREG, 'grids', 'elevation.json'), _ER, 'elevation.json#grids')
_EE = need(_EG, 'encoding', f'elevation.json#grids.{_ER}')
if need(_EREG, 'provenance', 'elevation.json') != 'RECORDED':
    raise BuildError('build_parishes: elevation.json is not RECORDED')
if not (ROOT / 'elevation/vendor' / need(_EG, 'file', 'elevation grid')).exists():
    raise BuildError(f'build_parishes: the RECORDED elevation grid elevation/vendor/{_EG["file"]} is missing')
_ECAP = 12.0 if ELEV_WORLD == 'bay' else 3.0   # AUTHORED clamp: metres above the median drawn at most
DATA['relief'] = {
    'mode': 'RECORDED', 'world': ELEV_WORLD, 'switch': 'relief=on', 'cell_m': 10, 'patch_r_m': 400, 'lift_m': 0.03,
    'max_slope': 0.25 if ELEV_WORLD == 'bay' else 0.15, 'cap_m': _ECAP,   # Bay: RECORDED 3DEP cell-mean gradients reach 0.168 within 2.5 km of the Oakland campus (node, 09:47, before any Bay relief row ran); parish 0.15 (run 2: 0.140)
    'ref_step_m': 100, 'ref_r_m': 1500,
    'legend': ('Ground relief: USGS 3DEP (RECORDED), shown relative to local median land; water level AUTHORED. '
               f'The median is of RECORDED land heights within 1.5 km of where you stood when the grid arrived (sampled every 100 m, then fixed); heights are '
               f'~150-185 m cell means (levees and street grades finer than a cell are not shown as measured), clamped to '
               f'0-{_ECAP:g} m above the median (lower land is drawn at the median, never below its water plane) and '
               f'flattened to street level near meshed streets, landmarks, stations and plots (AUTHORED); cells with no '
               f'RECORDED height use AUTHORED knolls and levees (counted). ' + need(need(_EREG, 'attribution', 'elevation.json'), 'text', 'attribution')),
    'note': 'AUTHORED relief - procedural knolls in park districts and levee banks beside AUTHORED channels; not real elevation',
    'dem': {'path': 'elevation/vendor/' + _EG['file'], 'sha256': need(_EG, 'sha256', 'elevation grid'),
            'w_arcsec': _EG['bounds_arcsec']['w'], 'n_arcsec': _EG['bounds_arcsec']['n'], 'cell_arcsec': need(_EG, 'cell_arcsec', 'grid'),
            'rows': need(_EG, 'rows', 'grid'), 'cols': need(_EG, 'cols', 'grid'), 'nodata': need(_EE, 'nodata_value', 'encoding'),
            'scale_m': need(_EE, 'scale_m', 'encoding'), 'offset_m': need(_EE, 'offset_m', 'encoding'), 'R_m': need(REG['frames'], 'R_m', 'frames'),
            'source': 'elevation/registry/elevation.json#grids.' + _ER + ' (USGS 3DEP 1 arc-second, public domain)',
            'origin': need(need(REG['frames'], 'world', 'frames'), 'origin', 'frames.world')},
    'knoll': ({'r': [90, 130], 'peak': [3.0, 6.0]} if ELEV_WORLD == 'bay' else {'r': [45, 80], 'peak': [0.8, 1.6]}),
    'levee': {'toe0': 3, 'crest': 16, 'toe1': 40, 'peak': 0.8 if ELEV_WORLD == 'bay' else 1.0, 'kinds': ['bayou', 'canal', 'stream']},
    # fades to 0 near what stands at 0 m; each width >= 10 x the tallest relief it cuts (smoothstep slope <= 0.15)
    'fade_m': ({'kerb': [3, 133], 'landmark': [50, 180], 'plot': [4, 134], 'station': [20, 150]} if ELEV_WORLD == 'bay'
               else {'kerb': [3, 33], 'landmark': [50, 80], 'plot': [4, 34], 'station': [20, 50]}),
}
PHYS_BLOCK = PHYS_BLOCK + '\n' + terrain_inline() + '\n'
# END ELEV w14 relief
# DEEP (wave 9): underwater regions (web/deepkit.py; underwater/registry/underwater.json is FETCHED on the first
# Dive/ROV press, never embedded: page weight and the overview are unchanged). AUTHORED depths; game camera only.
if (ROOT / 'underwater/registry/underwater.json').exists() and (HERE / 'deepkit.py').exists():
    from deepkit import DEEP_CSS, deep_inline, deep_panel_html, DEEP_I18N_KEYS  # noqa: E402
    DEEP_WORLD = 'parishes'   # the underwater.json world these pages draw (a world target may override it)
    DEEP_BLOCK = deep_inline() + f'\nconst DEEP_ON = true, DEEP_WORLD = {DEEP_WORLD!r};\n'
    DEEP_EMBED, DEEP_PANEL = f'<style id="deep-css">{DEEP_CSS}</style>', deep_panel_html(TS)
else:
    DEEP_BLOCK, DEEP_EMBED, DEEP_PANEL, DEEP_I18N_KEYS = 'const DEEP_ON = false, DEEP_WORLD = null;\n', '', '', []
    STATES['physics'], WHY['physics'] = 'stub', 'physics/registry/physics.json or web/physkit.py is not built'
# AMBIENT (AMBIENT_CONTRACT v1): registry data + the kit in the module; mounted by the Living world button
if (ROOT / 'ambient/registry/ambient.json').exists() and (HERE / 'ambientkit.py').exists():
    from ambientkit import AMBIENT_JS_INLINE, ambient_data  # noqa: E402
    _amb = ambient_data()
    DATA['honesty']['ambient'] = need(need(_amb, 'honesty', 'ambient_data'), 'page_line', 'ambient_data.honesty')
    # the kit's animal step keeps a LOCAL `mode`; the page's REVIEW check forbids any bare `mode = ` in the module
    # (only applyMode sets the page's mode), so the local is renamed here - exactly 8 sites, fail closed otherwise
    _amb_js, _n_mode = re.subn(r'(?<![.\w])mode\b(?!\s*:)', 'ambMode', AMBIENT_JS_INLINE)
    if _n_mode != 8:
        raise BuildError(f'build_parishes: ambientkit has {_n_mode} bare `mode` sites, expected 8 (the local rename no longer fits)')
    AMB_BLOCK = _amb_js + '\nconst AMB_DATA = ' + json.dumps(_amb, sort_keys=True, ensure_ascii=False).replace('</', '<\\/') + ';\n'
    STATES['ambient'] = 'wired'
else:
    AMB_BLOCK = 'const AMB_DATA = null;\n'
    STATES['ambient'], WHY['ambient'] = 'stub', 'ambient/registry/ambient.json or web/ambientkit.py is not built'
# ECON (ECON_CONTRACT v1): the play-coin panel shell + its script after the main module (local state only)
if (ROOT / 'economy/registry/economy.json').exists() and (HERE / 'econkit.py').exists():
    from econkit import ECON_CSS, econ_panel_html, econ_js  # noqa: E402
    ECON_PANEL, ECON_SCRIPT, ECON_CSS_BLOCK = econ_panel_html(), econ_js('all'), f'<style>{ECON_CSS}</style>'
    STATES['economy'] = 'wired'
else:
    ECON_PANEL = ECON_SCRIPT = ECON_CSS_BLOCK = ''
    STATES['economy'], WHY['economy'] = 'stub', 'economy/registry/economy.json or web/econkit.py is not built'
# FLEET: fleet/registry/fleet.json embedded verbatim, driven by web/fleetkit.py (FLEET_CONTRACT v1)
if (ROOT / 'fleet/registry/fleet.json').exists():
    from fleetkit import fleet_inline  # noqa: E402
    FLEET_REG = json.loads((ROOT / 'fleet/registry/fleet.json').read_text())
    for _k in ('families', 'fleet', 'honesty', 'counts'):
        need(FLEET_REG, _k, 'fleet/registry/fleet.json')
    FLEET_INLINE = fleet_inline()
    STATES['fleet'] = 'wired'
else:
    FLEET_REG, FLEET_INLINE = None, ''
    STATES['fleet'], WHY['fleet'] = 'stub', 'fleet/registry/fleet.json is not built'
# NPC: the registry's places are STUB (no coordinates) until parishes + layers both land in npcs/build.py
if (ROOT / 'npcs/registry/npcs.json').exists():
    _npc = json.loads((ROOT / 'npcs/registry/npcs.json').read_text())
    if need(_npc, 'places_status', 'npcs/registry/npcs.json') == 'PARISH+LAYERS':
        from npckit import NPC_JS_INLINE, NPC_CSS, npc_data  # noqa: E402
        NPC_DATA = {'npcs': [], 'places': {}, 'honesty': None}
        for _p in DATA['parishes']:
            _d = npc_data(_p['id'])
            # npckit renders honesty.scripted in the dialogue footer: pass the whole object, scripted required
            NPC_DATA['honesty'] = need(_d, 'honesty', 'npc_data')
            need(NPC_DATA['honesty'], 'scripted', 'npc_data.honesty')
            for _pid, _pl in need(_d, 'places', 'npc_data').items():
                _e, _n = need(_pl, 'world_m', f'npc place {_pid}')
                NPC_DATA['places'][_pid] = [_e, -_n]
            NPC_DATA['npcs'] += need(_d, 'npcs', 'npc_data')
        STATES['npcs'] = 'wired'
        NPC_CSS_BLOCK = f'<style>{NPC_CSS}</style>'
    else:
        NPC_DATA, NPC_JS_INLINE, NPC_CSS_BLOCK = None, '', ''
        STATES['npcs'], WHY['npcs'] = 'stub', f'npcs/registry places_status is {_npc["places_status"]}: NPC homes carry no coordinates yet'
else:
    NPC_DATA, NPC_JS_INLINE, NPC_CSS_BLOCK = None, '', ''
    STATES['npcs'], WHY['npcs'] = 'stub', 'npcs/registry/npcs.json is not built'
# LAYERS: web/pathkit.py path_data(fips) must resolve for every parish, or the layer stays a named stub
if (ROOT / 'layers/registry/layers.json').exists() and (HERE / 'pathkit.py').exists():
    # fail closed: a parish pathkit cannot resolve stops the build by name
    import pathkit  # noqa: E402
    PATHS = {}
    for _p in DATA['parishes']:
        _d = pathkit.path_data(_p['id'])
        for _st in need(_d, 'stations', f'pathkit.path_data({_p["id"]})'):
            for _k in ('id', 'layer', 'title', 'world_m', 'treasure', 'provenance'):
                need(_st, _k, f'layers station {_st.get("id")}')
        PATHS[_p['id']] = _d
    STATES['layers'] = 'wired'
    PATH_CSS_BLOCK, PATH_SCRIPT = f'<style>{pathkit.PATH_CSS}</style>', f'<script>{pathkit.PATH_JS}</script>'
else:
    PATHS, PATH_CSS_BLOCK, PATH_SCRIPT = {}, '', ''
    STATES['layers'], WHY['layers'] = 'stub', 'layers/registry/layers.json is not built'
# REACTOR: the Holodeck live view (web/reactorkit.py, REACTOR_CONTRACT (scratchpad)). Off by default; the SDK loads only
# on Connect and never sees a key. The bridge sends the parish name shown in #where and a still of the world canvas.
if (ROOT / 'reactor/registry/reactor.json').exists() and (HERE / 'reactorkit.py').exists():
    import reactorkit  # noqa: E402
    RK_IMPORTS, RK_CSS_BLOCK = reactorkit.reactor_import_entries('./'), f'<style>{reactorkit.REACTOR_CSS}</style>'
    RK_PANEL = reactorkit.reactor_panel('./') + '''<script data-rk-bridge>(function(){
var w = document.getElementById('where'), v = document.getElementById('view');
function put(){ if (window.ReactorKit && w) ReactorKit.setContext({place: w.textContent.trim().slice(0, 80)}); }
if (w) new MutationObserver(put).observe(w, {childList: true, characterData: true, subtree: true});
put();
if (window.ReactorKit && v) ReactorKit.setReferenceImage(function(){ return new Promise(function(res){
  requestAnimationFrame(function(){ v.toBlob(res, 'image/jpeg', 0.85); }); }); });
})();</script>'''
else:
    RK_IMPORTS, RK_CSS_BLOCK, RK_PANEL = '', '', ''


# ----------------------------------------------------------------- quests --
QUEST_SCRIPT, QUEST_CSS_BLOCK, QUEST_STATE, QUEST_ROWS = '', '', 'pending', []
qreg_path = ROOT / 'quests/registry/quests.json'
if qreg_path.exists() and (HERE / 'questkit.py').exists():
    _allq = json.loads(qreg_path.read_text())['quests']
    QIDS = {q['id'] for q in _allq}
    pq = [q for q in _allq if q['world'].startswith('parish:')]
    if pq:
        from questkit import QUEST_CSS, quest_js, egg_attr, quest_attr  # noqa: E402
        pids = {p['id'] for p in DATA['parishes']}
        for q in pq:
            pid = q['world'].split(':', 1)[1]
            if pid not in pids:
                raise BuildError(f'build_parishes: quest {q["id"]} names parish {pid!r}, not in the parish registry')
            # finds the world fires by play (arrive, landmark, guide, station) get no click-to-find button
            if re.match(r'treasure-(parish-\d+-(arrive|lm-.+)|guide-\d+|station-.+)$', q['id']):
                continue
            attr = egg_attr(q['id']) if q['kind'] in ('treasure', 'egg') else quest_attr(q['id'])
            QUEST_ROWS.append(f'<li><button type="button" class="tc-btn tc-btn-ghost" data-parish="{esc(pid)}" {attr}>'
                              f'{esc(q["title"])}</button> <span class="help">{esc(q["hint"])}</span></li>')
        QUEST_SCRIPT = quest_js('parishes')
        QUEST_CSS_BLOCK = f'<style>{QUEST_CSS}</style>'
        QUEST_STATE = 'wired'

# the quest finds the world triggers (LAYERS_CONTRACT): only ids the quest
# registry holds are wired; every landmark treasure must name a landmark here
def slug(name):
    return '-'.join(''.join(c.lower() if c.isalnum() else ' ' for c in name).split())


FINDS = {'arrive': {}, 'border': {}, 'landmark': {}, 'ride': {}}
if QUEST_STATE == 'wired':
    for p in DATA['parishes']:
        k = f'treasure-parish-{p["id"]}-arrive'
        if k in QIDS:
            FINDS['arrive'][p['id']] = k
        for lm in p['landmarks']:
            k = f'treasure-parish-{p["id"]}-lm-{slug(lm["name"])}'
            if k in QIDS:
                FINDS['landmark'][lm['id']] = k
        for n in p['neighbours']:
            a, b = sorted((p['id'], n['id']))
            k = f'treasure-border-{a}-{b}'
            if k in QIDS:
                FINDS['border'][f'{a}|{b}'] = k
    for m in ('land', 'water'):
        if f'treasure-ride-{m}' in QIDS:
            FINDS['ride'][m] = f'treasure-ride-{m}'
    _lmq = {q for q in QIDS if q.startswith('treasure-parish-') and '-lm-' in q}
    _orph = sorted(_lmq - set(FINDS['landmark'].values()))
    if _orph:
        raise BuildError(f'build_parishes: landmark treasures with no landmark in the parish registry: {_orph}')

# ------------------------------------------------------------------- html --
n_par = len(DATA['parishes'])
n_lm = sum(len(p['landmarks']) for p in DATA['parishes'])
n_border = sum(len(p['neighbours']) for p in DATA['parishes']) // 2
stub_banner = ''
pending_rows = ''.join(
    f'<li data-contract="{k}" data-state="{STATES[k]}"><b>{esc(k)}</b>: '
    + (f'{TS("parishes.wired")} <code>{esc(CONTRACTS[k][0])}</code>' if STATES[k] == 'wired'
       else f'{TS("parishes.missing")} <code>{esc(CONTRACTS[k][1])}</code> <span class="help" data-why>{esc(WHY[k])}</span>') + '</li>'
    for k in CONTRACTS)
lm_rows = ''.join(
    f'<li data-landmark="{esc(lm["id"])}"><b>{esc(lm["name"])}</b> <span class="prov tc-badge tc-badge-muted">{esc(lm["provenance"])}</span> '
    f'<span class="help">{esc(lm["note"])}</span> <span class="help">({esc(p["name"])})</span></li>'
    for p in DATA['parishes'] for lm in p['landmarks'])
quest_block = (f'<ul class="quests">{"".join(QUEST_ROWS)}</ul><div data-tc-questlog></div>' if QUEST_STATE == 'wired'
               else f'<p class="none" data-quests-pending>{TS("parishes.quests_pending")}</p>')
# wave 7: the world legend next to the 3D view - every line quoted from its registry (AUTHORED water, road
# cross-sections, arcade physics, ambience), plus the page's own crash/water help (i18n)
_wl = [(k, DATA['honesty'][k]) for k in ('water_world', 'roads', 'physics', 'ambient') if k in DATA['honesty']]
world_legend = ('<ul class="help" data-world-legend>' + ''.join(f'<li data-legend="{esc(k)}" lang="en">{esc(v)}</li>' for k, v in _wl)
                + f'<li data-legend="help">{TS("parishes.world.help")}</li></ul>')
# BEGIN ELEV w14 legend: 'relief: AUTHORED' next to the 3D view (the page un-hides it when the relief is on, and hides the
# flat-0 m line then; ?relief=off keeps the flat line)
if world_legend.count('<li data-legend="help">') != 1:
    raise BuildError('build_parishes: ELEV legend anchor <li data-legend="help"> must occur exactly once')
world_legend = world_legend.replace('<li data-legend="help">', f'<li data-legend="relief" lang="en" hidden>{esc(DATA["relief"]["legend"])}</li><li data-legend="help">', 1)   # NEEDS lead: switch to TS("elev.legend.authored") (8 locales) once test_parishes [i18n] counts elev.* keys
# END ELEV w14 legend
honesty_rows = ''.join(f'<li data-honesty-key="{esc(k)}">{esc(v)}</li>' for k, v in sorted(DATA['honesty'].items()))
embedded = json.dumps(DATA, sort_keys=True, ensure_ascii=False).replace('</', '<\\/')
finds_embedded = json.dumps(FINDS, sort_keys=True)
npcs_embedded = json.dumps(NPC_DATA, sort_keys=True, ensure_ascii=False).replace('</', '<\\/')
# pathkit's labels in every locale (pathkit.path_labels, QUESTS-owned path.* keys; fails closed)
PATH_LABELS_BY_LOC = {}
if PATHS:
    for _f in sorted((ROOT / 'i18n/locales').glob('*.json')):
        _c = json.loads(_f.read_text(encoding='utf-8'))
        PATH_LABELS_BY_LOC[_c['locale']] = pathkit.path_labels(_c['strings'])
pathlabels_embedded = json.dumps(PATH_LABELS_BY_LOC, sort_keys=True, ensure_ascii=False).replace('</', '<\\/')
paths_embedded = json.dumps(PATHS, sort_keys=True, ensure_ascii=False).replace('</', '<\\/')
fleet_embedded = json.dumps(FLEET_REG, sort_keys=True, ensure_ascii=False).replace('</', '<\\/') if FLEET_REG else 'null'
FLEET_HONESTY = esc(FLEET_REG['honesty']) if FLEET_REG else ''
JS_KEYS = ['parishes.mode.walk', 'parishes.mode.drive', 'parishes.mode.boat', 'parishes.mode.overview',
           'parishes.border', 'parishes.ground', 'parishes.sat.usgs', 'parishes.sat.failed',
           'parishes.boat.nowater', 'parishes.boat.noland', 'parishes.stub_vehicle']
# the NPC kit's own dialogue keys (npc.*, NPC-owned, all 8 locales) travel in this page's run-time catalogue
if NPC_DATA is not None:
    from npckit import NPC_I18N_KEYS  # noqa: E402
    JS_KEYS += list(NPC_I18N_KEYS)
JS_KEYS += list(DEEP_I18N_KEYS)   # DEEP (wave 9): the kit's HUD/refusal text at run time
_USED.update(JS_KEYS)

JS = r'''
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/addons/gltf/GLTFLoader.js';
''' + CORE + '\n' + FLEET_INLINE + '\n' + NPC_JS_INLINE + '\n' + PHYS_BLOCK + '\n' + DEEP_BLOCK + '\n' + AMB_BLOCK + r'''
const D = JSON.parse(document.getElementById('parishes-data').textContent);
const I18N = JSON.parse(document.getElementById('parishes-i18n').textContent);
function pickLocale() {
  const q = new URLSearchParams(location.search).get('lang');
  if (q && Object.hasOwn(I18N, q)) return q;
  const prefs = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || 'en'];
  for (const n of prefs) { const c = String(n).slice(0, 2).toLowerCase(); if (Object.hasOwn(I18N, c)) return c; }
  return 'en';
}
const LOC = pickLocale();
function tr(k) {
  const s = I18N[LOC].strings[k];
  if (typeof s !== 'string') throw new Error(`parishes i18n: locale ${LOC} has no ${k}`);
  return s;
}
document.documentElement.lang = LOC;
document.documentElement.dir = I18N[LOC].dir;
for (const el of document.querySelectorAll('[data-i18n]')) el.textContent = tr(el.dataset.i18n);
for (const el of document.querySelectorAll('[data-i18n-aria]')) el.setAttribute('aria-label', tr(el.dataset.i18nAria));

/* Declared once; web/eval_parishes.mjs holds the views to targets. */
const CHUNK_M = 250, RADIUS = 3, CELL = 25, BUILD_PER_FRAME = 3;
const STREAM_M = 1500;                 // a neighbour streams in when its shared border is this close
const CAP = { block: 6000, tree: 4000, lamp: 2500, marker: 64, lm: 64 };
const PACE = { walk: 1.6, run: 6, drive: 14, boat: 8 };   // m/s, AUTHORED
const EYE = { walk: 1.7, drive: 1.4, boat: 1.2, overview: 0 };
const SEED = 20260928;

const stage = document.getElementById('stage');
const canvas = document.getElementById('view');
/* alpha: the sky is the canvas's CSS gradient (#view), so the sky costs no draw call (wave 6) */
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true, powerPreference: 'high-performance' });
const BASE_PR = Math.min(window.devicePixelRatio, 1.25);
/* OVERVIEW_PR: the overview renders at 0.6 of the walk resolution. DIAG (scale 1 vs 0.6, Orleans overview median):
   5b 33.3 vs 33.3 ms; wave 6 run 1 49.9 vs 50.0 ms; wave 6 run 2 (with the draped ground texture) 49.9 vs 33.3 ms.
   Scale 1 WAS slower once the ground is textured, so 0.6 stays (declared in web/eval_parishes.mjs). */
const OVERVIEW_PR = 0.6;
let prScale = 1;
function applyPR(k) { prScale = k; renderer.setPixelRatio(BASE_PR * k); resize(); }
renderer.setPixelRatio(BASE_PR);
const scene = new THREE.Scene();
/* atmosphere (wave 6, AUTHORED): the sky gradient is CSS behind a transparent canvas (no draw call); the fog is the
   gradient's horizon colour, so far ground melts into the sky; the overview keeps its water-coloured clear */
const HORIZON = 0xD3DFE3;
const SKY_BG = null, WATER_BG = new THREE.Color(0x3E6E8E);
renderer.setClearColor(HORIZON, 0);
const SKY = [[0x6E9BC3, 0], [0x9DBDD6, 30], [0xC4D6E0, 46], [HORIZON, 52], [HORIZON, 100]];   // zenith -> horizon, % of the view height
canvas.style.backgroundImage = 'linear-gradient(180deg,' + SKY.map(([c, p]) => '#' + c.toString(16).padStart(6, '0') + ' ' + p + '%').join(',') + ')';
scene.background = SKY_BG;
scene.fog = new THREE.Fog(HORIZON, 700, 4200);
const camera = new THREE.PerspectiveCamera(62, 1, 0.3, 60000);
const hemi = new THREE.HemisphereLight(0xdde9f7, 0x5a5040, 0.95); scene.add(hemi);
/* sun direction: an AUTHORED mid-afternoon sun from the south-west, low enough that facades read as planes */
const SUN = new THREE.Vector3(-0.55, 0.62, 0.56).normalize();
const sun = new THREE.DirectionalLight(0xfff0d6, 1.75); sun.position.copy(SUN); scene.add(sun);
/* wave 8 (ENV): the land is FLAT (every vertex y = 0, normal +y), so its Lambert light is ONE constant: the hemisphere's
   sky term + the sun times max(0, sun.y), over PI (three r160 BRDF_Lambert, physically based light units). It is baked
   into an unlit land material: the same pixels for a fraction of the per-pixel cost (w7 run 4: the overview was bound
   by the land's fragments - 50 ms with the land, 33.4 without). Buildings, roads and water keep their lit materials. */
const FLAT_LIGHT = new THREE.Color().copy(hemi.color).multiplyScalar(hemi.intensity).add(new THREE.Color().copy(sun.color).multiplyScalar(sun.intensity * Math.max(0, SUN.y))).multiplyScalar(1 / Math.PI);
const lam = (c) => new THREE.MeshLambertMaterial({ color: c });
const matWater = new THREE.MeshLambertMaterial({ color: 0x3E6E8E, emissive: 0x9FC4DC, emissiveIntensity: 0.06 }), matBlock = lam(0xB9AE9C), matTree = new THREE.MeshLambertMaterial({ color: 0x3F6B3A, side: THREE.DoubleSide }), matMark = lam(0xE8A33D), matLm = lam(0xD8D2C4);
const LAND = [0xA7B58C, 0x9FB08F, 0xB1B790, 0x98A987];

const PAR = new Map(D.parishes.map((p, i) => {
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (const r of p.rings_m) for (const [x, z] of r) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
  return [p.id, Object.assign({}, p, { idx: i, bbox: [x0, z0, x1, z1] })];
}));
function inRing(r, x, z) {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [xi, zi] = r[i], [xj, zj] = r[j];
    if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c;
  }
  return c;
}
function inParish(p, x, z) {
  const b = p.bbox; if (x < b[0] || x > b[2] || z < b[1] || z > b[3]) return false;
  let c = false; for (const r of p.rings_m) if (inRing(r, x, z)) c = !c; return c;
}
/* land or water: the ground under a point is the parish that holds it, or water */
function parishAt(x, z) { for (const p of PAR.values()) if (inParish(p, x, z)) return p; return null; }
function segDist(px, pz, [ax, az], [bx, bz]) {
  const dx = bx - ax, dz = bz - az, L = dx * dx + dz * dz;
  const t = L ? Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / L)) : 0;
  return Math.hypot(px - ax - t * dx, pz - az - t * dz);
}
function longest(segs) { let b = segs[0], bl = -1; for (const sg of segs) { let l = 0; for (let i = 1; i < sg.length; i++) l += Math.hypot(sg[i][0] - sg[i - 1][0], sg[i][1] - sg[i - 1][1]); if (l > bl) { bl = l; b = sg; } } return b; }
function lineDist(x, z, pts) { let d = Infinity; for (let i = 1; i < pts.length; i++) d = Math.min(d, segDist(x, z, pts[i - 1], pts[i])); return d; }

/* BEGIN ELEV w14 relief (web/terrainkit.py): one AUTHORED height field, sampled on a 10 m lattice, is what the land
   mesh draws (a displaced patch merged INTO each parish's land mesh near the eye: no extra draw call) and what the
   walker, vehicles and building/tree/lamp bases stand on. Relief is 0 on water banks, meshed kerbs, landmarks, plots
   and stations, so everything that stands at 0 m still stands on the ground; the water keeps its level. */
let ELEV_ST = null;
function elevState() {
  if (ELEV_ST) return ELEV_ST;
  const R = D.relief, on = /[?&]relief=on\b/.test(location.search);   // default OFF (the eval 'ground' row holds the flat world); ?relief=on
  const K = R.knoll, LV = R.levee, F = R.fade_m, kinds = new Set(LV.kinds);
  const knolls = (x, z) => {
    if (landUse(x, z) !== 'park') return [];
    const a = Math.floor(x / DISTRICT_M), b = Math.floor(z / DISTRICT_M);
    const hx = wildsHash(a, b, SEED, 21), hz = wildsHash(a, b, SEED, 22), hr = wildsHash(a, b, SEED, 23), hp = wildsHash(a, b, SEED, 24);
    return [{ x: (a + 0.35 + 0.3 * hx) * DISTRICT_M, z: (b + 0.35 + 0.3 * hz) * DISTRICT_M, r: K.r[0] + (K.r[1] - K.r[0]) * hr, peak: K.peak[0] + (K.peak[1] - K.peak[0]) * hp }];
  };
  const levees = (x, z) => {
    let d = Infinity;
    for (const id of loaded) {
      const net = waterNet.get(id); if (!net) continue;
      if (!net.elevSeg) {   // bank segments of AUTHORED channels, bucketed by 64 m (built once per loaded water net)
        const bk = new Map();
        for (const f of net.feats) if (kinds.has(f.kind)) for (let i = 0, j = f.ring.length - 1; i < f.ring.length; j = i++) {
          const s = [f.ring[j][0], f.ring[j][1], f.ring[i][0], f.ring[i][1]], m = LV.toe1;
          for (let bx = Math.floor((Math.min(s[0], s[2]) - m) / 64); bx <= Math.floor((Math.max(s[0], s[2]) + m) / 64); bx++)
            for (let bz = Math.floor((Math.min(s[1], s[3]) - m) / 64); bz <= Math.floor((Math.max(s[1], s[3]) + m) / 64); bz++) { const k = bx + ',' + bz; if (!bk.has(k)) bk.set(k, []); bk.get(k).push(s); }
        }
        net.elevSeg = bk;
      }
      const list = net.elevSeg.get(Math.floor(x / 64) + ',' + Math.floor(z / 64)); if (!list) continue;
      for (const s of list) d = Math.min(d, segDist(x, z, [s[0], s[1]], [s[2], s[3]]));
    }
    return d < LV.toe1 ? [{ d, spec: LV }] : [];
  };
  const sm = (e0, e1, v) => terrainSmooth(e0, e1, v);
  const fade = (x, z) => {
    if (!parishAt(x, z) || inWaterAt(x, z)) return 0;
    let f = 1;
    const rn = roadNear(x, z, F.kerb[1] + 30); if (rn) f = Math.min(f, sm(F.kerb[0], F.kerb[1], rn.edge));
    for (const id of loaded) { const P = PAR.get(id); for (const l of P.landmarks) { const dd = Math.hypot(l.x - x, l.z - z); if (dd < F.landmark[1]) f = Math.min(f, sm(F.landmark[0], F.landmark[1], dd)); }
      if (PATHS[id]) for (const st of PATHS[id].stations) { const dd = Math.hypot(st.world_m[0] - x, -st.world_m[1] - z); if (dd < F.station[1]) f = Math.min(f, sm(F.station[0], F.station[1], dd)); } }
    for (const p of PLOTS) { const dd = Math.max(Math.abs(x - p.x) - p.hw, Math.abs(z - p.z) - p.hd); if (dd < F.plot[1]) f = Math.min(f, sm(F.plot[0], F.plot[1], dd)); }
    return f;
  };
  const authored = terrainAuthored({ note: R.note, floor: 0, fade, knolls, levees });
  /* RECORDED: 0 until the grid has loaded; then fade x clamp(3DEP - median, 0, cap); a None cell -> AUTHORED (counted) */
  const rec = { height: (x, z) => { const S = ELEV_ST; if (!S.dem) return S.demFailed ? authored.height(x, z) : 0; const f = fade(x, z); if (f <= 0) return 0;
    const h = S.dem.height(x, z); if (h === null) { S.none++; return authored.height(x, z); } S.rec++; return f * Math.max(0, Math.min(R.cap_m, h - S.ref)); }, provenance: 'RECORDED', source: R.dem.source };
  const sampler = on ? rec : { height: () => 0, provenance: 'AUTHORED', source: 'flat 0 m (relief off)' };
  const lat = terrainLattice(sampler, R.cell_m, 400000);
  const sun = new THREE.Vector3().copy(SUN);
  for (const el of document.querySelectorAll('[data-legend="relief"]')) el.hidden = !on;
  for (const el of document.querySelectorAll('[data-no-elevation]')) el.hidden = on;
  ELEV_ST = { dem: null, demFailed: null, ref: null, refN: 0, none: 0, rec: 0, R, on, lat, sampler, ver: '', cellKey: '', quads: 0, verts: 0, rebuilds: 0, ms: 0, sun, uSun: { value: sun } };
  if (on) elevLoadDem();
  return ELEV_ST;
}
/* fetch the RECORDED grid (gzip, sha256-pinned), decompress in the browser, fix the reference, restart the relief */
function elevLoadDem() {
  const E = ELEV_ST, M = E.R.dem;
  fetch('../' + M.path).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(async (gz) => {
    const hex = [...new Uint8Array(await crypto.subtle.digest('SHA-256', gz))].map((b) => b.toString(16).padStart(2, '0')).join('');
    if (hex !== M.sha256) throw new Error('sha256 ' + hex.slice(0, 16) + ' is not the pinned grid');
    const raw = new Uint8Array(await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    const dem = terrainDem(M, raw, M.origin), hs = [];
    /* run 3 (Bay): a whole-county median (183 m) left the Oakland flats flat - the reference is LOCAL: land within ref_r_m of the eye */
    const st = E.R.ref_step_m, rr = E.R.ref_r_m, cx = Math.round(eye.x / st) * st, cz = Math.round(eye.z / st) * st;
    for (let x = cx - rr; x <= cx + rr; x += st) for (let z = cz - rr; z <= cz + rr; z += st) {
      if ((x - cx) ** 2 + (z - cz) ** 2 > rr * rr) continue; const p = parishAt(x, z); if (!p || !loaded.has(p.id) || inWaterAt(x, z)) continue; const h = dem.height(x, z); if (h !== null) hs.push(h); }
    if (!hs.length) throw new Error('no RECORDED land height inside the outlines');
    hs.sort((a, b) => a - b); E.ref = hs[hs.length >> 1]; E.refN = hs.length; E.dem = dem; elevRestart();
  }).catch((e) => { E.demFailed = String(e.message || e); elevLegend(); elevRestart(); });
}
function elevRestart() {
  const E = ELEV_ST; E.lat.clear(); E.cellKey = ''; E.none = 0; E.rec = 0; elevLegend(); clearChunks(); markPhys();
  elevReseat();
}
function elevLegend() {
  const E = ELEV_ST;
  for (const el of document.querySelectorAll('[data-legend="relief"]')) el.textContent = E.demFailed ? 'relief: AUTHORED - the RECORDED USGS 3DEP grid did not load (' + E.demFailed + '); ' + E.R.note : E.R.legend;
}
/* the relief's inputs (streets, water) arrive by fetch: when they change the lattice restarts and the patch rebuilds */
function elevSync() {
  const E = elevState(); if (!E.on) return E;
  let v = ''; for (const id of loaded) v += id + (roadNet.get(id) ? 'r' : '') + (waterNet.get(id) ? 'w' : '') + ';';
  if (v !== E.ver) { E.ver = v; E.lat.clear(); E.cellKey = ''; elevReseat(); }
  return E;
}
/* parked land vehicles stand where the CURRENT relief is (eval run 2: 4 of 52 kept a stale height after a street/water net arrived) */
function elevReseat() { let list, rd; try { list = parked; rd = riding; } catch (e) { return; }   // not declared yet during start-up (TDZ)
  for (const p of list) if (p.medium === 'land' && (!rd || rd.st !== p.st)) { p.st.y = elevY(p.st.x, p.st.z); p.h.set(p.st); }
}
function elevHud() { const E = elevState(); if (!E.on) return null; return E.demFailed ? 'relief AUTHORED (RECORDED grid did not load)' : E.dem ? `relief RECORDED USGS 3DEP +${elevY(eye.x, eye.z).toFixed(1)} m above median land (${E.ref.toFixed(1)} m NAVD88)` : 'relief RECORDED USGS 3DEP (loading)'; }
function elevY(x, z) { const E = elevState(); return E.on ? E.lat.height(x, z) : 0; }
function elevSeat(x, z, w, d, yaw) { const E = elevState(); return E.on ? terrainSeat(E.lat, x, z, w, d, yaw) : 0; }
function elevGround() { const E = elevSync(); return E.on ? terrainGround(E.lat) : () => 0; }
function elevFleetGround(flat, isWater) { const E = elevState(); return E.on ? terrainFleetGround(E.lat, 0, isWater) : flat; }
/* the land patch: lattice quads with relief within patch_r of the eye, grouped by the parish whose dry land holds all
   four corners, merged into that parish's land mesh (same material: atlas, painted streets, hill shade) */
function elevRefresh(x, z, force) {
  const E = elevSync(); if (!E.on) return;
  const key = Math.floor(x / 200) + ',' + Math.floor(z / 200);   // run 2: a RECORDED rebuild costs ~97 ms (6,000 quads), so every 200 m
  if (!force && key === E.cellKey) return;
  E.cellKey = key; const t0 = performance.now(), c = E.R.cell_m, r = E.R.patch_r_m, lat = E.lat;
  const dry = (i, j) => { const px = i * c, pz = j * c, p = parishAt(px, pz); return p && !inWaterAt(px, pz) ? p.id : null; };
  const groups = terrainPatch(lat, x - r, z - r, x + r, z + r, (i, j) => {
    if (Math.max(lat.at(i, j), lat.at(i + 1, j), lat.at(i + 1, j + 1), lat.at(i, j + 1)) <= 0.001) return null;
    const a = dry(i, j); if (!a || !loaded.has(a) || dry(i + 1, j) !== a || dry(i + 1, j + 1) !== a || dry(i, j + 1) !== a) return null;
    return a;
  }, E.R.lift_m);
  E.quads = 0; E.verts = 0;
  for (const id of loaded) {
    const m = landMesh.get(id); if (!m) continue;
    if (m.geometry !== m.userData.elevMerged) m.userData.elevFlat = m.geometry;   // cutWater replaced the flat mesh
    const flat = m.userData.elevFlat, gp = groups.get(id);
    if (!gp) { if (m.geometry !== flat) { m.geometry.dispose(); m.geometry = flat; m.userData.elevMerged = null; } continue; }
    const pg = new THREE.BufferGeometry();
    pg.setAttribute('position', new THREE.BufferAttribute(gp.position, 3)); pg.setAttribute('normal', new THREE.BufferAttribute(gp.normal, 3)); pg.setAttribute('uv', new THREE.BufferAttribute(gp.uv, 2)); pg.setIndex(new THREE.BufferAttribute(gp.index, 1));
    const f2 = flat.clone(); f2.clearGroups();
    const merged = mergeGeometries([f2, pg]); f2.dispose(); pg.dispose();
    if (!merged) throw new Error('parishes: ELEV could not merge the relief patch into ' + id);
    if (m.geometry !== flat) m.geometry.dispose();
    m.geometry = merged; m.userData.elevMerged = merged; E.quads += gp.quads; E.verts += gp.position.length / 3;
  }
  E.rebuilds++; E.ms = +(performance.now() - t0).toFixed(1);
}
/* eval: sample N kit buildings / trees / lamps / parked vehicles and the slope around the eye */
function elevProbe(n) {
  const E = elevSync(), items = [];
  for (const c of chunkData.values()) for (const [x, z, w, h, d, , yaw] of c.block) { if (items.length >= n) break; items.push({ id: 'b' + items.length, x, z, w, d, yaw, y: elevSeat(x, z, w, d, yaw) }); }
  const trees = [], lampsL = [];
  for (const c of chunkData.values()) { for (const [x, z] of c.tree) if (trees.length < n) trees.push({ id: 't' + trees.length, x, z, w: 0.5, d: 0.5, yaw: 0, y: elevY(x, z) }); for (const [x, z] of c.lamp) if (lampsL.length < n) lampsL.push({ id: 'l' + lampsL.length, x, z, w: 0.2, d: 0.2, yaw: 0, y: elevY(x, z) }); }
  const veh = parked.filter((p) => p.medium === 'land').slice(0, n).map((p, i) => ({ id: 'v' + i, x: p.st.x, z: p.st.z, w: 0.1, d: 0.1, yaw: 0, y: p.st.y }));
  const drawn = [];   // the instance matrices as drawn (buildings: KIT families), so the row checks what is on screen
  for (const m of Object.values(KIT)) for (let i = 0; i < m.count && drawn.length < n; i++) { m.getMatrixAt(i, M4); M4.decompose(V, Q, S); const yaw = 2 * Math.atan2(Q.y, Q.w); drawn.push({ id: 'k' + drawn.length, x: V.x, z: V.z, w: S.x, d: S.z, yaw, y: V.y }); }
  let hmax = 0, relief = 0; const r = E.R.patch_r_m;
  for (let x = eye.x - r; x < eye.x + r; x += 20) for (let z = eye.z - r; z < eye.z + r; z += 20) { const h = elevY(x, z); hmax = Math.max(hmax, h); if (h > 0.05) relief++; }
  const sl = E.on ? terrainSlope(E.lat, eye.x - r, eye.z - r, eye.x + r, eye.z + r, E.R.cell_m) : { max: 0, at: null };
  return { on: E.on, mode: E.R.mode, provenance: E.sampler.provenance, demLoaded: !!E.dem, demFailed: E.demFailed, ref: E.ref, refN: E.refN, noneCells: E.none, recCells: E.rec, capM: E.R.cap_m, cell: E.R.cell_m, maxSlopeCap: E.R.max_slope, hmax: +hmax.toFixed(2), reliefSamples: relief,
    slope: +sl.max.toFixed(4), slopeAt: sl.at, quads: E.quads, verts: E.verts, rebuilds: E.rebuilds, ms: E.ms,
    buildings: terrainAudit(E.lat, drawn, 0.1), lots: terrainAudit(E.lat, items, 0.1), trees: terrainAudit(E.lat, trees, 0.1), lamps: terrainAudit(E.lat, lampsL, 0.1), vehicles: terrainAudit(E.lat, veh, 0.1),
    avatar: av ? { y: +av.y.toFixed(3), ground: +elevY(av.x, av.z).toFixed(3) } : null, waterY: WORLD ? WORLD.surface_y : null, waterPlaneY: water.position.y };
}
/* END ELEV w14 relief */
/* ---- ground (wave 6): the AUTHORED street grid that buildChunk leaves open (every 4th 25 m cell) is painted on
   the flat land in the fragment shader - carriageway, walkways and a dashed centre line - at no extra draw call or
   triangle; it fades out with distance so the overview does not shimmer. NOT the real street grid. ---- */
const STREET_GLSL = `
if (vGroundDist < 420.0 && uGrid > 0.5) { vec2 q = mod(vGroundXZ, 100.0);
  float road = max(step(5.0, q.x) * step(q.x, 20.0), step(5.0, q.y) * step(q.y, 20.0));
  float walk = max(step(1.5, q.x) * step(q.x, 23.5), step(1.5, q.y) * step(q.y, 23.5)) * (1.0 - road);
  float cross = step(q.x, 25.0) * step(q.y, 25.0);
  float dash = (step(abs(q.x - 12.5), 0.15) * step(0.5, fract(vGroundXZ.y / 6.0)) + step(abs(q.y - 12.5), 0.15) * step(0.5, fract(vGroundXZ.x / 6.0))) * road * (1.0 - cross);
  float far = 1.0 - smoothstep(220.0, 420.0, vGroundDist);
  far *= uGrid;   // wave 7: 0 once the parish's streets are meshed (PARISH v1.4)
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.70, 0.68, 0.63), walk * far);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.34, 0.35, 0.36), road * far);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.86, 0.82, 0.62), min(dash, 1.0) * far * (1.0 - smoothstep(120.0, 260.0, vGroundDist))); }
`;
/* wave 7: the grid block runs only where it can show (nearer than its 420 m fade, and not yet meshed) - eval run 4:
   the overview was fragment-bound on the land (50 ms with land, 33.4 without, 16.7 without rendering) */
/* PARISH v1.3 ground tiles (label-free, the same pixels as the 4k map's ground) are draped on the flat land: the
   grid x grid tiles are drawn into ONE GROUND_PX canvas per parish, sampled by world x/z over map_world, so the
   parks, water and land use under your feet match the 4k map; the ground stays at exactly 0 m. Near the eye the
   painted AUTHORED grid (the one the buildings stand on) takes over from the tile's streets. */
const GROUND_PX = 2048;
function groundTexture(p, onReady) {
  const cv = document.createElement('canvas'); cv.width = cv.height = GROUND_PX;
  const cx = cv.getContext('2d'), g = p.ground;
  const tex = new THREE.CanvasTexture(cv); tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearMipmapNearestFilter;   // wave 8 (ENV): one mip level per pixel (4 taps, not 8) - the overview reads the ground minified   // no anisotropy: SwiftShader pays per tap (w6 run 1: walk frames rose)
  /* WORLDS w11: ONE atlas image (parishes/build_atlas.py: the grid x grid tiles, each box-reduced 2x into its cell -
     the composition this loop used to draw from 16 tiles; lossless, so the same pixels) */
  const im = new Image();
  im.onload = () => { cx.drawImage(im, 0, 0, GROUND_PX, GROUND_PX); tex.needsUpdate = true; onReady(); };
  im.onerror = () => { groundFailed.push(g.atlas); };
  im.src = '../' + g.atlas;
  return tex;
}
const groundFailed = [], groundReady = new Set();
function streetMat(c, p) {
  const m = new THREE.MeshBasicMaterial({ color: c });   // unlit: FLAT_LIGHT is applied in the shader below
  const u = { uElevSun: elevState().uSun /* ELEV w14 hill shade */, uFlat: { value: FLAT_LIGHT }, uGround: { value: groundTexture(p, () => { u.uOn.value = 1; groundReady.add(p.id); }) }, uOn: { value: 0 }, uGrid: { value: 1 },
    uBox: { value: new THREE.Vector4(p.map_world[0], p.map_world[1], p.map_world[2] - p.map_world[0], p.map_world[3] - p.map_world[1]) } };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = 'varying vec2 vGroundXZ; varying float vGroundDist; varying vec3 vElevN;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n  vGroundXZ = position.xz; vGroundDist = -mvPosition.z; vElevN = normal;');
    sh.fragmentShader = 'uniform vec3 uElevSun; varying vec3 vElevN; uniform vec3 uFlat; uniform sampler2D uGround; uniform float uOn; uniform float uGrid; uniform vec4 uBox; varying vec2 vGroundXZ; varying float vGroundDist;\n' + sh.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n' +
      '{ vec2 guv = (vGroundXZ - uBox.xy) / uBox.zw; diffuseColor.rgb = mix(diffuseColor.rgb, texture2D(uGround, guv).rgb, uOn); }\n' + STREET_GLSL + '\ndiffuseColor.rgb *= uFlat;' + '\ndiffuseColor.rgb *= clamp(dot(normalize(vElevN), uElevSun) / max(uElevSun.y, 0.05), 0.5, 1.4);');   // ELEV w14: flat land (normal +y) x 1 exactly; relief shaded by the sun
  };
  m.customProgramCacheKey = () => 'parish-ground';
  m.userData.grid = u.uGrid;
  return m;
}

/* ---- parish streaming: land meshes (flat, 0 m) for the loaded parishes ---- */
const landMesh = new Map();
function makeLand(p) {
  const shapes = p.rings_m.map((r) => new THREE.Shape(r.map(([x, z]) => new THREE.Vector2(x, -z))));
  const g = new THREE.ShapeGeometry(shapes); g.rotateX(-Math.PI / 2);
  // flat AUTHORED ground: exactly 0 m (the rotation leaves ~1e-13 m of float noise)
  const pa = g.attributes.position.array; for (let i = 1; i < pa.length; i += 3) pa[i] = 0;
  const m = new THREE.Mesh(g, streetMat(LAND[p.idx % LAND.length], p)); m.userData.parish = p.id;
  m.renderOrder = -1;   // wave 8: the land is drawn first, so the water plane below it is depth-rejected under the land instead of shaded
  return m;
}
let current = null;
const loaded = new Set();
function wantedParishes(x, z) {
  const want = new Set();
  const here = parishAt(x, z) || current;
  if (here) {
    want.add(here.id);
    for (const n of here.neighbours) if (n.segments.some((sg) => lineDist(x, z, sg) < STREAM_M)) want.add(n.id);
  }
  return want;
}
function streamParishes(x, z) {
  const want = wantedParishes(x, z);
  let changed = false;
  for (const id of want) if (!loaded.has(id)) {
    if (!landMesh.has(id)) { landMesh.set(id, makeLand(PAR.get(id))); cutWater(PAR.get(id)); }
    scene.add(landMesh.get(id)); loaded.add(id); changed = true; loadWorld(PAR.get(id));
  }
  for (const id of [...loaded]) if (!want.has(id)) { scene.remove(landMesh.get(id)); loaded.delete(id); changed = true; }
  if (changed) { refillMarkers(); refillLandmarks(); refillStations(); }
}

/* ---- water: one plane that follows the eye, below the flat ground ---- */
const water = new THREE.Mesh(new THREE.PlaneGeometry(40000, 40000), matWater);
water.rotation.x = -Math.PI / 2; water.position.y = -0.4; scene.add(water);
/* water (wave 6): a grazing-angle sky reflection (Schlick-style fresnel toward the horizon colour) and a moving
   ripple on the same material - still one plane, one draw call */
const waterU = { uTime: { value: 0 } };
matWater.onBeforeCompile = (sh) => {
  sh.uniforms.uTime = waterU.uTime;
  sh.vertexShader = 'varying vec3 vWaterW;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n  vWaterW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
  sh.fragmentShader = 'uniform float uTime; varying vec3 vWaterW;\n' + sh.fragmentShader.replace('#include <color_fragment>',
    '#include <color_fragment>\n{ vec3 v = normalize(cameraPosition - vWaterW); float fr = pow(1.0 - clamp(v.y, 0.0, 1.0), 4.0);\n' +
    '  float rip = 0.5 + 0.5 * sin(vWaterW.x * 0.09 + uTime * 1.3) * sin(vWaterW.z * 0.07 - uTime * 0.9);\n' +
    '  diffuseColor.rgb = mix(diffuseColor.rgb * (0.92 + 0.12 * rip), vec3(0.83, 0.87, 0.89), fr * 0.75); }');
};
matWater.customProgramCacheKey = () => 'parish-water';

/* ---- AUTHORED water (PARISH v1.4 world layer, wave 7): lake stand-ins, bayous, canals, streams and ponds are cut out
   of the parish's land mesh as holes, so the existing water plane (same material, same one draw call) shows through at
   the registry's surface level - no new mesh. Streets cross channels on AUTHORED bridges (the road stays at 0 m);
   only a lake stand-in removes the streets over it. AUTHORED water - procedural, NOT the real lakes, rivers or bayous. */
const WORLD = D.world;
const waterNet = new Map(), waterFailed = [], CH_STEP = 8;   // eval run 3: at 4, 22051 border (Lafourche's 17k channel vertices) was 1.6k triangles over its headroom   // parish id -> { feats, surface } (null while in flight)
function loadWorld(p) {
  if (!WORLD || waterNet.has(p.id)) return;
  waterNet.set(p.id, null);
  fetch('../' + p.world).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then((j) => {
    if (j.fips !== p.id || !j.water) throw new Error('parishes: world file for ' + p.id + ' does not match');
    const w = j.water, [ox, oz] = p.origin_m, feats = [];
    /* channel ribbons (left bank out, right bank back) keep every CH_STEP-th vertex per bank for the hole AND the
       water test (w7 run 1: full-resolution holes cost ~10k triangles per land mesh, over the declared tris headroom) */
    const add = (kind, e) => {
      const pg = e.polygon, n = pg.length, half = n / 2, ribbon = kind !== 'lake' && kind !== 'pond' && n % 2 === 0;
      const ring = pg.filter((_, i) => !ribbon || (i < half ? i % CH_STEP === 0 || i === half - 1 : (i - half) % CH_STEP === 0 || i === n - 1)).map(([E, N]) => [ox + E, oz - N]); let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
      for (const [x, z] of ring) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
      feats.push({ id: e.id, kind, depth: e.depth_m, ring, bbox: [x0, z0, x1, z1] });
    };
    for (const e of w.lakes) add('lake', e);
    for (const e of w.channels) add(e.kind, e);
    for (const e of w.ponds) add('pond', e);
    if (w.surface_y_m !== WORLD.surface_y) throw new Error('parishes: world file ' + p.id + ' surface differs from world.json');
    waterNet.set(p.id, { feats, surface: w.surface_y_m });
    cutWater(p); clearChunks();
    loadRoads(p);
  }).catch((e) => { waterFailed.push(p.id + ': ' + e.message); });
}
/* a feature is looked up in its own parish first, then in every loaded parish: local frames join the world frame only
   approximately (PARISH frames: up to 0.571 % east-west), so a feature near an outline can sit over a neighbour's land */
function featIn(net, x, z) { if (!net) return null; for (const f of net.feats) { const b = f.bbox; if (x < b[0] || x > b[2] || z < b[1] || z > b[3]) continue; if (inRing(f.ring, x, z)) return f; } return null; }
function waterFeat(p, x, z) {
  const own = p && featIn(waterNet.get(p.id), x, z); if (own) return own;
  for (const id of loaded) { const f = featIn(waterNet.get(id), x, z); if (f) { f.owner = id; return f; } }
  return null;
}
function inWater(p, x, z) { const f = waterFeat(p, x, z); return !!f && f.kind === 'lake'; }   // only a lake stand-in removes streets
function inWaterAt(x, z) { return !!waterFeat(parishAt(x, z), x, z); }   // lots, trees and ambience keep off every AUTHORED water feature
/* the land mesh gets one hole per water feature inside its ring */
function cutWater(p) {
  const m = landMesh.get(p.id), net = waterNet.get(p.id); if (!m || !net) return;
  const shapes = p.rings_m.map((r) => new THREE.Shape(r.map(([x, z]) => new THREE.Vector2(x, -z))));
  for (const f of net.feats) {
    const k = p.rings_m.findIndex((r) => inRing(r, f.ring[0][0], f.ring[0][1])); if (k < 0) continue;
    shapes[k].holes.push(new THREE.Path(f.ring.map(([x, z]) => new THREE.Vector2(x, -z))));
  }
  const g = new THREE.ShapeGeometry(shapes); g.rotateX(-Math.PI / 2);
  const pa = g.attributes.position.array; for (let i = 1; i < pa.length; i += 3) pa[i] = 0;
  m.geometry.dispose(); m.geometry = g; waterCut.add(p.id);
}
const waterCut = new Set();
/* physkit's water hook: inland AUTHORED water under a point (never under a street: a crossing is a bridge) */
function waterAt(x, z) {
  const p = parishAt(x, z), f = waterFeat(p, x, z); if (!f) return null;
  if (f.kind !== 'lake') { const rn = roadNear(x, z, 30); if (rn && rn.edge < 0) return null; }
  const s = WORLD.surface_y; return { surface: s, bed: s - f.depth, kind: f.kind };
}

/* ---- roads (wave 7): PARISH v1.4 street polylines meshed as carriageway + kerb + sidewalk on both sides, ONE merged
   mesh (vertex colours, one material, one draw call) for every segment within ROAD_R of the eye, rebuilt when the eye
   changes chunk. Widths come from the registry's AUTHORED road profile per class; AUTHORED procedural streets, NOT
   the real street grid. Where a parish's streets have loaded, the painted grid is switched off for that parish and the
   buildings stand back from the meshed kerbs; elsewhere (not yet fetched) the painted grid still shows. ---- */
const ROAD_R = 600, ROAD_CAP = 4000, ROAD_Y = 0.05, BUCKET = 100, CURB_R = 250;
const roadNet = new Map(), roadFailed = [];   // parish id -> { buckets: Map, segs: [] }
/* wave 8 (ENV): street detail rides in the SAME one-draw-call street mesh, near the refill point only: zebra crossings where
   two meshed streets cross (the sidewalks stop at the crossing street's kerb line), street furniture (benches, bins,
   hydrants, bus shelters on arterials/collectors) on the sidewalks, and a coping band + bank face along AUTHORED water.
   An InstancedMesh per furniture kind would cost draw calls the walk views do not have (0-1 spare, w7 run 5); these are
   merged geometry, distance-culled by radius and capped. AUTHORED set dressing - not a survey of real streets. */
const XW_R = 300, XW_CAP = 80, XW_DY = 0.04, XW_W = 3.0, FURN_R = 240, FURN_M = 38, FURN_CAP = 120, SHORE_R = 450, SHORE_W = 1.6, SHORE_CAP = 300, DETAIL_V = 36000;
const roadPos = new Float32Array((ROAD_CAP * 30 + DETAIL_V) * 3), roadNor = new Float32Array((ROAD_CAP * 30 + DETAIL_V) * 3), roadCol = new Float32Array((ROAD_CAP * 30 + DETAIL_V) * 3), roadZeb = new Float32Array(ROAD_CAP * 30 + DETAIL_V).fill(-100);
const roadGeo = new THREE.BufferGeometry();
roadGeo.setAttribute('position', new THREE.BufferAttribute(roadPos, 3)); roadGeo.setAttribute('normal', new THREE.BufferAttribute(roadNor, 3)); roadGeo.setAttribute('color', new THREE.BufferAttribute(roadCol, 3));
roadGeo.setAttribute('zebra', new THREE.BufferAttribute(roadZeb, 1));   // across-street metres on a crossing quad, -100 elsewhere
roadGeo.setDrawRange(0, 0);
const matRoad = new THREE.MeshLambertMaterial({ vertexColors: true });
const zebraU = { uAsph: { value: new THREE.Color(0x3d4043) } };
matRoad.onBeforeCompile = (sh) => {
  sh.uniforms.uAsph = zebraU.uAsph;
  sh.vertexShader = 'attribute float zebra; varying float vZebra;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n  vZebra = zebra;');
  sh.fragmentShader = 'uniform vec3 uAsph; varying float vZebra;\n' + sh.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n  if (vZebra > -50.0) diffuseColor.rgb = mix(uAsph, diffuseColor.rgb, step(0.5, fract(vZebra / 1.1)));');
};
matRoad.customProgramCacheKey = () => 'parish-road';
const roads = new THREE.Mesh(roadGeo, matRoad); roads.frustumCulled = false; roads.userData.roads = true; scene.add(roads);
const ROAD_COL = { asphalt: new THREE.Color(0x3d4043), kerb: new THREE.Color(0xc9c3b6), walk: new THREE.Color(0xb3ada1) };
const DETAIL_COL = { paint: new THREE.Color(0xe8e6df), sand: new THREE.Color(0xb9a98a), bank: new THREE.Color(0x6b5e4a), bench: new THREE.Color(0x8a6a48), bin: new THREE.Color(0x2f4a3a),
  hydrant: new THREE.Color(0xb8322a), roof: new THREE.Color(0x5b6166), glass: new THREE.Color(0x9fb7c4) };
function bucketKey(bx, bz) { return bx + ',' + bz; }
function loadRoads(p) {
  if (!p.roads || roadNet.has(p.id)) return;
  roadNet.set(p.id, null);   // in flight
  fetch('../' + p.roads.path).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then((j) => {
    if (j.fips !== p.id || !j.classes) throw new Error('parishes: streets file for ' + p.id + ' does not match');
    const net = { buckets: new Map(), segs: [] }, [ox, oz] = p.origin_m;
    for (const [cls, prof] of Object.entries(p.roads.classes)) {
      const lines = j.classes[cls]; if (!lines) throw new Error('parishes: streets file ' + p.id + ' has no class ' + cls);
      for (const pl of lines) for (let i = 1; i < pl.length; i++) {
        const ax = ox + pl[i - 1][0], az = oz - pl[i - 1][1], bx = ox + pl[i][0], bz = oz - pl[i][1];
        if (inWater(p, (ax + bx) / 2, (az + bz) / 2)) continue;   // a street over AUTHORED water is not road
        const L = Math.hypot(bx - ax, bz - az); if (L < 1) continue;
        const s = { ax, az, bx, bz, L, dx: (bx - ax) / L, dz: (bz - az) / L, cw: prof.carriageway_m / 2, swl: prof.sidewalk_m[0], swr: prof.sidewalk_m[1], sw: Math.max(prof.sidewalk_m[0], prof.sidewalk_m[1]), kh: prof.curb_height_m, cls };
        net.segs.push(s);
        for (let t = 0; t <= L; t += BUCKET / 2) {
          const k = bucketKey(Math.floor((ax + s.dx * t) / BUCKET), Math.floor((az + s.dz * t) / BUCKET));
          const b = net.buckets.get(k); if (!b) net.buckets.set(k, [s]); else if (b[b.length - 1] !== s) b.push(s);
        }
      }
    }
    roadNet.set(p.id, net); roadsReady(p);
  }).catch((e) => { roadFailed.push(p.id + ': ' + e.message); });
}
function roadsReady(p) {
  const m = landMesh.get(p.id); if (m) m.material.userData.grid.value = 0;   // painted grid off where meshed streets exist
  clearChunks(); roadCell = '';   // rebuild the fabric around the new kerbs
}
function segsNear(x, z, r) {
  const out = new Set();
  for (const id of loaded) { const net = roadNet.get(id); if (!net) continue;
    for (let bx = Math.floor((x - r) / BUCKET); bx <= Math.floor((x + r) / BUCKET); bx++) for (let bz = Math.floor((z - r) / BUCKET); bz <= Math.floor((z + r) / BUCKET); bz++) { const b = net.buckets.get(bucketKey(bx, bz)); if (b) for (const s of b) out.add(s); } }
  return out;
}
/* nearest meshed kerb line to a point: distance to the carriageway edge's outer sidewalk edge and the unit normal from the road */
function roadNear(x, z, r) {
  let best = null;
  for (const s of segsNear(x, z, r)) {
    const t = Math.max(0, Math.min(s.L, (x - s.ax) * s.dx + (z - s.az) * s.dz)), px = s.ax + s.dx * t, pz = s.az + s.dz * t, d = Math.hypot(x - px, z - pz);
    const edge = d - s.cw - s.sw;
    if (!best || edge < best.edge) best = { edge, d, nx: d ? (x - px) / d : -s.dz, nz: d ? (z - pz) / d : s.dx, s };
  }
  return best;
}
function roadStreamed(x, z) { const p = parishAt(x, z); return !!(p && roadNet.get(p.id)); }
let roadCell = '', roadSegs = 0;
function roadQuad(o, a, b, c, d, n, col) {   // two triangles a b c, a c d
  for (const v of [a, b, c, a, c, d]) { roadPos.set(v, o); roadNor.set(n, o); roadCol[o] = col.r; roadCol[o + 1] = col.g; roadCol[o + 2] = col.b; roadZeb[o / 3] = -100; o += 3; }
  return o;
}
const detail = { first: null, junctions: 0, crosswalks: 0, cuts: 0, furniture: { bench: 0, bin: 0, hydrant: 0, shelter: 0 }, shore: 0, dropped: 0, tris: { crosswalk: 0, furniture: 0, shore: 0 } };
/* a quad wound so its face points along nrm (the street material is single-sided) */
function quadTo(o, a, b, c, d, nrm, col, zb) {
  const e1 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e2 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
  const cx = e1[1] * e2[2] - e1[2] * e2[1], cy = e1[2] * e2[0] - e1[0] * e2[2], cz = e1[0] * e2[1] - e1[1] * e2[0];
  const vs = cx * nrm[0] + cy * nrm[1] + cz * nrm[2] >= 0 ? [a, b, c, a, c, d] : [a, c, b, a, d, c];
  for (const v of vs) { roadPos.set(v, o); roadNor.set(nrm, o); roadCol[o] = col.r; roadCol[o + 1] = col.g; roadCol[o + 2] = col.b; roadZeb[o / 3] = zb; o += 3; }
  return o;
}
/* a box without its bottom face (5 faces, 10 triangles), long axis (ux, uz), standing at y0 */
function boxTo(o, cx, cz, ux, uz, y0, lx, ly, lz, col) {
  const wx = -uz, wz = ux, hx = lx / 2, hz = lz / 2, y1 = y0 + ly;
  const C = (i, j, y) => [cx + ux * hx * i + wx * hz * j, y, cz + uz * hx * i + wz * hz * j];
  o = quadTo(o, C(-1, -1, y1), C(1, -1, y1), C(1, 1, y1), C(-1, 1, y1), [0, 1, 0], col, -100);
  for (const [i, j, n] of [[1, 0, [ux, 0, uz]], [-1, 0, [-ux, 0, -uz]], [0, 1, [wx, 0, wz]], [0, -1, [-wx, 0, -wz]]]) {
    const A = i ? [i, -1] : [-1, j], B = i ? [i, 1] : [1, j];
    o = quadTo(o, C(A[0], A[1], y0), C(B[0], B[1], y0), C(B[0], B[1], y1), C(A[0], A[1], y1), n, col, -100);
  }
  return o;
}
function refillRoads(x, z) {
  let o = 0, n = 0;
  const UPN = [0, 1, 0], curbs = [], V_MAX = roadPos.length;
  detail.first = null; detail.cuts = 0;
  const near = [];
  for (const s of segsNear(x, z, ROAD_R)) {
    if (near.length >= ROAD_CAP) break;
    if (segDist(x, z, [s.ax, s.az], [s.bx, s.bz]) > ROAD_R) continue;
    near.push(s);
  }
  /* crossings: where two meshed streets cross near the refill point, each street's sidewalks stop at the other's kerb
     line and a zebra crossing is painted across it on the line of the other's sidewalks */
  const cuts = new Map(), xws = [];
  let nj = 0;
  const junction = (s, t, u, den) => {
    const cos = s.dx * t.dx + s.dz * t.dz, ad = Math.abs(den);
    let list = cuts.get(s); if (!list) cuts.set(s, list = []);
    for (const sd of [-1, 1]) { const w = sd > 0 ? s.swr : s.swl, c = u + sd * (s.cw + w / 2) * cos / den, h = t.cw / ad + Math.abs(cos / den) * w / 2; list.push([sd, (c - h) / s.L, (c + h) / s.L]); }
    for (const st of [-1, 1]) {
      const ot = st * (t.cw + (st > 0 ? t.swr : t.swl) / 2);
      const cs = [[-s.cw, -1], [s.cw, -1], [s.cw, 1], [-s.cw, 1]].map(([os, k]) => [u + (os * cos - (ot + k * XW_W / 2)) / den, os]);
      if (cs.some(([uu]) => uu < 0 || uu > s.L)) continue;
      xws.push({ s, cs });
    }
  };
  const cl = near.filter((s) => segDist(x, z, [s.ax, s.az], [s.bx, s.bz]) < XW_R);
  for (let i = 0; i < cl.length && nj < XW_CAP; i++) for (let j = i + 1; j < cl.length && nj < XW_CAP; j++) {
    const s = cl[i], t = cl[j], den = s.dx * t.dz - s.dz * t.dx; if (Math.abs(den) < 0.26) continue;   // near-parallel runs do not cross
    const rx = t.ax - s.ax, rz = t.az - s.az, u = (rx * t.dz - rz * t.dx) / den, v = (rx * s.dz - rz * s.dx) / den;
    if (u < 0 || u > s.L || v < 0 || v > t.L) continue;
    const jx = s.ax + s.dx * u, jz = s.az + s.dz * u; if (Math.hypot(jx - x, jz - z) > XW_R || inWaterAt(jx, jz)) continue;
    if (!nj) detail.first = [+jx.toFixed(1), +jz.toFixed(1)];
    junction(s, t, u, den); junction(t, s, v, -den); nj++;
  }
  /* the sidewalk pieces of one side of a street: [0, 1] minus its crossing cuts (fractions of the segment) */
  const pieces = (s, sd) => {
    const cs = (cuts.get(s) || []).filter((c) => c[0] === sd).map(([, a, b]) => [Math.max(0, a), Math.min(1, b)]).filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]);
    const out = []; let t0 = 0;
    for (const [a, b] of cs) { if (a > t0) out.push([t0, a]); t0 = Math.max(t0, b); }
    if (t0 < 1) out.push([t0, 1]);
    return out;
  };
  for (const s of near) {
    if (o + 30 * 3 > V_MAX) { detail.dropped++; break; }
    const nx = -s.dz, nz = s.dx, kt = ROAD_Y + s.kh;
    const P = (t, off, y) => [s.ax + s.dx * s.L * t + nx * off, y, s.az + s.dz * s.L * t + nz * off];
    o = roadQuad(o, P(0, -s.cw, ROAD_Y), P(0, s.cw, ROAD_Y), P(1, s.cw, ROAD_Y), P(1, -s.cw, ROAD_Y), UPN, ROAD_COL.asphalt);
    const inCurb = segDist(x, z, [s.ax, s.az], [s.bx, s.bz]) < CURB_R;
    for (const sd of [-1, 1]) {
      const w = sd > 0 ? s.swr : s.swl, a = sd * s.cw, b = sd * (s.cw + w), pcs = pieces(s, sd);
      detail.cuts += pcs.length - 1;
      for (const [p0, p1] of pcs) {
        if (o + 12 * 3 > V_MAX) { detail.dropped++; break; }
        const fl = sd > 0 ? [p0, p1] : [p1, p0];
        o = roadQuad(o, P(fl[0], a, kt), P(fl[0], b, kt), P(fl[1], b, kt), P(fl[1], a, kt), UPN, ROAD_COL.walk);   // sidewalk top
        o = roadQuad(o, P(fl[0], a, ROAD_Y), P(fl[0], a, kt), P(fl[1], a, kt), P(fl[1], a, ROAD_Y), [-sd * nx, 0, -sd * nz], ROAD_COL.kerb);   // kerb face toward the road
        if (inCurb) {   // the sidewalks as kerb boxes (stepped onto, never walked through) - the same pieces that are drawn
          const off = sd * (s.cw + w / 2), m = (p0 + p1) / 2 * s.L, L = (p1 - p0) * s.L;
          curbs.push({ id: 'k' + curbs.length, cx: s.ax + s.dx * m + nx * off, cz: s.az + s.dz * m + nz * off, hx: L / 2, hz: w / 2, yaw: Math.atan2(-s.dz, s.dx), y0: 0, y1: ROAD_Y + s.kh, kind: 'curb' });
        }
      }
    }
    n++;
  }
  let o0 = o;
  for (const { s, cs } of xws) {
    if (o + 6 * 3 > V_MAX) { detail.dropped++; break; }
    const nx = -s.dz, nz = s.dx, V3 = ([uu, os]) => [s.ax + s.dx * uu + nx * os, ROAD_Y + XW_DY, s.az + s.dz * uu + nz * os];
    const q = cs.map(V3);
    o = quadTo(o, q[0], q[1], q[2], q[3], UPN, DETAIL_COL.paint, 0);
    // the across-street coordinate per vertex: rewrite from the emitted positions (winding may have been swapped)
    for (let i = 0; i < 6; i++) { const k = o - 18 + i * 3, px = roadPos[k] - s.ax, pz = roadPos[k + 2] - s.az; roadZeb[k / 3] = px * nx + pz * nz + 50; }
  }
  detail.junctions = nj; detail.crosswalks = xws.length; detail.tris.crosswalk = (o - o0) / 9;
  /* street furniture on the sidewalks near the refill point (AUTHORED set dressing, generic forms) */
  o0 = o; const fc = { bench: 0, bin: 0, hydrant: 0, shelter: 0 }; let items = 0;
  for (const s of near) {
    if (items >= FURN_CAP) break;
    if (segDist(x, z, [s.ax, s.az], [s.bx, s.bz]) > FURN_R) continue;
    const nx = -s.dz, nz = s.dx, kt = ROAD_Y + s.kh;
    for (const sd of [-1, 1]) {
      const w = sd > 0 ? s.swr : s.swl, pcs = pieces(s, sd);
      for (let u = FURN_M * (sd > 0 ? 1 : 1.5); u < s.L - 6 && items < FURN_CAP; u += FURN_M) {
        if (Math.abs(u - Math.round(u / LAMP_M) * LAMP_M) < 6) continue;   // the lamp standards stand there
        if (!pcs.some(([p0, p1]) => u > p0 * s.L + 4 && u < p1 * s.L - 4)) continue;   // never in a crossing
        const h = wildsHash(Math.round(s.ax + s.dx * u), Math.round(s.az + s.dz * u), SEED, 11);
        const kind = s.cls !== 'local' && h < 0.16 ? 'shelter' : h < 0.4 ? 'bench' : h < 0.62 ? 'bin' : h < 0.8 ? 'hydrant' : null;
        if (!kind) continue;
        const off = sd * (kind === 'hydrant' ? s.cw + 0.45 : s.cw + w * 0.62), px = s.ax + s.dx * u + nx * off, pz = s.az + s.dz * u + nz * off;
        if (Math.hypot(px - x, pz - z) > FURN_R || !parishAt(px, pz) || inWaterAt(px, pz)) continue;
        if (o + 3 * 30 * 3 > V_MAX) { detail.dropped++; break; }   // a shelter: 3 boxes x 30 vertices x 3 floats
        const ox = nx * sd, oz = nz * sd;   // away from the road
        let hx, hz, top;
        if (kind === 'bench') { o = boxTo(o, px, pz, s.dx, s.dz, kt, 1.8, 0.45, 0.5, DETAIL_COL.bench); o = boxTo(o, px + ox * 0.22, pz + oz * 0.22, s.dx, s.dz, kt + 0.45, 1.8, 0.5, 0.07, DETAIL_COL.bench); hx = 0.9; hz = 0.25; top = 0.95; }
        else if (kind === 'bin') { o = boxTo(o, px, pz, s.dx, s.dz, kt, 0.55, 0.95, 0.55, DETAIL_COL.bin); hx = hz = 0.28; top = 0.95; }
        else if (kind === 'hydrant') { o = boxTo(o, px, pz, s.dx, s.dz, kt, 0.28, 0.75, 0.28, DETAIL_COL.hydrant); hx = hz = 0.14; top = 0.75; }
        else { o = boxTo(o, px, pz, s.dx, s.dz, kt + 2.4, 3.4, 0.12, 1.5, DETAIL_COL.roof); o = boxTo(o, px + ox * 0.7, pz + oz * 0.7, s.dx, s.dz, kt, 3.4, 2.4, 0.06, DETAIL_COL.glass); o = boxTo(o, px + s.dx * 1.67, pz + s.dz * 1.67, s.dx, s.dz, kt, 0.06, 2.4, 1.3, DETAIL_COL.glass); hx = 1.7; hz = 0.75; top = 2.52; }
        fc[kind]++; items++;
        if (Math.hypot(px - x, pz - z) < CURB_R) curbs.push({ id: 'f' + curbs.length, cx: px, cz: pz, hx, hz, yaw: Math.atan2(-s.dz, s.dx), y0: 0, y1: kt + top, kind: 'prop' });
      }
    }
  }
  detail.furniture = fc; detail.tris.furniture = (o - o0) / 9;
  /* shoreline edging along the AUTHORED water near the refill point: a coping band on the bank, a bank face down to the water */
  o0 = o; let ne = 0;
  for (const id of loaded) { const net = waterNet.get(id); if (!net) continue;
    for (const f of net.feats) {
      const b = f.bbox; if (x < b[0] - SHORE_R || x > b[2] + SHORE_R || z < b[1] - SHORE_R || z > b[3] + SHORE_R) continue;
      if (f.area === undefined) { let A = 0; for (let i = 0, j = f.ring.length - 1; i < f.ring.length; j = i++) A += f.ring[j][0] * f.ring[i][1] - f.ring[i][0] * f.ring[j][1]; f.area = A / 2; }
      const sg = f.area > 0 ? 1 : -1;
      for (let i = 0, j = f.ring.length - 1; i < f.ring.length && ne < SHORE_CAP; j = i++) {
        const [ax, az] = f.ring[j], [bx, bz] = f.ring[i], L = Math.hypot(bx - ax, bz - az); if (L < 0.5) continue;
        const mx = (ax + bx) / 2, mz = (az + bz) / 2; if (Math.hypot(mx - x, mz - z) > SHORE_R) continue;
        const ux = sg * (bz - az) / L, uz = -sg * (bx - ax) / L;   // outward: from the water onto the land
        if (!parishAt(mx + ux * SHORE_W, mz + uz * SHORE_W) || inWaterAt(mx + ux * SHORE_W, mz + uz * SHORE_W)) continue;
        if (o + 12 * 3 > V_MAX) { detail.dropped++; break; }
        const yb = ROAD_Y * 0.6, yw = WORLD.surface_y - 0.05;
        o = quadTo(o, [ax, yb, az], [bx, yb, bz], [bx + ux * SHORE_W, yb, bz + uz * SHORE_W], [ax + ux * SHORE_W, yb, az + uz * SHORE_W], UPN, DETAIL_COL.sand, -100);
        o = quadTo(o, [ax, yb, az], [bx, yb, bz], [bx - ux * 0.35, yw, bz - uz * 0.35], [ax - ux * 0.35, yw, az - uz * 0.35], [-ux * 0.75, 0.66, -uz * 0.75], DETAIL_COL.bank, -100);
        ne++;
      }
    }
  }
  detail.shore = ne; detail.tris.shore = (o - o0) / 9;
  roadSegs = n; roadGeo.setDrawRange(0, o / 3); curbBoxes = curbs; markPhys();
  for (const k of ['position', 'normal', 'color']) { const at = roadGeo.attributes[k]; at.clearUpdateRanges(); at.addUpdateRange(0, o); at.needsUpdate = true; }
  { const at = roadGeo.attributes.zebra; at.clearUpdateRanges(); at.addUpdateRange(0, o / 3); at.needsUpdate = true; }
}

/* ---- AUTHORED fabric: blocks and trees, chunk-streamed, one InstancedMesh each ---- */
/* trees: open-ended trunk (4 sides) and crown (6 sides), drawn double-sided: 14 triangles, was 32 (wave 6) -
   the caps were never seen from eye height; the saving pays for the building kit's roofs and porches */
const treeGeo = mergeGeometries([new THREE.CylinderGeometry(0.25, 0.3, 2, 4, 1, true).translate(0, 1, 0), new THREE.ConeGeometry(2.2, 6, 6, 1, true).translate(0, 5, 0)]);

/* ---- AUTHORED building kit (wave 6): two families, each ONE InstancedMesh (one draw call per family), style
   and height by an AUTHORED land-use district (DISTRICT_M squares hashed by wildsHash: residential, commercial,
   industrial, park) - generic forms only, no replica of any real building, NOT the real land use.
   house   : walls + gable roof + a front porch/gallery hint (canopy and two posts) - 24 triangles
   midrise : walls with a flat roof (blockGeo) - 10 triangles; the ground-floor band is painted. Industrial lots
             are low, wide flat-roofed shells in this same family with cladding colours (a separate shed family
             cost one more draw call per view, and NPC's wave-6 kit adds one: no call target may rise)
   Windows are not geometry: one shared fragment-shader pattern (bays x storeys in world metres) on every family,
   faded with distance so far facades do not shimmer. Per-instance colour (instanceColor) costs no draw call. ---- */
const DISTRICT_M = 400;
const LAND_USE = ['residential', 'commercial', 'industrial', 'park'];
function landUse(x, z) { const h = wildsHash(Math.floor(x / DISTRICT_M), Math.floor(z / DISTRICT_M), SEED, 7); return h < 0.5 ? 'residential' : h < 0.76 ? 'commercial' : h < 0.88 ? 'industrial' : 'park'; }
function triGeo(tris) {
  const pos = [], nor = [], uv = [], a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  for (const [p, q, r] of tris) {
    a.fromArray(p); b.fromArray(q); c.fromArray(r); n.subVectors(c, b).cross(new THREE.Vector3().subVectors(a, b)).normalize();
    for (const v of [p, q, r]) { pos.push(...v); nor.push(n.x, n.y, n.z); uv.push(0, 0); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  return g;
}
const quad = (p, q, r, t) => [[p, q, r], [p, r, t]];
/* unit walls 0..1 high, footprint -0.5..0.5, no floor (never seen): 10 triangles */
function walls() { const g = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0).toNonIndexed(); return keepTris(g, (ny) => ny > -0.9); }
function keepTris(g, keep) {
  const p = g.attributes.position.array, n = g.attributes.normal.array, u = g.attributes.uv.array, P = [], N = [], U = [];
  for (let t = 0; t < p.length / 9; t++) if (keep(n[t * 9 + 1])) { P.push(...p.slice(t * 9, t * 9 + 9)); N.push(...n.slice(t * 9, t * 9 + 9)); U.push(...u.slice(t * 6, t * 6 + 6)); }
  const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); o.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); o.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); return o;
}
/* a gable roof over the unit walls, ridge along x, eaves overhanging: 4 slope + 2 gable triangles */
function gable(rise, ox, oz) {
  const e = 0.97, r = 1 + rise, X = 0.5 + ox, Z = 0.5 + oz;
  return triGeo([
    ...quad([-X, e, Z], [X, e, Z], [X, r, 0], [-X, r, 0]),
    ...quad([X, e, -Z], [-X, e, -Z], [-X, r, 0], [X, r, 0]),
    [[0.5, 1, 0.5], [0.5, 1, -0.5], [0.5, r, 0]], [[-0.5, 1, -0.5], [-0.5, 1, 0.5], [-0.5, r, 0]],
  ]);
}
/* porch / gallery hint on the front (+z): canopy underside + fascia + two post faces (8 triangles) */
function porch() {
  const y = 0.48, t = 0.52, f = 0.74, w = 0.46, pw = 0.035;
  return triGeo([
    ...quad([-w, y, t], [w, y, t], [w, y, f], [-w, y, f]),
    ...quad([-w, y, f], [-w, y + 0.05, f], [w, y + 0.05, f], [w, y, f]).map((tr) => tr.slice().reverse()),
    ...quad([-w, 0, f - 0.01], [-w + pw, 0, f - 0.01], [-w + pw, y, f - 0.01], [-w, y, f - 0.01]),
    ...quad([w - pw, 0, f - 0.01], [w, 0, f - 0.01], [w, y, f - 0.01], [w - pw, y, f - 0.01]),
  ]);
}
const houseGeo = mergeGeometries([walls(), gable(0.42, 0.04, 0.08), porch()]);
const blockGeo = walls();
/* wave 8 (ENV): the house walls' top face lies inside the gable roof and is never seen - dropped (24 -> 22 triangles per
   house; ~2k triangles a walk view, which pays for the crosswalks, furniture and shoreline in the street mesh) */
function dropHiddenTop(g) {
  const p = g.attributes.position.array, keep = [];
  for (let t = 0; t < p.length / 9; t++) { const y = [p[t * 9 + 1], p[t * 9 + 4], p[t * 9 + 7]]; if (!(y.every((v) => Math.abs(v - 1) < 1e-6) && g.attributes.normal.array[t * 9 + 1] > 0.99)) keep.push(t); }
  for (const [k, at] of Object.entries(g.attributes)) { const n = at.itemSize * 3, a = new Float32Array(keep.length * n); keep.forEach((t, i) => a.set(at.array.subarray(t * n, t * n + n), i * n)); g.setAttribute(k, new THREE.BufferAttribute(a, at.itemSize)); }
  return g;
}
dropHiddenTop(houseGeo);
/* wave 8 (ENV): ONE shared kit material for both families; the family is a vertex attribute of its geometry (kitKind) and
   the AUTHORED land use a per-instance attribute (kitUse = use + 0.25 * variant: 0 residential, 1 commercial,
   2 industrial) - facade bands, gloss and grime by land use at 0 draw calls and 0 triangles */
const KIT_KIND = { house: 0, midrise: 1 };
const KIT_USE = { residential: 0, commercial: 1, industrial: 2 };
for (const [g, k] of [[houseGeo, KIT_KIND.house], [blockGeo, KIT_KIND.midrise]]) {
  g.setAttribute('kitKind', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(k), 1));
  g.setAttribute('kitUse', new THREE.InstancedBufferAttribute(new Float32Array(CAP.block), 1));
}
let KIT_MAT = null;
function kitMat(kind) {
  if (!(kind in KIT_KIND)) throw new Error('parishes: unknown kit family ' + kind);
  if (KIT_MAT) return KIT_MAT;   // one shared material (one program) for every family
  const m = new THREE.MeshLambertMaterial({ color: 0xffffff });
  m.onBeforeCompile = (sh) => {
    const V = 'varying vec3 vKitL; varying vec3 vKitW; varying vec3 vKitN; varying float vKitD; varying float vKitK; varying float vKitU;\n';
    sh.vertexShader = 'attribute float kitKind; attribute float kitUse;\n' + V + sh.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
  vKitL = position; vKitW = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;
  vKitN = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * objectNormal); vKitD = -mvPosition.z; vKitK = kitKind; vKitU = kitUse;`);
    sh.fragmentShader = V + sh.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
{ vec3 n = normalize(vKitN);
  float mid = step(0.5, vKitK), com = step(0.9, vKitU) * (1.0 - step(1.9, vKitU)), ind = step(1.9, vKitU), vari = step(0.2, fract(vKitU));
  float wall = (1.0 - step(0.3, abs(n.y))) * (1.0 - step(0.985, vKitL.y)) * step(abs(vKitL.z), 0.505) * step(abs(vKitL.x), 0.505);
  float u = abs(n.x) > abs(n.z) ? vKitW.z : vKitW.x;
  vec2 f = fract(vec2(u / 3.1, vKitW.y / 3.2));
  float near = 1.0 - smoothstep(160.0, 480.0, vKitD);
  float win = step(0.3, f.x) * step(f.x, 0.7) * step(0.3, f.y) * step(f.y, 0.82) * step(1.0, vKitW.y) * wall;
  float shop = step(0.4, vKitW.y) * step(vKitW.y, 3.3) * step(0.08, f.x) * step(f.x, 0.92) * wall;
  float winM = max(win * step(3.6, vKitW.y), shop);
  /* commercial offices (variant 1): ribbon glazing per storey, a mullion every 1.55 m */
  winM = mix(winM, max(step(0.22, f.y) * step(f.y, 0.86) * step(0.06, fract(u / 1.55)) * step(3.6, vKitW.y) * wall, shop), com * vari);
  /* industrial shells: one clerestory strip under the eaves instead of storeys of windows */
  winM = mix(winM, step(0.72, vKitL.y) * step(vKitL.y, 0.86) * step(0.1, fract(u / 4.0)) * wall, ind);
  win = mix(win, winM, mid);
  float door = step(vKitW.y, 4.2) * step(0.35, fract(u / 9.0)) * step(fract(u / 9.0), 0.75) * wall * ind;   // roller doors
  diffuseColor.rgb *= mix(vec3(1.0), vec3(0.96, 0.98, 1.03), com) * (1.0 - 0.08 * ind * step(0.5, fract(u / 0.6)) * wall * near);   // cool render / ribbed cladding
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.24, 0.25, 0.26), door * near);
  diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(0.15, 0.19, 0.24), vec3(0.19, 0.26, 0.32), com), win * near * 0.85);
  /* gloss by land use (a roughness stand-in; Lambert has none): glazing and metal pick up the sky at grazing angles */
  float fres = pow(1.0 - abs(dot(n, normalize(cameraPosition - vKitW))), 3.0);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.80, 0.86, 0.90), fres * near * (win * (0.25 + 0.45 * com) + 0.2 * ind * wall));
  diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(0.31, 0.29, 0.30), vec3(0.40, 0.40, 0.41), mid), step(0.4, n.y));
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.93, 0.92, 0.88), step(0.505, vKitL.z) * (1.0 - step(0.4, n.y)));
  diffuseColor.rgb *= 0.82 + 0.18 * smoothstep(0.0, 0.8 + 0.7 * ind, vKitW.y); }`);
  };
  m.customProgramCacheKey = () => 'parish-kit';
  KIT_MAT = m;
  return m;
}
/* generic facade palettes (AUTHORED): painted timber for houses, brick/stone/render for midrises, cladding for sheds */
const PALETTE = {
  house: [0xEDE3CC, 0xE9D8A6, 0xB9C9B0, 0xB7CBD8, 0xE3B7A0, 0xF2EEE6, 0xD7C3DD, 0xC9D8C2],
  midrise: [0xB08A74, 0x9E7A68, 0xC9BFAE, 0xD6CFC2, 0x8F8D88, 0xBDB3A0],
  shed: [0xA9B0B5, 0x8E9AA3, 0xB8B2A2, 0x9AA59A],
};
const blocks = new THREE.InstancedMesh(blockGeo, kitMat('midrise'), CAP.block);
const houses = new THREE.InstancedMesh(houseGeo, kitMat('house'), CAP.block);
const KIT = { house: houses, midrise: blocks };
const KC = new THREE.Color();
for (const m of Object.values(KIT)) { m.setColorAt(0, KC.set(0xffffff)); m.count = 0; m.frustumCulled = false; scene.add(m); }
/* a lot: [x, z, w, h, d, family, yaw, colour]; houses face their nearest street (porch to the kerb) */
function kitLot(use, ix, iz, x, z, jx, jz, hh) {
  const lot = kitLot0(use, ix, iz, x, z, jx, jz, hh);
  if (!(use in KIT_USE)) throw new Error('parishes: no kit land use ' + use);
  lot.push(KIT_USE[use] + (wildsHash(ix, iz, SEED, 6) < 0.5 ? 0.25 : 0));   // [8] kitUse: land use + variant
  return lot;
}
function kitLot0(use, ix, iz, x, z, jx, jz, hh) {
  const c = wildsHash(ix, iz, SEED, 5);
  if (use === 'residential') {
    const ax = ((ix % 4) + 4) % 4, az = ((iz % 4) + 4) % 4;
    const yaw = az === 1 ? Math.PI : az === 3 ? 0 : ax === 1 ? -Math.PI / 2 : ax === 3 ? Math.PI / 2 : 0;
    return [x, z, 8 + 4 * jx, 4.2 + 3.6 * hh, 11 + 6 * jz, 'house', yaw, PALETTE.house[Math.floor(c * PALETTE.house.length)]];
  }
  if (use === 'industrial') return [x, z, 15 + 8 * jx, 6 + 5 * hh, 15 + 8 * jz, 'midrise', 0, PALETTE.shed[Math.floor(c * PALETTE.shed.length)]];
  return [x, z, 10 + 9 * jx, 7 + 42 * Math.pow(hh, 3), 10 + 9 * jz, 'midrise', 0, PALETTE.midrise[Math.floor(c * PALETTE.midrise.length)]];
}
const trees = new THREE.InstancedMesh(treeGeo, matTree, CAP.tree);
trees.count = 0; trees.frustumCulled = false; scene.add(trees);
const chunkData = new Map(); let queue = [], dirty = false;
function lmNear(x, z) { for (const id of loaded) for (const l of PAR.get(id).landmarks) if (Math.hypot(l.x - x, l.z - z) < 45) return true; return false; }
function buildChunk(ci, cj) {
  const out = { block: [], tree: [], lamp: [] }, n = CHUNK_M / CELL;
  const wet = [], open = [];   // WORLDS w11: lots that fall in AUTHORED water / empty dry lot cells of this chunk
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
    const ix = ci * n + a, iz = cj * n + b;
    const h = wildsHash(ix, iz, SEED, 1), jx = wildsHash(ix, iz, SEED, 2), jz = wildsHash(ix, iz, SEED, 3);
    const x = (ix + 0.2 + 0.6 * jx) * CELL, z = (iz + 0.2 + 0.6 * jz) * CELL;
    if (!parishAt(x, z) || lmNear(x, z)) continue;
    if (inWaterAt(x, z)) { if (h < 0.55) { skipped.water++; wet.push([x, z]); } continue; }   // no building or tree stands in AUTHORED water
    if (roadStreamed(x, z)) {
      // wave 7: meshed PARISH streets - a lot stands back from the nearest sidewalk edge and faces that street
      const use = landUse(x, z), rn = roadNear(x, z, 45);
      if (use === 'park') { if (h < 0.8 && (!rn || rn.edge > 3)) out.tree.push([x, z, 0.8 + jz * 0.6, 0]); continue; }
      if (h < 0.55) {
        const lot = kitLot(use, ix, iz, x, z, jx, jz, wildsHash(ix, iz, SEED, 4));
        if (rn && rn.edge < Math.hypot(lot[2], lot[4]) / 2 + 0.5) { skipped.road++; if (rn.edge > 1 && h < 0.12) out.tree.push([x, z, 0.8 + jx * 0.5, 0]); continue; }
        if (rn) lot[6] = Math.atan2(-rn.nx, -rn.nz);
        out.block.push(lot);
      } else if (h < 0.8 && (!rn || rn.edge > 2.5)) out.tree.push([x, z, 0.8 + jz * 0.6, 0]);
      else if (h >= 0.8) open.push([ix, iz, x, z, jx, jz, use, rn]);
      continue;
    }
    // streets: every fourth cell row/column stays open (AUTHORED grid, not the real street grid)
    const sx = ((ix % 4) + 4) % 4 === 0, sz = ((iz % 4) + 4) % 4 === 0;
    if (sx || sz) {
      // street trees stand on the walkway verge, not in the painted carriageway (wave 6)
      if (h < 0.18) out.tree.push([sx ? (ix + (jx < 0.5 ? 0.1 : 0.9)) * CELL : x, sz ? (iz + (jz < 0.5 ? 0.1 : 0.9)) * CELL : z, 0.8 + jx * 0.5, 0]);
      // a lamp every fourth cell along each street (one per block side), at the kerb (AUTHORED furniture on AUTHORED streets)
      if (!(sx && sz) && (((sx ? iz : ix) % 4) + 4) % 4 === 2 && ((sx ? ix : iz) & 4) === 0) out.lamp.push(sx ? [(ix + 0.08) * CELL, (iz + 0.5) * CELL, 0] : [(ix + 0.5) * CELL, (iz + 0.08) * CELL, Math.PI / 2]);
      continue;
    }
    const use = landUse(x, z);
    if (use === 'park') { if (h < 0.8) out.tree.push([x, z, 0.8 + jz * 0.6, 0]); continue; }   // a park lot: trees, no building
    if (h < 0.55) out.block.push(kitLot(use, ix, iz, x, z, jx, jz, wildsHash(ix, iz, SEED, 4)));
    else if (h < 0.8) out.tree.push([x, z, 0.8 + jz * 0.6, 0]);
    else open.push([ix, iz, x, z, jx, jz, use, null]);
  }
  /* BEGIN WORLDS w13 cross-chunk re-seat: a chunk that is WHOLLY AUTHORED water (no dry in-parish cell) has nowhere to
     re-seat its lake lots, so it hands them to ONE neighbour - the one of its 8 neighbours with the most dry in-parish
     cells (first in fixed a/b order on a tie). That receiver adds them to its own wet list before the w11 re-seat below,
     so they land on ITS empty dry lot cells (inside the receiver, never on the water). Every term is a pure function of
     cell hashes and AUTHORED geometry, so every view builds the same boxes and physkit ids stay receiverKey:i. */
  const ownWet = wet.length, nb0 = out.block.length;
  for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
    if ((a || b) && wetDonor(ci + a, cj + b)) { const r = wetReceiver(ci + a, cj + b); if (r && r[0] === ci && r[1] === cj) for (const w of chunkWet(ci + a, cj + b).wet) if (!lmNear(w[0], w[1])) wet.push(w); }
  }
  /* END WORLDS w13 cross-chunk re-seat */
  /* BEGIN WORLDS w11 re-seat: a lot that falls in AUTHORED water is not dropped - it re-seats onto the EMPTY dry lot cell
     of the same chunk nearest the water (cells that would stand nothing: no street, no park, no landmark, h >= 0.8), one
     lot per cell, nearest first; the cell's own hashes size it, exactly as if the rule had kept it. Chunk-local, so every
     view builds the same boxes. Never on the lake; wet lots with no empty dry cell left stay dropped (skipped.water). */
  if (wet.length && open.length) {
    const dw = (c) => { let m = Infinity; for (const [wx, wz] of wet) m = Math.min(m, (wx - c[2]) ** 2 + (wz - c[3]) ** 2); return m; };
    const ranked = open.map((c, i) => [dw(c), i, c]).sort((u, v) => u[0] - v[0] || u[1] - v[1]);
    for (const [, , c] of ranked.slice(0, wet.length)) {
      const [ix, iz, x, z, jx, jz, use, rn] = c, lot = kitLot(use, ix, iz, x, z, jx, jz, wildsHash(ix, iz, SEED, 4));
      if (rn && rn.edge < Math.hypot(lot[2], lot[4]) / 2 + 0.5) continue;   // the kerb rule still holds on a re-seated lot
      if (rn) lot[6] = Math.atan2(-rn.nx, -rn.nz);
      out.block.push(lot); skipped.reseated++;
    }
  }
  /* END WORLDS w11 re-seat */
  skipped.cross += Math.max(0, out.block.length - nb0 - ownWet);   // WORLDS w13: lots this chunk seated beyond its own lake lots
  // wave 7: a lamp standard every LAMP_M along each meshed street, on its sidewalk, alternating sides (AUTHORED furniture)
  const x0 = ci * CHUNK_M, z0 = cj * CHUNK_M;
  /* BEGIN WORLDS w13 street detail by district: the AUTHORED land use at each lamp point sets the furniture - commercial
     streets get a second lamp mid-span (every LAMP_M / 2), residential streets every second lamp (2 x LAMP_M) and a street
     tree every STREET_TREE_M on the kerb verge between the w8 furniture slots (FURN_M lattice); industrial and park keep
     LAMP_M. Same two InstancedMeshes (0 draw calls); street items carry a 'street' tag and out.street counts street metres per
     district; streetDetail() classifies each STANDING tagged tree / lamp by the land use at its own position (not the branch
     that placed it), so the eval's streets row cannot be satisfied by a mislabelled count. */
  const inC = (px, pz) => px >= x0 && px < x0 + CHUNK_M && pz >= z0 && pz < z0 + CHUNK_M;
  out.street = { residential: [0, 0, 0], commercial: [0, 0, 0], industrial: [0, 0, 0], park: [0, 0, 0] };
  for (const s of segsNear(x0 + CHUNK_M / 2, z0 + CHUNK_M / 2, CHUNK_M * 0.75)) {
    for (let u = STREET_STEP / 2; u < s.L; u += STREET_STEP) { const px = s.ax + s.dx * u, pz = s.az + s.dz * u; if (inC(px, pz)) out.street[landUse(px, pz)][0] += STREET_STEP; }
    for (let k = 1; k * LAMP_M / 2 < s.L; k++) {
      const u0 = k * LAMP_M / 2, use = landUse(s.ax + s.dx * u0, s.az + s.dz * u0), mid = k % 2 === 1;
      if (mid ? use !== 'commercial' : use === 'residential' && (k / 2) % 2 === 1) continue;
      const sd = (mid ? (k + 1) / 2 : k / 2) % 2 ? 1 : -1;
      /* a mid-span lamp moves to the middle of its side's w8 furniture slots (+ side at FURN_M n, - side at FURN_M n + FURN_M / 2) */
      const u = mid ? (sd > 0 ? Math.round((u0 - FURN_M / 2) / FURN_M) * FURN_M + FURN_M / 2 : Math.round(u0 / FURN_M) * FURN_M) : u0;
      const off = sd * (s.cw + s.sw * 0.4), px = s.ax + s.dx * u - s.dz * off, pz = s.az + s.dz * u + s.dx * off;
      if (!inC(px, pz) || u <= 0 || u >= s.L) continue;
      out.lamp.push([px, pz, Math.atan2(sd * s.dx, sd * s.dz), 'street']);
    }
    for (let k = 1; k * STREET_TREE_M < s.L - 4; k++) {
      const sd = k % 2 ? -1 : 1, u = sd > 0 ? k * STREET_TREE_M + FURN_M / 2 : k * STREET_TREE_M;
      if (u >= s.L - 4 || Math.abs(u - Math.round(u / (LAMP_M / 2)) * (LAMP_M / 2)) < 6) continue;   // never at a lamp standard
      const off = sd * (s.cw + 0.8), px = s.ax + s.dx * u - s.dz * off, pz = s.az + s.dz * u + s.dx * off;
      if (landUse(px, pz) !== 'residential') continue;
      if (!inC(px, pz) || !parishAt(px, pz) || inWaterAt(px, pz) || out.lamp.some((l) => Math.hypot(l[0] - px, l[1] - pz) < 3)) continue;
      out.tree.push([px, pz, 0.7 + wildsHash(Math.round(px), Math.round(pz), SEED, 12) * 0.35, 0, 'street']);
    }
  }
  /* END WORLDS w13 street detail by district */
  /* BEGIN WORLDS w13 plot clearance: no generated building, tree or lamp stands on a FIELDS plot bed (+2 m) */
  if (PLOTS.length && !plotClearOff) {
    const near = PLOTS.filter((p) => p.x + p.hw + 40 > x0 && p.x - p.hw - 40 < x0 + CHUNK_M && p.z + p.hd + 40 > z0 && p.z - p.hd - 40 < z0 + CHUNK_M);
    if (near.length) {
      const hit = (x, z, r) => near.some((p) => Math.abs(x - p.x) < p.hw + r && Math.abs(z - p.z) < p.hd + r);
      const nb = out.block.length, nt = out.tree.length, nl = out.lamp.length;
      out.block = out.block.filter((l) => !hit(l[0], l[1], Math.hypot(l[2], l[4]) / 2 + 2));
      out.tree = out.tree.filter((t) => !hit(t[0], t[1], 2.2 * t[2] + 2));
      out.lamp = out.lamp.filter((t) => !hit(t[0], t[1], 3));
      skipped.plot += nb - out.block.length; skipped.plotFabric += nt - out.tree.length + nl - out.lamp.length;
    }
  }
  /* END WORLDS w13 plot clearance */
  return out;
}
const skipped = { water: 0, road: 0, reseated: 0 };   // lots not built (counted per chunk build; eval reads the view's share)
/* BEGIN WORLDS w13 helpers (cross-chunk re-seat, street detail, plot clearance) */
Object.assign(skipped, { cross: 0, plot: 0, plotFabric: 0 });   // w13: lots seated from wholly-wet neighbours; lots / trees+lamps kept off FIELDS plots
const STREET_STEP = 20, STREET_TREE_M = 2 * FURN_M;   // w13: street metres sampled every 20 m; a residential street tree every 76 m (alternating sides)
const PLOTS = D.plots_clear.map(([id, f, x, z, w, d]) => {
  const P = PAR.get(f); if (!P) throw new Error('parishes: FIELDS plot ' + id + ' names ' + f + ', which this page does not hold');
  return { id, x: P.origin_m[0] + x, z: P.origin_m[1] + z, hw: w / 2, hd: d / 2 };
});
let plotClearOff = false;   // eval only (plotProbe): builds a chunk WITHOUT the plot clearance to measure what it removes
const wetInfo = new Map();
/* a chunk's AUTHORED-water census (pure: cell hashes + geometry): dry in-parish cells and the lots that stand in water */
function chunkWet(ci, cj) {
  const key = ci + ',' + cj; let r = wetInfo.get(key); if (r) return r;
  const n = CHUNK_M / CELL; let dry = 0; const wet = [];
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
    const ix = ci * n + a, iz = cj * n + b, jx = wildsHash(ix, iz, SEED, 2), jz = wildsHash(ix, iz, SEED, 3);
    const x = (ix + 0.2 + 0.6 * jx) * CELL, z = (iz + 0.2 + 0.6 * jz) * CELL;
    if (!parishAt(x, z)) continue;
    if (inWaterAt(x, z)) { if (wildsHash(ix, iz, SEED, 1) < 0.55) wet.push([x, z]); } else dry++;
  }
  r = { dry, wet }; if (wetInfo.size > 4096) wetInfo.clear(); wetInfo.set(key, r); return r;
}
/* a donor is wholly AUTHORED water: its centre is wet or off-land (cheap reject), then no dry in-parish cell and >= 1 wet lot */
function wetDonor(ci, cj) {
  const cx = (ci + 0.5) * CHUNK_M, cz = (cj + 0.5) * CHUNK_M;
  if (parishAt(cx, cz) && !inWaterAt(cx, cz)) return false;
  const w = chunkWet(ci, cj); return w.dry === 0 && w.wet.length > 0;
}
function wetReceiver(ci, cj) {
  let best = null, bd = 0;
  for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { if (!a && !b) continue; const d = chunkWet(ci + a, cj + b).dry; if (d > bd) { bd = d; best = [ci + a, cj + b]; } }
  return best;
}
function streetDetail() {
  const t = { residential: [0, 0, 0], commercial: [0, 0, 0], industrial: [0, 0, 0], park: [0, 0, 0] };
  for (const c of chunkData.values()) {
    if (c.street) for (const [k, v] of Object.entries(c.street)) t[k][0] += v[0];
    for (const tr of c.tree) if (tr[4] === 'street') t[landUse(tr[0], tr[1])][1]++;
    for (const l of c.lamp) if (l[3] === 'street') t[landUse(l[0], l[1])][2]++;
  }
  return Object.fromEntries(Object.entries(t).map(([k, [m, tr, l]]) => [k, { m, trees: tr, lamps: l, treesPerKm: m ? +(tr / m * 1000).toFixed(2) : 0, lampsPerKm: m ? +(l / m * 1000).toFixed(2) : 0 }]));
}
/* END WORLDS w13 helpers */
const LAMP_M = 160;   // w7: at 45 m the lamps alone cost ~35k triangles (985 x 36); at 120 m 22071 origin was still 1k over its tris headroom (eval run 2)
function wantedChunks(x, z) {
  const ci = Math.floor(x / CHUNK_M), cj = Math.floor(z / CHUNK_M), s = new Set();
  for (let a = -RADIUS; a <= RADIUS; a++) for (let b = -RADIUS; b <= RADIUS; b++) s.add((ci + a) + ',' + (cj + b));
  return s;
}
function updateChunks(x, z) {
  const want = wantedChunks(x, z);
  for (const k of [...chunkData.keys()]) if (!want.has(k)) { chunkData.delete(k); dirty = true; if (amb) { const [a, b] = k.split(',').map(Number); amb.onChunkUnload(a, b); } }
  queue = [...want].filter((k) => !chunkData.has(k));
}
function pump(budget) {
  for (let i = 0; i < budget && queue.length; i++) { const k = queue.shift(); const [a, b] = k.split(',').map(Number); chunkData.set(k, buildChunk(a, b)); dirty = true; if (amb) amb.onChunkLoad(a, b, landUse); }
}
const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), S = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);
function refillFabric() {
  let nb = 0, nt = 0, nl = 0;
  elevSync();   // ELEV w14: bases read the current relief lattice
  const kn = { house: 0, midrise: 0 };
  for (const c of chunkData.values()) {
    for (const [x, z, w, h, d, fam, yaw, col, use] of c.block) {
      if (nb >= CAP.block) break;   // CAP.block bounds the buildings of all kit families together
      const m = KIT[fam]; if (!m) throw new Error('parishes: unknown building family ' + fam);
      m.geometry.attributes.kitUse.array[kn[fam]] = use;
      M4.compose(V.set(x, elevSeat(x, z, w, d, yaw), z), Q.setFromAxisAngle(UP, yaw), S.set(w, h, d));   /* ELEV w14 seat */ m.setMatrixAt(kn[fam], M4); m.setColorAt(kn[fam]++, KC.set(col)); nb++;
    }
    for (const [x, z, s] of c.tree) { if (nt >= CAP.tree) break; M4.compose(V.set(x, elevY(x, z), z), Q.identity(), S.set(s, s, s)); trees.setMatrixAt(nt++, M4); }
    for (const [x, z, r] of c.lamp) { if (nl >= CAP.lamp) break; M4.compose(V.set(x, elevY(x, z), z), Q.setFromAxisAngle(UP, r), S.set(1, 1, 1)); lamps.setMatrixAt(nl++, M4); }
  }
  for (const [f, m] of Object.entries(KIT)) { m.count = kn[f]; m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; m.geometry.attributes.kitUse.needsUpdate = true; }
  trees.count = nt; lamps.count = nl; Q.identity();
  blocks.instanceMatrix.needsUpdate = true; trees.instanceMatrix.needsUpdate = true; lamps.instanceMatrix.needsUpdate = true; dirty = false; markPhys();
}

/* ---- border markers and landmarks: one InstancedMesh per asset family ---- */
const markerGeo = mergeGeometries([new THREE.CylinderGeometry(0.4, 0.5, 9, 6).translate(0, 4.5, 0), new THREE.BoxGeometry(5, 1.4, 0.3).translate(0, 8, 0)]);
const markers = new THREE.InstancedMesh(markerGeo, matMark, CAP.marker); markers.count = 0; markers.frustumCulled = false; scene.add(markers);
/* generic silhouettes by kind: never a replica of the real building */
/* generic silhouettes by kind, never a replica of the real building (wave 5b: more parts, same one
   InstancedMesh per family, so detail costs triangles, not draw calls) */
const G = THREE;
const box = (w, h, d, x = 0, y = 0, z = 0) => new G.BoxGeometry(w, h, d).translate(x, y + h / 2, z);
const cyl = (r0, r1, h, x = 0, y = 0, z = 0, seg = 8) => new G.CylinderGeometry(r0, r1, h, seg).translate(x, y + h / 2, z);
const ring = (n, r, f) => Array.from({ length: n }, (_, i) => f(r * Math.cos(i * 2 * Math.PI / n), r * Math.sin(i * 2 * Math.PI / n)));
const FAMILY = {
  // a bell tower: plinth, shaft, open belfry of four corner posts, cornice, spire
  tower: () => mergeGeometries([box(9, 3, 9), box(6.5, 21, 6.5, 0, 3), ...[[-2.6, -2.6], [2.6, -2.6], [-2.6, 2.6], [2.6, 2.6]].map(([x, z]) => box(1.2, 6, 1.2, x, 24, z)),
    box(7.4, 1.2, 7.4, 0, 30), new G.ConeGeometry(4.4, 12, 4).rotateY(Math.PI / 4).translate(0, 37.2, 0)]),
  // a domed arena: stepped base, drum, dome, lantern
  dome: () => mergeGeometries([cyl(22, 22, 3, 0, 0, 0, 16), cyl(19, 19, 12, 0, 3, 0, 16), new G.SphereGeometry(19, 16, 6, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.55, 1).translate(0, 15, 0),
    cyl(2.2, 2.2, 3, 0, 25.4, 0, 8)]),
  // a civic hall: podium, block, six-column portico, pediment
  hall: () => mergeGeometries([box(36, 2, 24), box(30, 12, 16, 0, 2, -2), ...[-10, -6, -2, 2, 6, 10].map((x) => cyl(0.8, 0.8, 10, x, 2, 8.5)),
    box(24, 1, 5, 0, 12, 8.5), new G.ConeGeometry(14, 4, 4).rotateY(Math.PI / 4).scale(1, 1, 0.3).translate(0, 15, 8.5), box(30, 1, 16, 0, 14, -2)]),
  // a span: deck, two towers, stay cables as thin bars
  bridge: () => mergeGeometries([box(70, 1.6, 10, 0, 11), box(3, 26, 3, -18), box(3, 26, 3, 18),
    ...[-1, 1].flatMap((s) => [8, 14, 20].map((d) => box(d * 1.1, 0.3, 0.3, s * (18 - d / 2), 18 + d * 0.2, 0).rotateZ(0)))]),
  // a park or refuge pavilion: four posts, hipped roof, and a marker post
  other: () => mergeGeometries([...[[-4, -4], [4, -4], [-4, 4], [4, 4]].map(([x, z]) => cyl(0.35, 0.35, 4, x, 0, z, 6)),
    new G.ConeGeometry(7.5, 3, 4).rotateY(Math.PI / 4).translate(0, 5.5, 0), cyl(0.5, 0.9, 9, 9, 0, 0, 6)]),
};
/* AUTHORED street furniture: a lamp standard (pole, arm, lit head) on street cells, one InstancedMesh */
const lampGeo = (() => {
  const paint = (g, c) => { const col = new G.Color(c), n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) col.toArray(a, i * 3); g.setAttribute('color', new G.BufferAttribute(a, 3)); return g; };
  return mergeGeometries([paint(box(0.2, 6.2, 0.2), 0x3a3f44), paint(box(1.4, 0.12, 0.12, 0.7, 6.1), 0x3a3f44), paint(box(0.5, 0.22, 0.34, 1.35, 5.85), 0xfff0c2)]);
})();
const matLamp = new THREE.MeshLambertMaterial({ vertexColors: true, emissive: 0x2a2410 });
const lamps = new THREE.InstancedMesh(lampGeo, matLamp, CAP.lamp); lamps.count = 0; lamps.frustumCulled = false; scene.add(lamps);
const lmMeshes = {};
/* LAYERS stations (sims, tasks, lessons, Cognition.X K-12): one InstancedMesh, a generic kiosk */
const PATHS = JSON.parse(document.getElementById('parish-paths').textContent);
const stationGeo = mergeGeometries([new THREE.BoxGeometry(3, 3.2, 1.2).translate(0, 1.6, 0), new THREE.BoxGeometry(4, 0.5, 2).translate(0, 3.45, 0)]);
const stations = new THREE.InstancedMesh(stationGeo, matMark, 256); stations.count = 0; stations.frustumCulled = false; scene.add(stations);
for (const [k, f] of Object.entries(FAMILY)) { const m = new THREE.InstancedMesh(f(), matLm, CAP.lm); m.count = 0; m.frustumCulled = false; scene.add(m); lmMeshes[k] = m; }
const labelsEl = document.getElementById('labels');
let labelItems = [];
function refillMarkers() {
  let n = 0; const seen = new Set();
  for (const e of labelItems.filter((l) => l.kind === 'border')) e.el.remove();
  labelItems = labelItems.filter((l) => l.kind !== 'border');
  for (const id of loaded) for (const nb of PAR.get(id).neighbours) {
    const key = [id, nb.id].sort().join('|'); if (seen.has(key) || n >= CAP.marker) continue; seen.add(key);
    const pts = longest(nb.segments), mid = pts[Math.floor(pts.length / 2)];
    M4.compose(V.set(mid[0], elevY(mid[0], mid[1]), mid[1]), Q.identity(), S.set(1, 1, 1)); markers.setMatrixAt(n++, M4);
    const el = document.createElement('span'); el.className = 'lbl border'; el.dataset.border = key;
    el.textContent = `${tr('parishes.border')}: ${PAR.get(id).name} | ${PAR.get(nb.id).name}`;
    labelsEl.append(el); labelItems.push({ kind: 'border', el, x: mid[0], y: 11, z: mid[1] });
  }
  markers.count = n; markers.instanceMatrix.needsUpdate = true;
}
function refillStations() {
  stations.count = 0;
  for (const e of labelItems.filter((l) => l.kind === 'st')) e.el.remove();
  labelItems = labelItems.filter((l) => l.kind !== 'st');
  for (const id of loaded) for (const st of (PATHS[id] ? PATHS[id].stations : [])) {
    if (stations.count >= 256) break;
    const x = st.world_m[0], z = -st.world_m[1];
    M4.compose(V.set(x, 0, z), Q.identity(), S.set(1, 1, 1)); stations.setMatrixAt(stations.count++, M4);
    const el = document.createElement('button'); el.type = 'button'; el.className = 'lbl lm st'; el.dataset.station = st.id;
    el.textContent = st.title; el.setAttribute('aria-label', `${st.title} (${st.layer}, ${st.provenance})`);
    el.addEventListener('click', () => { if (window.TCPaths && PATHS[id]) { mountPaths(id); window.TCPaths.open(st.id); } if (window.TCClass) window.TCClass.reach('parish:' + id + '/' + st.id); });
    labelsEl.append(el); labelItems.push({ kind: 'st', el, x, y: 6, z });
  }
  stations.instanceMatrix.needsUpdate = true;
}
const pathsEl = document.getElementById('paths');
/* pathkit's labels in the reader's locale (parishes.path.*): the kit's English defaults are never used */
const PATH_L = JSON.parse(document.getElementById('parish-path-labels').textContent)[LOC];
let pathsFor = null;
function mountPaths(id) {
  if (pathsFor === id || !window.TCPaths || !PATHS[id]) return;
  pathsFor = id; pathsEl.replaceChildren(); window.TCPaths.mount(pathsEl, PATHS[id], { hrefPrefix: '', labels: PATH_L });
}
function refillLandmarks() {
  for (const m of Object.values(lmMeshes)) m.count = 0;
  for (const e of labelItems.filter((l) => l.kind === 'lm')) e.el.remove();
  labelItems = labelItems.filter((l) => l.kind !== 'lm');
  for (const id of loaded) for (const l of PAR.get(id).landmarks) {
    const m = lmMeshes[l.family]; if (!m) throw new Error(`parishes: landmark ${l.id} family ${l.family} has no mesh`);
    if (m.count >= CAP.lm) continue;
    M4.compose(V.set(l.x, 0, l.z), Q.identity(), S.set(1, 1, 1)); m.setMatrixAt(m.count++, M4);
    const el = document.createElement('button'); el.type = 'button'; el.className = 'lbl lm'; el.dataset.landmark = l.id;
    el.innerHTML = '<b></b><span class="note" role="tooltip"></span>';
    el.firstChild.textContent = l.name;
    el.lastChild.textContent = `${l.provenance}: ${l.note}`;
    el.setAttribute('aria-label', `${l.name}. ${l.provenance}: ${l.note}`);
    labelsEl.append(el); labelItems.push({ kind: 'lm', el, x: l.x, y: 36, z: l.z });
  }
  for (const m of Object.values(lmMeshes)) m.instanceMatrix.needsUpdate = true;
}
const PV = new THREE.Vector3();
function placeLabels() {
  const w = stage.clientWidth, h = stage.clientHeight;
  for (const it of labelItems) {
    PV.set(it.x, it.y, it.z);
    if (mode === 'overview' && it.kind === 'st') { it.el.hidden = true; continue; }
    const far = PV.distanceTo(camera.position) > (mode === 'overview' ? 1e9 : 2500);
    PV.project(camera);
    const vis = !far && PV.z < 1 && Math.abs(PV.x) < 1.05 && Math.abs(PV.y) < 1.05;
    it.el.hidden = !vis;
    if (vis) it.el.style.transform = `translate(${((PV.x + 1) / 2 * w).toFixed(0)}px,${((1 - PV.y) / 2 * h).toFixed(0)}px) translate(-50%,-100%)`;
  }
}

/* ---- the player: walk, drive (FLEET stub), boat (water only) ---- */
const eye = { x: 0, z: 0, yaw: 0, pitch: -0.08 };
let mode = 'walk', run = false;
const keys = new Set();
const toastEl = document.getElementById('toast');
let toastT = 0;
function toast(msg) { toastEl.textContent = msg; toastEl.hidden = false; toastT = performance.now() + 2600; }
function canStand(m, x, z) { return m === 'boat' ? parishAt(x, z) === null : parishAt(x, z) !== null; }
function nearest(x, z, wantWater) {
  for (let r = 4; r <= 60; r += 4) for (let a = 0; a < 16; a++) {
    const px = x + r * Math.cos(a * Math.PI / 8), pz = z + r * Math.sin(a * Math.PI / 8);
    if ((parishAt(px, pz) === null) === wantWater) return [px, pz];
  }
  return null;
}
/* one place applies a mode to the view (REVIEW wave 6: enterExit used to set mode directly, so leaving a ride from
   the overview kept the overview's render scale, hidden fabric and pressed Overview button) */
function applyMode(m) {
  mode = m;
  for (const b of document.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed', String(b.dataset.mode === m));
  stage.dataset.mode = m;
  applyPR(m === 'overview' ? OVERVIEW_PR : 1);
  blocks.visible = houses.visible = trees.visible = lamps.visible = roads.visible = m !== 'overview';
}
function setMode(m) {
  if (riding && m !== 'overview') {
    // riding: only the overview is another view; from the overview any mode button returns to the ride
    if (mode !== 'overview') return false;
    applyMode(riding.medium === 'water' ? 'boat' : 'drive'); return true;
  }
  /* BEGIN ENV w15 (ENV·Deep Environment): goal 1 root cause - the wave-5a line below toasted 'Generic stub vehicle: the fleet
     registry is not wired yet' on EVERY setMode('drive'|'boat') although FLEETREG is embedded (window.__parishes.setMode, as
     the media capture called it, showed the banner and a vehicle-less 14 m/s stub). With the fleet wired, Drive / Boat now
     board the nearest parked vehicle of that medium through enterExit (the same path as E), before the walker's 60 m
     water / land checks (a parked boat anywhere is the boat); the stub line stays only for FLEETREG === null, where it is true. */
  if ((m === 'drive' || m === 'boat') && FLEETREG) {
    const medium = m === 'boat' ? 'water' : 'land'; let v = null, best = Infinity;
    for (const q of parked) if (q.medium === medium) { const d2 = (q.st.x - eye.x) ** 2 + (q.st.z - eye.z) ** 2; if (d2 < best) { best = d2; v = q; } }
    if (!v) return false;
    applyMode('walk'); eye.x = v.st.x; eye.z = v.st.z; envBoardings++;
    return enterExit();
  }
  /* END ENV w15 */
  if (m === 'boat' && mode !== 'boat') {
    const w = nearest(eye.x, eye.z, true); if (!w) { toast(tr('parishes.boat.nowater')); return false; }
    eye.x = w[0]; eye.z = w[1];
  } else if (mode === 'boat' && m !== 'boat' && m !== 'overview') {
    const l = nearest(eye.x, eye.z, false); if (!l) { toast(tr('parishes.boat.noland')); return false; }
    eye.x = l[0]; eye.z = l[1];
  }
  applyMode(m);
  if (m === 'drive' || m === 'boat') toast(tr('parishes.stub_vehicle'));
  return true;
}
for (const b of document.querySelectorAll('[data-mode]')) b.addEventListener('click', () => setMode(b.dataset.mode));
addEventListener('keydown', (e) => { if (e.target.closest && e.target.closest('input,textarea,select')) return; keys.add(e.key.toLowerCase()); run = e.shiftKey; });
addEventListener('keyup', (e) => { keys.delete(e.key.toLowerCase()); run = e.shiftKey; });
let drag = null;
canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', (e) => { if (!drag) return; eye.yaw -= (e.clientX - drag[0]) * 0.005; eye.pitch = Math.max(-1.2, Math.min(0.6, eye.pitch - (e.clientY - drag[1]) * 0.004)); drag = [e.clientX, e.clientY]; });
canvas.addEventListener('pointerup', () => { drag = null; });
function step(fwd, side, dt) {
  const v = (mode === 'walk' ? (run ? PACE.run : PACE.walk) : PACE[mode]) * dt;
  const sx = -Math.sin(eye.yaw), sz = -Math.cos(eye.yaw);
  const nx = eye.x + (sx * fwd - sz * side) * v, nz = eye.z + (sz * fwd + sx * side) * v;
  if (canStand(mode, nx, nz)) { eye.x = nx; eye.z = nz; return true; }
  return false;
}
function control(dt) {
  if (mode === 'overview') return;
  if (riding) { drive(dt); return; }
  const f = (keys.has('w') || keys.has('arrowup') ? 1 : 0) - (keys.has('s') || keys.has('arrowdown') ? 1 : 0);
  const turn = (keys.has('a') || keys.has('arrowleft') ? 1 : 0) - (keys.has('d') || keys.has('arrowright') ? 1 : 0);
  eye.yaw += turn * dt * (mode === 'walk' ? 1.6 : 1.1);
  if (mode === 'walk' && W) walkPhys(f, dt);
  else if (f) step(f, 0, dt);
}
/* BEGIN PERF w13 (PERF·Map Performance) item 4 of wave 13, the "flat grey 3D view while driving": the chase camera
   eased toward its spot with a FIXED 1/60 s step per frame, so at SwiftShader's ~8-10 frames/s it trailed 6x longer than
   designed (w13 probe: 14.5 m behind the car instead of 8.8 m, seconds after ride()), and it has no notion of what
   stands between it and the car - a building wall or a tree canopy (open cone, DoubleSide) at eye height then fills the
   whole view with one colour. Now the easing uses the real frame step (camDt), and the camera is pulled in along the
   car -> camera line to just short of the first building box (taller than the camera) or canopy it would look through.
   The car, the physics and the vehicle state are untouched: this moves the camera only. DIAG.noChase = the old path. */
let camDt = 1 / 60, chasePulls = 0;
function chaseClear(st, spec) {
  const p = camera.position, dx = p.x - st.x, dz = p.z - st.z, L = Math.hypot(dx, dz);
  if (L < 1) return;
  const list = [], seen = new Set();
  for (const [x, z] of [[st.x, st.z], [p.x, p.z]]) {
    const k = Math.floor(x / CHUNK_M) + ',' + Math.floor(z / CHUNK_M); if (seen.has(k)) continue; seen.add(k);
    const c = chunkData.get(k); if (c) list.push(c);
  }
  let hit = 1;
  for (let i = 1, n = Math.ceil(L / 0.5); i <= n && hit === 1; i++) {
    const t = i / n, x = st.x + dx * t, z = st.z + dz * t;
    for (const c of list) {
      for (const b of c.block) {
        if (b[3] < p.y - 0.2) continue;   // lower than the camera: it looks over the roof
        const cs = Math.cos(b[6]), sn = Math.sin(b[6]), lx = cs * (x - b[0]) - sn * (z - b[1]), lz = sn * (x - b[0]) + cs * (z - b[1]);
        if (Math.abs(lx) < b[2] / 2 + 0.3 && Math.abs(lz) < b[4] / 2 + 0.3) { hit = t; break; }
      }
      if (hit < 1) break;
      for (const tr of c.tree) {
        if (p.y > 8 * tr[2] || p.y < 2 * tr[2] - 0.5) continue;   // above the canopy's tip / below its skirt
        if (Math.hypot(x - tr[0], z - tr[1]) < 2.2 * tr[2] + 0.4) { hit = t; break; }
      }
      if (hit < 1) break;
    }
  }
  if (hit === 1) return;
  const k = Math.max(hit - 0.7 / L, Math.min(1, (spec.L * 0.5 + 1.2) / L));
  p.x = st.x + dx * k; p.z = st.z + dz * k; chasePulls++;
  camera.lookAt(st.x, st.y + spec.H * 0.6, st.z);
}
/* END PERF w13 */
function placeCamera() {
  if (mode === 'overview') {
    const p = current || [...PAR.values()][0], b = p.bbox, span = Math.max(b[2] - b[0], b[3] - b[1]);
    camera.position.set((b[0] + b[2]) / 2, span * 0.95, (b[1] + b[3]) / 2 + span * 0.35);
    camera.lookAt((b[0] + b[2]) / 2, 0, (b[1] + b[3]) / 2);
    scene.fog.far = span * 4; return;
  }
  scene.fog.far = 4200;
  if (riding) { fleetChaseCamera(camera, riding.st, riding.spec, DIAG.noChase ? 1 / 60 : camDt, { snap: !!riding.snap }); riding.snap = false; if (!DIAG.noChase) chaseClear(riding.st, riding.spec); water.position.x = eye.x; water.position.z = eye.z; return; }
  camera.position.set(eye.x, EYE[mode] + (mode === 'walk' && av && W ? av.y : 0), eye.z);
  camera.rotation.set(eye.pitch, eye.yaw, 0, 'YXZ');
  water.position.x = eye.x; water.position.z = eye.z;
}
const mapLabel = document.getElementById('maplabel'), whereEl = document.getElementById('where'), hudEl = document.getElementById('hud');
/* quest finds (play only, device-only; the quest engine records them): arrive, border, landmark, ride */
const FINDS = JSON.parse(document.getElementById('parish-finds').textContent);
const found = [];
function qfind(id) { if (!id) return; found.push(id); if (window.TCQuests) window.TCQuests.find(id); }
let jumping = false;
function checkParish() {
  const p = parishAt(eye.x, eye.z);
  if (p && (!current || p.id !== current.id)) {
    if (current && !jumping) { toast(`${tr('parishes.border')}: ${current.name} → ${p.name}`); qfind(FINDS.border[[current.id, p.id].sort().join('|')]); }
    current = p;
    qfind(FINDS.arrive[p.id]);
  }
  if (current && !jumping) for (const l of current.landmarks) if (FINDS.landmark[l.id] && !found.includes(FINDS.landmark[l.id]) && Math.hypot(l.x - eye.x, l.z - eye.z) < 60) qfind(FINDS.landmark[l.id]);
  if (current) mountPaths(current.id);
  streamParishes(eye.x, eye.z);
}
function hud() {
  const lx = Math.round(eye.x - current.origin_m[0]), lz = Math.round(eye.z - current.origin_m[1]);
  whereEl.textContent = current.name;
  if (mapLabel.dataset.parish !== current.id) { mapLabel.dataset.parish = current.id; mapLabel.textContent = `${current.map_label} · ${current.map_fabric}`; }
  hudEl.textContent = `x ${lx} m · z ${lz} m · ${elevHud() || tr('parishes.ground')}`;   // ELEV w14: the relief line replaces 'flat ground' while relief is on
}
function teleport(x, z, yaw) {
  // a jump is not a crossing: step out of any vehicle, adopt the parish under the new spot silently
  if (riding) { riding = null; applyMode('walk'); enterBtn.setAttribute('aria-pressed', 'false'); }
  eye.x = x; eye.z = z; if (yaw !== undefined) eye.yaw = yaw;
  const was = current; current = parishAt(x, z) || current;
  if (current && current !== was) qfind(FINDS.arrive[current.id]);
  jumping = true; checkParish(); jumping = false; updateChunks(eye.x, eye.z); pump(1e9); refillFabric();
}

/* ---- minimap: the parish's own map image when the registry has one; else the outlines ---- */
const mini = document.getElementById('minimap'), mctx = mini.getContext('2d');
const mapImg = new Map();
function tok(n) { return getComputedStyle(document.body).getPropertyValue(n).trim(); }
const MINI_M = 9000;
function drawMinimap() {
  const S = mini.width, k = S / MINI_M, cx = eye.x, cz = eye.z;
  const X = (x) => (x - cx) * k + S / 2, Z = (z) => (z - cz) * k + S / 2;
  mctx.fillStyle = tok('--tc-steel'); mctx.globalAlpha = 0.35; mctx.fillRect(0, 0, S, S); mctx.globalAlpha = 1;
  for (const p of PAR.values()) {
    const src = p.map_preview;
    if (src && mapImg.has(src) && mapImg.get(src).complete && mapImg.get(src).naturalWidth) {
      const b = p.map_world; mctx.drawImage(mapImg.get(src), X(b[0]), Z(b[1]), (b[2] - b[0]) * k, (b[3] - b[1]) * k);
    } else {
      if (src && !mapImg.has(src)) { const im = new Image(); im.src = '../' + src; mapImg.set(src, im); }
      mctx.beginPath();
      for (const r of p.rings_m) r.forEach(([x, z], i) => (i ? mctx.lineTo(X(x), Z(z)) : mctx.moveTo(X(x), Z(z))));
      mctx.fillStyle = tok(loaded.has(p.id) ? '--tc-panel' : '--tc-plate'); mctx.fill('evenodd');
      mctx.strokeStyle = tok('--tc-muted'); mctx.lineWidth = 1; mctx.stroke();
    }
  }
  mctx.fillStyle = tok('--tc-amber'); mctx.beginPath(); mctx.arc(S / 2, S / 2, 4, 0, 7); mctx.fill();
  mctx.strokeStyle = tok('--tc-amber'); mctx.beginPath(); mctx.moveTo(S / 2, S / 2); mctx.lineTo(S / 2 - 12 * Math.sin(eye.yaw), S / 2 - 12 * Math.cos(eye.yaw)); mctx.stroke();
}

/* ---- satellite: VIEW-TIME only, requested by this browser, never stored ---- */
const R = D.region;
function lonlat(x, z) { return [R.lon0 + x / R.m_per_deg_lon, R.lat0 - z / R.m_per_deg_lat]; }
function tileOf(lon, lat, zm) {
  const n = 2 ** zm, xt = Math.floor((lon + 180) / 360 * n);
  const la = lat * Math.PI / 180, yt = Math.floor((1 - Math.log(Math.tan(la) + 1 / Math.cos(la)) / Math.PI) / 2 * n);
  return [xt, yt];
}
const satBtn = document.getElementById('sat'), satBox = document.getElementById('satbox'), satMsg = document.getElementById('satmsg');
/* Mapbox only with an operator token from the deploy-time runtime config
   (./config/runtime.json, never committed); read when the learner turns the
   layer on, never at load. Absent, unreadable or not a public pk. token: OFF. */
const SAT = D.satellite;
let mapboxToken = null, tokenRead = false;
/* one shared read of the operator config (REVIEW wave 6: a second toggle during the fetch used to see "no token"
   and a stale first call then appended a second <img>); every toggle bumps satGen and a superseded call stops */
let tokenP = null, satGen = 0;
function readToken() {
  if (tokenP) return tokenP; tokenRead = true;
  tokenP = (async () => {
    try {
      const r = await fetch('./config/runtime.json', { cache: 'no-store' });
      if (r.ok) { const j = await r.json(); if (j && typeof j.mapbox_token === 'string' && j.mapbox_token.startsWith('pk.')) mapboxToken = j.mapbox_token; }
    } catch (e) { mapboxToken = null; }
    return mapboxToken;
  })();
  return tokenP;
}
async function showSatellite(on) {
  const gen = ++satGen;
  satBtn.setAttribute('aria-pressed', String(on)); satBox.hidden = !on;
  satBox.replaceChildren();
  if (!on) { satMsg.textContent = ''; return satState(); }
  const tokenNow = await readToken();
  if (gen !== satGen) return satState();   // superseded by a later toggle
  const [lon, lat] = lonlat(eye.x, eye.z), zm = 16, [tx, ty] = tileOf(lon, lat, zm);
  const img = new Image(); img.alt = SAT.usgs.attribution; img.referrerPolicy = 'no-referrer';
  img.onerror = () => { satMsg.textContent = `${tr('parishes.sat.failed')} · ${tokenNow ? SAT.mapbox.attribution : SAT.mapbox.refusal_text}`; satBox.dataset.failed = '1'; };
  img.src = tokenNow ? SAT.mapbox.tiles.replace('{z}', zm).replace('{x}', tx).replace('{y}', ty).replace('{token}', encodeURIComponent(tokenNow))
    : SAT.usgs.tiles.replace('{z}', zm).replace('{y}', ty).replace('{x}', tx);
  satBox.append(img);
  satMsg.textContent = `${tr('parishes.sat.usgs')} (${SAT.usgs.attribution}) · ${tokenNow ? SAT.mapbox.attribution : SAT.mapbox.refusal_text}`;
  return satState();
}
function satState() { const im = satBox.querySelector('img'); return { box: !satBox.hidden, src: im ? im.src : null, msg: satMsg.textContent, token: mapboxToken !== null }; }
satBtn.addEventListener('click', () => showSatellite(satBtn.getAttribute('aria-pressed') !== 'true'));

/* ---- FLEET: parked vehicles per parish, enter/exit with E; boats on water only ---- */
const FLEETREG = JSON.parse(document.getElementById('fleet-registry').textContent);
const fground = elevFleetGround(fleetFlatGround(0, 0, (x, z) => parishAt(x, z) === null), (x, z) => parishAt(x, z) === null);   // ELEV w14: land rides the relief, water keeps its level
const parked = [];                     // {st, spec, h, medium}
let riding = null;
let fl = null;
function waterNear(x, z) {
  for (let r = 150; r <= 30000; r += 150) for (let a = 0; a < 24; a++) {
    const px = x + r * Math.cos(a * Math.PI / 12), pz = z + r * Math.sin(a * Math.PI / 12);
    if (parishAt(px, pz) === null && parishAt(px + 30, pz) === null && parishAt(px - 30, pz) === null && parishAt(px, pz + 30) === null && parishAt(px, pz - 30) === null) return [px, pz];
  }
  return null;
}
if (FLEETREG) {
  const land = FLEETREG.fleet.filter((e) => e.medium === 'land'), wet = FLEETREG.fleet.filter((e) => e.medium === 'water');
  const plan = [];
  D.parishes.forEach((p, i) => {
    const a = p.landmarks[0] ? [p.landmarks[0].x, p.landmarks[0].z + 90] : p.origin_m;
    for (let k = 0; k < 4; k++) plan.push({ e: land[(i * 4 + k) % land.length], x: a[0] + 14 + k * 9, z: a[1] + 8 });
    const w = waterNear(a[0], a[1]);
    if (w) for (let k = 0; k < 2; k++) plan.push({ e: wet[(i * 2 + k) % wet.length], x: w[0] + k * 25, z: w[1] });
  });
  const cap = Object.fromEntries(FLEETREG.families.map((f) => [f.id, Math.max(1, plan.filter((q) => q.e.family === f.id).length)]));
  fl = fleetCreate(THREE, FLEETREG, cap); scene.add(fl.group);
  for (const q of plan) {
    const spec = fleetSpec(q.e);
    if (!fleetCanSpawn(spec, fground, q.x, q.z).ok) continue;
    const st = fleetState(spec, fground, q.x, q.z, 0), h = fl.spawn(spec.id, st);
    parked.push({ st, spec, h, medium: q.e.medium, id: q.e.id });
  }
}
const enterBtn = document.getElementById('enter');
function enterExit() {
  if (!FLEETREG) { toast(tr('parishes.stub_vehicle')); return false; }
  if (riding) {
    const p = fleetExitPoint(riding.st, riding.spec, fground);
    if (!p) { toast(tr('parishes.boat.noland')); return false; }
    eye.x = p.x; eye.z = p.z; eye.yaw = riding.st.yaw + Math.PI; riding = null; applyMode('walk');
  } else {
    const v = fleetNearest({ x: eye.x, z: eye.z }, parked, 2.5);
    if (!v) return false;
    riding = v; riding.snap = true; applyMode(v.medium === 'water' ? 'boat' : 'drive');
    qfind(FINDS.ride[v.medium]);
  }
  stage.dataset.mode = mode; enterBtn.setAttribute('aria-pressed', String(!!riding));
  return true;
}
enterBtn.addEventListener('click', () => enterExit());   // PERF w13 (REVIEW13): enterExit toasts its own reason; the boat 'no water' line belongs to setMode('boat') only
/* E / T: no key-repeat, no modifier chords, not while typing (REVIEW wave 6) */
const plainKey = (e) => !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !(e.target.closest && e.target.closest('input,textarea,select'));
addEventListener('keydown', (e) => { if ((e.key === 'e' || e.key === 'E') && plainKey(e)) enterExit(); });
function drive(dt) {
  const f = (keys.has('w') || keys.has('arrowup') ? 1 : 0) - (keys.has('s') || keys.has('arrowdown') ? 1 : 0);
  const t = (keys.has('a') || keys.has('arrowleft') ? 1 : 0) - (keys.has('d') || keys.has('arrowright') ? 1 : 0);
  const input = { throttle: f, steer: t, brake: keys.has(' ') ? 1 : 0 };
  if (W) physDrive(input, dt); else fleetStep(riding.st, riding.spec, input, fground, dt);
  riding.h.set(riding.st); eye.x = riding.st.x; eye.z = riding.st.z;
}

/* ---- NPC guides (NPC contract v1): every line a verbatim registry quote with its source ---- */
const NPCD = JSON.parse(document.getElementById('parish-npcs').textContent);
const npcPanel = document.getElementById('npcpanel');
let npcKit = null;
const npcClock = NPCD ? makeClock(8, 1 / 60) : null;   // WORLDS (wave 10): makeClock is npckit's - absent when the NPC kit is stub (latent start-up crash)
if (NPCD) {
  npcKit = TCNPC.createNPCKit({
    THREE, scene, npcs: NPCD.npcs, panelRoot: npcPanel, honesty: NPCD.honesty,
    placeOf: (id) => (Object.hasOwn(NPCD.places, id) ? { x: NPCD.places[id][0], z: NPCD.places[id][1] } : null),
    labels: labelsFrom(tr),
    onTalk: (npc) => { if (window.TCQuests) window.TCQuests.find('treasure-guide-' + npc.parish); },
  });
}
function talk() { if (!npcKit) { toast(tr('parishes.stub_vehicle')); return null; } return npcKit.talkNearest(); }
document.getElementById('talk').addEventListener('click', () => talk());
addEventListener('keydown', (e) => { if ((e.key === 't' || e.key === 'T') && plainKey(e)) talk(); });

function resize() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
addEventListener('resize', resize);
let labelT = 0, econParish = null;
const diagHidden = [];   // WORLDS w11: objects the onlyLand DIAG switch hid, with their prior visibility
const DIAG = {};   // eval-only switches (__parishes.diag): which per-frame work costs the overview its frame
let last = performance.now(), info = { calls: 0, triangles: 0 }, frameMs = 0, miniT = 0, cell = '';
let jsMs = 0;   // PERF w13: frame() work outside renderer.render (eval DIAG kitCost)
/* BEGIN WORLDS w11 overview on demand: the overview is a still picture (the camera is fixed by the parish's bbox; water,
   fabric, vehicles, guides and ambience are hidden there), so it re-renders only when what it shows changes - the parish,
   the canvas size, a ground/water/parish load, the marker/landmark/station counts, the visible object set or a DIAG
   switch - plus a 1 s heartbeat for anything else. eval run 2 (w11): a rendered overview frame costs ~50 ms in this
   Chromium whatever is drawn (land only 50, no land 66.6, nothing rendered 16.7), so draw-work cuts measured NEUTRAL;
   DIAG.ovAlways forces the old every-frame render (eval prints it). Walk/drive/boat always render every frame. */
let ovKey = '', ovT = 0;
function ovNeedsRender(now) {
  if (mode !== 'overview' || DIAG.ovAlways) { ovKey = ''; return true; }
  let lm = 0; for (const m of Object.values(lmMeshes)) lm += m.count;
  let vis = 0; for (const c of scene.children) if (c.visible) vis++;
  const k = [current && current.id, renderer.domElement.width, renderer.domElement.height, groundReady.size, waterCut.size, loaded.size, markers.count, stations.count, lm, vis, JSON.stringify(DIAG)].join('|');
  if (k !== ovKey || now - ovT > 1000) { ovKey = k; ovT = now; return true; }
  return false;
}
/* END WORLDS w11 overview on demand */
/* BEGIN PERF w13 (PERF·Map Performance): two draw-list cuts, measured by web/eval_parishes.mjs (kit DIAG + rows).
   1. Fleet family meshes (FLEET: one InstancedMesh per family, 70 parked vehicles over 13 parishes) are drawn only
      while one of that family's vehicles stands nearer than the fog's far distance: beyond it every fragment is the
      fog colour, the same colour as the sky's horizon band behind it - nothing visible is removed. The wheel mesh
      group stays (fleetVisible keeps its meaning); the wheel mesh (all wheels in one) is drawn while ANY vehicle is inside
      the fog; the families' instances are untouched.
   2. The NPC guides' part meshes are hidden in the overview (guides are sub-pixel there and not updated - the
      overview comment above already said so; w13 kitCost found their 5 calls / 10,080 triangles still drawn).
   DIAG.noCull (eval only) turns both off for a same-load before/after. */
const npcParts = [];
let flFam = null;
function perfCull(over) {
  if (!npcParts.length) for (const c of scene.children) if (c.userData.npcPart) npcParts.push(c);
  for (const m of npcParts) m.visible = !over || !!DIAG.noCull;
  if (!fl || over) return;
  if (!flFam) { flFam = new Map(); for (const v of parked) flFam.set(v.h.family, fl.group.getObjectByName('fleet:' + v.h.family)); }
  const R2 = scene.fog.far * scene.fog.far, near = new Set();
  for (const v of parked) { const dx = v.st.x - eye.x, dz = v.st.z - eye.z; if (dx * dx + dz * dz < R2) near.add(v.h.family); }
  for (const [f, m] of flFam) if (m) m.visible = !!DIAG.noCull || near.has(f);
  fl.wheels.visible = !!DIAG.noCull || near.size > 0;   // the ONE wheel mesh (every vehicle's wheels, 10,080 triangles): off only when no vehicle is inside the fog
}
/* END PERF w13 */
function frame(now) {
  const tf0 = performance.now();   // PERF w13
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  /* the overview does not move the player: no parish check there (it would also pull the camera back to
     the player's parish and fire a false border find after view('overview', other)) */
  control(dt); if (mode !== 'overview') checkParish();
  const over = mode === 'overview';
  /* the overview (km above ground): vehicles and guides are sub-pixel, fabric is hidden, so none of them is
     updated, streamed or drawn there (headroom: web/eval_parishes.mjs overview rows) */
  if (fl) fl.group.visible = !over;
  water.visible = !over; scene.background = over ? WATER_BG : SKY_BG;   // overview: one clear instead of a full-screen water pass
  if (npcKit && !over) npcKit.update(dt, { x: eye.x, z: eye.z }, npcClock.tick(dt));   // AUTHORED game clock (npckit makeClock): one game hour per real minute
  const c = Math.floor(eye.x / CHUNK_M) + ',' + Math.floor(eye.z / CHUNK_M);
  if (!over) { if (c !== cell) { cell = c; updateChunks(eye.x, eye.z); } pump(BUILD_PER_FRAME); if (dirty) refillFabric(); }
  const rc = Math.floor(eye.x / 200) + ',' + Math.floor(eye.z / 200);   // meshed streets re-gather every 200 m of travel
  if (!over && rc !== roadCell) { roadCell = rc; refillRoads(eye.x, eye.z); }
  if (!over) elevRefresh(eye.x, eye.z);   // ELEV w14: the relief patch follows the eye (rebuilt per 200 m cell)
  if (!over && physDirty && now - physT > 400) { physT = now; rebuildPhysics(); }
  if (!over) { stepSplash(dt); if (smoke && smoke.mesh.visible) smoke.update(dt); }
  if (amb) { amb.setOverview(over); if (!over) amb.update(dt, { x: eye.x, z: eye.z }, riding ? [{ x: riding.st.x, z: riding.st.z }] : []); }
  if (!over && !DIAG.noEcon && window.TCEcon && current) { if (econParish !== current.id) { econParish = current.id; window.TCEcon.mountEcon(null, { parish: current.id }); } window.TCEcon.onPlayerMove(current.id, eye.x - current.origin_m[0], eye.z - current.origin_m[1]); }
  matWater.emissiveIntensity = 0.06 + 0.05 * Math.sin(now / 900);   // water shimmer: one uniform, no extra draw
  waterU.uTime.value = now / 1000;
  camDt = dt;   // PERF w13: the chase camera eases by the real frame step
  placeCamera();
  if (deep) deep.update(dt, over);   // DEEP: dive/ROV camera + underwater look (0 draw calls above the surface and in the overview)
  perfCull(over);   // PERF w13 (after placeCamera: fog.far is the view's)
  const t0 = performance.now(); if (!DIAG.noRender && ovNeedsRender(now)) renderer.render(scene, camera); frameMs = performance.now() - t0;
  info = { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles };
  if (!DIAG.noLabels && (!over || now - labelT > 250)) { labelT = now; placeLabels(); }
  if (!DIAG.noMini && now - miniT > 200) { miniT = now; drawMinimap(); hud(); }
  if (!toastEl.hidden && now > toastT) toastEl.hidden = true;
  jsMs = performance.now() - tf0 - frameMs;   // PERF w13
  requestAnimationFrame(frame);
}

/* ---- AMBIENT (wave 7, AMBIENT_CONTRACT v1): grass, bushes, palms, litter, birds, pets and animals in one AUTHORED
   wind field. OFF until the Living world button: its six instanced families cost six draw calls, more than the walk
   views' declared call headroom (web/eval_parishes.mjs measures it ON in its own row); hidden in the overview. ---- */
let amb = null;
const ambBtn = document.getElementById('amb');
function isRoadAt(x, z) {
  if (roadStreamed(x, z)) { const rn = roadNear(x, z, 20); return !!rn && rn.d < rn.s.cw; }
  const ix = Math.floor(x / CELL), iz = Math.floor(z / CELL); return ((ix % 4) + 4) % 4 === 0 || ((iz % 4) + 4) % 4 === 0;
}
function setAmbient(on) {
  if (!AMB_DATA) return false;
  if (on && !amb) {
    amb = createAmbient(scene, { THREE, data: AMB_DATA, seed: SEED, chunkM: CHUNK_M, isRoad: isRoadAt, isGround: (x, z) => !!parishAt(x, z) && !inWaterAt(x, z) });
    for (const k of chunkData.keys()) { const [a, b] = k.split(',').map(Number); amb.onChunkLoad(a, b, landUse); }
  } else if (!on && amb) { amb.dispose(); amb = null; }
  if (ambBtn) ambBtn.setAttribute('aria-pressed', String(!!amb));
  return true;
}
if (ambBtn) ambBtn.addEventListener('click', () => setAmbient(!amb));
/* the fabric around the eye is rebuilt AT ONCE when a parish's water or streets arrive (eval run 2: pumping 49 chunks
   at BUILD_PER_FRAME left views measured with chunks pending) - one spike on arrival instead of 17 half-built frames */
function clearChunks() {
  if (amb) for (const k of chunkData.keys()) { const [a, b] = k.split(',').map(Number); amb.onChunkUnload(a, b); }
  chunkData.clear(); cell = Math.floor(eye.x / CHUNK_M) + ',' + Math.floor(eye.z / CHUNK_M); updateChunks(eye.x, eye.z); pump(1e9); refillFabric();
}

/* ---- PHYS (wave 7): solid buildings, kerbs, gravity, jump, wade/swim - physkit (PHYS_CONTRACT v1), arcade physics
   with AUTHORED coefficients; only gravity (9.81 m/s^2) is standard. The page hands physkit its OWN boxes (the lots
   buildChunk kept, and the sidewalks refillRoads meshed), so what you see is what you bump into. ---- */
const PHYS_REG = PHYS_ON ? JSON.parse(document.getElementById('physics-registry').textContent) : null;
let W = null, physDirty = true, physT = 0, physBoxes = 0;
let curbBoxes = [];
const av = PHYS_REG ? physAvatar(0, 0, 0) : null;
const physLog = { splash: 0, jump: 0, land: 0, 'enter-water': 0, 'climb-out': 0, swim: 0, crash: 0, yield: 0 };
function markPhys() { physDirty = true; }
function rebuildPhysics() {
  if (!PHYS_REG) return;
  W = createPhysics({ reg: PHYS_REG, cell: 16, ground: () => 0, water: waterAt });
  if (elevState().on) W = createPhysics({ reg: PHYS_REG, cell: 16, ground: elevGround(), water: waterAt });   // ELEV w14: the walker stands on the relief
  const list = [];
  for (const c of chunkData.values()) for (const [x, z, w, h, d, , yaw] of c.block) list.push({ id: 'b' + list.length, cx: x, cz: z, hx: w / 2, hz: d / 2, yaw, y0: 0, y1: h, kind: 'building' });
  if (elevState().on) for (const b of list) { const y = elevSeat(b.cx, b.cz, b.hx * 2, b.hz * 2, b.yaw); b.y0 += y; b.y1 += y; }   // ELEV w14: each box stands where its mesh stands
  for (const b of curbBoxes) list.push(b);
  W.addBoxes(list); physBoxes = list.length; physDirty = false;
}
/* splash: one ring that grows and fades where the avatar met the water (drawn only while it plays) */
const splash = new THREE.Mesh(new THREE.RingGeometry(0.35, 0.8, 20).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xeef6fa, transparent: true, opacity: 0.8, depthWrite: false }));
splash.visible = false; splash.userData.t = 0; scene.add(splash);
function onPhys(e) {
  if (e.type in physLog) physLog[e.type]++;
  if (e.type === 'splash') { splash.position.set(e.x, WORLD ? WORLD.surface_y + 0.03 : 0, e.z); splash.userData.t = 0; splash.userData.k = 0.6 + e.strength; splash.visible = true; }
}
function stepSplash(dt) {
  if (!splash.visible) return;
  const t = (splash.userData.t += dt); splash.scale.setScalar(1 + t * 4 * splash.userData.k); splash.material.opacity = Math.max(0, 0.8 - t);
  if (t > 0.8) splash.visible = false;
}
/* walking: desired velocity from the keys; physkit moves the avatar (walls stop it, kerbs step up, water slows/floats) */
function walkPhys(f, dt) {
  if (Math.abs(av.x - eye.x) > 0.01 || Math.abs(av.z - eye.z) > 0.01) Object.assign(av, physAvatar(eye.x, W.floorAt(eye.x, eye.z), eye.z));   // teleported
  const v = (run ? PACE.run : PACE.walk) * f, sx = -Math.sin(eye.yaw), sz = -Math.cos(eye.yaw), px = av.x, pz = av.z;
  const evs = W.stepAvatar(av, { vx: sx * v, vz: sz * v, jump: keys.has(' ') }, dt);
  if (!canStand('walk', av.x, av.z)) { av.x = px; av.z = pz; av.vx = 0; av.vz = 0; }   // open water outside every outline stays a boat's
  eye.x = av.x; eye.z = av.z;
  for (const e of evs) onPhys(e);
}
/* driving: fleetPhysStep - crashes against other vehicles and the static boxes; people, guides, pets and animals are
   never struck (the kit refuses the move before contact; no injury is ever depicted) */
const smoke = PHYS_REG ? fleetSmoke(THREE, 48) : null;
if (smoke) scene.add(smoke.mesh);
function people() {
  const out = [];
  if (npcKit) for (const a of npcKit.agents) out.push({ x: a.x, z: a.z, r: 0.6, cls: 'npc' });
  if (amb) out.push(...amb.people());   // ambientkit's pets and animals in physkit's shape {x, z, r, cls}
  return out;
}
function physDrive(input, dt) {
  const near = parked.filter((v) => v !== riding && v.medium === riding.medium && Math.hypot(v.st.x - riding.st.x, v.st.z - riding.st.z) < 40);
  fleetPhysStep(riding.st, riding.spec, input, fground, dt, { coeffs: PHYS_REG, world: W, others: near.map((v) => ({ st: v.st, spec: v.spec })), people: people(),
    onEvent: (e) => { onPhys(e); if (e.type === 'crash') smoke.puff(e.x, (e.y || 0) + 0.6, e.z, Math.min(1, e.speed / 15)); } });
  for (const v of near) v.h.set(v.st);
}

/* ---- eval + test hooks (web/eval_parishes.mjs) ---- */
function borderApproach(a, b) {
  const nb = PAR.get(a).neighbours.find((n) => n.id === b); if (!nb) throw new Error(`parishes: ${a} has no neighbour ${b}`);
  const pts = longest(nb.segments), i = Math.floor(pts.length / 2), p0 = pts[Math.max(0, i - 1)], p1 = pts[Math.min(pts.length - 1, i)];
  const mx = (p0[0] + p1[0]) / 2, mz = (p0[1] + p1[1]) / 2;
  let nx = -(p1[1] - p0[1]), nz = p1[0] - p0[0]; const L = Math.hypot(nx, nz) || 1; nx /= L; nz /= L;
  if (!inParish(PAR.get(a), mx + nx * 40, mz + nz * 40)) { nx = -nx; nz = -nz; }
  return { from: [mx + nx * 40, mz + nz * 40], yaw: Math.atan2(nx, nz), mid: [mx, mz] };
}
/* the start spot: 90 m south of the parish's first landmark (facing it), else the frame origin when on land, else an outline vertex */
function startSpot(p) { const l = p.landmarks[0]; if (l && parishAt(l.x, l.z + 90) === p) return [l.x, l.z + 90]; return parishAt(p.origin_m[0], p.origin_m[1]) === p ? p.origin_m : p.rings_m[0][0]; }
window.__parishes = {
  elev: { probe: (n) => elevProbe(n), refresh: () => elevRefresh(eye.x, eye.z, true),
    goRelief: (minH, maxR) => { const E = elevState(); if (!E.on) return null; let best = null;   // eval/screenshot: nearest walkable spot with relief >= minH
      for (let r = 50; r <= maxR && !best; r += 50) for (let k = 0; k < 64 && !best; k++) { const a = k / 64 * 2 * Math.PI, x = eye.x + r * Math.cos(a), z = eye.z + r * Math.sin(a);
        if (parishAt(x, z) && loaded.has(parishAt(x, z).id) && !inWaterAt(x, z) && elevY(x, z) >= minH) best = { x: +x.toFixed(1), z: +z.toFixed(1), h: +elevY(x, z).toFixed(2), r }; }
      if (best) { if (mode !== 'walk') setMode('walk'); teleport(best.x, best.z, eye.yaw); } return best; },
 state: () => { const E = elevState(); return { on: E.on, mode: E.R.mode, quads: E.quads, rebuilds: E.rebuilds, ms: E.ms }; },
    sun: (y) => { const E = elevState(); E.sun.set(SUN.x, y, SUN.z).normalize(); return E.sun.toArray(); } },   // ELEV w14 (sun: the hill shade's sun only, for a low-sun screenshot)
  ids: () => [...PAR.keys()],
  pairs: () => [...PAR.values()].flatMap((p) => p.neighbours.map((n) => [p.id, n.id])).filter(([a, b]) => a < b),
  current: () => current && current.id, loaded: () => [...loaded].sort(), mode: () => mode,
  eye: () => ({ ...eye }), teleport, setMode,
  local: () => ({ parish: current.id, x: eye.x - current.origin_m[0], z: eye.z - current.origin_m[1] }),
  view(name, id) {
    const p = PAR.get(id || D.parishes[0].id);
    if (name === 'overview') { current = p; setMode('overview'); return; }
    if (mode !== 'walk') setMode('walk');
    if (name === 'origin') { const o = startSpot(p); teleport(o[0], o[1], 0); }
    else if (name === 'border') { const n = p.neighbours[0]; if (!n) throw new Error('parishes: no neighbour for ' + p.id); const a = borderApproach(p.id, n.id); teleport(a.from[0], a.from[1], a.yaw); }
    else throw new Error('parishes: unknown view ' + name);
  },
  /* walk from 40 m inside parish a straight over its border with b; returns what was seen */
  cross(a, b, mode2 = 'walk') {
    const ap = borderApproach(a, b); setMode('walk'); teleport(ap.from[0], ap.from[1], ap.yaw);
    if (mode2 !== 'walk') setMode(mode2);
    const before = { current: current.id, loaded: [...loaded].sort() };
    let n = 0; while (current.id === a && n < 400) { if (!step(1, 0, 0.5)) break; checkParish(); n++; }
    return { before, after: { current: current.id, loaded: [...loaded].sort() }, steps: n,
      marker: [...document.querySelectorAll('.lbl.border')].map((e) => e.dataset.border) };
  },
  canStand: (m, x, z) => canStand(m, x, z),
  npcs: () => (npcKit ? { count: npcKit.agents.length, stats: npcKit.stats() } : null),
  /* stand beside the nearest guide of this parish and talk: returns the dialogue's first line and source */
  talkIn(fips) {
    if (!npcKit) throw new Error('parishes: NPC guides are off on this page');   // WORLDS (wave 10): named error, not a TypeError
    const a = npcKit.agents.find((q) => q.npc.parish === fips); if (!a) throw new Error('parishes: no guide placed in ' + fips);
    teleport(a.x + 1, a.z + 1); npcKit.update(0.016, { x: eye.x, z: eye.z }, 12); npcKit.talkTo(a.id);
    // the HUD layout manager adopts the kit's rendered .npc-panel out of #npcpanel into its slot (wave 10): read the live panel
    const live = document.querySelector('.npc-panel');
    if (!live) throw new Error('parishes: the NPC dialogue panel was not rendered');
    const q = live.querySelector('blockquote'), src = live.querySelector('.npc-src code');
    return { id: a.id, line: q ? q.textContent : null, source: src ? src.textContent : null, open: !live.hidden };
  },
  fleet: () => ({ parked: parked.length, land: parked.filter((v) => v.medium === 'land').length, water: parked.filter((v) => v.medium === 'water').length,
    riding: riding && riding.id, drawCalls: fl ? fl.drawCalls() : 0,
    wrongMedium: parked.filter((v) => (v.medium === 'water') !== (parishAt(v.st.x, v.st.z) === null)).map((v) => v.id) }),
  /* stand beside a parked vehicle of that medium, enter, drive dt seconds full throttle, report */
  ride(medium, seconds) {
    const v = parked.find((q) => q.medium === medium); if (!v) throw new Error('parishes: no parked ' + medium + ' vehicle');
    if (riding) enterExit();
    setMode('walk'); eye.x = v.st.x + Math.sin(v.st.yaw) * 0; eye.z = v.st.z; if (!enterExit()) throw new Error('parishes: could not enter ' + v.id);
    const x0 = v.st.x, z0 = v.st.z; let wet = 0, n = 0;
    for (let t = 0; t < seconds; t += 0.05) { keys.add('w'); drive(0.05); n++; if ((parishAt(v.st.x, v.st.z) === null) !== (medium === 'water')) wet++; }
    keys.delete('w');
    return { id: v.id, moved: Math.hypot(v.st.x - x0, v.st.z - z0), wrongMediumSteps: wet, steps: n, mode, refused: v.st.refused };
  },
  exit: () => { const ok = riding ? enterExit() : false; return { ok, mode, riding: riding && riding.id }; },
  /* WORLDS w13 (eval only): every FIELDS plot's covering chunks built fresh (pure, not added to the scene) with the plot
     clearance on and, for comparison, off - the raw block / tree / lamp lists, so the eval judges overlap with its own
     geometry; the plot rectangles in scene metres */
  plotProbe: () => PLOTS.map((p) => {
    const ks = new Set(); for (const sx of [-1, 1]) for (const sz of [-1, 1]) ks.add(Math.floor((p.x + sx * (p.hw + 30)) / CHUNK_M) + ',' + Math.floor((p.z + sz * (p.hd + 30)) / CHUNK_M));
    const build = (off) => { plotClearOff = off; const sk = { ...skipped }; try { const o = { block: [], tree: [], lamp: [] }; for (const k of ks) { const [a, b] = k.split(',').map(Number), c = buildChunk(a, b); o.block.push(...c.block); o.tree.push(...c.tree); o.lamp.push(...c.lamp); } return o; } finally { plotClearOff = false; Object.assign(skipped, sk); } };
    return { id: p.id, x: p.x, z: p.z, hw: p.hw, hd: p.hd, land: !!parishAt(p.x, p.z), on: build(false), off: build(true) };
  }),
  stats: () => ({
    mode, current: current && current.id, loaded: [...loaded].sort(), calls: info.calls, triangles: info.triangles,
    chunks: chunkData.size, pending: queue.length, frameMs,
    instances: { block: blocks.visible ? houses.count + blocks.count : 0, tree: trees.visible ? trees.count : 0, lamp: lamps.visible ? lamps.count : 0, marker: markers.count,
      ...Object.fromEntries(Object.entries(lmMeshes).map(([k, m]) => ['lm_' + k, m.count])) },
    kit: Object.fromEntries(Object.entries(KIT).map(([k, m]) => [k, m.visible ? m.count : 0])),
    kitTris: { house: houseGeo.attributes.position.count / 3, midrise: blockGeo.attributes.position.count / 3, tree: treeGeo.index ? treeGeo.index.count / 3 : treeGeo.attributes.position.count / 3 },
    ground: { ready: [...groundReady].sort(), failed: groundFailed.slice(), px: GROUND_PX },
    roads: { ready: [...roadNet.entries()].filter(([, v]) => v).map(([k]) => k).sort(), failed: roadFailed.slice(), segs: roadSegs, tris: roadGeo.drawRange.count / 3, visible: roads.visible,
      gridOff: [...landMesh.entries()].filter(([, m]) => m.material.userData.grid.value === 0).map(([k]) => k).sort() },
    detail: JSON.parse(JSON.stringify(detail)),
    kitUse: Object.fromEntries(Object.entries(KIT).map(([k, m]) => { const a = m.geometry.attributes.kitUse.array, c = [0, 0, 0]; for (let i = 0; i < m.count; i++) c[Math.floor(a[i] + 0.01)]++; return [k, c]; })),
    landLit: [...landMesh.values()].every((m) => m.material.isMeshBasicMaterial && m.renderOrder === -1),
    phys: { on: !!PHYS_REG, boxes: physBoxes, curbs: curbBoxes.length, y: av ? +av.y.toFixed(3) : null, water: av ? av.water : null, log: { ...physLog }, smoke: smoke ? smoke.mesh.visible : null, splash: splash.visible },
    streetDetail: streetDetail(), plots: { clear: PLOTS.length },   // WORLDS w13
    skipped: { ...skipped }, ambient: amb ? amb.stats() : null, econ: !!(window.TCEcon && document.querySelector('[data-tc-econ]')),
    water: { cut: [...waterCut].sort(), failed: waterFailed.slice(), feats: Object.fromEntries([...waterNet.entries()].filter(([, v]) => v).map(([k, v]) => [k, v.feats.length])) },
    atmosphere: { skyCss: getComputedStyle(canvas).backgroundImage.startsWith('linear-gradient'), clearAlpha: renderer.getClearAlpha(), fog: scene.fog.color.getHex(), horizon: HORIZON, sun: SUN.toArray().map((v) => +v.toFixed(3)) },
    fleetVisible: fl ? fl.group.visible : null, finds: [...found],
    instancedFamilies: [blocks, houses, trees, lamps, markers, stations, ...Object.values(lmMeshes)].every((m) => m.isInstancedMesh),
    stations: stations.count, pathsFor, pathChooser: !!pathsEl.querySelector('[role="radiogroup"], [role="radio"]'),
    fabricMeshes: scene.children.filter((o) => o.geometry === blockGeo || o.geometry === treeGeo).length,
    landMeshes: scene.children.filter((o) => o.userData.parish).length,
    groundY: [...landMesh.values()].every((m) => { const a = m.geometry.attributes.position.array; for (let i = 1; i < a.length; i += 3) if (a[i] !== 0) return false; return true; }),
    caps: CAP, chunkM: CHUNK_M, radius: RADIUS,
  }),
  frameTimes(n) { return new Promise((res) => { const t = []; const f = (now) => { t.push(now); if (t.length > n) res(t.slice(1).map((v, i) => v - t[i])); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
  satellite: (on) => showSatellite(on), satState,
  /* wave 7 (eval): living world on/off; physics probes that walk the avatar into a building and drop it into water */
  ambient: (on) => { setAmbient(on); return amb ? amb.stats() : null; },
  diag: (o) => { for (const k of Object.keys(DIAG)) delete DIAG[k]; Object.assign(DIAG, o); for (const [id, m] of landMesh) m.visible = !DIAG.noLand && (!DIAG.ownLand || !current || id === current.id);
    /* WORLDS w11 (eval only): onlyLand hides every non-land scene object (restored by the next diag call) */
    for (const [c, v] of diagHidden) c.visible = v; diagHidden.length = 0;
    if (DIAG.onlyLand) for (const c of scene.children) if (!c.isLight && ![...landMesh.values()].includes(c)) { diagHidden.push([c, c.visible]); c.visible = false; }
    return { ...DIAG }; },
  physWall() {
    if (physDirty || !W) rebuildPhysics();
    let best = null; for (const c of chunkData.values()) for (const b of c.block) { const d = Math.hypot(b[0] - eye.x, b[1] - eye.z); if (!best || d < best.d) best = { b, d }; }
    if (!best) throw new Error('parishes: no building near the eye');
    const [x, z, w, h, d] = best.b, r = Math.hypot(w, d) / 2 + 4, a = Math.atan2(eye.x - x, eye.z - z);
    const p = physAvatar(x + Math.sin(a) * r, 0, z + Math.cos(a) * r), dx = x - p.x, dz = z - p.z, L = Math.hypot(dx, dz);
    for (let t = 0; t < 8; t += 1 / 60) W.stepAvatar(p, { vx: dx / L * PACE.run, vz: dz / L * PACE.run, jump: false }, 1 / 60);
    const lx = Math.cos(best.b[6]) * (p.x - x) - Math.sin(best.b[6]) * (p.z - z), lz = Math.sin(best.b[6]) * (p.x - x) + Math.cos(best.b[6]) * (p.z - z);
    return { inside: Math.abs(lx) < w / 2 && Math.abs(lz) < d / 2, dist: +Math.hypot(p.x - x, p.z - z).toFixed(2), half: [w / 2, d / 2], boxes: physBoxes };
  },
  /* wave 8 (eval): the street detail gathered around the eye, or around the current parish's first AUTHORED pond ('shore',
     which also walks the eye to 30 m south of it for a look); the street mesh re-gathers at the eye on the next frame */
  detailProbe(what) {
    let x = eye.x, z = eye.z;
    if (what === 'shore') {
      const net = current && waterNet.get(current.id), f = net && net.feats.find((q) => q.kind === 'pond'); if (!f) return null;
      [x, z] = f.ring[0]; refillRoads(x, z); const out = JSON.parse(JSON.stringify(detail)); teleport(x, z + 30, 0); roadCell = ''; return out;
    }
    refillRoads(x, z); const out = JSON.parse(JSON.stringify(detail));
    if (what === 'crossing' && out.first) teleport(out.first[0] + 4, out.first[1] + 16, 0.25);
    roadCell = ''; return out;
  },
  physWater() {
    if (physDirty || !W) rebuildPhysics();
    const net = current && waterNet.get(current.id); if (!net || !net.feats.length) return { feats: 0 };
    const f = net.feats.find((q) => q.kind === 'pond') || net.feats[0], n = f.ring.length;
    const cx = (f.ring[0][0] + f.ring[Math.floor(n / 2)][0]) / 2, cz = (f.ring[0][1] + f.ring[Math.floor(n / 2)][1]) / 2;
    const p = physAvatar(cx, 0.5, cz), evs = [];
    for (let t = 0; t < 3; t += 1 / 60) evs.push(...W.stepAvatar(p, { vx: 0, vz: 0, jump: false }, 1 / 60));
    return { feats: net.feats.length, kind: f.kind, water: p.water, y: +p.y.toFixed(2), events: evs.map((e) => e.type), wet: waterAt(cx, cz) };
  },
  /* diagnosis only (eval): render scale in the current view */
  /* eval only: draw calls per fabric family, measured as (calls with everything) - (calls with that family hidden) */
  familyCalls() {
    const fam = { house: houses, midrise: blocks, tree: trees, lamp: lamps }, out = {};
    renderer.render(scene, camera); const all = renderer.info.render.calls;
    for (const [k, m] of Object.entries(fam)) { const v = m.visible; m.visible = false; renderer.render(scene, camera); out[k] = all - renderer.info.render.calls; m.visible = v; }
    return out;
  },
  renderScale: (k) => { if (k !== undefined) applyPR(k); return { prScale, pixelRatio: renderer.getPixelRatio() }; },
  /* BEGIN PERF w13 (PERF·Map Performance) eval DIAG only, not a target: where a frame of the current view goes, BY KIT.
     Each group of scene objects is hidden in turn: calls/tris = the renderer.info difference, ms = the difference of a
     render forced to completion (a 1-pixel readPixels waits for it; min of reps) = SwiftShader's raster + vertex work for that group.
     jsMs = the page's own frame() work outside renderer.render (the kits' own rAF loops are not in it). */
  kitCost(reps = 3) {
    const gl = renderer.getContext(), px1 = new Uint8Array(4);
    const timed = () => { let best = Infinity, c = 0, t = 0; for (let i = 0; i < reps; i++) { const t0 = performance.now(); renderer.render(scene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px1); best = Math.min(best, performance.now() - t0); c = renderer.info.render.calls; t = renderer.info.render.triangles; } return { ms: best, calls: c, tris: t }; };
    const known = new Map(), tag = (o, k) => { if (o) known.set(o, k); };
    for (const m of landMesh.values()) tag(m, 'land');
    tag(water, 'water'); tag(roads, 'streets+facades'); tag(houses, 'fabric:house'); tag(blocks, 'fabric:midrise'); tag(trees, 'fabric:tree'); tag(lamps, 'lamps');
    tag(markers, 'markers'); tag(stations, 'stations'); for (const m of Object.values(lmMeshes)) tag(m, 'landmarks'); if (fl) tag(fl.group, 'fleet'); tag(splash, 'splash');
    const groups = {};
    for (const c of scene.children) {
      if (c.isLight) continue;
      let k = known.get(c);
      if (!k) { const n = c.name || ''; k = n.startsWith('tc-facades') ? 'facade-signs' : n.startsWith('fish') ? 'fish' : n.startsWith('fields') ? 'fields' : n.startsWith('tc-ambient') ? 'ambient' : n.startsWith('deep') ? 'deep' : c.userData.npcPart ? 'npc' : 'other:' + (n || c.type); }
      (groups[k] = groups[k] || []).push(c);
    }
    timed();   // warm-up: the first render after a view change carries one-time uploads (eval run 4: 700+ ms)
    const all = timed(), out = { all: { calls: all.calls, tris: all.tris, ms: +all.ms.toFixed(1) }, jsMs: +jsMs.toFixed(1), groups: {} };
    for (const [k, list] of Object.entries(groups)) {
      const vis = list.map((o) => o.visible);
      if (!vis.some(Boolean)) { out.groups[k] = { calls: 0, tris: 0, ms: 0, n: list.length, hidden: true }; continue; }
      for (const o of list) o.visible = false;
      const r = timed(); list.forEach((o, i) => { o.visible = vis[i]; });
      out.groups[k] = { calls: all.calls - r.calls, tris: all.tris - r.tris, ms: +(all.ms - r.ms).toFixed(1), n: list.length };
    }
    const vs = scene.children.map((o) => o.visible); for (const o of scene.children) if (!o.isLight) o.visible = false;
    const e = timed(); scene.children.forEach((o, i) => { o.visible = vs[i]; });
    out.empty = { calls: e.calls, ms: +e.ms.toFixed(1) };
    return out;
  },
  /* where the camera is (item 4 of wave 13: the grey view while driving) */
  camProbe: () => { const d = new THREE.Vector3(); camera.getWorldDirection(d); const r = (v) => +v.toFixed(2);
    return { mode, cam: camera.position.toArray().map(r), dir: d.toArray().map(r), eye: [r(eye.x), r(eye.z)], fogFar: scene.fog.far,
      riding: riding ? { id: riding.id, st: [r(riding.st.x), r(riding.st.y), r(riding.st.z), r(riding.st.yaw)], L: riding.spec.L, H: riding.spec.H } : null,
      fleetDrawn: fl ? fl.drawCalls() : null, npcVisible: npcParts.some((m) => m.visible), chasePulls,
      camToCar: riding ? +Math.hypot(camera.position.x - riding.st.x, camera.position.z - riding.st.z).toFixed(2) : null }; },
  /* END PERF w13 */
};
/* ---- DEEP (wave 9): underwater regions - web/deepkit.py. The registry is fetched on the first Dive/ROV press;
   seafloor + 3 habitat families (<= 4 draw calls), none above the surface or in the overview. Depths/habitats are
   AUTHORED; dive/ROV is a game camera for monitoring practice, not dive training. ---- */
let deep = null, deepLoading = false;
function deepLoad(kind) {
  if (!DEEP_ON || deep || deepLoading) return; deepLoading = true;
  fetch('../underwater/registry/underwater.json').then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then((j) => {
    deep = deepMount({ THREE, scene, camera, data: deepWorld(j, DEEP_WORLD), eye, getMode: () => mode, waterState: () => (mode === 'walk' && av ? av.water : 'dry'),
      T: tr, hudParent: document.getElementById('stage'), initial: kind });
    window.__deep = deep;
  }).catch((e) => { deepLoading = false; window.__deepError = e.message; });
}
if (DEEP_ON) for (const [id, k] of [['deep-dive', 'dive'], ['deep-rov', 'rov']]) document.getElementById(id).addEventListener('click', () => deepLoad(k));
resize();
{ const p = PAR.get('22071') || PAR.get(D.parishes[0].id); const o = startSpot(p); teleport(o[0], o[1], 0); }
requestAnimationFrame(frame);
document.documentElement.dataset.parishesReady = '1';
'''

# CLASS (wave 8): the class session HUD + lesson moments at mapped places (web/classkit.py; play only, local,
# never a completion record). Mounted folded (compact) so it never covers the world's own controls.
# BEGIN PERF w13 (PERF·Map Performance) REVIEW13: a Drive/Boat (E) press with no parked vehicle within reach names that
# reason (parishes.novehicle) once all 8 locales carry the key (NEEDS i18n, logged); until then the press is refused
# without the wrong boat message. The key joins the used set, so a locale without it stops the build by name (fail closed).
if 'parishes.novehicle' in json.loads((ROOT / 'i18n/locales/en.json').read_text(encoding='utf-8'))['strings']:
    JS_KEYS.append('parishes.novehicle'); _USED.add('parishes.novehicle')   # _USED builds the run-time catalogue
    _pv = '    const v = fleetNearest({ x: eye.x, z: eye.z }, parked, 2.5);\n    if (!v) return false;\n'
    if JS.count(_pv) != 1:
        raise BuildError('build_parishes: PERF enterExit anchor (fleetNearest ... if (!v) return false;) must occur exactly once')
    JS = JS.replace(_pv, _pv.replace('if (!v) return false;', "if (!v) { toast(tr('parishes.novehicle')); return false; }"), 1)
# END PERF w13
# BEGIN WORLD w16 (WORLD·Worlds & Locales): Talk (T) with no NPC kit on this map (the Bay page switches NPCs off,
# KITS_OFF['npcs']) toasted the wave-5a stub-VEHICLE line - a wrong reason. It now names the real one,
# parishes.npc_off (8 locales). The key joins the used set, so a locale without it stops the build by name (fail closed).
T('parishes.npc_off')   # en must carry it (fail closed, named)
JS_KEYS.append('parishes.npc_off'); _USED.add('parishes.npc_off')
_WT = "function talk() { if (!npcKit) { toast(tr('parishes.stub_vehicle')); return null; }"
if JS.count(_WT) != 1:
    raise BuildError('build_parishes: WORLD w16 talk anchor (function talk() ... stub_vehicle) must occur exactly once')
JS = JS.replace(_WT, _WT.replace("tr('parishes.stub_vehicle')", "tr('parishes.npc_off')"), 1)
# END WORLD w16
# BEGIN WORLD w16c (WORLD·Worlds & Locales): Drive / Boat (setMode, ENV w15 boarding path) when NO parked vehicle of
# that medium stands anywhere on this map returned false silently. It now says so (parishes.novehicle_map, 8 locales);
# the ENV w15 block itself is not edited - its one anchor is rewritten here, exactly once, or the build stops by name.
T('parishes.novehicle_map')   # en must carry it (fail closed, named)
JS_KEYS.append('parishes.novehicle_map'); _USED.add('parishes.novehicle_map')
_WM = "    if (!v) return false;\n    applyMode('walk'); eye.x = v.st.x; eye.z = v.st.z; envBoardings++;\n"
if JS.count(_WM) != 1:
    raise BuildError('build_parishes: WORLD w16c setMode anchor (ENV w15 if (!v) return false; applyMode(walk) ...) must occur exactly once')
JS = JS.replace(_WM, _WM.replace('if (!v) return false;', "if (!v) { toast(tr('parishes.novehicle_map')); return false; }"), 1)
# END WORLD w16c
# GROUND2 BEGIN relief-overview (wave 16): the RECORDED relief patch is not drawn in the overview. Measured with
# ?relief=on (GROUND C, gate load 3.24): Bay overview triangles 06001 15,449 > 4,943 and 06081 8,060 > 1,980 because the
# patch merged into the land meshes stayed drawn there. elevOverview parks it (web/terrainkit.py terrainOverviewPark:
# the land meshes show their flat geometry) on the first overview frame and restores it on the way out, BEFORE
# elevRefresh runs; relief off returns at once (nothing merged). Page JS carries only the neutral RELIEF-OVERVIEW name.
_RO_CALL = '  if (!over) elevRefresh(eye.x, eye.z);'
_RO_DEF = '/* END ELEV w14 relief */\n'
if JS.count(_RO_CALL) != 1 or JS.count(_RO_DEF) != 1:
    raise BuildError('build_parishes: RELIEF-OVERVIEW anchors (frame elevRefresh call, END ELEV w14 relief) must occur exactly once')
JS = JS.replace(_RO_DEF, _RO_DEF + r"""/* RELIEF-OVERVIEW: the overview draws the flat land; the relief patch is parked there and restored on the way out */
let elevOver = false;
function elevOverview(over) {
  const E = elevState(); if (!E.on || over === elevOver) return;
  elevOver = over; const r = terrainOverviewPark(landMesh.values(), over);
  E.overview = { over, parked: r.parked, restored: r.restored, dropped: r.dropped };
  if (r.dropped) E.cellKey = '';   // a land mesh changed while parked: elevRefresh rebuilds the patch this frame
}
""", 1)
JS = JS.replace(_RO_CALL, '  elevOverview(over);   // RELIEF-OVERVIEW: park / restore the relief patch before it follows the eye\n' + _RO_CALL, 1)
# GROUND2 END relief-overview
# RELIEF BEGIN relief-aware (wave 22): the relief-aware ground rule beside the flat-ground one. window.__parishes.elev gets
# groundAudit() (terrainGroundAudit over the land meshes: flat vertices at y = 0, patch vertices on the lattice at height +
# lift, none under 0) and eyeAudit() (the drawn camera stands EYE[mode] above the ground under it). Page JS names only RELIEF-AWARE.
_RA_DEF = "  if (r.dropped) E.cellKey = '';   // a land mesh changed while parked: elevRefresh rebuilds the patch this frame\n}\n"
_RA_API = '  elev: { probe: (n) => elevProbe(n), refresh: () => elevRefresh(eye.x, eye.z, true),\n'
if JS.count(_RA_DEF) != 1 or JS.count(_RA_API) != 1:
    raise BuildError('build_parishes: RELIEF-AWARE anchors (elevOverview end, elev API head) must occur exactly once')
JS = JS.replace(_RA_DEF, _RA_DEF + r"""/* RELIEF-AWARE: the ground rule that holds with relief on AND off (beside the flat y = 0 rule, which still holds off / parked) */
function elevGroundAudit() {
  const E = elevSync(), all = [...landMesh.values()], drawn = all.filter((m) => m.parent), a = terrainGroundAudit(drawn, E.lat, E.R.lift_m, 0.002);   // judged: the land meshes in the scene (a streamed-out parish's mesh is not drawn)
  return { on: E.on, overview: elevOver, notInScene: all.length - drawn.length, ...a };
}
function elevEyeAudit() {
  const E = elevSync(), p = camera.position, g = E.on ? E.lat.height(p.x, p.z) : 0;
  return { on: E.on, mode, riding: !!riding, camY: +p.y.toFixed(3), ground: +g.toFixed(3), above: +(p.y - g).toFixed(3), eyeH: EYE[mode], avY: av ? +av.y.toFixed(3) : null };
}
""", 1)
JS = JS.replace(_RA_API, _RA_API + '    groundAudit: () => elevGroundAudit(), eyeAudit: () => elevEyeAudit(),\n', 1)
# RELIEF END relief-aware
# RELIEF BEGIN relief-held (wave 23): the relief patch is released when a land mesh streams out of the scene (wave 22 measured
# 965-6,569 stale patch vertices, up to 12 m off, held on the meshes of streamed-out parishes), and groundAudit() now also
# judges the meshes that are held but not in the scene (each must be flat: no patch, nothing parked, every vertex at y = 0).
# Re-entry gets a fresh patch from elevRefresh (E.ver changes when the loaded set changes). Page JS names only RELIEF-HELD.
_RH_STREAM = "for (const id of [...loaded]) if (!want.has(id)) { scene.remove(landMesh.get(id)); loaded.delete(id); changed = true; }"
_RH_AUDIT = "  return { on: E.on, overview: elevOver, notInScene: all.length - drawn.length, ...a };\n"
_RH_EYE = "avY: av ? +av.y.toFixed(3) : null };\n}\n"
if JS.count(_RH_STREAM) != 1 or JS.count(_RH_AUDIT) != 1 or JS.count(_RH_EYE) != 1:
    raise BuildError('build_parishes: RELIEF-HELD anchors (streamParishes stream-out line, elevGroundAudit return, elevEyeAudit end) must occur exactly once')
JS = JS.replace(_RH_STREAM, "for (const id of [...loaded]) if (!want.has(id)) { elevRelease(landMesh.get(id)); scene.remove(landMesh.get(id)); loaded.delete(id); changed = true; }", 1)
JS = JS.replace(_RH_AUDIT, "  const held = terrainHeldAudit(all.filter((m) => !m.parent));   // RELIEF-HELD: held but not in the scene - each must be flat\n  return { on: E.on, overview: elevOver, notInScene: all.length - drawn.length, ...a, held, heldBad: held.bad, released: E.released || 0, releasedVerts: E.releasedVerts || 0 };\n", 1)
JS = JS.replace(_RH_EYE, _RH_EYE + r"""/* RELIEF-HELD: a land mesh leaving the scene gives its relief patch back (flat geometry restored, patch disposed) */
function elevRelease(m) {
  if (!m || !ELEV_ST || !ELEV_ST.on) return;
  const r = terrainRelease(m); if (r.released) { ELEV_ST.released = (ELEV_ST.released || 0) + r.released; ELEV_ST.releasedVerts = (ELEV_ST.releasedVerts || 0) + r.verts; }
}
""", 1)
# RELIEF END relief-held
# WORLDHD BEGIN world-tex (wave 17, WORLDHD·High-res Worlds): SURFACE DETAIL BY DEVICE TIER on the walkable worlds.
# The ground, the streets and the kit buildings are flat colours (the ground: one 2048 px atlas over a whole parish, a few
# metres per texel at your feet). On a GPU that can afford it the page now multiplies world-space detail textures over
# them - grass or grain on the ground (picked by the land cover the atlas shows), asphalt on the streets, siding / brick /
# corrugated walls by AUTHORED land use, shingle roofs - generated in the browser by web/worldtexkit.py (patternkit
# recipes + painters), never fetched. Tiers mirror the 3D page: base (software rasteriser, < 4 GB, texture limit < 4096:
# NOTHING changes), high 1024 px, ultra 2048 px; ?tex= overrides; painted after the first frame, mipmapped + anisotropic;
# budget high 48 MB / ultra 144 MB (2048 -> 1024, then skip). Every texture covers fixed metres (tile_m x 4), the same at
# every tier. 0 draw calls and 0 triangles added. The Bay page inherits it. Page JS carries only the neutral WORLD-TEX.
from worldtexkit import worldtex_js, recipe_surfaces, WorldTexError  # noqa: E402
_WT_ANCHORS = {'def': 'const GROUND_PX = 2048;\n',
               'ground': "  m.customProgramCacheKey = () => 'parish-ground';\n",
               'road': "matRoad.customProgramCacheKey = () => 'parish-road';\n",
               'kit': "  m.customProgramCacheKey = () => 'parish-kit';\n",
               'kit_glsl': '  win = mix(win, winM, mid);\n'}
for _k, _a in _WT_ANCHORS.items():
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: WORLD-TEX anchor {_k} ({_a.strip()!r}) must occur exactly once, found {JS.count(_a)}')
try:
    _wt_surf = ([{'id': 'ground.grass', 'paint': 'grass', 'world_m': 4.0}]
                + recipe_surfaces([('ground.grain', 'render.stucco')])
                + [{'id': 'road.asphalt', 'paint': 'asphalt', 'world_m': 6.0}]
                + recipe_surfaces([('roof.shingle', 'roof.asphalt_shingle'), ('wall.residential', 'siding.clapboard'),
                                   ('wall.commercial', 'brick.running'), ('wall.industrial', 'metal.corrugated')]))
    _WT_DEF = worldtex_js(_wt_surf, {'high': 48, 'ultra': 144}, {
        # the ground: grain on built land, grass where the atlas is green; the ground's grain is fainter than a wall's courses
        'ground': {'anchor': '#include <alphamap_fragment>', 'normal': 'vec3(0.0, 1.0, 0.0)', 'glsl': """{ float wtF = (1.0 - smoothstep(60.0, 260.0, vWtD)) * uWtAmt * 1.5; vec3 wtC = diffuseColor.rgb;
  float wtG = clamp((wtC.g - max(wtC.r, wtC.b)) * 8.0, 0.0, 1.0);
  diffuseColor.rgb *= mix(1.0, mix(TEX(ground.grain, vWtP.xz), TEX(ground.grass, vWtP.xz), wtG), wtF); }
"""},
        # streets: the carriageway faces only (the facade kit's parts share this buffer and stand upright)
        'road': {'anchor': '#include <alphamap_fragment>', 'normal': 'objectNormal', 'glsl': """{ float wtF = (1.0 - smoothstep(80.0, 300.0, vWtD)) * step(0.85, abs(normalize(vWtN).y)) * uWtAmt;
  diffuseColor.rgb *= mix(1.0, TEX(road.asphalt, vWtP.xz), wtF); }
"""},
        # the building kit: walls by AUTHORED land use, roofs; in front of the windows, so glazing is never bricked over
        'kit': {'anchor': _WT_ANCHORS['kit_glsl'], 'normal': 'objectNormal', 'glsl': """  { float wtF = (1.0 - smoothstep(60.0, 240.0, vWtD)) * uWtAmt, wtRoof = step(0.4, n.y), wtRes = 1.0 - com - ind;
    vec2 wq = vec2(u, vKitW.y);
    float wtW = TEX(wall.residential, wq) * wtRes + TEX(wall.commercial, wq) * com + TEX(wall.industrial, wq) * ind;
    float wtR = TEX(roof.shingle, vKitW.xz);
    diffuseColor.rgb *= mix(1.0, mix(wtW, wtR, wtRoof), max(wall, wtRoof) * wtF); }
"""}})
except (WorldTexError, SystemExit) as _e:
    raise BuildError(f'build_parishes: {_e}')
JS = JS.replace(_WT_ANCHORS['def'], _WT_DEF + _WT_ANCHORS['def'], 1)
JS = JS.replace(_WT_ANCHORS['ground'], _WT_ANCHORS['ground'] + "  worldTexHook(m, 'ground');   // WORLD-TEX\n", 1)
JS = JS.replace(_WT_ANCHORS['road'], _WT_ANCHORS['road'] + "worldTexHook(matRoad, 'road');   // WORLD-TEX\n", 1)
JS = JS.replace(_WT_ANCHORS['kit'], _WT_ANCHORS['kit'] + "  worldTexHook(m, 'kit');   // WORLD-TEX\n", 1)
# WORLDHD END world-tex
# REALISM BEGIN (wave 19, REALISM·Realistic Look): ONE physically based look from web/lookkit.py - ACES Filmic, sRGB
# output, the stated worlds exposure (0.95); the one sun and one sky hemisphere set by the kit's AUTHORED rule from the
# sun's own elevation (Meinel air mass for intensity, a Tanner-Helland colour temperature, an 8000 K sky); the one
# water material becomes a standard (PBR) material of the water class (roughness / metalness from the shared table).
# Land, buildings and trees stay diffuse (Lambert = roughness 1, metalness 0): a per-pixel PBR ground would be paid on
# every pixel of a software-rasterised frame. Only uniforms and one shader change: 0 draw calls and 0 triangles added.
# Page JS carries only the neutral LOOK-KIT.
from lookkit import look_js as _look_js, LookError as _LookError  # noqa: E402
try:
    _LOOK_JS = _look_js('parishes')
except _LookError as _e:
    raise BuildError(f'build_parishes: {_e}')
_LK_SUN = 'const sun = new THREE.DirectionalLight(0xfff0d6, 1.75); sun.position.copy(SUN); scene.add(sun);\n'
_LK_WATER = 'const matWater = new THREE.MeshLambertMaterial({ color: 0x3E6E8E, emissive: 0x9FC4DC, emissiveIntensity: 0.06 }), '
_LK_FLAT = 'const FLAT_LIGHT = '
for _a in (_LK_SUN, _LK_WATER, _LK_FLAT):
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: LOOK-KIT anchor must occur exactly once, found {JS.count(_a)}: {_a[:60]!r}')
if not JS.index(_LK_SUN) < JS.index(_LK_FLAT):
    raise BuildError('build_parishes: LOOK-KIT: the sun must be set before FLAT_LIGHT bakes it into the land')
# the sun and sky are set by the rule BEFORE FLAT_LIGHT bakes them into the unlit land, so land and lit surfaces agree
JS = JS.replace(_LK_SUN, _LK_SUN + _LOOK_JS + 'lookRenderer(renderer); lookSun(sun, hemi);   // LOOK-KIT\n', 1)
_lk_i = JS.index(_LK_WATER)
_lk_e = JS.index('\n', _lk_i) + 1
JS = (JS[:_lk_i] + _LK_WATER.replace('MeshLambertMaterial', 'MeshStandardMaterial') + JS[_lk_i + len(_LK_WATER):_lk_e]
      + 'lookMats({ matWater });   // LOOK-KIT\n' + JS[_lk_e:])
# REALISM END
# BEGIN HIVE w16 (HIVE·Omega Hive Agents): the world guides walking this map speak - on a click only - with the voice
# the Omega Hive (hive/registry/hive.json) gives them: a Speak and a Mute button join the NPC dialogue, and Speak says the
# registry line the dialogue is showing, on an on-device voice, at the guide's AUTHORED pitch and rate (web/hivekit.py).
# Classroom mode starts muted and speaks only play-safe guides' unheld lines. The Speak / Mute words travel in the hive
# block (hive.* keys, 8 locales), so this map's run-time catalogue is unchanged. Every NPC placed on this map must have a
# hive voice, or the build stops by name. Off (no block, no bytes) where the NPC kit is off, as on the Bay page.
HIVE_TAIL = ''
if NPC_DATA is not None and (ROOT / 'hive/registry/hive.json').exists():
    from hivekit import voice_data as _hive_voices, HIVE_PARISH_JS, world_embed  # noqa: E402
    _hive_ids = {'npc:' + n['id'] for n in NPC_DATA['npcs']}
    _hive = _hive_voices(_hive_ids)
    if {a['id'] for a in _hive['agents']} != _hive_ids:
        raise BuildError('build_parishes: HIVE w16 - NPCs on this map with no hive voice: '
                         f'{sorted(_hive_ids - {a["id"] for a in _hive["agents"]})[:3]}')
    if JS.count('window.__parishes = {') != 1:
        raise BuildError('build_parishes: HIVE w16 mount anchor `window.__parishes = {` must occur exactly once')
    JS = JS.replace('window.__parishes = {', HIVE_PARISH_JS + 'window.__hiveWorld = hiveWorld;\nwindow.__parishes = {', 1)
    HIVE_TAIL = world_embed(_hive)
# END HIVE w16
# AVATAR BEGIN (wave 17 B1, AVATAR·Agents Embodied): the world guides wear the rest of their Omega Hive outfit (hair,
# sleeves in their top colour, a tool belt - three InstancedMeshes, one draw call each, hidden in the overview with the
# NPC kit's own parts), open their dialogue on the line the AUTHORED-trait rule picks (an index into their own npcs.json
# knowledge lines; web/hivekit.py behaviour()), and make one idle gesture (wave / nod / point) as an instance transform.
# The kit's body colours are its npcs.json proxy hexes; the build holds them equal to the roster's. SCRIPTED: no line is
# written here; page markers are neutral (AGENT-AVATAR). Off (no block, no bytes) where the NPC kit is off.
AV_GUIDES = None
if NPC_DATA is not None and (ROOT / 'hive/registry/hive.json').exists():
    from hivekit import guide_rows as _av_guides, hive_registry as _av_reg, AVATAR_PARISH_OPEN_JS, AVATAR_PARISH_JS  # noqa: E402
    _av_ids = {'npc:' + n['id'] for n in NPC_DATA['npcs']}
    AV_GUIDES = _av_guides(_av_ids)
    if {r['k'] for r in AV_GUIDES['rows']} != {n['id'] for n in NPC_DATA['npcs']}:
        raise BuildError('build_parishes: AGENT-AVATAR - guides on this map with no roster outfit: '
                         f'{sorted({n["id"] for n in NPC_DATA["npcs"]} - {r["k"] for r in AV_GUIDES["rows"]})[:3]}')
    _av_hive = {a['id']: a for a in _av_reg()['agents']}
    for _n in NPC_DATA['npcs']:
        _hx = _av_hive['npc:' + _n['id']]['avatar']['proxy']
        for _k, _v in _n['appearance']['proxy'].items():
            if (_v['hex'] if _v else None) != (_hx[_k]['hex'] if _hx.get(_k) else None):
                raise BuildError(f'build_parishes: AGENT-AVATAR - guide {_n["id"]} {_k} colour is not its roster outfit\'s')
        _o = next(r for r in AV_GUIDES['rows'] if r['k'] == _n['id'])
        if not (0 <= _o['o'] < len(_n['knowledge']) and 0 <= _o['o12'] < len(_n['knowledge'])):
            raise BuildError(f'build_parishes: AGENT-AVATAR - guide {_n["id"]} opens past its knowledge lines')
    _AV_P = [
        ('    talking = a; lineIdx = 0; a.follow = null;\n',
         '    talking = a; lineIdx = opt.openAt ? opt.openAt(a.npc) : 0; a.follow = null;   // AGENT-AVATAR: the opener\n'),
        ('    labels: labelsFrom(tr),\n', '    labels: labelsFrom(tr),\n    openAt: agentGuideOpen,   // AGENT-AVATAR\n'),
        ('function talk() {', AVATAR_PARISH_OPEN_JS.lstrip('\n') + AVATAR_PARISH_JS.lstrip('\n') + 'function talk() {'),
    ]
    for _o, _n2 in _AV_P:
        if JS.count(_o) != 1:
            raise BuildError(f'build_parishes: AGENT-AVATAR anchor must occur exactly once: {_o.strip()[:60]!r}')
        JS = JS.replace(_o, _n2, 1)
    _AV_UP = '  if (npcKit && !over) npcKit.update(dt, { x: eye.x, z: eye.z }, npcClock.tick(dt));'
    if JS.count(_AV_UP) != 1:
        raise BuildError('build_parishes: AGENT-AVATAR anchor (the NPC kit update in the frame) must occur exactly once')
    _i = JS.index('\n', JS.index(_AV_UP)) + 1
    JS = JS[:_i] + '  if (agentGuides && !over) agentGuides.frame(dt, eye.x, eye.z);   // AGENT-AVATAR\n' + JS[_i:]
# AVATAR END
# STREETS BEGIN street-kit (wave 17, STREETS·World Exteriors): STREET-LEVEL SCENE DETAIL in the walkable worlds.
# Near the eye the page now dresses the streamed lots and the meshed streets with generic, AUTHORED-by-rule forms:
#   house fronts  - a porch deck under the existing porch canopy and two steps down to the front yard (stoop);
#   residential lots - a picket fence, a low brick wall or a hedge on the back and both sides (the front stays open
#                   for the walk and the driveway strip, which no box ever enters);
#   kerb side     - a post mailbox right of the front walk, just behind the sidewalk;
#   junctions     - on the four sidewalk corners of every meshed crossing: a street-name signpost, a hydrant on the
#                   diagonal, a collection mailbox (residential) or a bin, and a bus-stop shelter where a non-local
#                   street meets (else a bench).
# Rule inputs: the streamed lots (house family, yaw to the street), the AUTHORED land use, the meshed street segments
# (carriageway / sidewalk widths, class) and the AUTHORED water. Every box footprint (corners, centre, and every 2.5 m
# along a long box) must be on dry in-parish land; lot boxes stay behind the sidewalk, corner boxes stay off the
# carriageway, and no box enters another lot's house footprint or any driveway strip. ONE InstancedMesh of boxes
# (+1 draw call), pooled nearest-first: at most SK_CAP boxes (12 triangles each) within SK_R m of the eye; hidden in the
# overview. The boxes the walker meets are physkit 'prop' boxes (solid). Not a survey of real street furniture.
# The Bay page inherits it (web/build_bayworld.py execs this builder). Page markers are neutral: STREET-KIT.
_SK_JS = r"""/* STREET-KIT BEGIN: AUTHORED street-level detail near the eye - stoops and steps, lot fences / low walls / hedges,
   kerb-side mailboxes, and junction-corner furniture (signposts, hydrants, collection mailboxes or bins, benches or
   bus-stop shelters), placed by rule from the streamed lots, the AUTHORED land use and the meshed streets; never on a
   carriageway, a sidewalk run, a driveway strip or AUTHORED water. ONE InstancedMesh of boxes, pooled nearest-first
   within SK_R m (SK_CAP boxes), hidden in the overview; the boxes are solid to the walker. Generic forms. */
/* STREET-KIT CORE BEGIN */
const SK_R = 90, SK_CAP = 300, SK_DRIVE_W = 2.8, SK_FENCE_M = 1.6;
const SK_COL = { deck: 0x8b6f52, step: 0xbdb8ad, picket: 0xe9e4d8, wall: 0x9a5a44, hedge: 0x3f6b35, post: 0x4a3b2a, box: 0x2d2f33,
  pole: 0x6e7378, blade: 0x2f6b45, hydrant: 0xb8322a, bin: 0x2f4a3a, drop: 0x2c4a7a, bench: 0x8a6a48, roof: 0x5b6166, glass: 0x9fb7c4 };
const SK_FAMS = ['stoop', 'fence', 'mailbox', 'signpost', 'hydrant', 'bin', 'bench', 'shelter'];
/* a box: [cx, cz, yaw, y0, sx, sy, sz, colour, solid]; yaw is three.js rotation about +y (local x -> (cos, -sin)) */
function skPts(b) {
  const c = Math.cos(b[2]), s = Math.sin(b[2]), hx = b[4] / 2, hz = b[6] / 2, P = (a, e) => [b[0] + c * a + s * e, b[1] - s * a + c * e];
  const out = [P(-hx, -hz), P(hx, -hz), P(hx, hz), P(-hx, hz), [b[0], b[1]]];
  if (hx > 1.25) for (let a = -hx + 2.5; a < hx; a += 2.5) out.push(P(a, 0));
  if (hz > 1.25) for (let e = -hz + 2.5; e < hz; e += 2.5) out.push(P(0, e));
  return out;
}
/* [carriageway clearance, sidewalk-outer-edge clearance] of a point against the meshed street segments (m; < 0 = on it) */
function skClear(x, z, segs) {
  let car = Infinity, walk = Infinity;
  for (const s of segs) {
    const t = Math.max(0, Math.min(s.L, (x - s.ax) * s.dx + (z - s.az) * s.dz)), d = Math.hypot(x - s.ax - s.dx * t, z - s.az - s.dz * t);
    car = Math.min(car, d - s.cw); walk = Math.min(walk, d - s.cw - s.sw);
  }
  return [car, walk];
}
function skIn(f, x, z) { const dx = x - f.x, dz = z - f.z; return Math.abs(f.c * dx - f.s * dz) < f.hx && Math.abs(f.s * dx + f.c * dz) < f.hz; }
/* the AUTHORED placement rule for one box: dry in-parish land; a lot box behind the sidewalk (walk >= 0.25 m), a corner
   box off the carriageway (car >= 0.3 m); never inside an avoided footprint (other houses, driveway strips) */
function skOk(b, segs, env, corner, avoid) {
  for (const [x, z] of skPts(b)) {
    if (!env.dry(x, z)) return false;
    const [car, walk] = skClear(x, z, segs);
    if (corner ? car < 0.3 : walk < 0.25) return false;
    for (const f of avoid) if (skIn(f, x, z)) return false;
  }
  return true;
}
function skFrame(L) { const y = L[6]; return { x: L[0], z: L[1], c: Math.cos(y), s: Math.sin(y) }; }
function skAt(o, lx, lz) { return [o.x + o.c * lx + o.s * lz, o.z - o.s * lx + o.c * lz]; }
/* a house's footprint with its porch (local z -d/2 .. 0.74 d), and its driveway strip: local x -w/2 .. -w/2 + SK_DRIVE_W,
   from the porch line toward the street until it meets the carriageway (at most 30 m) */
function skFoot(L) {
  const o = skFrame(L), w = L[2], d = L[4], porch = L[5] === 'house' ? 0.74 : 0.5, [x, z] = skAt(o, 0, (porch - 0.5) * d / 2);
  return { x, z, c: o.c, s: o.s, hx: w / 2 + 0.2, hz: (0.5 + porch) * d / 2 + 0.2 };
}
function skDrive(L, segs) {
  const o = skFrame(L), w = L[2], d = L[4], lx = -w / 2 + SK_DRIVE_W / 2; let len = 30;
  for (let t = 0; t < 30; t += 0.5) { const p = skAt(o, lx, 0.74 * d + t); if (skClear(p[0], p[1], segs)[0] < 0) { len = t; break; } }
  const [x, z] = skAt(o, lx, 0.74 * d + len / 2); return { x, z, c: o.c, s: o.s, hx: SK_DRIVE_W / 2, hz: len / 2, drive: true };
}
function skLot(L, segs, env, avoid) {
  const [x, z, w, , d, fam, yaw] = L; if (fam !== 'house') return [];
  const o = skFrame(L), out = [], k = Math.round(x) + ',' + Math.round(z);
  const box = (lx, lz, y0, sx, sy, sz, col, solid, yw) => { const [bx, bz] = skAt(o, lx, lz); return [bx, bz, yw === undefined ? yaw : yw, y0, sx, sy, sz, col, solid]; };
  const push = (f, boxes, i) => { if (boxes.every((b) => skOk(b, segs, env, false, avoid))) out.push({ fam: f, k: 'l' + k + ':' + f + i, x: boxes[0][0], z: boxes[0][1], boxes }); };
  /* stoop: a deck under the porch canopy (local z 0.5 d .. 0.74 d) and two steps down toward the street */
  push('stoop', [box(0, 0.62 * d, 0, 0.6 * w, 0.36, 0.24 * d, SK_COL.deck, 1), box(0, 0.74 * d + 0.18, 0, 1.8, 0.24, 0.36, SK_COL.step, 1), box(0, 0.74 * d + 0.54, 0, 1.8, 0.12, 0.36, SK_COL.step, 1)], 0);
  /* fence on the back and both sides (front open): picket, low wall or hedge by the lot's hash; residential only */
  if (env.use(x, z) === 'residential') {
    const h = env.hash(Math.round(x), Math.round(z), 41), m = SK_FENCE_M;
    const [H, T, col] = h < 0.5 ? [0.95, 0.06, SK_COL.picket] : h < 0.8 ? [0.6, 0.28, SK_COL.wall] : [1.1, 0.6, SK_COL.hedge];
    push('fence', [box(0, -(d / 2 + m), 0, w + 2 * m, H, T, col, 1)], 0);
    push('fence', [box(-(w / 2 + m), -m / 2, 0, T, H, d + m, col, 1)], 1);
    push('fence', [box(w / 2 + m, -m / 2, 0, T, H, d + m, col, 1)], 2);
  }
  /* mailbox: right of the front walk (never the driveway side), on the last yard point >= 0.8 m behind the sidewalk */
  if (env.hash(Math.round(x), Math.round(z), 42) < 0.7) {
    const xm = w / 4 + 0.6; let at = null;
    for (let t = 0.74 * d + 1.2; t < 0.74 * d + 30; t += 0.5) { const p = skAt(o, xm, t); if (skClear(p[0], p[1], segs)[1] < 0.8) { at = t - 0.5; break; } }
    if (at !== null && at >= 0.74 * d + 1.2) push('mailbox', [box(xm, at, 0, 0.09, 1.05, 0.09, SK_COL.post, 1), box(xm, at, 1.0, 0.22, 0.24, 0.48, SK_COL.box, 0)], 0);
  }
  return out;
}
/* meshed street crossings near the eye: two segments that cross (not near-parallel), counted once per 8 m; a polyline
   bend (two segment ends meeting, nothing else) is not a junction */
function skKey(s) { return [s.ax, s.az, s.bx, s.bz].map((v) => v.toFixed(2)).join(); }
function skJunctions(segs, eye, R) {
  const out = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const [s, t] = skKey(segs[i]) < skKey(segs[j]) ? [segs[i], segs[j]] : [segs[j], segs[i]], den = s.dx * t.dz - s.dz * t.dx;   // pair order is canonical
    if (Math.abs(den) < 0.26) continue;
    const rx = t.ax - s.ax, rz = t.az - s.az, u = (rx * t.dz - rz * t.dx) / den, v = (rx * s.dz - rz * s.dx) / den;
    if (u < -0.5 || u > s.L + 0.5 || v < -0.5 || v > t.L + 0.5) continue;   // street polylines meet at shared vertices: 0.5 m tolerance
    const jx = s.ax + s.dx * u, jz = s.az + s.dz * u;
    if (Math.hypot(jx - eye.x, jz - eye.z) > R + 10 || out.some((q) => Math.hypot(q.x - jx, q.z - jz) < 8)) continue;
    const inner = (u > 2 && u < s.L - 2) || (v > 2 && v < t.L - 2);
    let arms = 0; for (const g of segs) { const tt = Math.max(0, Math.min(g.L, (jx - g.ax) * g.dx + (jz - g.az) * g.dz)); if (Math.hypot(jx - g.ax - g.dx * tt, jz - g.az - g.dz * tt) < 1) arms++; }
    if (!inner && arms < 3) continue;
    out.push({ x: jx, z: jz, s, t, den });
  }
  return out;
}
/* the four sidewalk corners of a junction (0: -s -t, 1: +s -t, 2: +s +t, 3: -s +t); the junction's hash picks corner k0:
   k0 signpost, k0 + 2 (the diagonal) hydrant, k0 + 1 collection mailbox (residential) or bin, k0 + 3 bus-stop shelter
   where a non-local street meets (bench if it does not fit), else a bench on half the junctions */
function skCorner(J, segs, env, avoid) {
  const { s, t } = J, ad = Math.abs(J.den), out = [], k0 = Math.floor(env.hash(Math.round(J.x), Math.round(J.z), 31) * 4) % 4;
  const a = (t.cw + 0.55 * t.sw) / ad, b = (s.cw + 0.55 * s.sw) / ad, ys = Math.atan2(-s.dz, s.dx), yt = Math.atan2(-t.dz, t.dx);
  const kt = env.roadY + Math.max(s.kh, t.kh), SG = [[-1, -1], [1, -1], [1, 1], [-1, 1]], key = Math.round(J.x) + ',' + Math.round(J.z);
  const bus = s.cls !== 'local' ? s : t.cls !== 'local' ? t : null;
  for (let r = 0; r < 4; r++) {
    const ci = (k0 + r) % 4, [g1, g2] = SG[ci], px = J.x + g1 * a * s.dx + g2 * b * t.dx, pz = J.z + g1 * a * s.dz + g2 * b * t.dz;
    const B = (dx, dz, y0, sx, sy, sz, col, solid, yw) => [px + dx, pz + dz, yw, kt + y0, sx, sy, sz, col, solid];
    const tries = [];
    if (r === 0) tries.push(['signpost', [B(0, 0, 0, 0.1, 2.9, 0.1, SK_COL.pole, 1, ys), B(0, 0, 2.55, 0.95, 0.2, 0.03, SK_COL.blade, 0, ys), B(0, 0, 2.78, 0.95, 0.2, 0.03, SK_COL.blade, 0, yt)]]);
    if (r === 2) tries.push(['hydrant', [B(0, 0, 0, 0.32, 0.62, 0.32, SK_COL.hydrant, 1, ys), B(0, 0, 0.62, 0.22, 0.14, 0.22, SK_COL.hydrant, 0, ys), B(0, 0, 0.36, 0.5, 0.12, 0.12, SK_COL.hydrant, 0, ys)]]);
    if (r === 1) tries.push(env.use(px, pz) === 'residential' ? ['mailbox', [B(0, 0, 0, 0.5, 1.1, 0.5, SK_COL.drop, 1, ys)]] : ['bin', [B(0, 0, 0, 0.55, 0.95, 0.55, SK_COL.bin, 1, ys)]]);
    if (r === 3) {
      /* along the bus street, away from the crossing (g: the corner's side of the junction), its back to the lots */
      const q = bus || s, nx = -q.dz, nz = q.dx, sd = (px - J.x) * nx + (pz - J.z) * nz >= 0 ? 1 : -1, ox = nx * sd, oz = nz * sd, yq = Math.atan2(-q.dz, q.dx);
      const g = (px - J.x) * q.dx + (pz - J.z) * q.dz >= 0 ? 1 : -1, sx = q.dx * g, sz = q.dz * g;
      if (bus) tries.push(['shelter', [B(sx * 1.6 + ox * 0.2, sz * 1.6 + oz * 0.2, 2.4, 3.0, 0.12, 1.4, SK_COL.roof, 0, yq), B(sx * 1.6 + ox * 0.8, sz * 1.6 + oz * 0.8, 0, 3.0, 2.4, 0.06, SK_COL.glass, 1, yq),
        B(sx * 3.07 + ox * 0.15, sz * 3.07 + oz * 0.15, 0, 0.06, 2.4, 1.2, SK_COL.glass, 1, yq), B(sx * 1.6 + ox * 0.45, sz * 1.6 + oz * 0.45, 0, 2.0, 0.45, 0.45, SK_COL.bench, 1, yq)]]);
      if (bus || env.hash(Math.round(J.x), Math.round(J.z), 32) < 0.5) tries.push(['bench', [B(sx * 1.0, sz * 1.0, 0, 1.8, 0.45, 0.5, SK_COL.bench, 1, yq), B(sx * 1.0 + ox * 0.22, sz * 1.0 + oz * 0.22, 0.45, 1.8, 0.5, 0.07, SK_COL.bench, 0, yq)]]);
    }
    for (const [f, boxes] of tries) if (boxes.every((bx) => skOk(bx, segs, env, true, avoid))) { out.push({ fam: f, k: 'j' + key + ':' + ci, x: px, z: pz, boxes }); break; }
  }
  return out;
}
/* the pool: every candidate within SK_R of the eye, nearest first (ties by key), whole items only, <= SK_CAP boxes */
function skPlan(eye, lots, segs, env) {
  const R = env.R, cand = [], fam = Object.fromEntries(SK_FAMS.map((f) => [f, 0]));
  const near = lots.filter((L) => Math.hypot(L[0] - eye.x, L[1] - eye.z) < R + 30).map((L) => ({ L, f: skFoot(L), dr: L[5] === 'house' ? skDrive(L, segs) : null }));
  for (const q of near) {
    if (q.L[5] !== 'house' || Math.hypot(q.L[0] - eye.x, q.L[1] - eye.z) > R + 15) continue;
    const avoid = [q.dr]; for (const o of near) if (o !== q && Math.hypot(o.L[0] - q.L[0], o.L[1] - q.L[1]) < 45) { avoid.push(o.f); if (o.dr) avoid.push(o.dr); }
    cand.push(...skLot(q.L, segs, env, avoid));
  }
  const junctions = skJunctions(segs, eye, R), every = [];   // corner furniture avoids every house and driveway strip too
  for (const o of near) { every.push(o.f); if (o.dr) every.push(o.dr); }
  for (const J of junctions) cand.push(...skCorner(J, segs, env, every));
  for (const it of cand) it.d = Math.hypot(it.x - eye.x, it.z - eye.z);
  const keep = cand.filter((it) => it.d <= R).sort((p, q) => p.d - q.d || (p.k < q.k ? -1 : p.k > q.k ? 1 : 0));
  const items = []; let boxes = 0, dropped = 0;
  for (const it of keep) { if (boxes + it.boxes.length > env.cap) { dropped++; continue; } items.push(it); boxes += it.boxes.length; fam[it.fam]++; }
  return { items, boxes, fam, cand: cand.length, dropped, junctions: junctions.length };
}
/* STREET-KIT CORE END */
const skGeo = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);   // a unit box standing on y = 0
const skMesh = new THREE.InstancedMesh(skGeo, new THREE.MeshLambertMaterial({ color: 0xffffff }), SK_CAP);
skMesh.count = 0; skMesh.frustumCulled = false; skMesh.name = 'street-kit'; skMesh.userData.streetKit = true;
skMesh.setColorAt(0, new THREE.Color(0xffffff)); scene.add(skMesh);
const SK = { on: true, key: '', t: 0, plan: null, solids: [], refreshes: 0, ms: 0 };
const skM4 = new THREE.Matrix4(), skQ = new THREE.Quaternion(), skV = new THREE.Vector3(), skS = new THREE.Vector3(), skC = new THREE.Color(), skUP = new THREE.Vector3(0, 1, 0);
function skEnv() { return { R: SK_R, cap: SK_CAP, roadY: ROAD_Y, hash: (x, z, k) => wildsHash(x, z, SEED, k), use: landUse, dry: (x, z) => !!parishAt(x, z) && !inWaterAt(x, z) }; }
function streetKitRefresh() {
  const t0 = performance.now(), lots = [];
  for (const c of chunkData.values()) for (const L of c.block) if (Math.abs(L[0] - eye.x) < SK_R + 40 && Math.abs(L[1] - eye.z) < SK_R + 40 && roadStreamed(L[0], L[1])) lots.push(L);
  const P = skPlan({ x: eye.x, z: eye.z }, lots, [...segsNear(eye.x, eye.z, SK_R + 40)], skEnv());
  let n = 0; const solids = [];
  for (const it of P.items) for (const b of it.boxes) {
    skM4.compose(skV.set(b[0], b[3] + elevY(b[0], b[1]), b[1]), skQ.setFromAxisAngle(skUP, b[2]), skS.set(b[4], b[5], b[6]));
    skMesh.setMatrixAt(n, skM4); skMesh.setColorAt(n++, skC.set(b[7]));
    if (b[8]) solids.push({ id: 'k' + solids.length, cx: b[0], cz: b[1], hx: Math.max(b[4] / 2, 0.12), hz: Math.max(b[6] / 2, 0.12), yaw: b[2], y0: b[3], y1: b[3] + b[5], kind: 'prop' });
  }
  skMesh.count = n; skMesh.instanceMatrix.needsUpdate = true; if (skMesh.instanceColor) skMesh.instanceColor.needsUpdate = true;
  SK.plan = P; SK.solids = solids; SK.refreshes++; SK.ms = +(performance.now() - t0).toFixed(1); markPhys();
}
function streetKitSolids() { return SK.on ? SK.solids : []; }
/* called from frame() after perfCull: hidden in the overview; re-planned per 8 m of travel or when chunks / streets change */
function streetKitFrame(over) {
  skMesh.visible = SK.on && !over;
  if (over || !SK.on) return;
  const now = performance.now(); if (now - SK.t < 250) return;
  const key = Math.round(eye.x / 8) + ',' + Math.round(eye.z / 8) + ',' + chunkData.size + ',' + queue.length + ',' + roadSegs + ',' + loaded.size;
  if (key === SK.key) return;
  SK.t = now; SK.key = key; streetKitRefresh();
}
window.__streetKit = {
  stats: () => ({ on: SK.on, visible: skMesh.visible, count: skMesh.count, tris: skMesh.count * 12, cap: SK_CAP, radius: SK_R, solids: SK.solids.length,
    refreshes: SK.refreshes, ms: SK.ms, fam: SK.plan ? { ...SK.plan.fam } : null, cand: SK.plan ? SK.plan.cand : 0, dropped: SK.plan ? SK.plan.dropped : 0,
    junctions: SK.plan ? SK.plan.junctions : 0, far: SK.plan ? SK.plan.items.filter((it) => it.d > SK_R).length : 0 }),
  set: (on) => { SK.on = !!on; SK.key = ''; markPhys(); return SK.on; },
  items: () => (SK.plan ? SK.plan.items.map((it) => ({ fam: it.fam, x: +it.x.toFixed(2), z: +it.z.toFixed(2), d: +it.d.toFixed(1), boxes: it.boxes.map((b) => b.slice(0, 7).map((v) => +v.toFixed(3))) })) : []),
  segsNear: (r) => [...segsNear(eye.x, eye.z, r || SK_R + 40)].map((s) => ({ ax: s.ax, az: s.az, dx: s.dx, dz: s.dz, L: s.L, cw: s.cw, sw: s.sw })),
  dry: (x, z) => !!parishAt(x, z) && !inWaterAt(x, z),
};
/* STREET-KIT END */
"""
_SK_ANCHORS = [
    ('window.__parishes = {', _SK_JS + 'window.__parishes = {'),
    ('  perfCull(over);   // PERF w13 (after placeCamera: fog.far is the view\'s)\n',
     '  perfCull(over);   // PERF w13 (after placeCamera: fog.far is the view\'s)\n  streetKitFrame(over);   // STREET-KIT\n'),
    ('  for (const b of curbBoxes) list.push(b);\n',
     '  for (const b of curbBoxes) list.push(b);\n  for (const b of streetKitSolids()) list.push(b);   // STREET-KIT: the street-level boxes near the eye are solid\n'),
]
for _a, _b in _SK_ANCHORS:
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: STREET-KIT anchor must occur exactly once, found {JS.count(_a)}: {_a.strip()[:60]!r}')
    JS = JS.replace(_a, _b, 1)
# STREETS END street-kit
# RENDER-CULL BEGIN fabric-view-cull (wave 20, RENDER·Frame Cost): the fabric InstancedMeshes (houses, midrise, trees, lamps)
# are each ONE draw call but SwiftShader still shades every instance's vertices, also the ones behind the camera (the 22051
# border view: houses 28,116 + trees 30,540 + midrise 6,430 + lamps 3,708 of 85,890 triangles; frustumCulled is false on
# purpose because the instances span the whole 7x7 chunk window). This keeps the BUILT instances in a snapshot (what the
# eval's fabric floor, the kit rows and the elevation audit count) and fills the meshes' own arrays with only the instances
# whose bounding sphere touches the camera frustum (inflated 4 m + 2.5 % of its distance; a re-cull runs at every 2 m of travel or
# half a degree of turn, so the drift between two culls never shows a pop). Same instances on screen: lossless, no ceiling or target touched. DIAG.noCull
# (eval only) draws all of them again, as it does for the PERF w13 culls.
_FC_JS = r"""
/* FABRIC-CULL BEGIN: draw only the fabric instances inside the view frustum; the built set stays in FAB */
const FAB = { fam: [], key: '', drawn: { house: 0, midrise: 0, tree: 0, lamp: 0 }, culls: 0, ms: 0 };
const FAB_PM = new THREE.Matrix4(), FAB_FR = new Float32Array(24);
function fabSnapshot() {
  FAB.fam = [['house', houses], ['midrise', blocks], ['tree', trees], ['lamp', lamps]].map(([name, m]) => {
    const n = m.count, g = m.geometry; if (!g.boundingSphere) g.computeBoundingSphere();
    const mat = m.instanceMatrix.array.slice(0, n * 16), sp = new Float32Array(n * 4), c = g.boundingSphere.center, R = g.boundingSphere.radius;
    for (let i = 0; i < n; i++) {
      const o = i * 16, sx = Math.hypot(mat[o], mat[o + 1], mat[o + 2]), sy = Math.hypot(mat[o + 4], mat[o + 5], mat[o + 6]), sz = Math.hypot(mat[o + 8], mat[o + 9], mat[o + 10]);
      sp[i * 4] = mat[o] * c.x + mat[o + 4] * c.y + mat[o + 8] * c.z + mat[o + 12];
      sp[i * 4 + 1] = mat[o + 1] * c.x + mat[o + 5] * c.y + mat[o + 9] * c.z + mat[o + 13];
      sp[i * 4 + 2] = mat[o + 2] * c.x + mat[o + 6] * c.y + mat[o + 10] * c.z + mat[o + 14];
      sp[i * 4 + 3] = R * Math.max(sx, sy, sz);
    }
    const ku = g.attributes.kitUse;
    return { name, m, n, mat, sp, col: m.instanceColor ? m.instanceColor.array.slice(0, n * 3) : null, use: ku ? ku.array.slice(0, n) : null, kuAttr: ku || null };
  });
  FAB.key = '';
}
const fabFam = (m) => FAB.fam.find((f) => f.m === m) || null;
const fabBuilt = (m) => { const f = fabFam(m); return f ? f.n : m.count; };
function fabPlanes() {
  FAB_PM.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  const q = FAB_PM.elements, F = FAB_FR;   // Gribb-Hartmann planes, normalised
  const rows = [[3, 0, 1], [3, 0, -1], [3, 1, 1], [3, 1, -1], [3, 2, 1], [3, 2, -1]];
  for (let k = 0; k < 6; k++) {
    const [, r, s] = rows[k]; const a = q[3] + s * q[r], b = q[7] + s * q[r + 4], c = q[11] + s * q[r + 8], d = q[15] + s * q[r + 12];
    const L = Math.hypot(a, b, c) || 1; F[k * 4] = a / L; F[k * 4 + 1] = b / L; F[k * 4 + 2] = c / L; F[k * 4 + 3] = d / L;
  }
}
function fabCull(over) {
  if (over || !FAB.fam.length) return;
  const e = camera.matrixWorld.elements, p = camera.projectionMatrix.elements;
  /* the key cells bound the drift between two culls: 2 m per axis (< 3.5 m in 3D) and 1/114 per direction component (< 0.9 degrees),
     inside the 4 m + 2.5 % of distance (1.4 degrees) the spheres are inflated by */
  const key = [Math.round(e[12] / 2), Math.round(e[13] / 2), Math.round(e[14] / 2), Math.round(e[8] * 114), Math.round(e[9] * 114), Math.round(e[10] * 114), Math.round(p[0] * 1000), Math.round(p[5] * 1000), !!DIAG.noCull].join(',');
  if (key === FAB.key) return;
  FAB.key = key; const t0 = performance.now();
  if (DIAG.noCull) { for (const f of FAB.fam) fabFill(f, null); FAB.culls++; FAB.ms = performance.now() - t0; return; }
  fabPlanes(); const F = FAB_FR, cx = e[12], cy = e[13], cz = e[14];
  for (const f of FAB.fam) {
    const keep = new Uint32Array(f.n); let k = 0; const sp = f.sp;
    for (let i = 0; i < f.n; i++) {
      const x = sp[i * 4], y = sp[i * 4 + 1], z = sp[i * 4 + 2], r = sp[i * 4 + 3] + 4 + 0.025 * Math.hypot(x - cx, y - cy, z - cz);
      let out = false;
      for (let j = 0; j < 24; j += 4) if (F[j] * x + F[j + 1] * y + F[j + 2] * z + F[j + 3] < -r) { out = true; break; }
      if (!out) keep[k++] = i;
    }
    fabFill(f, keep.subarray(0, k));
  }
  FAB.culls++; FAB.ms = performance.now() - t0;
}
/* the NPC guides (npckit: 168 guides over all 13 parishes, 5 part meshes of boxes, 10,080 triangles always drawn): drawn through a
   per-frame copy of the part meshes holding only the guides inside the frustum and within NPC_FAR_M (a 1.8 m figure is ~2 px at
   600 m, and the fog starts at 700 m); the guides' own meshes stay the source of truth (hidden while the copy draws) */
const NPC_FAR_M = 600, FABG = { src: [], ghosts: [], drawn: 0 };
function fabNpc(over) {
  if (over) { for (const g of FABG.ghosts) g.visible = false; return; }
  fabPlanes();
  if (FABG.src.some((m) => !m.parent)) { for (const g of FABG.ghosts) scene.remove(g); FABG.src = []; FABG.ghosts = []; }
  if (!FABG.src.length) {
    for (const c of scene.children) if (c.userData.npcPart && c.isInstancedMesh && !c.name) FABG.src.push(c);
    for (const s of FABG.src) {
      const g = new THREE.InstancedMesh(s.geometry, s.material, s.instanceMatrix.count); g.setColorAt(0, new THREE.Color(1, 1, 1));
      g.name = 'npc-view'; g.frustumCulled = false; g.count = 0; g.visible = false; scene.add(g); FABG.ghosts.push(g);
      if (!s.geometry.boundingSphere) s.geometry.computeBoundingSphere();
    }
  }
  const F = FAB_FR, e = camera.matrixWorld.elements, cx = e[12], cy = e[13], cz = e[14], far2 = NPC_FAR_M * NPC_FAR_M; let drawn = 0;
  FABG.src.forEach((s, gi) => {
    const g = FABG.ghosts[gi], on = s.visible && !DIAG.noCull;
    g.visible = on; if (on) s.visible = false;   // perfCull set the source's visibility for this view; the copy takes it over
    if (!on) return;
    const sm = s.instanceMatrix.array, sc = s.instanceColor ? s.instanceColor.array : null, gm = g.instanceMatrix.array, gc = g.instanceColor.array, bs = s.geometry.boundingSphere;
    let k = 0;
    for (let i = 0; i < s.count; i++) {
      const o = i * 16, sx = Math.hypot(sm[o], sm[o + 1], sm[o + 2]), sy = Math.hypot(sm[o + 4], sm[o + 5], sm[o + 6]), sz = Math.hypot(sm[o + 8], sm[o + 9], sm[o + 10]), r = bs.radius * Math.max(sx, sy, sz);
      if (r < 1e-6) continue;   // a part this guide does not wear (zero scale)
      const x = sm[o] * bs.center.x + sm[o + 4] * bs.center.y + sm[o + 8] * bs.center.z + sm[o + 12], y = sm[o + 1] * bs.center.x + sm[o + 5] * bs.center.y + sm[o + 9] * bs.center.z + sm[o + 13], z = sm[o + 2] * bs.center.x + sm[o + 6] * bs.center.y + sm[o + 10] * bs.center.z + sm[o + 14];
      const dx = x - cx, dz = z - cz; if (dx * dx + dz * dz > far2) continue;
      const rr = r + 4 + 0.025 * Math.hypot(dx, y - cy, dz); let out = false;
      for (let j = 0; j < 24; j += 4) if (F[j] * x + F[j + 1] * y + F[j + 2] * z + F[j + 3] < -rr) { out = true; break; }
      if (out) continue;
      gm.set(sm.subarray(o, o + 16), k * 16); if (sc) gc.set(sc.subarray(i * 3, i * 3 + 3), k * 3); k++;
    }
    g.count = k; drawn += k; g.instanceMatrix.needsUpdate = true; g.instanceColor.needsUpdate = true;
  });
  FABG.drawn = drawn;
}
function fabFill(f, idx) {
  const m = f.m, k = idx ? idx.length : f.n, A = m.instanceMatrix, C = m.instanceColor;
  for (let j = 0; j < k; j++) {
    const i = idx ? idx[j] : j;
    A.array.set(f.mat.subarray(i * 16, i * 16 + 16), j * 16);
    if (f.col) C.array.set(f.col.subarray(i * 3, i * 3 + 3), j * 3);
    if (f.use) f.kuAttr.array[j] = f.use[i];
  }
  m.count = k; FAB.drawn[f.name] = k;
  for (const a of [A, C, f.kuAttr]) if (a) { a.needsUpdate = true; if (a.clearUpdateRanges) { a.clearUpdateRanges(); a.addUpdateRange(0, k * a.itemSize); } }
}
/* FABRIC-CULL END */
"""
_FC_ANCHORS = [
    # the built set is snapshotted when refillFabric has filled the meshes' arrays
    ('  blocks.instanceMatrix.needsUpdate = true; trees.instanceMatrix.needsUpdate = true; lamps.instanceMatrix.needsUpdate = true; dirty = false; markPhys();\n',
     '  blocks.instanceMatrix.needsUpdate = true; trees.instanceMatrix.needsUpdate = true; lamps.instanceMatrix.needsUpdate = true; dirty = false; markPhys(); fabSnapshot();   // FABRIC-CULL\n'),
    # frame(): after the camera is placed
    # the guides' copy meshes take over after perfCull has set the guides' visibility, right before the draw
    ('  const t0 = performance.now(); if (!DIAG.noRender && ovNeedsRender(now)) renderer.render(scene, camera); frameMs',
     '  fabNpc(over);   // FABRIC-CULL (after perfCull)\n  const t0 = performance.now(); if (!DIAG.noRender && ovNeedsRender(now)) renderer.render(scene, camera); frameMs'),
    # the fabric cull runs at the top of perfCull (which frame() calls once, right after placeCamera)
    ('function perfCull(over) {\n',
     'function perfCull(over) {\n  camera.updateMatrixWorld(); camera.matrixWorldInverse.copy(camera.matrixWorld).invert(); fabCull(over);   // FABRIC-CULL (the camera is placed)\n'),
    # the eval's counts are the BUILT instances, not the drawn ones
    ('    instances: { block: blocks.visible ? houses.count + blocks.count : 0, tree: trees.visible ? trees.count : 0, lamp: lamps.visible ? lamps.count : 0, marker: markers.count,\n',
     '    instances: { block: blocks.visible ? fabBuilt(houses) + fabBuilt(blocks) : 0, tree: trees.visible ? fabBuilt(trees) : 0, lamp: lamps.visible ? fabBuilt(lamps) : 0, marker: markers.count,\n'
     '      drawn: { ...FAB.drawn, npc: FABG.drawn }, cullMs: +FAB.ms.toFixed(2), culls: FAB.culls,   // FABRIC-CULL: what the frustum cut left in the draw (built counts above)\n'),
    ('    kit: Object.fromEntries(Object.entries(KIT).map(([k, m]) => [k, m.visible ? m.count : 0])),\n',
     '    kit: Object.fromEntries(Object.entries(KIT).map(([k, m]) => [k, m.visible ? fabBuilt(m) : 0])),\n'),
    ('const a = m.geometry.attributes.kitUse.array, c = [0, 0, 0]; for (let i = 0; i < m.count; i++) c[Math.floor(a[i] + 0.01)]++;',
     'const f = fabFam(m), a = f && f.use ? f.use : m.geometry.attributes.kitUse.array, c = [0, 0, 0]; for (let i = 0; i < fabBuilt(m); i++) c[Math.floor(a[i] + 0.01)]++;'),
    ('for (let i = 0; i < m.count && drawn.length < n; i++) { m.getMatrixAt(i, M4);',
     'for (let i = 0; i < fabBuilt(m) && drawn.length < n; i++) { const f = fabFam(m); if (f) M4.fromArray(f.mat, i * 16); else m.getMatrixAt(i, M4);'),
]
# the block's JS rides in front of the KIT-less helpers that need `camera` and `DIAG` (both exist before frame())
_FC_ANCHORS.append(('const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), S = new THREE.Vector3();\nconst UP = new THREE.Vector3(0, 1, 0);\nfunction refillFabric() {\n',
                    'const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), S = new THREE.Vector3();\nconst UP = new THREE.Vector3(0, 1, 0);\n' + _FC_JS + 'function refillFabric() {\n'))
for _a, _b in _FC_ANCHORS:
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: RENDER-CULL anchor must occur exactly once, found {JS.count(_a)}: {_a.strip()[:60]!r}')
    JS = JS.replace(_a, _b, 1)
# RENDER-CULL END fabric-view-cull
# WATER-SKIP BEGIN inland-water-skip (wave 21, WATER·Inland Water): the water plane is ONE full-screen pass (a 40 km plane
# that follows the eye; SwiftShader shades every pixel of it, the ones the land then covers included, RENDER2: 0-20 ms where
# water shows). It is not drawn when NO water can be seen from the eye, decided by exact geometry, never a guess:
#   water that can show = a point of the water plane (y = -0.4) inside the view that no land mesh covers. The land is flat at
#   y = 0 and the eye is above it, so a ray reaches the plane only through the ground plane: the footprint F of the view
#   frustum on y = 0 (the four side planes, and the view depth capped at the fog's far distance: beyond it water is exactly
#   the fog colour) holds every such point. F is convex. If NO edge that can border water (a loaded parish outline edge that
#   is not shared, with opposite interior sides, by another loaded outline; the edges of every cut hole) touches F, no cut
#   hole contains or overlaps F, and one point of F is on drawn land, then ALL of F is land and the plane is skipped.
#   Anything else draws it (an eye at or under the surface, a dive, the overview keeps its own rule). The decision is
#   re-run only when the camera or the loaded land/holes change; stats report it (water.skip) and the true plane state.
_WSK_JS = r"""
/* WATER-SKIP BEGIN: the water plane is not drawn when no water can be seen (exact frustum-vs-land geometry, see WATER-SKIP PURE) */
/* WATER-SKIP PURE BEGIN */
function wskIn(r, x, z) {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const xi = r[i][0], zi = r[i][1], xj = r[j][0], zj = r[j][1];
    if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c;
  }
  return c;
}
function wskBox(r) { let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity; for (const q of r) { if (q[0] < x0) x0 = q[0]; if (q[0] > x1) x1 = q[0]; if (q[1] < z0) z0 = q[1]; if (q[1] > z1) z1 = q[1]; } return [x0, z0, x1, z1]; }
/* P: [{ rings: [[x, z]...], holes: [[[x, z]...]...] }] for the LOADED parishes (the holes are the ones cut into that parish's land mesh) */
function wskGeo(P) {
  const seen = new Map(), bnd = [], parishes = [], holes = [];
  for (const p of P) {
    const rings = p.rings.map((r) => ({ r, box: wskBox(r) })), hs = p.holes.map((r) => ({ r, box: wskBox(r) }));
    parishes.push({ rings, holes: hs, box: wskBox(rings.flatMap((q) => q.r)) });
    for (const h of hs) holes.push(h);
    for (const { r } of rings) {
      let a2 = 0; for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; a2 += a[0] * b[1] - b[0] * a[1]; }
      const s = a2 >= 0 ? 1 : -1;   // +1: the interior is left of the walk direction, -1: right
      for (let i = 0; i < r.length; i++) {
        const a = r[i], b = r[(i + 1) % r.length]; if (a[0] === b[0] && a[1] === b[1]) continue;
        const fwd = a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]), key = fwd ? a[0] + ',' + a[1] + '|' + b[0] + ',' + b[1] : b[0] + ',' + b[1] + '|' + a[0] + ',' + a[1];
        const bit = s * (fwd ? 1 : -1) > 0 ? 1 : 2, e = seen.get(key);
        if (e) e.mask |= bit; else { const o = { mask: bit, a, b }; seen.set(key, o); bnd.push(o); }
      }
    }
  }
  const edges = bnd.filter((o) => o.mask !== 3);   // an edge walked from both sides, interiors on opposite sides, is a seam between two drawn lands
  return { parishes, holes, edges: Float64Array.from(edges.flatMap((o) => [o.a[0], o.a[1], o.b[0], o.b[1]])), seams: bnd.length - edges.length, nEdges: bnd.length };
}
/* a point on drawn land: inside some ring of a parish and not inside a hole cut into that parish's mesh */
function wskLand(G, x, z) {
  for (const p of G.parishes) {
    const b = p.box; if (x < b[0] || x > b[2] || z < b[1] || z > b[3]) continue;
    if (!p.rings.some((q) => x >= q.box[0] && x <= q.box[2] && z >= q.box[1] && z <= q.box[3] && wskIn(q.r, x, z))) continue;
    if (p.holes.some((h) => x >= h.box[0] && x <= h.box[2] && z >= h.box[1] && z <= h.box[3] && wskIn(h.r, x, z))) continue;
    return true;
  }
  return false;
}
/* the view's half-planes on y = 0, A x + B z + C >= 0, grown by a 1 % slope slack and 2 m. c: eye ex/ey/ez, forward f, right r, up u
   (unit, world), half-tangents tx/ty, depth cap far. Points of y = 0 inside the view pyramid with depth <= far (the near plane is left
   out on purpose: a ray crosses y = 0 before it reaches the water at y = -0.4, so its crossing is never deeper than its water point). */
function wskPlanes(c) {
  const sx = c.tx * 1.01 + 0.01, sy = c.ty * 1.01 + 0.01, M = 2, out = [];
  const add = (nx, ny, nz) => { const A = nx, B = nz, C = -(nx * c.ex + ny * c.ey + nz * c.ez); out.push([A, B, C + M * Math.hypot(A, B)]); };
  add(sx * c.fx - c.rx, sx * c.fy - c.ry, sx * c.fz - c.rz);   // right
  add(sx * c.fx + c.rx, sx * c.fy + c.ry, sx * c.fz + c.rz);   // left
  add(sy * c.fx - c.ux, sy * c.fy - c.uy, sy * c.fz - c.uz);   // top
  add(sy * c.fx + c.ux, sy * c.fy + c.uy, sy * c.fz + c.uz);   // bottom
  const far = c.far + 2; out.push([-c.fx, -c.fz, c.fx * c.ex + c.fy * c.ey + c.fz * c.ez + far + M * Math.hypot(c.fx, c.fz)]);   // depth <= far
  return out;
}
/* the convex footprint polygon (Sutherland-Hodgman from a square that holds the whole truncated pyramid) */
function wskPoly(pl, c) {
  const R = (c.far + 2) * (1 + c.tx * 1.01 + c.ty * 1.01 + 0.02) + 50;
  let poly = [[c.ex - R, c.ez - R], [c.ex + R, c.ez - R], [c.ex + R, c.ez + R], [c.ex - R, c.ez + R]];
  for (const [A, B, C] of pl) {
    const out = [];
    for (let i = 0; i < poly.length; i++) {
      const p = poly[i], q = poly[(i + 1) % poly.length], fp = A * p[0] + B * p[1] + C, fq = A * q[0] + B * q[1] + C;
      if (fp >= 0) out.push(p);
      if ((fp >= 0) !== (fq >= 0)) { const t = fp / (fp - fq); out.push([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])]); }
    }
    poly = out; if (poly.length < 3) return [];
  }
  return poly;
}
/* does the segment touch the convex region (Cyrus-Beck)? */
function wskSeg(pl, x0, z0, x1, z1) {
  let t0 = 0, t1 = 1;
  for (const [A, B, C] of pl) {
    const f0 = A * x0 + B * z0 + C, f1 = A * x1 + B * z1 + C;
    if (f0 < 0 && f1 < 0) return false;
    if (f0 < 0) t0 = Math.max(t0, f0 / (f0 - f1)); else if (f1 < 0) t1 = Math.min(t1, f0 / (f0 - f1));
    if (t0 > t1) return false;
  }
  return true;
}
/* { water: can any water be seen, why } - water is true whenever it cannot be shown that none can be */
function wskWater(c, G) {
  if (!(c.ey > 0.25)) return { water: true, why: 'eye-low' };
  const pl = wskPlanes(c), poly = wskPoly(pl, c);
  if (poly.length < 3) return { water: false, why: 'no-ground' };   // the view holds no ray that reaches the ground plane
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, cx = 0, cz = 0;
  for (const [x, z] of poly) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (z < z0) z0 = z; if (z > z1) z1 = z; cx += x; cz += z; }
  cx /= poly.length; cz /= poly.length;
  const E = G.edges;
  for (let i = 0; i < E.length; i += 4) {
    if (Math.max(E[i], E[i + 2]) < x0 || Math.min(E[i], E[i + 2]) > x1 || Math.max(E[i + 1], E[i + 3]) < z0 || Math.min(E[i + 1], E[i + 3]) > z1) continue;
    if (wskSeg(pl, E[i], E[i + 1], E[i + 2], E[i + 3])) return { water: true, why: 'outline-edge' };
  }
  for (const h of G.holes) {
    const b = h.box; if (b[2] < x0 || b[0] > x1 || b[3] < z0 || b[1] > z1) continue;
    if (wskIn(h.r, cx, cz)) return { water: true, why: 'in-hole' };
    const r = h.r;
    for (let i = 0; i < r.length; i++) {
      const p = r[i], q = r[(i + 1) % r.length];
      if (Math.max(p[0], q[0]) < x0 || Math.min(p[0], q[0]) > x1 || Math.max(p[1], q[1]) < z0 || Math.min(p[1], q[1]) > z1) continue;
      if (wskSeg(pl, p[0], p[1], q[0], q[1])) return { water: true, why: 'hole-edge' };
    }
  }
  if (!wskLand(G, cx, cz)) return { water: true, why: 'off-land' };
  return { water: false, why: 'inland' };
}
/* WATER-SKIP PURE END */
const WSK = { frames: 0, skipped: 0, evals: 0, ms: 0, skip: false, why: 'init', cam: new Float64Array(14), geoKey: '', geo: null, dive: false };
function wskCam() {
  camera.updateMatrixWorld(); const e = camera.matrixWorld.elements, pj = camera.projectionMatrix.elements;
  return { ex: e[12], ey: e[13], ez: e[14], rx: e[0], ry: e[1], rz: e[2], ux: e[4], uy: e[5], uz: e[6], fx: -e[8], fy: -e[9], fz: -e[10], tx: 1 / pj[0], ty: 1 / pj[5],
    far: Math.min(camera.far, scene.fog ? scene.fog.far : camera.far) };
}
/* the land the renderer holds right now: the loaded parishes' outlines and the holes cutWater really cut into their meshes */
function wskLandNow() {
  const P = [];
  for (const id of loaded) {
    const p = PAR.get(id), net = waterNet.get(id), cut = waterCut.has(id) && net;
    P.push({ rings: p.rings_m, holes: cut ? net.feats.filter((f) => p.rings_m.some((r) => inRing(r, f.ring[0][0], f.ring[0][1]))).map((f) => f.ring) : [] });
  }
  return wskGeo(P);
}
function wskFrame(over) {
  WSK.frames++;
  if (over) { WSK.skip = false; WSK.why = 'overview'; WSK.geoKey = ''; return; }   // frame() hid the plane for the overview already
  if (DIAG.noWaterSkip) { WSK.skip = false; WSK.why = 'diag-off'; WSK.geoKey = ''; water.visible = true; return; }
  if (deep && deep.state && deep.state.mode !== 'off') { WSK.skip = false; WSK.why = 'dive'; WSK.geoKey = ''; water.visible = true; return; }
  const t0 = performance.now(), c = wskCam();
  const v = [c.ex, c.ey, c.ez, c.rx, c.ry, c.rz, c.ux, c.uy, c.uz, c.fx, c.fy, c.fz, c.tx, c.ty];
  const gk = [...loaded].sort().map((id) => id + (waterCut.has(id) && waterNet.get(id) ? ':' + waterNet.get(id).feats.length : '')).join(';') + '/' + c.far;
  let same = gk === WSK.geoKey; for (let i = 0; same && i < 14; i++) if (Math.abs(v[i] - WSK.cam[i]) > 1e-9) same = false;
  if (!same) {
    if (gk !== WSK.geoKey || !WSK.geo) { WSK.geo = wskLandNow(); WSK.geoKey = gk; }
    WSK.cam.set(v); const r = wskWater(c, WSK.geo); WSK.skip = !r.water; WSK.why = r.why; WSK.evals++; WSK.ms += performance.now() - t0;
  }
  water.visible = !WSK.skip; if (WSK.skip) WSK.skipped++;
}
function wskStats() { return { on: !DIAG.noWaterSkip, skip: WSK.skip, why: WSK.why, frames: WSK.frames, skippedFrames: WSK.skipped, evals: WSK.evals, ms: +WSK.ms.toFixed(2), edges: WSK.geo ? WSK.geo.edges.length / 4 : 0, seams: WSK.geo ? WSK.geo.seams : 0 }; }
/* WATER-SKIP END */
"""
_WSK_ANCHORS = [
    # the block rides in front of frame() (DIAG, camera, scene, water, loaded, waterNet, waterCut, deep all exist by the time a frame runs)
    ('function frame(now) {\n  const tf0 = performance.now();   // PERF w13\n',
     _WSK_JS + 'function frame(now) {\n  const tf0 = performance.now();   // PERF w13\n'),
    # after the camera is placed and the culls ran, right before the draw
    ('  fabNpc(over);   // FABRIC-CULL (after perfCull)\n',
     '  wskFrame(over);   // WATER-SKIP (the plane is drawn only where water can show)\n  fabNpc(over);   // FABRIC-CULL (after perfCull)\n'),
    # the stats say the truth about the plane
    ('    water: { cut: [...waterCut].sort(), failed: waterFailed.slice(),',
     '    water: { visible: water.visible, skip: wskStats(), cut: [...waterCut].sort(), failed: waterFailed.slice(),'),
]
for _a, _b in _WSK_ANCHORS:
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: WATER-SKIP anchor must occur exactly once, found {JS.count(_a)}: {_a.strip()[:60]!r}')
    JS = JS.replace(_a, _b, 1)
# WATER-SKIP END inland-water-skip
# ROBOWORLD BEGIN robot-yard (wave 18, ROBOWORLD·Robots in the Worlds): ONE small robot yard in the walkable world.
# An AUTHORED rover runs on a loop near the walker's spawn point: it replays the arena's SCRIPTED reference steps for
# world.litter-pickup (robotics/registry/robotics.json reference_policy, read fail closed): turn toward the nearest open
# target (proportional on bearing), drive at a speed that falls with the heading error. The yard has no obstacles, so
# the veer step never fires. Targets come from mulberry32(seed) with a fixed seed; the episode restarts identically,
# so the loop is deterministic. ONE InstancedMesh (+1 draw call, 13 boxes x 12 triangles), walk view only, hidden in
# the overview; nothing is stored, sent or controlled (play only, classroom included). A DOM label (no draw call) links
# to the Robotics lab arena. Page marker: ROVER-YARD. The Bay page inherits it through web/build_bayworld.py.
_RY_REG = json.loads((ROOT / 'robotics/registry/robotics.json').read_text())
try:
    _RY_POL = _RY_REG['envs']['world.litter-pickup']['reference_policy']
    _RY_POL_ID, _RY_POL_PROV = _RY_POL['id'], _RY_POL['provenance']
except KeyError as _e:
    raise BuildError(f'build_parishes: ROVER-YARD needs robotics.json envs.world.litter-pickup.reference_policy, missing {_e}')
# ROBOT-MODELS (company robot line): the yard's rover is drawn with the robot model robotmodels/ binds to the
# rover.wheeled embodiment (M2 Rover), read fail closed; until the .glb loads, or if it cannot, the boxes stand in.
try:
    _RM_REG = json.loads((ROOT / 'robotmodels/registry/robotmodels.json').read_text())
    _RM = _RM_REG['robots'][_RM_REG['embodiments']['rover.wheeled']]
    _RM_GLB, _RM_NAME, _RM_PROV = _RM['glb'], _RM['name'], _RM['provenance']
except (OSError, KeyError) as _e:
    raise BuildError(f'build_parishes: ROVER-YARD needs robotmodels/registry/robotmodels.json rover.wheeled model, missing {_e}')
if not (ROOT / _RM_GLB).exists():
    raise BuildError(f'build_parishes: ROVER-YARD robot model {_RM_GLB} is missing')
if _RY_POL_PROV != 'SCRIPTED':
    raise BuildError(f'build_parishes: ROVER-YARD reference policy must be SCRIPTED, found {_RY_POL_PROV!r}')
_RY_JS = r"""/* ROVER-YARD BEGIN: one rover near the walker's spawn point, replaying the SCRIPTED reference steps of the
   arena's litter-pickup task on a seeded loop. ONE InstancedMesh for targets and posts; the rover itself is the company's
   M2 Rover robot model (IMPORTED .glb, its arm playing the MuJoCo-recorded demo clip) once loaded, boxes until then.
   Walk view only, hidden in the overview; play only. */
/* ROVER-YARD CORE BEGIN */
const RY_POLICY = '__RY_POL_ID__', RY_SEED = 1, RY_N = 6, RY_HALF = 6, RY_DT = 0.1, RY_MAX = 600;
function ryRng(a) { return function () { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function ryEpisode(seed) {
  const r = ryRng(seed), tg = [];
  for (let i = 0; i < RY_N; i++) tg.push([(r() * 2 - 1) * (RY_HALF - 1), (r() * 2 - 1) * (RY_HALF - 1)]);
  return { x: 0, z: 0, h: 0, tg, open: tg.map(() => true), k: 0, laps: 0, seed };
}
/* one fixed step of the SCRIPTED reference: nearest open target, proportional turn, speed falls with heading error;
   when every target is collected (or RY_MAX steps pass) the same seeded episode starts again */
function ryStep(S) {
  let best = -1, bd = 1e9;
  for (let i = 0; i < S.tg.length; i++) if (S.open[i]) { const d = Math.hypot(S.tg[i][0] - S.x, S.tg[i][1] - S.z); if (d < bd) { bd = d; best = i; } }
  if (best < 0 || S.k >= RY_MAX) { const N = ryEpisode(S.seed); N.laps = S.laps + 1; Object.assign(S, N); return S; }
  const want = Math.atan2(S.tg[best][0] - S.x, S.tg[best][1] - S.z);
  let err = want - S.h; while (err > Math.PI) err -= 2 * Math.PI; while (err < -Math.PI) err += 2 * Math.PI;
  S.h += Math.max(-1.8 * RY_DT, Math.min(1.8 * RY_DT, 2.5 * err * RY_DT));
  const v = 1.2 * Math.max(0, Math.cos(err));
  S.x += Math.sin(S.h) * v * RY_DT; S.z += Math.cos(S.h) * v * RY_DT;
  if (bd < 0.4) S.open[best] = false;
  S.k++; return S;
}
function ryTrace(seed, steps) { const S = ryEpisode(seed), out = []; for (let i = 0; i < steps; i++) { ryStep(S); out.push([+S.x.toFixed(3), +S.z.toFixed(3), +S.h.toFixed(3), S.open.filter(Boolean).length, S.laps]); } return out; }
/* ROVER-YARD CORE END */
const RY_VIEW = 120, RY_SPOTS = [[14, 0], [0, 14], [-14, 0], [0, -14], [12, 12], [-12, 12], [-12, -12], [12, -12], [24, 0], [0, 24], [-24, 0], [0, -24]];
const RY_LABEL = '__RM_NAME__ robot model · SCRIPTED reference policy · no AI model', RY_MODEL = '__RM_GLB__';
const ryGeo = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
const ryMesh = new THREE.InstancedMesh(ryGeo, new THREE.MeshLambertMaterial({ color: 0xffffff }), 13);
ryMesh.frustumCulled = false; ryMesh.visible = false; ryMesh.name = 'robot-yard';
for (let i = 0; i < 13; i++) ryMesh.setColorAt(i, new THREE.Color(i < 3 ? [0xe0a030, 0x404850, 0x30c0e0][i] : i < 9 ? 0x58b858 : 0xcfcfcf));
scene.add(ryMesh);
/* the rover's body: the robot model (static asset GET, nothing sent); MuJoCo X-forward, so yaw = heading - pi/2 */
const RYM = { obj: null, mixer: null, calls: 0, tris: 0, failed: false };
new GLTFLoader().load('../' + RY_MODEL, (g) => {
  const o = g.scene; o.visible = false; o.name = 'robot-yard-model';
  o.traverse((m) => { if (m.isMesh) { RYM.calls += 1; RYM.tris += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3; } });
  const clip = g.animations.find((a) => a.name === 'demo');
  if (clip) { RYM.mixer = new THREE.AnimationMixer(o); RYM.mixer.clipAction(clip).play(); }
  scene.add(o); RYM.obj = o;
}, undefined, () => { RYM.failed = true; });
const ryLab = document.createElement('a');
ryLab.className = 'robot-yard-label'; ryLab.href = 'trade_craft_robotics.html#model-arena'; ryLab.textContent = RY_LABEL; ryLab.hidden = true;
ryLab.setAttribute('data-robot-yard', '');
ryLab.style.cssText = 'position:absolute;left:0;top:0;transform:translate(-50%,-100%);z-index:5;font:12px/1.3 system-ui,sans-serif;padding:3px 7px;border-radius:6px;background:rgba(20,24,30,.82);color:#fff;text-decoration:underline;white-space:nowrap;pointer-events:auto';
stage.appendChild(ryLab);
const RY = { S: ryEpisode(RY_SEED), anchor: null, acc: 0, t: 0, frames: 0 };
const ryM = new THREE.Matrix4(), ryQ = new THREE.Quaternion(), ryP = new THREE.Vector3(), ryS = new THREE.Vector3(), ryE = new THREE.Euler(), ryV = new THREE.Vector3();
function ryDry(x, z) { return !!parishAt(x, z) && !inWaterAt(x, z); }
function ryPick() {   /* the first AUTHORED spot near the walker whose yard (corners and centre) is dry, in-parish land */
  for (const [dx, dz] of RY_SPOTS) {
    const cx = eye.x + dx, cz = eye.z + dz;
    if ([[0, 0], [-RY_HALF, -RY_HALF], [RY_HALF, -RY_HALF], [RY_HALF, RY_HALF], [-RY_HALF, RY_HALF]].every(([a, b]) => ryDry(cx + a, cz + b))) return { x: cx, z: cz };
  }
  return null;
}
function ryPut(i, x, z, sx, sy, sz, yaw, y0) {
  ryE.set(0, yaw, 0); ryQ.setFromEuler(ryE); ryP.set(x, y0, z); ryS.set(sx, sy, sz); ryM.compose(ryP, ryQ, ryS); ryMesh.setMatrixAt(i, ryM);
}
/* called from frame() after perfCull: walk view only; the overview hides the yard and its label */
function robotYardFrame(over) {
  const now = performance.now(), dt = RY.t ? Math.min(0.25, (now - RY.t) / 1000) : 0; RY.t = now;
  if (RYM.obj) RYM.obj.visible = false;
  if (over) { ryMesh.visible = false; ryLab.hidden = true; return; }
  if (!RY.anchor || Math.hypot(RY.anchor.x - eye.x, RY.anchor.z - eye.z) > 400) { RY.anchor = ryPick(); if (!RY.anchor) { ryMesh.visible = false; ryLab.hidden = true; return; } }
  const A = RY.anchor, near = Math.hypot(A.x - eye.x, A.z - eye.z) < RY_VIEW;
  ryMesh.visible = near; if (!near) { ryLab.hidden = true; return; }
  RY.acc += dt; while (RY.acc >= RY_DT) { ryStep(RY.S); RY.acc -= RY_DT; }
  const S = RY.S, gy = (x, z) => (typeof elevY === 'function' ? elevY(x, z) : 0);
  const rx = A.x + S.x, rz = A.z + S.z, y = gy(rx, rz);
  if (RYM.obj) {   /* the robot model drives; the three stand-in boxes shrink away */
    for (let i = 0; i < 3; i++) ryPut(i, rx, rz, 0.0001, 0.0001, 0.0001, 0, y);
    RYM.obj.visible = true; RYM.obj.position.set(rx, y, rz); RYM.obj.rotation.y = S.h - Math.PI / 2;
    if (RYM.mixer) RYM.mixer.update(dt);
  } else {
    ryPut(0, rx, rz, 0.9, 0.35, 0.6, S.h, y + 0.12);
    ryPut(1, rx - Math.sin(S.h) * 0.25, rz - Math.cos(S.h) * 0.25, 0.08, 0.7, 0.08, S.h, y + 0.47);
    ryPut(2, rx - Math.sin(S.h) * 0.25, rz - Math.cos(S.h) * 0.25, 0.3, 0.12, 0.2, S.h, y + 1.17);
  }
  for (let i = 0; i < RY_N; i++) { const [tx, tz] = S.tg[i], s = S.open[i] ? 0.25 : 0.0001; ryPut(3 + i, A.x + tx, A.z + tz, s, s, s, 0, gy(A.x + tx, A.z + tz)); }
  [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([a, b], j) => ryPut(9 + j, A.x + a * RY_HALF, A.z + b * RY_HALF, 0.15, 0.6, 0.15, 0, gy(A.x + a * RY_HALF, A.z + b * RY_HALF)));
  ryMesh.instanceMatrix.needsUpdate = true;
  ryV.set(rx, y + 1.6, rz).project(camera);
  const el = renderer.domElement;
  if (ryV.z > 1 || Math.abs(ryV.x) > 1.1 || Math.abs(ryV.y) > 1.1) { ryLab.hidden = true; return; }
  ryLab.hidden = false; ryLab.style.left = ((ryV.x + 1) / 2 * el.clientWidth).toFixed(0) + 'px'; ryLab.style.top = ((1 - ryV.y) / 2 * el.clientHeight).toFixed(0) + 'px';
  RY.frames++;
}
window.__robotYard = {
  stats: () => ({ visible: ryMesh.visible, label: !ryLab.hidden, anchor: RY.anchor, step: RY.S.k, laps: RY.S.laps, open: RY.S.open.filter(Boolean).length,
    calls: ryMesh.visible ? 1 + (RYM.obj ? RYM.calls : 0) : 0, tris: ryMesh.visible ? 13 * 12 + (RYM.obj ? RYM.tris : 0) : 0,
    model: RYM.obj ? 'loaded' : RYM.failed ? 'failed (boxes)' : 'loading (boxes)', model_file: RY_MODEL, policy: RY_POLICY, seed: RY_SEED, frames: RY.frames }),
  trace: (n) => ryTrace(RY_SEED, n || 100),
};
/* ROVER-YARD END */
""".replace('__RY_POL_ID__', _RY_POL_ID).replace('__RM_NAME__', _RM_NAME).replace('__RM_GLB__', _RM_GLB)
# MODULE-LINK BEGIN (wave 20, MODULE-LINK): the robot yard label gets a "Practice module" link to its world module
# (modules/registry/modules.json, read fail closed by web/modulelinks.py); the link shows and hides with the label.
import modulelinks  # noqa: E402
_RY_JS = modulelinks.robot_yard_js(_RY_JS, ROOT)
# MODULE-LINK END
_RY_ANCHORS = [
    ('window.__parishes = {', _RY_JS + 'window.__parishes = {'),
    ('  streetKitFrame(over);   // STREET-KIT\n',   # after perfCull and the street kit (STREETS block above)
     '  streetKitFrame(over);   // STREET-KIT\n  robotYardFrame(over);   // ROVER-YARD\n'),
]
for _a, _b in _RY_ANCHORS:
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: ROVER-YARD anchor must occur exactly once, found {JS.count(_a)}: {_a.strip()[:60]!r}')
    JS = JS.replace(_a, _b, 1)
# ROBOWORLD END robot-yard
# ACCESS BEGIN door-link (wave 19, ACCESS·Internal & External Access): DOORS from the walkable world into the 3D interiors.
# Every door comes from registry data, none is invented:
#   - union halls on their campus lots: campusplan/registry/campusplan.json campuses.<k>.placement.parish names a parish
#     of this page; each lot's building.door (campus frame: x east, z south, origin = commons centre) is added to the
#     placement's world_scene point (rot_y must be 0, the registry's north-up rule); the hall name is unions.json's;
#     the hall must be listed on that campus in unions/registry/campuses.json. Door -> trade_craft_3d.html?hall=<slug>.
#   - the campus commons (same placement) and the Bay campus landmark (bayarea.json counties.*.campuses[].campus) ->
#     ?campus=<key> (the chapter-hall campus view).
#   - restoration-site landmarks (bayarea.json counties.*.restoration_sites[].id) whose restoration.json record is
#     pin true, campus set, walkable true (exactly the sites the 3D page can walk) -> ?resto=<id> (3D page, ACCESS block).
#   - the robot yard: robotics.json envs.world.litter-pickup.world.pages lists NO 3D page, so its door is its existing
#     arena link (decorated for keyboard use at run time, never re-pointed); a 3D page listed there stops this build.
# Markers are DOM <a> elements (0 draw calls), shown within DL_R of the eye, hidden in the overview. The click appends
# from=<world>&at=<x>,<z>,<yaw>&place=<parish name> so the 3D page can offer "Back to <place>"; ?at= on this page lands
# the walker on that point. Keyboard: Tab reaches a shown door, Enter or Space opens it, Esc closes the doors (focus
# back to the 3D view) until the walker moves on. Page marker: DOOR-LINK. The Bay page inherits it.
_DL_WORLD = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
_DL_CP = json.loads((ROOT / 'campusplan/registry/campusplan.json').read_text())
_DL_UN = {u['slug']: u for u in json.loads((ROOT / 'unions/registry/unions.json').read_text())['unions']}
_DL_UC = json.loads((ROOT / 'unions/registry/campuses.json').read_text())['campuses']
_DL_RS = {s['id']: s for s in json.loads((ROOT / 'restoration/registry/restoration.json').read_text())['sites']}
_DL_PAR = {p['id']: p for p in DATA['parishes']}
_DL_DOORS = []
for _k, _c in _DL_CP['campuses'].items():
    _pl = _c['placement']['parish']
    if _pl is None or _pl['fips'] not in _DL_PAR:
        continue
    if _pl['rot_y'] != 0:
        raise BuildError(f'build_parishes: DOOR-LINK campus {_k} placement rot_y {_pl["rot_y"]!r} is not the north-up rule (0)')
    _cx, _cz = _pl['world_scene']['x'], _pl['world_scene']['z']
    _cm = _c['commons']
    _DL_DOORS.append({'id': f'campus:{_k}', 'kind': 'campus', 'name': _c['name'], 'x': round(_cx + _cm['x'], 2),
                      'z': round(_cz + _cm['z'], 2), 'href': f'trade_craft_3d.html?campus={_k}', 'parish': _pl['fips'],
                      'prov': 'DERIVED - campusplan placement.parish world_scene + commons centre'})
    for _lot in _c['lots']:
        _h = _lot['hall']
        if _h not in _DL_UN:
            raise BuildError(f'build_parishes: DOOR-LINK lot {_lot["id"]} hall {_h!r} is not in unions/registry/unions.json')
        if _h not in _DL_UC[_k]['halls']:
            raise BuildError(f'build_parishes: DOOR-LINK lot {_lot["id"]} hall {_h!r} is not a hall of campus {_k} (unions/registry/campuses.json)')
        _dr = _lot['building']['door']
        _DL_DOORS.append({'id': f'hall:{_h}', 'kind': 'hall', 'name': _DL_UN[_h]['name'], 'x': round(_cx + _dr['x'], 2),
                          'z': round(_cz + _dr['z'], 2), 'href': f'trade_craft_3d.html?hall={_h}', 'parish': _pl['fips'],
                          'prov': 'DERIVED - campusplan placement.parish world_scene + lot building.door'})
if _DL_WORLD == 'bay':
    _DL_BAY = json.loads((ROOT / 'bayarea/registry/bayarea.json').read_text())['counties']
    for _f, _cty in _DL_BAY.items():
        if _f not in _DL_PAR:
            continue
        _lms = _DL_PAR[_f]['landmarks']
        for _rec, _kind in [(x, 'campus') for x in _cty['campuses']] + [(x, 'resto') for x in _cty['restoration_sites']]:
            _hit = [l for l in _lms if l['name'].split('\n')[0] == _rec['name'] and [l['x'], -l['z']] == list(_rec['world_m'])]
            if len(_hit) != 1:
                raise BuildError(f'build_parishes: DOOR-LINK {_kind} {_rec["name"][:40]!r} matches {len(_hit)} landmarks of {_f}')
            if _kind == 'campus':
                _key = _rec['campus']
                if _key not in _DL_CP['campuses']:
                    raise BuildError(f'build_parishes: DOOR-LINK Bay campus {_key!r} is not in campusplan/registry/campusplan.json')
                _DL_DOORS.append({'id': f'campus:{_key}', 'kind': 'campus', 'name': _DL_CP['campuses'][_key]['name'],
                                  'x': _hit[0]['x'], 'z': _hit[0]['z'], 'href': f'trade_craft_3d.html?campus={_key}',
                                  'parish': _f, 'prov': 'RECORDED campus landmark point (bayarea.json)'})
            else:
                _s = _DL_RS.get(_rec['id'])
                if _s is None:
                    raise BuildError(f'build_parishes: DOOR-LINK restoration site {_rec["id"]!r} is not in restoration/registry/restoration.json')
                if not (_s.get('pin') is True and _s.get('campus') and _s.get('walkable') is True):
                    continue   # the 3D page has no walk for this site (walkable false, or no campus): no door
                _DL_DOORS.append({'id': f'resto:{_s["id"]}', 'kind': 'resto', 'name': _s['name'], 'x': _hit[0]['x'],
                                  'z': _hit[0]['z'], 'href': f'trade_craft_3d.html?resto={_s["id"]}', 'parish': _f,
                                  'prov': 'RECORDED restoration landmark point (bayarea.json)'})
if len({d['id'] for d in _DL_DOORS}) != len(_DL_DOORS):
    raise BuildError('build_parishes: DOOR-LINK door ids must be unique')
_DL_RY_PAGES = _RY_REG['envs']['world.litter-pickup']['world']['pages']
if 'web/trade_craft_3d.html' in _DL_RY_PAGES:
    raise BuildError('build_parishes: DOOR-LINK robotics.json now lists a 3D page for world.litter-pickup - wire the robot-yard door to it')
if 'web/trade_craft_robotics.html' not in _DL_RY_PAGES:
    raise BuildError('build_parishes: DOOR-LINK robot yard needs web/trade_craft_robotics.html in robotics.json world.pages')
_DL_JS = r"""/* DOOR-LINK BEGIN: doors from this world into the 3D interiors (union halls on their campus lots, the campus commons,
   walkable restoration sites), from registry data. DOM links (no draw call) near the eye only, hidden in the overview. */
const DL_DOORS = __DL_DOORS__, DL_WORLD = '__DL_WORLD__', DL_R = 80, DL_CLOSE_M = 6;
const DL_KIND = { hall: 'union hall · 3D interior', campus: 'campus · 3D view', resto: 'restoration site · 3D walk' };
const dlCss = document.createElement('style');
dlCss.textContent = '.door-link{position:absolute;left:0;top:0;transform:translate(-50%,-100%);z-index:6;font:13px/1.3 system-ui,sans-serif;padding:4px 9px;border-radius:6px;background:#10161e;color:#fff;border:1px solid #9fd3ff;text-decoration:none;white-space:nowrap;pointer-events:auto}'
  + '.door-link:hover{text-decoration:underline}.door-link:focus-visible,[data-robot-yard]:focus-visible{outline:3px solid #ffd54a;outline-offset:2px;box-shadow:0 0 0 6px #10161e}'
  + '.door-link-in:focus-visible{outline:3px solid #ffd54a;outline-offset:2px}';
document.head.appendChild(dlCss);
const DL = { els: [], closed: null, shown: 0, arrived: null, ry: false };
function dlHref(d) {
  const p = current ? current.name : '';
  return d.href + '&from=' + DL_WORLD + '&at=' + eye.x.toFixed(1) + ',' + eye.z.toFixed(1) + ',' + (eye.yaw || 0).toFixed(2) + '&place=' + encodeURIComponent(p);
}
function dlClose(el) {   /* Esc: the doors close until the walker moves DL_CLOSE_M, focus goes back to the 3D view */
  DL.closed = { x: eye.x, z: eye.z };
  for (const a of DL.els) a.hidden = true;
  const c = renderer.domElement; if (!c.hasAttribute('tabindex')) c.setAttribute('tabindex', '-1'); c.focus();
}
function dlKeys(el) {
  el.addEventListener('keydown', (e) => {
    if (e.key === ' ' || e.key === 'Spacebar') { e.preventDefault(); e.stopPropagation(); el.click(); }
    else if (e.key === 'Enter') { e.stopPropagation(); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); dlClose(el); }
  });
}
for (const d of DL_DOORS) {
  const a = document.createElement('a');
  a.className = 'door-link'; a.href = d.href; a.hidden = true; a.dataset.door = d.id; a.dataset.doorKind = d.kind;
  a.textContent = d.name + ' → 3D';
  a.setAttribute('aria-label', 'Enter ' + d.name + ' (' + DL_KIND[d.kind] + ')');
  a.addEventListener('click', () => { a.href = dlHref(d); });
  dlKeys(a); stage.appendChild(a); DL.els.push(a);
}
const dlV = new THREE.Vector3();
/* called from frame() after the robot yard: walk view only */
function doorLinkFrame(over) {
  if (!DL.ry) { const y = document.querySelector('[data-robot-yard]'); if (y) { DL.ry = true; y.setAttribute('aria-label', 'Robot yard: M2 Rover robot model, SCRIPTED reference policy, no AI model - opens the Robotics lab arena'); dlKeys(y); } }
  if (DL.closed && Math.hypot(eye.x - DL.closed.x, eye.z - DL.closed.z) > DL_CLOSE_M) DL.closed = null;
  let shown = 0;
  const el = renderer.domElement, f = document.activeElement;
  for (let i = 0; i < DL_DOORS.length; i++) {
    const d = DL_DOORS[i], a = DL.els[i];
    if (over || DL.closed || Math.hypot(d.x - eye.x, d.z - eye.z) > DL_R) { if (!a.hidden) a.hidden = true; continue; }
    dlV.set(d.x, (typeof elevY === 'function' ? elevY(d.x, d.z) : 0) + 2.4, d.z).project(camera);
    const off = dlV.z > 1 || Math.abs(dlV.x) > 1.05 || Math.abs(dlV.y) > 1.05;
    if (off && f !== a) { if (!a.hidden) a.hidden = true; continue; }
    const sx = Math.min(1, Math.max(-1, dlV.x)), sy = Math.min(1, Math.max(-1, dlV.y));
    a.hidden = false; a.style.left = ((sx + 1) / 2 * el.clientWidth).toFixed(0) + 'px'; a.style.top = ((1 - sy) / 2 * el.clientHeight).toFixed(0) + 'px';
    shown++;
  }
  DL.shown = shown;
}
/* ?at=<x>,<z>,<yaw> (the 3D page's "Back to" link): land on that world point when it lies in a parish of this world */
function doorLinkArrive() {
  const q = new URLSearchParams(location.search).get('at');
  if (!q) return;
  const v = q.split(',').map(Number);
  if (v.length < 2 || v.length > 3 || !v.every(Number.isFinite) || !parishAt(v[0], v[1])) { DL.arrived = { ok: false, at: q }; return; }
  teleport(v[0], v[1], v.length === 3 ? v[2] : 0);
  DL.arrived = { ok: true, x: v[0], z: v[1], parish: current ? current.id : null };
}
/* the Bay restoration panels (site panel, scenario runner) carry the site's door too: a panel that shows a site with a
   3D walk gets one "Walk this site in 3D" link at its end (re-synced whenever the panel opens or changes site) */
function dlPanelSync(p) {
  for (const x of p.querySelectorAll('[data-door-panel]')) x.remove();
  const d = !p.hidden && DL_DOORS.find((q) => q.id === 'resto:' + p.dataset.site);
  if (!d) return;
  const row = document.createElement('p'), a = document.createElement('a');
  row.dataset.doorPanel = d.id; a.className = 'door-link-in'; a.href = d.href; a.textContent = 'Walk this site in 3D →';
  a.setAttribute('aria-label', 'Enter ' + d.name + ' (' + DL_KIND.resto + ')');
  a.addEventListener('click', () => { a.href = dlHref(d); });
  row.appendChild(a); p.appendChild(row);
}
for (const id of ['resto-site', 'resto-sims']) {
  const p = document.getElementById(id);
  if (p) { new MutationObserver(() => dlPanelSync(p)).observe(p, { attributes: true, attributeFilter: ['hidden', 'data-site'] }); dlPanelSync(p); }
}
window.__doorLink = {
  doors: () => DL_DOORS.map((d, i) => ({ ...d, shown: !DL.els[i].hidden, dist: Math.round(Math.hypot(d.x - eye.x, d.z - eye.z)) })),
  panel: () => [...document.querySelectorAll('[data-door-panel]')].map((x) => x.dataset.doorPanel),
  stats: () => ({ n: DL_DOORS.length, shown: DL.shown, closed: !!DL.closed, calls: 0, arrived: DL.arrived, world: DL_WORLD }),
  href: (id) => { const d = DL_DOORS.find((x) => x.id === id); return d ? dlHref(d) : null; },
  go: (id, dz) => { const d = DL_DOORS.find((x) => x.id === id); if (!d) return false; teleport(d.x, d.z + (dz ?? 12), 0); return true; },
};
/* DOOR-LINK END */
""".replace('__DL_DOORS__', json.dumps(_DL_DOORS, ensure_ascii=False).replace('</', '<\\/')).replace('__DL_WORLD__', _DL_WORLD)
_DL_BOOT = "{ const p = PAR.get('22071') || PAR.get(D.parishes[0].id); const o = startSpot(p); teleport(o[0], o[1], 0); }\n"
_DL_ANCHORS = [
    ('window.__parishes = {', _DL_JS + 'window.__parishes = {'),
    ('  robotYardFrame(over);   // ROVER-YARD\n', '  robotYardFrame(over);   // ROVER-YARD\n  doorLinkFrame(over);   // DOOR-LINK\n'),
    (_DL_BOOT, _DL_BOOT + 'doorLinkArrive();   // DOOR-LINK: ?at= from the 3D page\'s back link\n'),
]
for _a, _b in _DL_ANCHORS:
    if JS.count(_a) != 1:
        raise BuildError(f'build_parishes: DOOR-LINK anchor must occur exactly once, found {JS.count(_a)}: {_a.strip()[:60]!r}')
    JS = JS.replace(_a, _b, 1)
# ACCESS END door-link
# MODULE-LINK BEGIN (wave 21, LINKS2): a campus door whose campus carries a work site of a district module gets a
# second "Practice module" link beneath it (modules/registry/modules.json, read fail closed by web/modulelinks.py).
_MOD_DOOR_ANCHOR = '/* DOOR-LINK END */\n'
if JS.count(_MOD_DOOR_ANCHOR) != 1:
    raise BuildError(f'build_parishes: MODULE-LINK door anchor must occur exactly once, found {JS.count(_MOD_DOOR_ANCHOR)}')
JS = JS.replace(_MOD_DOOR_ANCHOR, _MOD_DOOR_ANCHOR + modulelinks.campus_door_js([d['id'] for d in _DL_DOORS], ROOT), 1)
# MODULE-LINK END
# BEGIN FACADE w11 (FACADE·Exteriors & Signs): AUTHORED facade details on the kit buildings nearest the eye and PLAY
# signs on the economy/ commercial lots (web/facadekit.py, facades/registry/facades.json) - ONE InstancedMesh, one draw
# call, hidden in the overview; the glue reads the streamed chunks and never changes them (details are not solid).
if (ROOT / 'facades/registry/facades.json').exists() and (HERE / 'facadekit.py').exists():
    from facadekit import facade_mount_js, pattern_honesty_line  # noqa: E402
    FACADE_WORLD = 'parishes'   # the facades world these pages draw (a world target may override it)
    _fa = 'window.__parishes = {'
    if JS.count(_fa) != 1:
        raise BuildError('build_parishes: FACADE mount anchor `window.__parishes = {` must occur exactly once')
    JS = JS.replace(_fa, facade_mount_js(FACADE_WORLD, host_js=JS) + r"""
if (typeof PatternKit !== 'undefined') setColourAdapter(facPatternAdapter(FAC_DATA, PatternKit));   // PATTERN_CONTRACT v1 colours
/* 0 draw calls for details: the parts are written as triangles into the tail of the street mesh's merged
   vertex-coloured buffer (roadGeo) after the streets' own vertices; a street refill rewrites from 0 and the parts are
   re-appended. Only textured play-sign boards within 45 m of the eye use the kit's own mesh (1 call while one is near).
   Budget (lead, w11 eval): 220 parts x 8 triangles within 75 m. */
const FAC = createFacades(scene, { THREE, data: FAC_DATA, world: FAC_WORLD, maxBoxes: 220, radius: 75, sink: true, signNear: 45,
  makeCanvas: () => document.createElement('canvas') });
window.__facades = FAC;
let facKey = '', facT = 0, facBase = 0, facEnd = -1;
function facFlush() {
  if (roadGeo.drawRange.count !== facEnd) facBase = roadGeo.drawRange.count;   // the streets were refilled: append after them
  const nv = FAC.writeInto(roadPos, roadNor, roadCol, roadZeb, facBase, roadPos.length / 3);
  facEnd = facBase + nv; roadGeo.setDrawRange(0, facEnd);
  for (const k of ['position', 'normal', 'color']) { const at = roadGeo.attributes[k]; at.addUpdateRange(facBase * 3, nv * 3); at.needsUpdate = true; }
  { const at = roadGeo.attributes.zebra; at.addUpdateRange(facBase, nv); at.needsUpdate = true; }
}
function facStep(now) {
  const over = mode === 'overview';
  FAC.setVisible(!over);
  if (!over && now - facT > 250) {
    facT = now;
    const k = Math.round(eye.x / 12) + ',' + Math.round(eye.z / 12) + ',' + chunkData.size + ',' + [...loaded].sort().join() + ',' + FAC.stats().enabled;
    if (k !== facKey) {
      facKey = k;
      const bl = []; for (const c of chunkData.values()) for (const b of c.block) bl.push(b);
      const shops = [];
      for (const id of loaded) {
        const p = PAR.get(id);
        for (const s of FAC.signsFor(id)) {
          const x = p.origin_m[0] + s.x, z = p.origin_m[1] + s.z, rn = roadStreamed(x, z) ? roadNear(x, z, 60) : null;
          shops.push({ sign: s, x, z, yaw: rn ? Math.atan2(-rn.nx, -rn.nz) : 0 });
        }
      }
      FAC.update(bl, shops, eye); facFlush();
    } else if (roadGeo.drawRange.count !== facEnd) facFlush();
  }
  requestAnimationFrame(facStep);
}
requestAnimationFrame(facStep);
""" + _fa, 1)
    # the legend line is quoted from the facades registry (lang="en"), like the other registry legend lines
    import json as _fj
    _fh = _fj.loads((ROOT / 'facades/registry/facades.json').read_text())['honesty']
    _fl = '<li data-legend="help">'
    if world_legend.count(_fl) != 1:
        raise BuildError('build_parishes: FACADE legend anchor <li data-legend="help"> must occur exactly once')
    world_legend = world_legend.replace(_fl, f'<li data-legend="facades" lang="en">{esc(_fh["styles"])} {esc(_fh["signs"])} {esc(pattern_honesty_line())}</li>' + _fl, 1)
# END FACADE w11
if (ROOT / 'classroom/registry/classroom.json').exists() and (HERE / 'classkit.py').exists():
    from classkit import class_data, class_i18n, auth_core, js_json, CLASS_CSS, CLASS_JS  # noqa: E402
    CLASS_DATA = class_data(['parishes'])
    CLASS_EMBED = (f'<style id="class-css">{CLASS_CSS}</style>'
                   f'<script type="application/json" id="class-data">{js_json(CLASS_DATA)}</script>'
                   f'<script type="application/json" id="class-i18n">{js_json(class_i18n())}</script>'
                   f'<script id="class-auth">{auth_core()}</script>'
                   f'<script id="class-kit">{CLASS_JS}\nTCClass.mount({{ compact: true }});</script>')
else:
    CLASS_DATA, CLASS_EMBED = None, ''

# UX (wave 10): ONE layout manager for the world UI over the stage (web/hudkit.py). No kit positions itself here:
# each panel is REGISTERED into a named slot (corners ts/te/bs/be, edges t/b; the canvas centre is an empty grid track),
# stacked with a gap, folded to icons under 600 px of stage width, mirrored in RTL, padded for safe-area insets.
# 'flow' registrations are the sections below the stage (path chooser, city life, legend/honesty): dock chips reach them.
from hudkit import HUD_CSS, HUD_JS, hud_layer, flow_anchors_present  # noqa: E402
HUD_PANELS = [
    {'id': 'mode', 'kind': 'panel', 'sel': '.ctl', 'slot': 'ts', 'order': 0, 'compact': 'scroll'},
    {'id': 'toast', 'kind': 'panel', 'sel': '#toast', 'slot': 't', 'order': 0, 'compact': 'none'},
    {'id': 'satellite', 'kind': 'panel', 'sel': '#satbox', 'slot': 'be', 'order': 0, 'compact': 'none'},
    {'id': 'minimap', 'kind': 'panel', 'sel': '#minimap', 'slot': 'be', 'order': 1, 'compact': 'none'},
    {'id': 'paths', 'kind': 'flow', 'goto': '#paths', 'anchor': '<section id="paths" data-paths', 'icon': 'route', 'label': 'hud.open.paths'},
    {'id': 'legend', 'kind': 'flow', 'goto': '[data-world-legend]', 'anchor': '<ul class="help" data-world-legend>', 'icon': 'info', 'label': 'hud.open.legend'},
]
if DEEP_PANEL:
    HUD_PANELS.append({'id': 'deep', 'kind': 'panel', 'sel': '#deep-hud', 'slot': 'b', 'order': 0, 'compact': 'none'})
if CLASS_EMBED:
    HUD_PANELS.append({'id': 'class', 'kind': 'panel', 'sel': '.tcc-hud', 'slot': 'te', 'order': 1, 'compact': 'none'})
if RK_PANEL:
    HUD_PANELS.append({'id': 'reactor', 'kind': 'panel', 'sel': '#rk-panel', 'slot': 'bs', 'order': 1, 'compact': 'icon',
                       'icon': 'screen', 'label': 'hud.toggle.reactor'})
if NPC_CSS_BLOCK:
    HUD_PANELS.append({'id': 'npc', 'kind': 'panel', 'sel': '.npc-panel', 'slot': 'bs', 'order': 0, 'compact': 'none'})
if ECON_PANEL:
    HUD_PANELS.append({'id': 'city', 'kind': 'flow', 'goto': '#tc-econ', 'anchor': 'id="tc-econ"', 'icon': 'city', 'label': 'hud.open.city'})
# ROBOLAB (wave 11) BEGIN: robotics sandbox (web/robokit.py) - an AUTHORED arena beside this world where a learner
# teleoperates an AUTHORED robot, records a world-teleop episode on purpose, and compares a SCRIPTED reference policy.
# A section below the stage; robokit carries its own robo.* catalogue ([data-robo-i18n]) so this page's catalogue is
# unchanged. The dock chip registers once UX's hud.open.robo key exists. Nothing is trained; the Bay page inherits this.
if (ROOT / 'robotics/registry/robotics.json').exists() and (HERE / 'robokit.py').exists():
    from robokit import robo_panel_html, robo_world_T, robo_world_tail  # noqa: E402
    ROBO_WORLD = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
    ROBO_SECTION, ROBO_TAIL = robo_panel_html(robo_world_T, ROBO_WORLD), robo_world_tail(ROBO_WORLD)
    if 'hud.open.robo' in _CAT:
        HUD_PANELS.append({'id': 'robo', 'kind': 'flow', 'goto': '#robo', 'anchor': '<section class="robo" id="robo"',
                           'icon': 'screen', 'label': 'hud.open.robo'})
else:
    ROBO_SECTION = ROBO_TAIL = ''
# ROBOLAB (wave 11) END
# BEGIN FIELDS w12 (FIELDS·Seasons & Harvest): seasons & harvest play (web/fieldkit.py, seasons/registry) - a game
# clock, in-season board (hudkit panel 'fields', #fk-board, slot te, compact icon), farm-plot mini-game and harvest log
# below the stage; the AUTHORED plots of the loaded parishes/counties are ONE InstancedMesh drawn only while the player
# shows them (0 draw calls otherwise). The Bay page inherits this through web/build_bayworld.py (world 'bay').
if (ROOT / 'seasons/registry/seasons.json').exists() and (HERE / 'fieldkit.py').exists():
    from fieldkit import fields_section_html, fields_tail, fields_scene_js, fields_board_html, FIELDS_HUD_PANEL  # noqa: E402
    FIELDS_WORLD = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
    FIELDS_SECTION, FIELDS_TAIL, FIELDS_BOARD = fields_section_html(FIELDS_WORLD), fields_tail(FIELDS_WORLD), fields_board_html()
    if JS.count('window.__parishes = {') != 1:
        raise BuildError('build_parishes: FIELDS mount anchor `window.__parishes = {` must occur exactly once')
    JS = JS.replace('window.__parishes = {', fields_scene_js() + 'window.__parishes = {', 1)
    HUD_PANELS.append(dict(FIELDS_HUD_PANEL))
else:
    FIELDS_SECTION = FIELDS_TAIL = FIELDS_BOARD = ''
# END FIELDS w12
HUD_LAYER = hud_layer(HUD_PANELS, TS, TA)

page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>{STYLE_HEAD_JS}</script>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230C1113'/%3E%3Cpath d='M7 21 L16 7 L25 21 Z' fill='none' stroke='%23E8A33D' stroke-width='2.6' stroke-linejoin='round'/%3E%3Cpath d='M11 21 h10' stroke='%2341C4D4' stroke-width='2.6' stroke-linecap='round'/%3E%3C/svg%3E">
<title>SmartCiti.X : Trade Craft Academy — the parishes</title>
<style>
/* UI colours come ONLY from the site theme's tokens (--tc-*), so all five
   styles reach this page; the world's sky, land and water are the world's. */
body.tc-theme-canvas{{--plate:var(--tc-plate);--panel:var(--tc-panel);--ink:var(--tc-ink);--muted:var(--tc-muted);
  --rule:var(--tc-line);--mark:var(--tc-amber);--mark-ink:var(--tc-amber-ink);--steel:var(--tc-steel);
  --scrim:color-mix(in srgb,var(--tc-plate) 84%,transparent);--sunk:color-mix(in srgb,var(--tc-plate) 78%,black);
  --paper:var(--tc-plate)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--plate);color:var(--ink);font:16px/1.6 "IBM Plex Sans",system-ui,sans-serif}}
.wrap{{max-width:1280px;margin:0 auto;padding:0 16px 48px}}
header{{padding:24px 0 8px;border-bottom:3px solid var(--mark)}}
header h1{{font:700 30px/1.1 "Barlow Condensed",system-ui,sans-serif;margin:0}}
header p{{color:var(--muted);margin:6px 0 10px}}
a{{color:var(--steel)}}
.stub{{background:var(--sunk);border-inline-start:3px solid var(--mark);padding:8px 12px;border-radius:6px}}
#stage{{position:relative;height:min(72vh,720px);min-height:380px;border:1px solid var(--rule);border-radius:10px;overflow:hidden;touch-action:none;margin-top:12px;background:var(--sunk)}}
#view{{display:block;width:100%;height:100%;outline:none}}
#view:focus-visible{{outline:3px solid var(--mark);outline-offset:-3px}}
#labels{{position:absolute;inset:0;pointer-events:none;overflow:hidden}}
.lbl{{position:absolute;left:0;top:0;font:600 12px/1.2 "IBM Plex Sans",system-ui,sans-serif;background:var(--scrim);color:var(--ink);border:1px solid var(--mark);border-radius:5px;padding:4px 7px;white-space:nowrap}}
.lbl.border{{border-color:var(--steel)}}
.lbl.lm{{pointer-events:auto;cursor:help}}
.lbl.lm .note{{display:none;white-space:normal;max-width:260px;font-weight:400;color:var(--muted)}}
.lbl.lm:hover .note,.lbl.lm:focus-visible .note,.lbl.lm:focus .note{{display:block}}
.ctl{{position:absolute;top:10px;inset-inline-start:10px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;max-width:calc(100% - 240px)}}
.ctl .tc-btn{{background:var(--scrim);color:var(--ink);min-block-size:40px;padding:8px 12px}}
.ctl .tc-btn[aria-pressed="true"]{{background:var(--steel);color:var(--sunk);border-color:var(--steel)}}
.where{{background:var(--scrim);color:var(--ink);border-radius:6px;padding:8px 10px;font-size:13px}}
#minimap{{position:absolute;bottom:10px;inset-inline-end:10px;width:200px;height:200px;border:2px solid var(--sunk);border-radius:8px;background:var(--sunk)}}
#satbox{{position:absolute;bottom:220px;inset-inline-end:10px;width:200px;height:200px;border:2px solid var(--steel);border-radius:8px;overflow:hidden;background:var(--sunk)}}
#satbox img{{width:100%;height:100%;object-fit:cover;display:block}}
#toast{{position:absolute;bottom:20px;left:50%;transform:translateX(-50%);background:var(--mark);color:var(--mark-ink);border-radius:6px;padding:8px 14px;font-weight:600;max-width:70%}}
.help,.none{{color:var(--muted);font-size:14px;overflow-wrap:anywhere}}
.none{{font-style:italic}}
.prov{{font:600 11px/1 "IBM Plex Mono",monospace;background:var(--sunk);color:var(--muted);border-radius:4px;padding:3px 6px}}
.honesty{{background:var(--sunk);border-inline-start:3px solid var(--mark);border-radius:6px;padding:12px 26px;color:var(--muted);font-size:14px}}
h2{{font:700 24px/1.1 "Barlow Condensed",system-ui,sans-serif;margin:22px 0 6px}}
code{{font:13px "IBM Plex Mono",monospace;color:var(--steel)}}
kbd{{font:12px "IBM Plex Mono",monospace;border:1px solid var(--rule);border-radius:4px;padding:1px 5px;background:var(--sunk)}}
@media(max-width:720px){{#minimap,#satbox{{width:120px;height:120px}}#satbox{{bottom:140px}}.ctl{{max-width:calc(100% - 20px)}}}}
/* BEGIN UX: AUDIT row 9, phone tap targets for the world mode buttons */@media(max-width:720px){{.ctl .tc-btn{{min-block-size:44px}}}}/* END UX */
</style>
<style>{NAV_CSS}</style>
<style data-tc-theme="canvas">{THEME_CSS}</style>
{QUEST_CSS_BLOCK}
{PATH_CSS_BLOCK}
{NPC_CSS_BLOCK}
{ECON_CSS_BLOCK}
{RK_CSS_BLOCK}
<style id="hud-css">{HUD_CSS}</style>
</head>
<body class="tc-theme-canvas">
{NAV}<div class="wrap">
<header>
  <h1>{TS("parishes.title")}</h1>
  <p>{TS("parishes.lede")}</p>
</header>
{stub_banner}
<div id="stage" data-mode="walk" data-parish-state="{PARISH_STATE}">
  <canvas id="view" tabindex="0" aria-label="{TA("parishes.canvas_label")}" data-i18n-aria="parishes.canvas_label"></canvas>
  <div id="labels"></div>
  <div class="ctl"><span class="where" id="where"></span>
    <button type="button" class="tc-btn tc-btn-ghost" data-mode="walk" aria-pressed="true">{TS("parishes.mode.walk")}</button>
    <button type="button" class="tc-btn tc-btn-ghost" id="enter" aria-pressed="false">{TS("parishes.mode.drive")} / {TS("parishes.mode.boat")} (E)</button>
    <button type="button" class="tc-btn tc-btn-ghost" id="talk">{TS("parishes.npc.talk")}</button>
    <button type="button" class="tc-btn tc-btn-ghost" data-mode="overview" aria-pressed="false">{TS("parishes.mode.overview")}</button>
    <button type="button" class="tc-btn tc-btn-ghost" id="sat" aria-pressed="false">{TS("parishes.sat.toggle")}</button>
    <button type="button" class="tc-btn tc-btn-ghost" id="amb" aria-pressed="false">{TS("parishes.ambient.toggle")}</button>
    <span class="where" id="hud"></span></div>
  <canvas id="minimap" width="200" height="200" aria-label="{TA("parishes.minimap_label")}" data-i18n-aria="parishes.minimap_label"></canvas>
  <div id="satbox" hidden></div>
  <div id="toast" hidden role="status"></div>
  {HUD_LAYER}
</div>
{DEEP_PANEL}
<p class="help" id="maplabel" data-map-label></p>
<p class="help" data-ground-label lang="en">{esc(DATA["honesty"]["ground"])}</p>
<p class="help" id="satmsg" data-sat-msg aria-live="polite"></p>
{world_legend}
<p class="help">{TS("parishes.help")}</p>
<h2>{TS("parishes.h.landmarks")}</h2>
<ul data-landmarks>{lm_rows}</ul>
<h2>{TS("parishes.h.layers")}</h2>
<section id="paths" data-paths aria-live="polite"></section>
<div id="npcpanel" data-npc-root></div>
{ECON_PANEL}
<ul data-contracts>{pending_rows}</ul>
<h2>{TS("parishes.h.quests")}</h2>
<p class="help">{TS("parishes.play_note")}</p>
{quest_block}
<h2>{TS("parishes.h.honesty")}</h2>
<ul class="honesty" data-honesty-panel>
<li data-no-elevation>{TS("parishes.no_elevation")}</li>
<li>{TS("parishes.fabric_note")}</li>
<li>{TS("parishes.sat_note")}</li>
<li data-fleet-honesty>{FLEET_HONESTY}</li>
{honesty_rows}
</ul>
<footer class="help" data-honesty>Parish registry <code>parishes/registry/parishes.json</code> ({esc(PARISH_STATE)}) · stamp <code data-stamp>{esc(DATA["source_stamp"])}</code> · {n_par} parishes · {n_border} shared borders · {n_lm} landmarks · terrain core <code>wilds/core.mjs</code>.</footer>
<script type="application/json" id="parishes-data">{embedded}</script>
<script type="application/json" id="fleet-registry">{fleet_embedded}</script>
<script type="application/json" id="parish-paths">{paths_embedded}</script>
<script type="application/json" id="parish-path-labels">{pathlabels_embedded}</script>
<script type="application/json" id="parish-npcs">{npcs_embedded}</script>
<script type="application/json" id="parish-finds">{finds_embedded}</script>
<script type="application/json" id="parishes-i18n">__PARISHES_I18N__</script>
<script type="importmap">
{{"imports":{{
  "three":"./vendor/three.module.min.js",
  "three/addons/":"./vendor/addons/"{RK_IMPORTS}
}}}}
</script>
{PHYS_EMBED}
{DEEP_EMBED}
{ECON_SCRIPT}
<script type="module" id="parishes-main">{JS}</script>
{QUEST_SCRIPT}
{PATH_SCRIPT}
{CLASS_EMBED}
{RK_PANEL}
<script id="hud-kit">{HUD_JS}</script>
<script>{STYLE_JS}</script>
</div></body>
</html>
'''

# BEGIN DRIVE w11 (DRIVE·Drivable Fleet): the parish (and, through web/build_bayworld.py, the Bay) drive loop gets the
# fleet's per-family handling classes (fleetkit fleetFamilyHandling / fleetShapeInput, AUTHORED from fleet/registry
# figures; motion stays SCHEMATIC fleetPhysStep), a driving HUD registered with the HUD layout manager (hudkit panel
# 'drive', #fleet-hud, slot t) and phone controls (fleetkit fleetTouchControls, shown only while aboard on coarse
# pointers; minimap + satellite box step aside while aboard). Applied to the BUILT page on its own JS lines (each
# exactly once) - the source lines above stay unchanged.
if FLEET_REG:
    _DRIVE_KEYS = (['fleet.touch.' + k for k in ('group', 'stick', 'throttle', 'brake', 'enter', 'exit')]
                   + ['fleet.hud.' + k for k in ('region', 'kmh', 'gear_D', 'gear_R', 'gear_N', 'land', 'water', 'exit', 'exit_e',
                                                 'cls_cycle', 'cls_nimble', 'cls_standard', 'cls_worksite', 'cls_heavy',
                                                 'cls_paddle', 'cls_planing', 'cls_displacement', 'cls_ship')])
    for _k in _DRIVE_KEYS:
        T(_k)
    _USED.update(_DRIVE_KEYS)
    _DRIVE_PAGE = [
     ("const enterBtn = document.getElementById('enter');\n",
      "const enterBtn = document.getElementById('enter');\n"
      "/* DRIVE w11: handling classes, driving HUD, phone controls */\n"
      "const DRIVE_CLS = FLEETREG ? fleetFamilyHandling(FLEETREG) : null;\n"
      "const driveHud = FLEETREG ? fleetDriveHud(document, document.getElementById('fleet-hud'), Object.fromEntries(FLEET_HUD_LABELS.map((k) => [k, tr(k === 'exit' ? 'fleet.hud.exit_e' : 'fleet.hud.' + k)]))) : null;\n"
      "const driveTouch = FLEETREG ? fleetTouchControls(document, stage, Object.fromEntries(['group', 'stick', 'throttle', 'brake', 'enter', 'exit'].map((k) => [k, tr('fleet.touch.' + k)])), () => enterExit()) : null;\n"   # PERF w13 (REVIEW13): no boat 'no water' toast on a refused enter
      "const driveCls = (sp) => DRIVE_CLS.get(sp.id.split('.')[0]).cls;\n"),
     ("  stage.dataset.mode = mode; enterBtn.setAttribute('aria-pressed', String(!!riding));\n",
      "  stage.dataset.mode = mode; enterBtn.setAttribute('aria-pressed', String(!!riding));\n"
      "  if (driveHud) driveHud.show(!!riding); if (driveTouch) driveTouch.setAboard(!!riding);\n"),
     ("  if (W) physDrive(input, dt); else fleetStep(riding.st, riding.spec, input, fground, dt);\n",
      "  if (driveTouch) { const _t = driveTouch.input(); input.throttle = Math.max(-1, Math.min(1, input.throttle + _t.throttle)); input.steer = Math.max(-1, Math.min(1, input.steer + _t.steer)); input.brake = input.brake || _t.brake ? 1 : 0; }\n"
      "  if (DRIVE_CLS) { const _s = fleetShapeInput(riding.shaped || (riding.shaped = { throttle: 0, steer: 0 }), input, driveCls(riding.spec), dt); input.throttle = _s.throttle; input.steer = _s.steer; }\n"
      "  if (W) physDrive(input, dt); else fleetStep(riding.st, riding.spec, input, fground, dt);\n"),
     ("  riding.h.set(riding.st); eye.x = riding.st.x; eye.z = riding.st.z;\n",
      "  riding.h.set(riding.st); eye.x = riding.st.x; eye.z = riding.st.z;\n"
      "  if (driveHud) driveHud.update(fleetHudState(riding.st, riding.spec, driveCls(riding.spec)));\n"),
     ('<div id="toast" hidden role="status"></div>', '<div id="toast" hidden role="status"></div><div id="fleet-hud" class="tc-panel"></div>'),
     ('</head>', '<style id="drive-css">#fleet-hud{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:6px 10px;'
      'font-variant-numeric:tabular-nums}#fleet-hud[hidden]{display:none}.fleet-hud-speed{font-weight:700}'
      '#stage:not([data-mode="drive"]):not([data-mode="boat"]) .fleet-touch{display:none!important}'
      '@media (pointer:coarse){#stage[data-mode="drive"] #minimap,#stage[data-mode="boat"] #minimap,'
      '#stage[data-mode="drive"] #satbox,#stage[data-mode="boat"] #satbox{display:none!important}}'
      '@media (max-width:600px){#fleet-hud .fleet-hud-hint,#fleet-hud .fleet-hud-cls{display:none}}</style>\n</head>'),
    ]
    for _a, _b in _DRIVE_PAGE:
        if page.count(_a) != 1:
            raise BuildError(f'build_parishes: DRIVE anchor found {page.count(_a)}x: {_a[:60]!r}')
        page = page.replace(_a, _b)
    HUD_PANELS.append({'id': 'drive', 'kind': 'panel', 'sel': '#fleet-hud', 'slot': 't', 'order': 1, 'compact': 'none'})
    if page.count(HUD_LAYER) != 1:
        raise BuildError('build_parishes: DRIVE - the HUD layer is not in the page exactly once')
    page = page.replace(HUD_LAYER, hud_layer(HUD_PANELS, TS, TA))
# END DRIVE w11

# BEGIN FISH w12 (FISH·Fishing & Crawfish): the fishing & crawfish game (web/fishkit.py, outdoors/registry/outdoors.json)
# on this world (and, through web/build_bayworld.py, the Bay: world 'bay'). Spots are DERIVED from the AUTHORED water;
# a HUD panel 'fish' (#fish-hud, slot b) + a section below the stage (#fish, dock chip); ONE
# InstancedMesh for every marker (one draw call, only while a spot is within 150 m). Play only, device-local.
if (ROOT / 'outdoors/registry/outdoors.json').exists() and (HERE / 'fishkit.py').exists():
    from fishkit import fish_embed  # noqa: E402
    _FISH_WORLD = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
    _fh, _fs, _ft = fish_embed(_FISH_WORLD)
    _FISH_OLD_LAYER = hud_layer(HUD_PANELS, TS, TA)
    _FISH_HOST = ("/* FISH w12 host bridge (web/fishkit.py reads it) */\n"
                  "window.__fishHost = { THREE, scene, where: () => current ? { region: current.id, x: eye.x - current.origin_m[0], z: eye.z - current.origin_m[1] } : null,\n"
                  "  regions: () => [...loaded], toWorld: (r, x, z) => { const p = PAR.get(r); return p ? [p.origin_m[0] + x, p.origin_m[1] + z] : null; },\n"
                  "  teleport: (x, z) => { if (mode !== 'walk') setMode('walk'); teleport(x, z, eye.yaw); }, surfaceY: () => (WORLD ? WORLD.surface_y : 0) };\n")
    for _a, _b in (('window.__parishes = {', _FISH_HOST + 'window.__parishes = {'),
                   ('<div id="satbox" hidden></div>', '<div id="satbox" hidden></div>' + _fh),
                   ('<ul data-contracts>', _fs + '\n<ul data-contracts>'),
                   ('</div></body>', _ft + '</div></body>'),
                   (_FISH_OLD_LAYER, None)):
        if page.count(_a) != 1:
            raise BuildError(f'build_parishes: FISH anchor found {page.count(_a)}x: {_a[:60]!r}')
        if _b is not None:
            page = page.replace(_a, _b)
    # compact 'none' (the panel is one 44 px button + a small meter); the dock chip joins once UX's hud.open.fish exists
    HUD_PANELS.append({'id': 'fish', 'kind': 'panel', 'sel': '#fish-hud', 'slot': 'b', 'order': 1, 'compact': 'none'})
    if 'hud.open.fish' in json.loads((ROOT / 'i18n/locales/en.json').read_text(encoding='utf-8'))['strings']:
        HUD_PANELS.append({'id': 'fishsec', 'kind': 'flow', 'goto': '#fish', 'anchor': '<section id="fish"', 'icon': 'route',
                           'label': 'hud.open.fish'})
    page = page.replace(_FISH_OLD_LAYER, hud_layer(HUD_PANELS, TS, TA))
# END FISH w12

# BEGIN BAYOU w12 (BAYOU·Wildlife & Easter Eggs): wildlife watch (web/wildkit.py, wildlife/registry/wildlife.json) on this
# world (and, through web/build_bayworld.py, the Bay: region 'bay'). Sightings are seeded per 250 m cell on this page's
# AUTHORED habitat (inWaterAt / parishAt); photo mode refuses a shot closer than the species' safe distance; a field-guide
# codex, the gator-season SIMULATION (K-12: nest survey) and turtle / litter games live in ONE hudkit panel 'wild'
# (#wild-panel, slot bs, compact icon). No meshes, no draw calls. Hidden egg hooks for this world's triggered eggs
# (quests/source/bayou.json); the Bay page, whose parish quest list is off, carries quest_js('bay') here. Play only.
if (ROOT / 'wildlife/registry/wildlife.json').exists() and (HERE / 'wildkit.py').exists():
    import wildkit as _wk  # noqa: E402
    from questkit import quest_js as _wq_js, egg_attr as _wq_egg, in_scope as _wq_in, QUEST_CSS as _WQ_CSS  # noqa: E402
    _WILD_REGION = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'parishes'
    _wall = json.loads((ROOT / 'quests/registry/quests.json').read_text())['quests']
    _whooks = [q['id'] for q in _wall if q['kind'] == 'egg' and 'trigger' in q   # every source's triggered eggs (GAMES_CONTRACT)
               and (q['world'] == _WILD_REGION or (_WILD_REGION == 'bay' and q['world'].startswith('bay:')))]
    for _wid in _whooks:
        if not _wq_in(next(q for q in _wall if q['id'] == _wid), _WILD_REGION):
            raise BuildError(f'build_parishes: BAYOU hook {_wid} is not in quest scope {_WILD_REGION!r}')
    _WILD_PANEL = _wk.wild_panel_html(_WILD_REGION, [_wq_egg(i) for i in _whooks])
    _WILD_DATA = ('<script type="application/json" id="wild-data">'
                  + json.dumps(_wk.wild_data(_WILD_REGION), ensure_ascii=False).replace('</', '<\\/') + '</script>'
                  + '<script type="application/json" id="wild-i18n">'
                  + json.dumps(_wk.wild_i18n(), ensure_ascii=False).replace('</', '<\\/') + '</script>')
    _WILD_HOST = (_wk.WILD_JS + "\n/* BAYOU w12 wildlife mount */\n"
                  "const WILD = TCWILD.mount({ root: document.getElementById('wild-panel'), data: JSON.parse(document.getElementById('wild-data').textContent),\n"
                  "  i18n: JSON.parse(document.getElementById('wild-i18n').textContent), getPlayer: () => ({ x: eye.x, z: eye.z }),\n"
                  "  isWater: (x, z) => inWaterAt(x, z), isGround: (x, z) => !!parishAt(x, z), seed: SEED,\n"
                  "  month: Number(new URLSearchParams(location.search).get('wildmonth')) || (new Date().getMonth() + 1) });\n")
    _WILD_TAIL = _WILD_DATA
    if _WILD_REGION == 'bay' and QUEST_STATE != 'wired':
        _WILD_TAIL += f'<style>{_WQ_CSS}</style>' + _wq_js('bay')
    _WILD_OLD_LAYER = hud_layer(HUD_PANELS, TS, TA)
    for _a, _b in (('window.__parishes = {', _WILD_HOST + 'window.__parishes = {'),
                   ('<div id="satbox" hidden></div>', '<div id="satbox" hidden></div>' + _WILD_PANEL),
                   ('</div></body>', _WILD_TAIL + '</div></body>'),
                   ('</head>', f'<style id="wild-css">{_wk.WILD_CSS}</style>\n</head>'),
                   (_WILD_OLD_LAYER, None)):
        if page.count(_a) != 1:
            raise BuildError(f'build_parishes: BAYOU anchor found {page.count(_a)}x: {_a[:60]!r}')
        if _b is not None:
            page = page.replace(_a, _b)
    # compact 'none': the panel is a <details> that folds to its 44 px summary line (no hud.* launcher key needed)
    HUD_PANELS.append({'id': 'wild', 'kind': 'panel', 'sel': '#wild-panel', 'slot': 'bs', 'order': 2, 'compact': 'none'})
    page = page.replace(_WILD_OLD_LAYER, hud_layer(HUD_PANELS, TS, TA))
# END BAYOU w12

# BEGIN VEG w14 (VEG·Vegetation & Detail): regional vegetation and street detail (web/florakit.py, flora/registry/flora.json)
# on this world - region 'louisiana' here, 'bay' on web/trade_craft_bay.html (this builder, run by build_bayworld.py).
# Real regional plants named generally, placed by AUTHORED rules on the page's AUTHORED land use (landUse) and distance to
# AUTHORED water (inWaterAt); generic street furniture on kerb samples beside the carriageway (isRoadAt). One InstancedMesh
# per family (<= 7 calls, registry budgets), nearest-cap LOD per family, frustum-culled; hidden in the overview (0 calls).
# Ground: the page's ELEV w14 elevY(x, z) when mounted, else globalThis.TCTERRAIN.heightAt(x, z), else the flat y = 0.
if (ROOT / 'flora/registry/flora.json').exists() and (HERE / 'florakit.py').exists():
    import florakit as _fk  # noqa: E402
    _FLORA_REGION = 'bay' if PAGE.endswith('trade_craft_bay.html') else 'louisiana'
    # VEG w14 RECORDED land cover (LANDCOVER_CONTRACT v1, GEO): the page fetches the vendored ESA WorldCover grid itself,
    # checks its pinned sha256, unzips it (DecompressionStream) and samples the containing ~90 m cell (never interpolated)
    # with the same frame as landcover/sample.py; until it arrives, or where a cell is nodata / outside, landClass is null
    # and the AUTHORED rules place plants (counted in stats().landcover). On arrival the kit re-places (flora.reset()).
    _LREG = json.loads((ROOT / 'landcover/registry/landcover.json').read_text(encoding='utf-8'))
    if need(_LREG, 'provenance', 'landcover.json') != 'RECORDED':
        raise BuildError('build_parishes: VEG landcover.json is not RECORDED')
    _LG = need(need(_LREG, 'grids', 'landcover.json'), 'bayarea' if _FLORA_REGION == 'bay' else 'parishes', 'landcover.json#grids')
    _LA = need(_LREG, 'attribution', 'landcover.json')
    if not (ROOT / 'landcover/vendor' / need(_LG, 'file', 'landcover grid')).exists():
        raise BuildError(f'build_parishes: VEG the RECORDED land-cover grid landcover/vendor/{_LG["file"]} is missing')
    _LWO = need(need(REG['frames'], 'world', 'frames'), 'origin', 'frames.world')
    _LM = {'path': 'landcover/vendor/' + _LG['file'], 'sha256': need(_LG, 'sha256', 'landcover grid'),
           'w': need(_LG, 'bounds_arcsec', 'grid')['w'], 'n': _LG['bounds_arcsec']['n'], 'c': need(_LG, 'cell_arcsec', 'grid'),
           'rows': need(_LG, 'rows', 'grid'), 'cols': need(_LG, 'cols', 'grid'),
           'nodata': need(need(_LG, 'encoding', 'grid'), 'nodata_value', 'grid.encoding'), 'R': need(REG['frames'], 'R_m', 'frames'),
           'lat0': need(_LWO, 'lat', 'frames.world.origin'), 'lng0': need(_LWO, 'lng', 'frames.world.origin')}
    _FLORA_LC_JS = ('const FLORA_LC = ' + json.dumps(_LM) + ';\n'
        "let floraLC = null, floraLCState = 'loading';\n"
        "const floraClass = (x, z) => { if (!floraLC) return null; const M = FLORA_LC, lat = M.lat0 + (-z / M.R) * 180 / Math.PI, lng = M.lng0 + (x / (M.R * Math.cos(M.lat0 * Math.PI / 180))) * 180 / Math.PI;\n"
        "  const fy = (M.n - lat * 3600) / M.c, fx = (lng * 3600 - M.w) / M.c; if (!(fy >= 0 && fy <= M.rows && fx >= 0 && fx <= M.cols)) return null;\n"
        "  const v = floraLC[Math.min(Math.floor(fy), M.rows - 1) * M.cols + Math.min(Math.floor(fx), M.cols - 1)]; return v === M.nodata ? null : v; };\n")
    _FLORA_LC_LOAD = ("fetch('../' + FLORA_LC.path).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(async (gz) => {\n"
        "  const hex = [...new Uint8Array(await crypto.subtle.digest('SHA-256', gz))].map((b) => b.toString(16).padStart(2, '0')).join('');\n"
        "  if (hex !== FLORA_LC.sha256) throw new Error('sha256 ' + hex.slice(0, 16) + ' is not the pinned land-cover grid');\n"
        "  const raw = new Uint8Array(await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());\n"
        "  if (raw.length !== FLORA_LC.rows * FLORA_LC.cols) throw new Error('land-cover grid is ' + raw.length + ' bytes');\n"
        "  floraLC = raw; floraLCState = 'RECORDED'; flora.reset(); const lcLi = document.querySelector('[data-flora-landcover]'); if (lcLi) lcLi.hidden = false; }).catch((e) => { floraLCState = 'failed: ' + (e.message || e); });\n"
        "window.__floraLC = () => floraLCState;\n")
    _FLORA_HOST = _FLORA_LC_JS + _fk.flora_mount_js(_FLORA_REGION, seed='SEED', chunk_m='CHUNK_M', land_class='floraClass',
                                     is_ground='(x, z) => !!parishAt(x, z) && !inWaterAt(x, z)', is_road='isRoadAt',
                                     is_water='(x, z) => inWaterAt(x, z)', land_use='landUse',
                                     eye='{ x: eye.x, z: eye.z }', overview="mode === 'overview'",
                                     # ELEV w14's relief (elevY: AUTHORED knolls/levees, 0 on flat ground) when mounted
                                     ground_y='(x, z) => elevY(x, z)' if 'function elevY(x, z)' in page else None)
    _FLORA_HOST += _FLORA_LC_LOAD
    _FLORA_REG = _fk.flora_data()   # the honesty line is the registry's own (English, lang=en - like the FACADE legend line)
    if any(c in _FLORA_REG['honesty']['page_line'] for c in '<>&"'):
        raise BuildError('build_parishes: VEG flora honesty.page_line carries markup characters')
    _FLORA_LI = f'<li data-flora-honesty lang="en" data-flora-stamp="{_FLORA_REG["source_stamp"]}">{_FLORA_REG["honesty"]["page_line"]}</li>'
    _FLORA_LC_LINE = (f'Vegetation placed on {need(_LA, "title", "attribution")} land cover (RECORDED, ~90 m majority cells, '
                      f'{need(_LA, "license_id", "attribution").replace("-", " ").replace("CC BY 4.0", "CC BY 4.0")}); modified: {need(_LA, "changes", "attribution")}; '
                      f'species and exact positions AUTHORED; cells with no RECORDED class use the AUTHORED rules. {need(_LA, "text", "attribution")}')
    if any(c in _FLORA_LC_LINE for c in '<>&"'):
        raise BuildError('build_parishes: VEG land-cover legend carries markup characters')
    _FLORA_LI += f'\n<li data-flora-landcover hidden lang="en" data-flora-lc-sha="{_LM["sha256"][:16]}">{_FLORA_LC_LINE}</li>'
    for _a, _b in (('window.__parishes = {', _FLORA_HOST + 'window.__parishes = {'),
                   ('<li data-fleet-honesty>', _FLORA_LI + '\n<li data-fleet-honesty>')):
        if page.count(_a) != 1:
            raise BuildError(f'build_parishes: VEG anchor found {page.count(_a)}x: {_a[:60]!r}')
        page = page.replace(_a, _b)
    STATES['flora'] = 'wired'
# END VEG w14
# BEGIN ENV w15 (ENV·Deep Environment): flora footprint adapters (web/florakit.py createFlora footprint / chunkReady) -
# no plant or kerb detail stands inside a page building. footprint(x, z) tests the oriented block boxes [x, z, w, h, d, fam,
# yaw] of the sample's chunk and its 8 neighbours (a box centred next door can reach in; WORLDS' lake re-seats live in the
# receiver's list) padded by ENV_FOOT_PAD; chunkReady(ci, cj) holds a flora chunk until those 9 page chunks are built (flora's
# stream radius ceil(max lod_m / CHUNK_M) = 2 < the page's RADIUS 3, so the gate always opens). Same draw calls: only
# fewer instances. window.__envFoot() (eval): adapter stats + drawn flora items standing inside a building box now. Also
# counts the Drive/Boat boardings of the ENV setMode block above (envBoardings).
if STATES.get('flora') == 'wired':
    import florakit as _fk_env  # noqa: E402
    _ENV_MARK = 'landClass: floraClass' + _fk_env.FLORA_ADAPTERS_MARK
    if page.count(_ENV_MARK) != 1:
        raise BuildError(f'build_parishes: ENV flora adapter mark found {page.count(_ENV_MARK)}x (florakit FLORA_ADAPTERS_MARK)')
    page = page.replace(_ENV_MARK, 'landClass: floraClass, footprint: envFootprint, chunkReady: envChunkReady')
    _ENV_JS = (
        "/* ENV w15 flora footprint adapters (see the ENV w15 block in web/build_parishes.py) */\n"
        "const ENV_FOOT_PAD = 0.5, envFootCache = new Map();\n"
        "function envFootList(ci, cj) {\n"
        "  const refs = []; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) refs.push(chunkData.get((ci + a) + ',' + (cj + b)) || null);\n"
        "  const k = ci + ',' + cj, hit = envFootCache.get(k); if (hit && hit.refs.every((r, i) => r === refs[i])) return hit.list;\n"
        "  const x0 = ci * CHUNK_M, z0 = cj * CHUNK_M, list = [];\n"
        "  for (const c of refs) if (c) for (const [x, z, w, , d, , yaw] of c.block) { const r = Math.hypot(w, d) / 2 + ENV_FOOT_PAD;\n"
        "    if (x + r >= x0 && x - r <= x0 + CHUNK_M && z + r >= z0 && z - r <= z0 + CHUNK_M) list.push([x, z, w / 2 + ENV_FOOT_PAD, d / 2 + ENV_FOOT_PAD, Math.cos(yaw), Math.sin(yaw)]); }\n"
        "  if (envFootCache.size > 96) envFootCache.clear(); envFootCache.set(k, { refs, list }); return list;\n"
        "}\n"
        "function envInBox(x, z, list) { for (const [bx, bz, hx, hz, c, s] of list) { const dx = x - bx, dz = z - bz; if (Math.abs(c * dx - s * dz) <= hx && Math.abs(s * dx + c * dz) <= hz) return true; } return false; }\n"
        "function envFootprint(x, z) { return envInBox(x, z, envFootList(Math.floor(x / CHUNK_M), Math.floor(z / CHUNK_M))); }\n"
        "function envChunkReady(ci, cj) { for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) if (!chunkData.has((ci + a) + ',' + (cj + b))) return false; return true; }\n"
        "let envBoardings = 0;\n"
        "window.__envFoot = () => { const all = []; for (const c of chunkData.values()) for (const [x, z, w, , d, , yaw] of c.block) all.push([x, z, w / 2, d / 2, Math.cos(yaw), Math.sin(yaw)]);\n"
        "  const items = flora.near(eye.x, eye.z, 1e7), inside = items.filter((it) => envInBox(it.x, it.z, all));\n"
        "  return { footprint: flora.stats().footprint, drawn: items.length, plants: items.filter((it) => it.f !== 'detail').length, inside: inside.length,\n"
        "    insidePlants: inside.filter((it) => it.f !== 'detail').length, blocks: all.length, drawCalls: flora.stats().drawCalls, boardings: envBoardings,\n"
        "    placed: (() => { const ci = Math.floor(eye.x / CHUNK_M), cj = Math.floor(eye.z / CHUNK_M); let n = 0, inP = 0, inD = 0;   // every item flora PLACES in its 5 x 5 window (not only the LOD-drawn ones)\n"
        "      for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) for (const it of flora.placeChunk(ci + a, cj + b)) { n++; if (envInBox(it.x, it.z, all)) { if (it.f === 'detail') inD++; else inP++; } }\n"
        "      return { items: n, insidePlants: inP, insideDetails: inD }; })() }; };\n")
    _ENV_A = 'window.__parishes = {'
    if page.count(_ENV_A) != 1:
        raise BuildError(f'build_parishes: ENV anchor found {page.count(_ENV_A)}x: {_ENV_A!r}')
    page = page.replace(_ENV_A, _ENV_JS + _ENV_A)
    STATES['env_foot'] = 'wired'
# END ENV w15

I18N_CAT = {}
for _f in sorted((ROOT / 'i18n/locales').glob('*.json')):
    _c = json.loads(_f.read_text(encoding='utf-8'))
    for _need in ('locale', 'dir', 'language', 'strings'):
        need(_c, _need, _f.name)
    _s = {}
    for _k in sorted(_USED):
        if _k not in _c['strings'] or not isinstance(_c['strings'][_k], str) or not _c['strings'][_k].strip():
            raise BuildError(f'build_parishes: locale {_c["locale"]} has no parishes chrome key {_k!r}')
        _s[_k] = _c['strings'][_k]
    I18N_CAT[_c['locale']] = {'dir': _c['dir'], 'language': _c['language'], 'strings': _s}
if len(I18N_CAT) != 8 or 'en' not in I18N_CAT:
    raise BuildError(f'build_parishes: expected 8 locales incl. en, found {sorted(I18N_CAT)}')
# ROBOLAB (wave 11) BEGIN: place the robotics section before the contracts list and its kit before </body>
if ROBO_SECTION:
    for _ra, _rb in (('<ul data-contracts>', ROBO_SECTION + '\n<ul data-contracts>'), ('</div></body>', ROBO_TAIL + '</div></body>')):
        if page.count(_ra) != 1:
            raise BuildError(f'build_parishes: ROBOLAB anchor {_ra!r} must occur exactly once')
        page = page.replace(_ra, _rb)
# ROBOLAB (wave 11) END
# BEGIN FIELDS w12 (FIELDS·Seasons & Harvest): section before the contracts list, board inside the stage, kit before </body>
if FIELDS_SECTION:
    for _fa, _fb in (('<ul data-contracts>', FIELDS_SECTION + '\n<ul data-contracts>'),
                     ('<div id="toast" hidden role="status"></div>', '<div id="toast" hidden role="status"></div>' + FIELDS_BOARD),
                     ('</div></body>', FIELDS_TAIL + '</div></body>')):
        if page.count(_fa) != 1:
            raise BuildError(f'build_parishes: FIELDS anchor {_fa!r} must occur exactly once')
        page = page.replace(_fa, _fb)
# END FIELDS w12
# BEGIN HIVE w16 (HIVE·Omega Hive Agents): the hive voice block and kit before </body> (classic scripts, so they run
# before the page's module script mounts the voice on the NPC dialogue)
if HIVE_TAIL:
    if page.count('</div></body>') != 1:
        raise BuildError("build_parishes: HIVE w16 anchor '</div></body>' must occur exactly once")
    page = page.replace('</div></body>', HIVE_TAIL + '</div></body>')
# END HIVE w16
# AVATAR BEGIN (wave 17 B2, AVATAR·Agents Embodied): the guides' outfit / behaviour rows (JSON) before </body>
if AV_GUIDES is not None:
    if page.count('</div></body>') != 1:
        raise BuildError("build_parishes: AGENT-AVATAR anchor '</div></body>' must occur exactly once")
    from hivekit import js_json as _av_json  # noqa: E402
    page = page.replace('</div></body>', f'<script type="application/json" id="agent-avatar-guides">{_av_json(AV_GUIDES)}</script></div></body>')
# AVATAR END
flow_anchors_present(HUD_PANELS, page)
page = page.replace('__PARISHES_I18N__', json.dumps(I18N_CAT, ensure_ascii=False, sort_keys=True).replace('</', '<\\/'))

# search and link-preview head tags (web/seo.py): head region only
page = apply_seo(page, PAGE, 'The parishes \u2014 SmartCiti.X : Trade Craft Academy',
                 'Walk and drive connected New Orleans parishes on flat authored ground: generic landmark assets, '
                 'satellite imagery as a view-time layer only.', 'page')
emit(HERE / 'trade_craft_parishes.html', page,
     f'{n_par} parishes ({PARISH_STATE}) | {n_border} borders | {n_lm} landmarks | nav wired | '
     + ' | '.join(f'{k} {v}' for k, v in STATES.items()) + f' | quests {QUEST_STATE}')
