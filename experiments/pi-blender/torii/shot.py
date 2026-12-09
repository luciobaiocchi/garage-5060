"""Blender 4.5: measure a planned shot, or render its reference and depth frames."""
import json
import math
from pathlib import Path
import random
import runpy
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

mode, plan_file, out_dir = sys.argv[sys.argv.index("--") + 1:]
spring = mode == "spring-render"
last_frame = 160 if spring else 128
out = Path(out_dir)
out.mkdir(parents=True, exist_ok=True)
points = [Vector((p["x"], p["y"])) for p in json.loads(Path(plan_file).read_text())]
assert len(points) == 5
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 8
sc.render.fps = 16
sc.frame_start, sc.frame_end = 0, last_frame
sc.render.resolution_x, sc.render.resolution_y = (608, 352) if spring else (640, 384)
sc.render.resolution_percentage = 100


def material(name, color, roughness=0.7):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    return m


def paint(name, mat):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def box(name, pos, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = paint(name, mat)
    obj.dimensions = size
    return obj


def cylinder(name, pos, radius, height, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=height, location=pos)
    return paint(name, mat)


def mesh(name, verts, faces, mats, indices):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    sc.collection.objects.link(obj)
    for m in mats:
        data.materials.append(m)
    for face, index in zip(data.polygons, indices):
        face.material_index = index
    return obj


red = material("Weathered vermilion", (0.56, 0.065, 0.019))
black = material("Charcoal roof", (0.035, 0.028, 0.022))
moss = material("Riverbank", (0.085, 0.15, 0.085))
stone = material("Basalt", (0.17, 0.20, 0.18))
water = material("Jade water", (0.055, 0.19, 0.17), 0.22)
box("Water", (0, 1, -0.07), (80, 80, 0.12), water)
for x in (-1.1, 1.1):
    cylinder("Gate post", (x, 0, 0.91), 0.22, 1.9, red)
    cylinder("Post foot", (x, 0, 0.15), 0.235, 0.3, black)
box("Lower crossbar", (0, 0, 1.50), (3.03, 0.23, 0.13), red)
box("Centre tablet", (0, 0, 1.69), (0.22, 0.19, 0.28), red)
# Two gently rising ends give the lintel its characteristic silhouette.
xs = [-1.76, -1.32, 0, 1.32, 1.76]
for name, z, thickness, width, mat in [("Lintel",1.82,.14,.31,red),("Roof",1.96,.08,.36,black)]:
    vv = []
    for x in xs:
        rise = 0.10 * (abs(x) / 1.76)**4
        vv.extend([(x,y,z+rise+h) for y,h in [(-width/2,0),(width/2,0),(width/2,thickness),(-width/2,thickness)]])
    faces = [(4*i+j,4*i+(j+1)%4,4*(i+1)+(j+1)%4,4*(i+1)+j) for i in range(4) for j in range(4)]
    faces.extend([(3,2,1,0),(16,17,18,19)])
    mesh(name,vv,faces,[mat],[0]*len(faces))
rng = random.Random(5060)
for i in range(15):
    side = -1 if i%2 else 1
    x = side*rng.uniform(3.35,5.0)
    y = rng.uniform(-0.2,6)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(x,y,-.15))
    obj = paint("Bank stone", stone if i%3 else moss)
    obj.scale = (rng.uniform(.35,.8),rng.uniform(.45,.9),rng.uniform(.3,.7))
for i in range(7):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(-12+i*4,11+rng.random()*2,0))
    paint("Far bank", moss).scale = (3.5,2.4,rng.uniform(1,2.6))

if spring:
    runpy.run_path(str(Path(__file__).with_name("spring.py")))["add_riverbank"](sc, material, paint)

paper = material("Rice paper", (.94,.80,.52))
fold = material("Lit paper folds", (1.0,.95,.77))
inner = material("Inside hull", (.55,.32,.13))
verts = [(-.45,0,.19),(0,-.22,.13),(.45,0,.19),(0,.22,.13),
         (-.26,0,.025),(.26,0,.025),(0,0,.42),(-.20,0,.11),(.20,0,.11)]
faces = [(0,1,4),(1,5,4),(1,2,5),(2,3,5),(3,4,5),(3,0,4),
         (0,7,1),(1,8,2),(2,8,3),(3,7,0),(7,6,1),(1,6,8),(8,6,3),(3,6,7)]
boat = mesh("Ivory origami boat",verts,faces,[paper,fold,inner],[0,0,1,1,0,1,2,2,2,2,1,0,0,1])
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 34
sc.camera = cam
sc.world = bpy.data.worlds.new("Morning mist")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.61,.76,.80,1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = .7
bpy.ops.object.light_add(type="SUN")
sun = bpy.context.object
sun.rotation_euler = (.55,-.7,-.45)
sun.data.energy = 3.2
sun.data.angle = .13

def route(t):
    # Interpolate through the model's five positions with a continuous tangent.
    u = min(3.999999, max(0,t*4))
    i = int(u)
    a,b,c,d = [points[max(0,min(i+j,4))] for j in (-1,0,1,2)]
    f = u-i
    return 0.5 * (2*b + (-a+c)*f + (2*a-5*b+4*c-d)*f*f + (-a+3*b-3*c+d)*f**3)

positions=[]
for frame in range(last_frame + 1):
    t = frame/128
    p = route(t)
    v = route(min(1,t+.001))-route(max(0,t-.001))
    if frame > 128:
        # Continue from the existing endpoint at its final spline velocity.
        v = (route(1) - route(.999)) / .001
        p = points[-1] + v * (t - 1) * t
    boat.location = (*p,.016+.007*math.sin(4*math.pi*t))
    boat.rotation_euler = (.06*math.sin(4*math.pi*t),.025*math.cos(3*math.pi*t),math.atan2(v.y,v.x))
    cam.location = (.38*t,-6.5+.23*t,1.65-.09*t)
    cam.rotation_euler = (Vector((.06*t,0,.65))-cam.location).to_track_quat("-Z","Y").to_euler()
    for obj in [boat,cam]:
        for prop in ["location","rotation_euler"]:
            obj.keyframe_insert(data_path=prop,frame=frame)
    positions.append(p.copy())

def check():
    occlusion=[]
    in_frame=True
    collisions=[]
    samples = [Vector(v) for v in verts[:7]]+[Vector((0,0,.12))]
    for f,p in enumerate(positions):
        sc.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        hidden=0
        for local in samples:
            world = boat.matrix_world @ local
            uv=world_to_camera_view(sc,cam,world)
            in_frame &= 0.01 < uv.x < .99 and .01 < uv.y < .99 and uv.z>0
            ray=world-cam.location
            hit,_,_,_,obj,_ = sc.ray_cast(deps,cam.location,ray.normalized(),distance=ray.length)
            if hit and obj.name.startswith(("Gate post","Post foot")) and obj.location.x<0:
                hidden+=1
        occlusion.append(hidden/len(samples))
        # Conservative circular hull bound around the moving boat's centre.
        if min((p-Vector((x,0))).length for x in (-1.1,1.1)) < .45+.235:
            collisions.append(f)
    crossings=[f for f in range(1, last_frame + 1) if positions[f-1].y>0>=positions[f].y and abs(positions[f].x)<.865]
    peak=occlusion.index(max(occlusion))
    initial=positions[16]-positions[0]
    final=positions[-1]-positions[-17]
    angle=math.degrees(initial.angle(final,0))
    return dict(in_frame=bool(in_frame),behind_left=max(occlusion),peak_frame=peak,
                reappears=bool(max(occlusion)>=.5 and min(occlusion[peak:])==0),
                crossing_frames=crossings,clearance_warnings=len(collisions),
                ends_toward_camera=bool(final.y<0 and angle>25),turn_degrees=round(angle,1))

audit=check()
print("BOAT_AUDIT "+json.dumps(audit),flush=True)
(out/"audit.json").write_text(json.dumps(audit,indent=2))
if mode in ("render", "spring-render"):
    sc.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str((out/"torii.blend").resolve()))
    sc.render.filepath=str((out/"reference.png").resolve())
    bpy.ops.render.render(write_still=True)
    depth=material("Metric depth",(1,1,1))
    nodes=depth.node_tree.nodes
    links=depth.node_tree.links
    camera=nodes.new("ShaderNodeCameraData")
    remap=nodes.new("ShaderNodeMapRange")
    for k,v in [("From Min",3),("From Max",13),("To Min",1),("To Max",0)]:
        remap.inputs[k].default_value=v
    em=nodes.new("ShaderNodeEmission")
    links.new(camera.outputs["View Z Depth"],remap.inputs["Value"])
    links.new(remap.outputs["Result"],em.inputs["Color"])
    links.new(em.outputs[0],nodes.get("Material Output").inputs["Surface"])
    sc.view_layers[0].material_override=depth
    sc.view_settings.view_transform="Raw"
    sc.cycles.samples=1
    sc.cycles.use_denoising=False
    if spring:
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    for f in range(last_frame + 1):
        sc.frame_set(f)
        sc.render.filepath=str((out/"depth"/f"frame_{f:04d}.png").resolve())
        bpy.ops.render.render(write_still=True)
