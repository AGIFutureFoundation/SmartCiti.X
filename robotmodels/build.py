#!/usr/bin/env python3
"""The robot models pack: the company robot line as articulated glTF models.

WHAT THIS IS. Seventeen robots of the BuilderSpace Robotics line (five core: A1 Forge arm, M2 Rover mobile
manipulator, H3 Titan wheeled dual-arm humanoid, T1 Tender rail-mounted arm, S1 Swift SCARA; twelve trades /
dangerous-jobs robots) as .glb files in robotmodels/glb/, each exported from the robot's own MuJoCo model
(us-robot-line sim/export_gltf.py). Provenance word: IMPORTED - the geometry is the primitive geometry the
physics model uses, at true size; it is not the detailed printable CAD and not a render of hardware. Every
hinge/slide joint is a glTF node named J_<joint> with {joint, type, axis, range, rest_*} extras; the clip
"demo" is a MuJoCo rollout (position actuators zero -> task pose -> zero, 8 s, 20 Hz), so the motion is
MEASURED from a physics simulation, not hand-keyed. No robot here has been built or run as hardware.

Writes robotmodels/registry/robotmodels.json (schema tc-robotmodels/1):
  * robots       - id, name, line, description, glb + demo file, sha256, joint list, mass, triangle count
  * seats        - a robot is bound to a training seat ONLY where sims/registry/sims.json has that seat; the
                   seat's halls are read from sims.json, never typed here
  * halls        - extra union halls per robot, each one checked against unions/registry/unions.json
  * embodiments  - which robotics/ embodiment each robot model now draws (the robot yard rover), checked
                   against robotics/registry/robotics.json

Fail closed: a missing GLB, a hash that does not match source_manifest.json, a joint the GLB does not carry, a
seat, hall or embodiment id the other registries do not have, all stop the build by name.

    python3 robotmodels/build.py           write the registry
    python3 robotmodels/build.py --check   exit 1 if the registry on disk is not what the build writes
"""
import hashlib
import json
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
GLB = HERE / 'glb'
OUT = HERE / 'registry' / 'robotmodels.json'
SCHEMA = 'tc-robotmodels/1'
BUILT = '2026-12-06'


class RobotModelsError(SystemExit):
    pass


def need(cond, msg):
    if not cond:
        raise RobotModelsError(f'robotmodels: {msg}')


# AUTHORED catalogue facts (names, one-line descriptions, list prices and plants are the company's own figures)
ROBOTS = {
    'a1_forge': ('A1 Forge', 'core', '6-DOF collaborative arm', 14950, 'NE'),
    'm2_rover': ('M2 Rover', 'core', 'mobile manipulator: wheeled base, lift and an A1 arm', 49900, 'LA'),
    'h3_titan': ('H3 Titan', 'core', 'wheeled dual-arm humanoid', 99000, 'LA'),
    't1_tender': ('T1 Tender', 'core', 'A1 arm on a 3 m rail for CNC machine tending', 34900, 'NE'),
    's1_swift': ('S1 Swift', 'core', '4-axis SCARA assembly cell', 8950, 'NE'),
    'k1_excavator': ('K1 Operator Kit', 'trades', 'retrofit autonomy kit for excavators and skid-steers', 59000, 'LA'),
    'k1f_forestry': ('K1-F Forestry', 'trades', 'K1 kit with a felling head for land and line clearing', 64000, 'LA'),
    'w1_weld_cell': ('W1 Weld Cell', 'trades', 'A1 arm and a 2-axis positioner welding cell', 42500, 'NE'),
    'r2_rebar': ('R2 Rebar Tier', 'trades', 'gantry rebar-tying robot that rides the deck', 59000, 'LA'),
    'd2_driller': ('D2 Overhead Driller', 'trades', 'M2-based overhead anchor drilling', 79000, 'LA'),
    'f2_finisher': ('F2 Finisher', 'trades', 'drywall finishing: mud, sand and spray', 89000, 'LA'),
    'l1_marker': ('L1 Layout Marker', 'trades', 'floor layout printing rover', 14900, 'NE'),
    'n1_stitch': ('N1 Stitch Cell', 'trades', 'sewing-cell retrofit with an A1 arm', 19900, 'NE'),
    'rf1_roofer': ('RF1 Roof Runner', 'trades', 'tethered roof shingle-nailing robot', 49000, 'LA'),
    'z1_cone': ('Z1 Cone Arm', 'trades', 'truck-mounted work-zone cone placing arm', 44500, 'NE'),
    'c3_crawler': ('C3 Confined-Space Crawler', 'trades', 'tracked crawler with an arm for tanks, pipes and vaults', 69000, 'LA'),
    'g1_grind_cell': ('G1 Grind Cell', 'trades', 'A1 arm and positioner grinding and finishing cell', 49500, 'NE'),
}
# robot -> the sims/ training seats whose machine work it automates or assists (seat ids checked against sims.json)
SEATS = {
    'k1_excavator': ['excavator-trench'],
    'w1_weld_cell': ['weld-bead'],
    'd2_driller': ['boom-lift'],
    'f2_finisher': ['airless-sprayer'],
    'm2_rover': ['forklift-run'],
}
# robot -> union halls beyond its seats' halls (slugs checked against unions.json)
HALLS = {
    'a1_forge': ['robotics', 'automation-int', 'plc-techs'],
    'm2_rover': ['robotics', 'automation-int', 'industrial-clean'],
    'h3_titan': ['robotics', 'automation-int'],
    't1_tender': ['machinists', 'toolmakers', 'automation-int'],
    's1_swift': ['automation-int', 'cleanroom', 'robotics'],
    'k1_excavator': ['heavy-equip', 'shoring'],
    'k1f_forestry': ['grounds', 'line-workers', 'operating-eng'],
    'w1_weld_cell': ['welders', 'fabricators'],
    'r2_rebar': ['ironworkers', 'lathers', 'post-tension', 'decking'],
    'd2_driller': ['electricians', 'sheetmetal', 'fire-sprinkler', 'hvacr', 'pipefitters'],
    'f2_finisher': ['drywall', 'plasterers', 'painters'],
    'l1_marker': ['surveyors', 'carpenters'],
    'n1_stitch': [],
    'rf1_roofer': ['roofers', 'waterproofers'],
    'z1_cone': ['site-safety', 'laborers', 'teamsters'],
    'c3_crawler': ['confined-space', 'hazmat', 'wastewater', 'water-distrib', 'industrial-clean'],
    'g1_grind_cell': ['foundry', 'fabricators', 'machinists', 'smelter'],
}
# robotics/ embodiment -> the robot model that now draws it
EMBODIMENTS = {'rover.wheeled': 'm2_rover'}


def glb_json(path):
    b = path.read_bytes()
    need(len(b) >= 20 and struct.unpack('<I', b[:4])[0] == 0x46546C67, f'{path.name} is not a glTF binary')
    n, kind = struct.unpack('<II', b[12:20])
    need(kind == 0x4E4F534A, f'{path.name}: first chunk is not JSON')
    return json.loads(b[20:20 + n])


def build():
    src = json.loads((GLB / 'source_manifest.json').read_text())
    by_id = {r['id']: r for r in src['robots']}
    sims = json.loads((ROOT / 'sims/registry/sims.json').read_text())['sims']
    halls = {u['slug'] for u in json.loads((ROOT / 'unions/registry/unions.json').read_text())['unions']}
    embs = json.loads((ROOT / 'robotics/registry/robotics.json').read_text())['embodiments']
    need(set(by_id) == set(ROBOTS), f'source_manifest robots {sorted(set(by_id) ^ set(ROBOTS))} differ from the catalogue')
    robots = {}
    for rid, (name, line, desc, price, plant) in ROBOTS.items():
        s = by_id[rid]
        p = GLB / s['file']
        need(p.exists(), f'{s["file"]} missing')
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        need(sha == s['glb_sha256'], f'{s["file"]} sha256 {sha[:12]} does not match source_manifest {s["glb_sha256"][:12]}')
        need((GLB / s['demo']['file']).exists(), f'{s["demo"]["file"]} missing')
        g = glb_json(p)
        in_glb = sorted(n['extras']['joint'] for n in g['nodes'] if 'joint' in n.get('extras', {}))
        need(in_glb == sorted(j['name'] for j in s['joints']), f'{rid}: GLB joint nodes differ from source_manifest')
        anim = [a for a in g.get('animations', []) if a.get('name') == 'demo']
        need(len(anim) == 1 and len(anim[0]['channels']) == len(in_glb), f'{rid}: demo clip missing or not one channel per joint')
        seats = SEATS.get(rid, [])
        for seat in seats:
            need(seat in sims, f'{rid}: seat {seat!r} is not in sims/registry/sims.json')
        seat_halls = sorted({h for seat in seats for h in sims[seat]['halls']})
        for h in HALLS[rid]:
            need(h in halls, f'{rid}: hall {h!r} is not in unions/registry/unions.json')
        robots[rid] = {
            'id': rid, 'name': name, 'line': line, 'description': desc, 'list_price_usd': price, 'plant': plant,
            'provenance': 'IMPORTED', 'motion_provenance': 'MEASURED (MuJoCo rollout)',
            'glb': f'robotmodels/glb/{s["file"]}', 'glb_sha256': sha, 'bytes': p.stat().st_size,
            'demo': f'robotmodels/glb/{s["demo"]["file"]}', 'demo_seconds': s['demo']['seconds'], 'task_pose': s['demo']['task_pose'],
            'joints': [{'name': j['name'], 'type': j['type'], 'range': j['range']} for j in s['joints']],
            'mass_kg': s['mass_kg'], 'triangles': s['triangles'], 'bodies': s['bodies'], 'source_mjcf': s['source_mjcf'],
            'seats': seats, 'halls': sorted(set(seat_halls) | set(HALLS[rid])),
        }
    for e, rid in EMBODIMENTS.items():
        need(e in embs, f'embodiment {e!r} is not in robotics/registry/robotics.json')
        need(rid in robots, f'embodiment {e!r} names unknown robot {rid!r}')
    hall_cover = sorted({h for r in robots.values() for h in r['halls']})
    return {
        'pack': 'robotmodels', 'schema': SCHEMA, 'built': BUILT,
        'honesty': ('IMPORTED: each model is exported from the robot\'s MuJoCo model; geometry is the physics primitives '
                    'at true size, not the printable CAD. The demo clip is MEASURED from a MuJoCo rollout. No robot here has '
                    'been built or run as hardware, and none is trained here.'),
        'exporter': {'tool': 'us-robot-line sim/export_gltf.py', 'mujoco': src['mujoco'], 'source_schema': src['schema']},
        'robots': robots,
        'embodiments': EMBODIMENTS,
        'counts': {'robots': len(robots), 'with_seat': sum(1 for r in robots.values() if r['seats']),
                   'seats_covered': len({s for r in robots.values() for s in r['seats']}), 'seats_total': len(sims),
                   'halls_covered': len(hall_cover), 'halls_total': len(halls)},
    }


def main():
    reg = build()
    text = json.dumps(reg, indent=1, ensure_ascii=False) + '\n'
    if '--check' in sys.argv:
        cur = OUT.read_text() if OUT.exists() else ''
        if cur != text:
            print('robotmodels/registry/robotmodels.json is stale: run python3 robotmodels/build.py'); sys.exit(1)
        print('robotmodels/registry/robotmodels.json is current'); return
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(text)
    c = reg['counts']
    print(f"robotmodels: {c['robots']} robots, {c['with_seat']} bound to {c['seats_covered']} of {c['seats_total']} seats, "
          f"{c['halls_covered']} of {c['halls_total']} halls")


if __name__ == '__main__':
    main()
