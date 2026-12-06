#!/usr/bin/env python3
"""The dangerous-jobs VR training pack (hazardvr/): one walkable scenario per job the company's robots
are built to take over, each in three phases a trainee plays in a headset or a browser.

  LEARN       stand where the worker stands, find the hazards, watch how the job kills people
  SUPERVISE   the robot does the job; the trainee watches from a safe post and hits STOP when it must stop
  TELEOPERATE the trainee drives the robot's joints onto the task pose shown as a ghost

Every scenario names a robot in robotmodels/, joints that robot really has (with targets inside their
range, taken from the registry's own task_pose), and halls that exist in unions/. The figures quoted are
the dangerous-jobs fleet table's (BLS CFOI 2024). Nothing here certifies anyone.

  python3 hazardvr/build.py           # writes hazardvr/registry/hazardvr.json
  python3 hazardvr/build.py --check   # fails if the file on disk is not what the build writes
"""
import json, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'registry' / 'hazardvr.json'


class BuildError(Exception):
    pass


HONESTY = ('AUTHORED: scenes are schematic, built from primitives, not surveyed sites. Robot models and demo '
           'motion are the robotmodels pack (IMPORTED geometry, MEASURED MuJoCo motion); no robot here has been '
           'built or run as hardware. Rules quoted are general practice with the regulation they come from, not '
           'legal advice and not a site plan. Finishing a scenario certifies, licenses or qualifies nobody; a '
           'qualified person on the real site decides who works there.')

# phases a scenario carries, in play order
PHASES = ['learn', 'supervise', 'teleoperate']
ENVS = ['roof', 'forest', 'deck', 'highway', 'tank', 'ceiling', 'trench', 'foundry']

S = []
def sc(**k):
    S.append(k)

sc(id='roof-shingle', rank=1, env='roof', robot='rf1_roofer',
   title='Steep-slope re-roof', job='Roofers', halls=['roofers', 'waterproofers', 'high-angle'],
   replaces='The shingle installer working on the roof',
   hazard='Falls: 96 of 120 roofing-contractor deaths in 2024 were falls',
   rate=48.7, rate_source='BLS CFOI 2024 (roofers), deaths per 100,000 full-time workers',
   incident='A roofer kneels near the eave to nail a course, the bundle shifts, a foot slides on granules and there is nothing between the eave and the ground.',
   hazards=[
     dict(id='eave', label='Unprotected eave edge', at=[0, 3.2, 3.6],
          fact='Any walking surface with an unprotected edge 6 ft or more above a lower level needs guardrails, a safety net or a personal fall arrest system (29 CFR 1926.501(b)(1)).'),
     dict(id='slope', label='8:12 pitch, loose granules', at=[-2.4, 4.6, 1.4],
          fact='On a steep roof (over 4:12) a slip becomes a slide; loose granules and morning dew make it worse. The robot sits on tracks and is held by a tether at the ridge.'),
     dict(id='ladder', label='Ladder not tied off', at=[4.9, 1.6, 4.4],
          fact='A ladder used to reach a roof must extend at least 3 ft above the landing and be secured (29 CFR 1926.1053(b)(1)).'),
     dict(id='skylight', label='Skylight opening', at=[1.8, 5.2, 0.6],
          fact='Skylights are holes: workers fall through them. Covers or guardrails are required (29 CFR 1926.501(b)(4)).'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Tether tension 180 N, steady', fact='Inside the 120 to 400 N band: carry on.', gauge=[180, 400]),
     dict(t=13, kind='stop', cue='gauge', label='Tether tension dropped to 20 N', fact='A slack tether means the anchor or rope has let go; the robot must stop and hold.', gauge=[20, 120, 'low']),
     dict(t=21, kind='stop', cue='intruder', label='Helper climbs the ladder into the work zone', fact='The nailing zone is a no-person zone while the gantry runs.'),
     dict(t=28, kind='ok', cue='wind', label='Gust 18 mph', fact='Under the 25 mph limit set for the roof run.', gauge=[18, 25]),
   ],
   teleop=dict(joints=['gantry_x_axis', 'course_y_axis', 'nail_z'], note='Line the nailer up on the next course and press it to the shingle.'),
   human_post='Ground control station behind the drip line, beside the tether anchor display')

sc(id='forest-felling', rank=2, env='forest', robot='k1f_forestry',
   title='Line-clearing tree felling', job='Logging and tree-care workers', halls=['grounds', 'line-workers', 'heavy-equip'],
   replaces='The feller and the chainsaw crew on the ground',
   hazard='Struck by falling trees and logs (39 of 59 logging deaths)',
   rate=110.4, rate_source='BLS CFOI 2024 (logging workers), deaths per 100,000 full-time workers',
   incident='A faller notches a leaning oak; the hinge breaks early, the trunk barber-chairs and the butt kicks back toward where the faller is standing.',
   hazards=[
     dict(id='lean', label='Leaning tree with a heavy crown', at=[3.2, 4.5, -6.5],
          fact='Lean, crown weight and wind decide where a tree really falls; a leaning tree can split (barber-chair) before it is cut through.'),
     dict(id='zone', label='Felling zone: two tree lengths', at=[-6, 0.4, -2],
          fact='No one stays within two tree lengths of a tree being felled (29 CFR 1910.266).'),
     dict(id='widow', label='Widow-maker in the canopy', at=[-2.5, 8.5, -8],
          fact='A broken limb hung up in the canopy can drop with no warning when the next tree is touched.'),
     dict(id='escape', label='No escape route cleared', at=[2, 0.4, 3],
          fact='A faller plans and clears an escape path at 45 degrees back from the line of fall before cutting.'),
   ],
   events=[
     dict(t=7, kind='ok', cue='wind', label='Wind 9 mph from the south', fact='Under the 20 mph limit and behind the lean: carry on.', gauge=[9, 20]),
     dict(t=14, kind='stop', cue='intruder', label='Ground worker walks inside two tree lengths', fact='Felling stops whenever a person is inside the zone.'),
     dict(t=22, kind='stop', cue='wind', label='Gust 27 mph toward the power line', fact='Over the limit and pushing the tree toward the line: stop and hold.', gauge=[27, 20]),
     dict(t=29, kind='ok', cue='gauge', label='Saw head temperature 68 C', fact='Inside its 90 C limit.', gauge=[68, 90]),
   ],
   teleop=dict(joints=['boom', 'stick', 'head_tilt', 'grab_l_joint', 'grab_r_joint'], note='Bring the felling head to the trunk and close the grab arms.'),
   human_post='Remote control post 30 m back, outside two tree lengths')

sc(id='deck-studs', rank=3, env='deck', robot='r2_rebar',
   title='Metal deck shear studs and rebar', job='Structural iron and steel workers', halls=['ironworkers', 'decking', 'steel-erectors'],
   replaces='Ironworkers who walk deck edges tying rebar and shooting studs',
   hazard='Falls from deck edges, struck-by loads',
   rate=37.8, rate_source='BLS CFOI 2024 (structural iron and steel workers), deaths per 100,000 full-time workers',
   incident='An ironworker backs up while tying a mat, steps over the last bar and off the leading edge of the deck, nine metres up.',
   hazards=[
     dict(id='edge', label='Leading edge, no guardrail', at=[0, 9.6, -6.2],
          fact='Steel erection workers more than 15 ft above a lower level need fall protection (29 CFR 1926.760(a)(1)); a decking controlled zone is allowed only between 15 and 30 ft.'),
     dict(id='opening', label='Unprotected deck opening', at=[4.2, 9.4, 1.4],
          fact='Deck holes and openings are covered and marked "HOLE" or "COVER" as soon as they are cut (29 CFR 1926.754(e)).'),
     dict(id='load', label='Bundle hanging overhead', at=[-4.5, 13, 0],
          fact='No one works under a suspended load except while connecting or hooking it (29 CFR 1926.753(d)).'),
     dict(id='trip', label='Rebar ends and trip lines', at=[-1.5, 9.4, 2.5],
          fact='Uncapped bar ends impale; mats and cords make the deck a trip field.'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Stud gun current 1,450 A', fact='Inside the 1,200 to 1,800 A weld window.', gauge=[1450, 1800]),
     dict(t=12, kind='stop', cue='intruder', label='Worker walks toward the leading edge in front of the robot', fact='The robot stops whenever a person is in its path or between it and the edge.'),
     dict(t=20, kind='stop', cue='edge', label='Robot 0.6 m from the leading edge', fact='Below the 1.0 m edge setback: stop before the wheels go anywhere near it.', gauge=[0.6, 1.0, 'low']),
     dict(t=27, kind='ok', cue='wind', label='Wind 15 mph', fact='Under the 25 mph limit for deck work.', gauge=[15, 25]),
   ],
   teleop=dict(joints=['y_axis', 'z_axis', 'tool_yaw'], note='Slide the tool over the next bar crossing, drop it and twist to tie.'),
   human_post='Behind the cable rail at the core, 10 m from the leading edge',
   robot_note='The R2-S stud welder is shown as its R2 Rebar Tier base model; the stud gun is not modelled yet.')

sc(id='highway-cones', rank=4, env='highway', robot='z1_cone',
   title='Work-zone cone setting', job='Highway work-zone cone setters', halls=['laborers', 'site-safety'],
   replaces='Workers who ride the truck tail placing and picking up cones',
   hazard='Struck by passing traffic while placing cones off the truck tail',
   rate=15.8, rate_source='BLS CFOI 2024 (construction laborers), deaths per 100,000 full-time workers',
   incident='A worker leans off the tail of the cone truck at dusk; a car drifts out of its lane past the arrow board and clips the tail.',
   hazards=[
     dict(id='traffic', label='Live lane, 55 mph traffic', at=[3.5, 1.2, -4],
          fact='Temporary traffic control follows MUTCD Part 6: advance warning, a taper, then the work area. Every metre from the live lane matters.'),
     dict(id='tail', label='Riding the truck tail', at=[-0.6, 1.4, 3],
          fact='Standing on a moving truck to place cones puts the worker in the struck-by and fall zone at once.'),
     dict(id='tma', label='Shadow vehicle and attenuator', at=[-0.2, 1.6, 12],
          fact='A truck-mounted attenuator behind the work vehicle absorbs a rear-end hit; it is only useful if it is there and the right distance back.'),
     dict(id='dusk', label='Low light, glare', at=[6, 3, -16],
          fact='High-visibility apparel to ANSI/ISEA 107 Class 3 at night; drivers see silhouettes late at dusk.'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Truck speed 4 mph', fact='Inside the 3 to 6 mph cone-placing speed.', gauge=[4, 6]),
     dict(t=13, kind='stop', cue='car', label='Car drifts into the closed lane', fact='An errant vehicle in the taper: stop the arm, lights and horn, and get the crew clear.'),
     dict(t=21, kind='ok', cue='gauge', label='Cone 14 of 20 placed, spacing 12 m', fact='On the plan spacing.', gauge=[12, 15]),
     dict(t=27, kind='stop', cue='intruder', label='Flagger walks behind the truck into the arm swing', fact='No person inside the arm reach while it moves.'),
   ],
   teleop=dict(joints=['arm_shoulder_pan', 'arm_shoulder_lift', 'arm_elbow', 'arm_wrist1'], note='Swing the arm out over the lane line and lower the cone to the road.'),
   human_post='On the shoulder behind the barrier, arm pendant in hand')

sc(id='tank-entry', rank=5, env='tank', robot='c3_crawler',
   title='Tank and vessel cleaning', job='Tank cleaners and confined-space entrants', halls=['confined-space', 'hazmat', 'industrial-clean', 'tank-erectors'],
   replaces='Entrants who go into tanks, vessels and sumps to clean, sample and inspect',
   hazard='Toxic or oxygen-deficient atmospheres, engulfment; would-be rescuers often die too',
   rate=15.8, rate_source='proxy: construction laborers rate (BLS CFOI 2024)',
   incident='A cleaner climbs into a sludge tank to free a line; hydrogen sulfide released from the sludge drops him. A coworker goes in after him without a respirator.',
   hazards=[
     dict(id='air', label='Untested atmosphere', at=[0, 2.6, 0],
          fact='Test in order: oxygen, then flammables, then toxics. Acceptable oxygen is 19.5 to 23.5 percent (29 CFR 1910.146).'),
     dict(id='sludge', label='Sludge that releases H2S when stirred', at=[-2, 0.3, 1.5],
          fact='Disturbing sludge can release hydrogen sulfide far above the level that knocks a person down.'),
     dict(id='manway', label='Single small manway', at=[0, 4.3, -4.6],
          fact='One way in and out; a permit space needs an attendant outside and a rescue plan that does not mean another person going in.'),
     dict(id='lines', label='Lines not isolated', at=[3.8, 1.2, -1],
          fact='Every line into the space is blanked or disconnected and locked out before entry.'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Oxygen 20.8 %', fact='Inside 19.5 to 23.5 %.', gauge=[20.8, 19.5, 'low']),
     dict(t=12, kind='stop', cue='gas', label='H2S 14 ppm and rising', fact='Over the 10 ppm alarm: stop stirring, ventilate, hold.', gauge=[14, 10]),
     dict(t=20, kind='ok', cue='gauge', label='LEL 2 %', fact='Under the 10 % limit.', gauge=[2, 10]),
     dict(t=27, kind='stop', cue='intruder', label='Attendant starts to climb in through the manway', fact='No one enters: the robot is the entrant. The attendant stays out.'),
   ],
   teleop=dict(joints=['shoulder_lift', 'elbow', 'wrist_pitch'], note='Reach the vacuum nozzle down into the sludge by the drain.'),
   human_post='Attendant post at the manway, outside the tank')

sc(id='overhead-drill', rank=6, env='ceiling', robot='d2_driller',
   title='Overhead anchor drilling', job='MEP install crews', halls=['electricians', 'pipefitters', 'fire-sprinkler'],
   replaces='Workers drilling ceiling anchors from ladders and lifts',
   hazard='Falls from ladders and lifts, silica dust, shoulder injuries',
   rate=15.8, rate_source='BLS CFOI 2024 (construction laborers; electricians 5.3)',
   incident='A fitter on the top step of a ladder leans out for one more anchor; the drill binds in rebar, twists, and the ladder walks out from under him.',
   hazards=[
     dict(id='ladder', label='Standing on the top step', at=[-2.5, 2.2, 1],
          fact='Do not use the top step or top cap of a stepladder as a step (29 CFR 1926.1053(b)(13)).'),
     dict(id='silica', label='Concrete dust overhead', at=[0, 4.1, 0],
          fact='Drilling concrete makes respirable crystalline silica; Table 1 of 29 CFR 1926.1153 calls for dust collection on the drill.'),
     dict(id='reach', label='Arms over the head all shift', at=[2.4, 2.4, -1.5],
          fact='Hours of overhead drilling with a 3 to 5 kg drill is a leading cause of shoulder injury.'),
     dict(id='rebar', label='Bind in rebar or conduit', at=[1.2, 4.15, 1.8],
          fact='Scan the slab first; a bit that hits rebar or a live conduit kicks the drill and the person holding it.'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Dust shroud vacuum 95 % flow', fact='Above the 80 % minimum.', gauge=[95, 80, 'low']),
     dict(t=13, kind='stop', cue='gauge', label='Drill torque spike: rebar hit', fact='Stop, retract, re-scan and move the hole.', gauge=[48, 30]),
     dict(t=21, kind='stop', cue='intruder', label='Electrician walks under the mast', fact='No one under the drilling mast while it runs.'),
     dict(t=28, kind='ok', cue='gauge', label='Mast tilt 0.4 degrees', fact='Under the 2 degree limit.', gauge=[0.4, 2]),
   ],
   teleop=dict(joints=['lift_joint', 'arm_shoulder_lift', 'arm_elbow', 'arm_wrist1'], note='Raise the mast and set the drill square to the slab.'),
   human_post='Floor, 3 m back from the mast, tablet in hand')

sc(id='trench-grade', rank=7, env='trench', robot='k1_excavator',
   title='Trench digging and grade checks', job='Excavator and trench crews', halls=['operating-eng', 'laborers', 'shoring'],
   replaces='Excavator operators and the laborers who go into trenches to check grade',
   hazard='Trench cave-ins, struck-by and caught-between',
   rate=11.7, rate_source='BLS CFOI 2024 (operating engineers / equipment operators)',
   incident='A laborer climbs into an unshored 2 m trench to check grade with a rod; the wall shears off and buries him to the chest.',
   hazards=[
     dict(id='walls', label='Vertical walls, no protective system', at=[0, -1.0, 0.9],
          fact='Trenches 5 ft or deeper need sloping, shoring or a trench box unless in stable rock (29 CFR 1926.652).'),
     dict(id='spoil', label='Spoil pile at the edge', at=[-4, 1.1, 2.7],
          fact='Spoil and equipment stay at least 2 ft back from the edge (29 CFR 1926.651(j)(2)).'),
     dict(id='egress', label='No ladder out', at=[3, -1.2, 0.9],
          fact='Trenches 4 ft or deeper need a ladder or ramp within 25 ft of travel (29 CFR 1926.651(c)(2)).'),
     dict(id='swing', label='Bucket swing radius', at=[-1, 2.5, -3],
          fact='No one stands under a load or inside the swing radius of the machine.'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Grade laser: 3 cm above design', fact='Inside the 5 cm tolerance; keep digging.', gauge=[3, 5]),
     dict(t=13, kind='stop', cue='intruder', label='Laborer steps down into the trench', fact='No one enters the trench: the robot checks grade from the bucket sensor.'),
     dict(t=21, kind='stop', cue='crack', label='Tension crack opens along the edge', fact='A crack parallel to the trench means the wall is about to go: stop and pull back.'),
     dict(t=28, kind='ok', cue='gauge', label='Machine tilt 3 degrees', fact='Under the 10 degree limit.', gauge=[3, 10]),
   ],
   teleop=dict(joints=['swing', 'boom', 'stick', 'bucket'], note='Bring the bucket down to grade at the trench floor.'),
   human_post='Remote post at the site trailer, 30 m back')

sc(id='foundry-grind', rank=8, env='foundry', robot='g1_grind_cell',
   title='Foundry riser grinding', job='Foundry fettlers and grinders', halls=['foundry', 'smelter', 'fabricators'],
   replaces='Fettlers grinding risers and flash off castings by hand',
   hazard='Silica dust, hand-arm vibration, lacerations, hearing loss',
   rate=3.3, rate_source='all-worker rate (BLS CFOI 2024); the harm here is mostly illness',
   incident='A fettler grinds risers off sand castings for a full shift; the wheel throws silica dust and sparks, the vibration numbs his fingers, and one day a wheel shatters.',
   hazards=[
     dict(id='silica', label='Silica dust from sand castings', at=[0.4, 1.4, 0.2],
          fact='The general-industry silica standard (29 CFR 1910.1053) sets a limit of 50 micrograms per cubic metre over 8 hours.'),
     dict(id='wheel', label='Abrasive wheel without a guard', at=[-0.6, 1.2, 0.8],
          fact='Abrasive wheels need guards and a speed rating above the spindle speed (29 CFR 1910.215).'),
     dict(id='vibe', label='Hand-arm vibration', at=[1.6, 1.0, 1.2],
          fact='Years of grinder vibration cause white finger and nerve damage that does not heal.'),
     dict(id='noise', label='Noise over 100 dBA', at=[-2, 2.4, -1.5],
          fact='Over 85 dBA averaged over 8 hours requires a hearing conservation programme (29 CFR 1910.95).'),
   ],
   events=[
     dict(t=6, kind='ok', cue='gauge', label='Spindle 6,000 rpm, wheel rated 8,500', fact='Under the wheel rating.', gauge=[6000, 8500]),
     dict(t=13, kind='stop', cue='intruder', label='Operator opens the cell gate', fact='The interlocked gate stops the arm; you stop it first.'),
     dict(t=20, kind='ok', cue='gauge', label='Dust extraction 1,900 m3/h', fact='Above the 1,500 m3/h minimum.', gauge=[1900, 1500, 'low']),
     dict(t=27, kind='stop', cue='gauge', label='Wheel vibration jumps to 3x baseline', fact='A cracked or loaded wheel: stop before it shatters.', gauge=[3.0, 1.5]),
   ],
   teleop=dict(joints=['arm_shoulder_lift', 'arm_elbow', 'arm_wrist1', 'pos_tilt', 'pos_rotate'], note='Tilt the casting and bring the wheel onto the riser stub.'),
   human_post='Outside the fenced cell at the operator panel')


def load(p):
    return json.loads((ROOT / p).read_text())


def build():
    models = load('robotmodels/registry/robotmodels.json')['robots']
    halls = {u['slug'] for u in load('unions/registry/unions.json')['unions']}
    seen = set()
    out = []
    for s in S:
        if s['id'] in seen:
            raise BuildError('duplicate scenario ' + s['id'])
        seen.add(s['id'])
        if s['env'] not in ENVS:
            raise BuildError(s['id'] + ': unknown env ' + s['env'])
        m = models.get(s['robot'])
        if not m:
            raise BuildError(s['id'] + ': robot not in robotmodels: ' + s['robot'])
        for h in s['halls']:
            if h not in halls:
                raise BuildError(s['id'] + ': hall not in unions: ' + h)
        if len(s['hazards']) < 3:
            raise BuildError(s['id'] + ': fewer than 3 hazards')
        kinds = {e['kind'] for e in s['events']}
        if kinds != {'ok', 'stop'}:
            raise BuildError(s['id'] + ': supervise needs both stop and ok events')
        joints = {j['name']: j for j in m['joints']}
        targets = []
        for jn in s['teleop']['joints']:
            j = joints.get(jn)
            if not j:
                raise BuildError(s['id'] + ': robot has no joint ' + jn)
            if jn not in m['task_pose']:
                raise BuildError(s['id'] + ': joint ' + jn + ' has no task_pose target')
            q = m['task_pose'][jn]
            lo, hi = j['range'] or [-3.142, 3.142]
            if not lo <= q <= hi:
                raise BuildError(s['id'] + ': target out of range for ' + jn)
            tol = 0.02 if j['type'] == 'slide' else 0.06
            start = min(hi, max(lo, 0.0))   # the robot starts at rest, clipped into range (the K1 stick rests outside it)
            if abs(q - start) <= tol:
                continue                    # already on target at rest: nothing to teach on this joint
            targets.append(dict(joint=jn, type=j['type'], target=q, start=start, range=[lo, hi], tol=tol))
        if not targets:
            raise BuildError(s['id'] + ': no joint left to drive')
        r = dict(s)
        r['teleop'] = dict(s['teleop'], targets=targets)
        r['robot_name'] = m['name']
        r['glb'] = m['glb']
        r['glb_sha256'] = m['glb_sha256']
        r['demo_seconds'] = m['demo_seconds']
        r['duration'] = max(e['t'] for e in s['events']) + 6
        out.append(r)
    return dict(pack='hazardvr', schema=1, honesty=HONESTY, phases=PHASES, envs=ENVS,
                source='dangerous-jobs fleet table (BLS CFOI 2024 fatality rates)',
                scenarios=sorted(out, key=lambda r: r['rank']),
                counts=dict(scenarios=len(out), hazards=sum(len(r['hazards']) for r in out),
                            events=sum(len(r['events']) for r in out),
                            robots=len({r['robot'] for r in out}),
                            halls=len({h for r in out for h in r['halls']})))


def main():
    text = json.dumps(build(), indent=1, ensure_ascii=False) + '\n'
    if '--check' in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print('hazardvr/build.py --check: hazardvr/registry/hazardvr.json is stale; run python3 hazardvr/build.py')
            sys.exit(1)
        print('hazardvr: registry up to date')
        return
    OUT.write_text(text)
    print('hazardvr: wrote', OUT.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except BuildError as e:
        print('BuildError:', e); sys.exit(2)
