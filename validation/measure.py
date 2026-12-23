"""Measure or temporarily edit the open Twin Tide scene. Never writes a .blend."""

import json
import math
import os

import bpy
from mathutils import Vector

s = bpy.context.scene
db = bpy.data.objects
s.frame_set(1)
bpy.context.view_layer.update()
case = os.environ.get("TIDE_CASE", "baseline")
if case not in ("baseline", "no_ball", "gap", "limit", "exam"):
    raise ValueError("Choose baseline, no_ball, gap, limit or exam.")
rows = {
    "stem": [db["Stem • %02d" % n] for n in range(1, 8)] + [db["Fork • bridge"]],
    "ebb": [db["Ebb • %02d" % n] for n in range(1, 55)],
    "flow": [db["Flow • %02d" % n] for n in range(1, 55)],
}
tiles = sum(rows.values(), [])
arms = [db["Needle | " + t] for t in ("Ebb", "Flow")]
joints = [db["Pivot | " + t].rigid_body_constraint for t in ("Ebb", "Flow")]
ball = db["01 | Starter"]
world = s.rigidbody_world
assert len(set(tiles)) == 116
assert all(ob.rigid_body and ob.rigid_body.type == "ACTIVE" for ob in tiles + [ball] + arms)
assert all(ob.rigid_body.collision_shape == "BOX" for ob in tiles + arms)
assert all(any(mod.type == "BEVEL" for mod in ob.modifiers) for ob in tiles + arms)
assert all(
    ob.animation_data is None and not ob.rigid_body.kinematic for ob in tiles + arms + [ball]
)
assert all(
    j.type == "HINGE"
    and j.enabled
    and j.use_limit_ang_z
    and j.object1 == db["Board | table"]
    and j.object2 == ob
    for j, ob in zip(joints, arms)
)
assert world.enabled and not world.point_cache.is_baked
assert s.frame_start == 1 and s.frame_end == 240 and s.render.fps == 30
assert (world.substeps_per_frame, world.solver_iterations) == (12, 28)
assert len(bpy.data.libraries) == 0 and not list(
    bpy.utils.blend_paths(absolute=True, packed=False)
)
assert all(o.data.materials for o in s.objects if o.type in {"MESH", "CURVE", "FONT"})
assert not bpy.data.actions and not bpy.data.texts
assert len([o for o in s.objects if o.type == "CAMERA"]) == 5
assert len(world.collection.objects) == 123
assert len([o for o in world.collection.objects if o.rigid_body.type == "PASSIVE"]) == 4


def park(ob, x):
    # Disable motion for the parked test piece and move it completely off the deck.
    ob.rigid_body.kinematic = True
    ob.location = (x, 5, 2)


if case == "no_ball":
    park(ball, 0)
if case == "gap":
    for i in range(19, 22):
        park(rows["ebb"][i], i - 20)
if case == "limit":
    joints[1].limit_ang_z_upper = math.radians(62)

s.frame_set(1)
bpy.context.view_layer.update()
axis = Vector((1, 0, 0))
vertical = Vector((0, 0, 1))


def tilt(ob):
    up = (ob.matrix_world.to_3x3() @ vertical).normalized()
    return math.degrees(math.acos(max(-1.0, min(1.0, up.z))))


def angle(ob):
    direction = ob.matrix_world.to_3x3() @ axis
    return (
        math.degrees(math.atan2(direction.y, direction.x)) - ob["Zero degrees"] + 180
    ) % 360 - 180


first = {}
angles = [[], []]
final = {}
heights = []
count = []
low = float("inf")
max_pivot_drift = 0.0
starts = [o.matrix_world.translation.copy() for o in arms]
worst_upright = 0.0
for f in range(1, 241):
    s.frame_set(f)
    for o in tiles:
        t = tilt(o)
        if f == 1:
            worst_upright = max(worst_upright, t)
        if t >= 25:
            first.setdefault(o.name, f)
        if f == 240:
            final[o.name] = round(t, 3)
        low = min(low, o.matrix_world.translation.z)
    for i, o in enumerate(arms):
        angles[i].append(angle(o))
        max_pivot_drift = max(max_pivot_drift, (o.matrix_world.translation - starts[i]).length)
    heights.append(ball.matrix_world.translation.z)
    count.append(len(first))

crossings = {name: [first.get(o.name) for o in seq] for name, seq in rows.items()}
counts = {name: sum(x is not None for x in seq) for name, seq in crossings.items()}


def hand(samples):
    peak = max(range(240), key=lambda j: abs(samples[j]))
    return {
        "onset": next((f + 1 for f, a in enumerate(samples) if abs(a) > 2), None),
        "peak_frame": peak + 1,
        "peak_deg": round(samples[peak], 3),
        "end_deg": round(samples[-1], 3),
    }


left, right = [hand(x) for x in angles]
result = {
    "blender": bpy.app.version_string,
    "case": case,
    "scene": {
        "objects": len(s.objects),
        "bodies": len(world.collection.objects),
        "active": 119,
        "hinges": len(joints),
        "materials": len(bpy.data.materials),
        "frames": 240,
        "fps": 30,
        "substeps": world.substeps_per_frame,
        "iterations": world.solver_iterations,
    },
    "trigger_deg": 25,
    "crossings": crossings,
    "tripped": counts,
    "hands": [left, right],
    "first_frame_max_tilt_deg": round(worst_upright, 4),
    "min_center_height_m": round(low, 5),
    "max_pivot_drift_m": round(max_pivot_drift, 7),
    "ball_drop_m": round(heights[0] - min(heights), 5),
    "final_min_tilt_deg": min(final.values()),
    "limits_deg": [
        [
            round(math.degrees(j.limit_ang_z_lower), 3),
            round(math.degrees(j.limit_ang_z_upper), 3),
        ]
        for j in joints
    ],
    "samples": [
        [f, count[f - 1], round(angles[0][f - 1], 2), round(angles[1][f - 1], 2)]
        for f in (1, 24, 47, 53, 99, 125, 168, 177, 181, 189, 194, 220, 240)
    ],
}
print("TIDE_RESULT", json.dumps(result, separators=(",", ":")), flush=True)
assert worst_upright < 0.1 and low > 0.011 and max_pivot_drift < 0.003
if case == "no_ball":
    assert not first and all(abs(h["peak_deg"]) < 1.5 for h in (left, right))
else:
    assert 0.16 < result["ball_drop_m"] < 0.22
    assert 20 <= first[tiles[0].name] <= 36 and 40 <= first[tiles[7].name] <= 55
    for key, cross in crossings.items():
        hits = [f for f in cross if f is not None]
        assert hits == sorted(hits)
    assert counts["stem"] == 8 and counts["flow"] == 54
    assert 164 <= crossings["flow"][-1] <= 192
    assert 0 <= right["onset"] - crossings["flow"][-1] <= 7
    if case == "gap":
        assert counts["ebb"] == 19 and not any(crossings["ebb"][19:])
        assert abs(left["peak_deg"]) < 1.5
    else:
        assert counts["ebb"] == 54
        assert abs(crossings["flow"][-1] - crossings["ebb"][-1]) <= 5
        assert 0 <= left["onset"] - crossings["ebb"][-1] <= 7
        assert result["final_min_tilt_deg"] > 60
        assert 106 <= left["peak_deg"] <= 120 and 67 <= left["end_deg"] <= 111
    if case in ("exam", "limit"):
        assert abs(result["limits_deg"][1][1] - 62) < 0.1
        assert -69 <= right["peak_deg"] <= -55 and -72 <= right["end_deg"] <= -18
    else:
        assert -120 <= right["peak_deg"] <= -106 and -111 <= right["end_deg"] <= -67
print("TIDE_OK", case)
