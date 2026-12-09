"""Add a flowering cherry and a rippled river surface to the existing torii set."""
import math
import random

import bpy
from mathutils import Vector


def add_riverbank(scene, material, paint):
    rng = random.Random(5062)
    bark = material("Dark cherry bark", (.17, .086, .055))
    petals = [
        material("Blush petals", (.83, .48, .54)),
        material("Pale petals", (1.0, .80, .79)),
        material("Shadowed petals", (.61, .32, .38)),
    ]

    def branch(a, b, radius):
        start, end = Vector(a), Vector(b)
        axis = end - start
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=radius,
            radius2=radius * .65, depth=axis.length, location=(start + end) / 2)
        limb = paint("Cherry limb", bark)
        limb.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()

    base = Vector((3.45, 3.2, -.15))
    fork = Vector((3.05, 3.15, 1.22))
    branch(base, fork, .23)
    for i in range(10):
        angle = math.tau * i / 10 + rng.uniform(-.25, .25)
        spread = rng.uniform(.72, 1.6)
        tip = fork + Vector((spread*math.cos(angle), spread*math.sin(angle), rng.uniform(.6, 1.3)))
        joint = fork.lerp(tip, .54) + Vector((-.12, .08, .15))
        branch(fork, joint, .095)
        branch(joint, tip, .067)
        for _ in range(6):
            end = tip + Vector((rng.uniform(-.5,.5), rng.uniform(-.4,.4), rng.uniform(-.1,.55)))
            branch(tip, end, .024)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=end)
            tuft = paint("Blossom spray", rng.choice(petals))
            tuft.scale = (rng.uniform(.19,.38), rng.uniform(.15,.32), rng.uniform(.12,.22))

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=170, y_subdivisions=165,
                                    size=15, location=(0, 1, -.008))
    surface = paint("Stream surface", bpy.data.materials["Jade water"])
    original = bpy.data.objects["Water"]
    original.location.z -= .09
    # Moving texture coordinates carry the ripples downstream in world space.
    anchor = bpy.data.objects.new("Ripple drift", None)
    scene.collection.objects.link(anchor)
    anchor.keyframe_insert(data_path="location", frame=0)
    anchor.location.y = -1.6
    anchor.keyframe_insert(data_path="location", frame=scene.frame_end)
    texture = bpy.data.textures.new("Small river undulations", type="CLOUDS")
    texture.noise_scale = .29
    texture.noise_depth = 1
    ripple = surface.modifiers.new("Current", "DISPLACE")
    ripple.texture = texture
    ripple.texture_coords = "OBJECT"
    ripple.texture_coords_object = anchor
    ripple.strength = .038
    for polygon in surface.data.polygons:
        polygon.use_smooth = True
