"""
Dark, creepy forest - automatic generation for Unreal Engine 5
--------------------------------------------------------------
How to use:
 1. Enable the "Python Editor Script Plugin" (Edit > Plugins), restart.
 2. Import realistic trees (forest packs on Fab / Megascans, etc.).
 3. Replace the paths in TREES / DEAD_TREES / UNDERGROWTH with your own
    (right-click the asset > Copy Reference, keep the /Game/... part).
 4. Open an empty level (or one with a Landscape), then:
    Tools > Execute Python Script... > pick this file.
 5. If your Landscape is hilly: select the "Forest" folder in the
    Outliner, then press End to drop the trees onto the ground.
"""

import math
import random
import unreal

# ===================== SETTINGS =====================

# Living trees (pines, spruces, dark oaks...)
TREES = [
    "/Game/Forest/Trees/SM_Pine_01",
    "/Game/Forest/Trees/SM_Pine_02",
    "/Game/Forest/Trees/SM_Spruce_01",
]
# Dead / twisted trees: these are what make the forest creepy
DEAD_TREES = [
    "/Game/Forest/Trees/SM_DeadTree_01",
    "/Game/Forest/Trees/SM_DeadTree_02",
]
# Undergrowth: bushes, stumps, rocks, fallen logs
UNDERGROWTH = [
    "/Game/Forest/Props/SM_Bush_01",
    "/Game/Forest/Props/SM_Stump_01",
    "/Game/Forest/Props/SM_Rock_01",
]

AREA_SIZE = 12000          # forest side length in cm (12000 = 120 m)
TREE_COUNT = 450
UNDERGROWTH_COUNT = 600
DEAD_TREE_RATIO = 0.25     # 25% dead trees
CLUSTER_COUNT = 14         # dense groves
CLEARING_RADIUS = 1500     # empty clearing in the center (player feels exposed)
GROUND_HEIGHT = 0.0
CREATE_GROUND = True       # creates a flat ground if you have no Landscape
SEED = 666                 # same seed = same forest

FOLDER = "Forest"

# ====================================================

random.seed(SEED)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def load_meshes(paths):
    meshes = []
    for p in paths:
        a = unreal.EditorAssetLibrary.load_asset(p)
        if a:
            meshes.append(a)
        else:
            unreal.log_warning(f"[Forest] Asset not found: {p}")
    return meshes


def set_prop(obj, name, value):
    """set_editor_property that tolerates differences between UE versions."""
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception:
        return False


def spawn_class(cls, loc=unreal.Vector(0, 0, 0), rot=unreal.Rotator(0, 0, 0)):
    a = actors.spawn_actor_from_class(cls, loc, rot)
    a.set_folder_path(f"{FOLDER}/Atmosphere")
    return a


def point_outside_clearing(centers):
    """Pick a point, biased toward the groves, outside the clearing."""
    half = AREA_SIZE / 2
    for _ in range(50):
        if centers and random.random() < 0.7:
            cx, cy = random.choice(centers)
            ang = random.uniform(0, 2 * math.pi)
            r = abs(random.gauss(0, 900))
            x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        else:
            x, y = random.uniform(-half, half), random.uniform(-half, half)
        if abs(x) < half and abs(y) < half and math.hypot(x, y) > CLEARING_RADIUS:
            return x, y
    return half * 0.9, half * 0.9


def place(mesh, x, y, scale, tilt, subfolder):
    rot = unreal.Rotator(
        roll=random.uniform(-tilt, tilt),
        pitch=random.uniform(-tilt, tilt),
        yaw=random.uniform(0, 360),
    )
    a = actors.spawn_actor_from_object(mesh, unreal.Vector(x, y, GROUND_HEIGHT), rot)
    if a:
        a.set_actor_scale3d(unreal.Vector(scale, scale, scale * random.uniform(0.9, 1.15)))
        a.set_folder_path(f"{FOLDER}/{subfolder}")


# ---------- Ground ----------
if CREATE_GROUND:
    plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    ground = actors.spawn_actor_from_object(plane, unreal.Vector(0, 0, GROUND_HEIGHT), unreal.Rotator(0, 0, 0))
    s = AREA_SIZE / 100 * 1.2
    ground.set_actor_scale3d(unreal.Vector(s, s, 1))
    ground.set_actor_label("Forest_Ground")
    ground.set_folder_path(FOLDER)

# ---------- Vegetation ----------
alive, dead, props = load_meshes(TREES), load_meshes(DEAD_TREES), load_meshes(UNDERGROWTH)
half = AREA_SIZE / 2
centers = [(random.uniform(-half, half), random.uniform(-half, half)) for _ in range(CLUSTER_COUNT)]

with unreal.ScopedSlowTask(TREE_COUNT + UNDERGROWTH_COUNT, "Generating forest...") as task:
    task.make_dialog(True)
    for _ in range(TREE_COUNT):
        if task.should_cancel():
            break
        task.enter_progress_frame(1)
        x, y = point_outside_clearing(centers)
        if dead and (random.random() < DEAD_TREE_RATIO or not alive):
            place(random.choice(dead), x, y, random.uniform(0.8, 1.6), 8, "DeadTrees")
        elif alive:
            place(random.choice(alive), x, y, random.uniform(0.8, 1.5), 3, "Trees")
    for _ in range(UNDERGROWTH_COUNT):
        if task.should_cancel():
            break
        task.enter_progress_frame(1)
        if not props:
            break
        x, y = point_outside_clearing(centers)
        place(random.choice(props), x, y, random.uniform(0.6, 1.4), 10, "Undergrowth")

# ---------- Moon: cold, dim, low-angle light ----------
moon = spawn_class(unreal.DirectionalLight, rot=unreal.Rotator(roll=0, pitch=-25, yaw=40))
moon.set_actor_label("Moon")
mc = moon.get_component_by_class(unreal.DirectionalLightComponent)
mc.set_intensity(0.6)
mc.set_light_color(unreal.LinearColor(0.55, 0.65, 0.9, 1.0))
set_prop(mc, "volumetric_scattering_intensity", 4.0)   # moonbeams through the fog
set_prop(mc, "atmosphere_sun_light", True)

# ---------- Night sky ----------
spawn_class(unreal.SkyAtmosphere).set_actor_label("SkyAtmosphere")
sky = spawn_class(unreal.SkyLight)
sky.set_actor_label("SkyLight")
sc = sky.get_component_by_class(unreal.SkyLightComponent)
sc.set_intensity(0.15)
sc.set_light_color(unreal.LinearColor(0.3, 0.38, 0.5, 1.0))
set_prop(sc, "real_time_capture", True)

# ---------- Thick volumetric fog ----------
fog = spawn_class(unreal.ExponentialHeightFog, loc=unreal.Vector(0, 0, GROUND_HEIGHT))
fog.set_actor_label("Fog")
fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
set_prop(fc, "fog_density", 0.06)
set_prop(fc, "fog_height_falloff", 0.35)
fog_color = unreal.LinearColor(0.04, 0.05, 0.06, 1.0)
if not set_prop(fc, "fog_inscattering_luminance", fog_color):   # UE 5.1+
    set_prop(fc, "fog_inscattering_color", fog_color)            # older versions
set_prop(fc, "volumetric_fog", True)
set_prop(fc, "volumetric_fog_extinction_scale", 2.5)
set_prop(fc, "volumetric_fog_distance", 6000.0)

# ---------- Post-process: dark, desaturated, grain, vignette ----------
pp = spawn_class(unreal.PostProcessVolume)
pp.set_actor_label("PostProcess_Creepy")
set_prop(pp, "unbound", True)
st = pp.get_editor_property("settings")
pp_settings = {
    "auto_exposure_min_brightness": 0.3,   # stops the eye from "adjusting" to the dark
    "auto_exposure_max_brightness": 0.6,
    "auto_exposure_bias": -0.5,
    "color_saturation": unreal.Vector4(0.6, 0.65, 0.7, 1.0),
    "color_gain": unreal.Vector4(0.85, 0.92, 1.0, 1.0),          # cold tint
    "vignette_intensity": 0.75,
    "film_grain_intensity": 0.35,
    "bloom_intensity": 0.3,
    "scene_fringe_intensity": 0.6,          # slight chromatic aberration
}
for name, val in pp_settings.items():
    set_prop(st, "override_" + name, True)
    if not set_prop(st, name, val):
        unreal.log_warning(f"[Forest] Post-process setting skipped: {name}")
pp.set_editor_property("settings", st)

unreal.log(f"[Forest] Done: {TREE_COUNT} trees, {UNDERGROWTH_COUNT} undergrowth items.")
