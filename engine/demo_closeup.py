import sys, time, math; sys.path.insert(0, '' + __import__('os').path.dirname(__file__) + '')
import bpy, textures as T
from build import *
sc = setup_scene(ground="#7EC66F")
sc.render.film_transparent = False
stars = T.save(T.pattern("stars", "#2F5BD3", "#FFD43B", seed=3), "hero_stars")
knit = T.save(T.pattern("knit", "#C8323C", "#2E8B57"), "knit_red")
dots = T.save(T.pattern("dots", "#F4A7C0", "#FFFFFF"), "dots_pink")
stripes = T.save(T.pattern("stripes", "#3FB6A8", "#FFFFFF"), "stripes_teal")
logo = T.save(T.chest_logo("cubeville"), "logo")
hero = character("hero", shirt="#2F5BD3", pants="#2F5BD3", hat="#2F5BD3", hat_style="beanie", pattern=stars, logo=logo, expr="laugh")
hero['armR'].rotation_euler.x = -0.3; hero['armL'].rotation_euler.x = -0.3
# crowd on bleachers
for i, (x, step, sh, pat) in enumerate([(-5, 0, "#C8323C", knit), (-1.5, 1, "#F4A7C0", dots), (2.5, 0, "#3FB6A8", stripes), (6, 1, "#E0B43A", None), (-3.5, 2, "#8E5AC8", None), (1.5, 2, "#C8323C", knit)]):
    y = 6 + step * 2.2; z = step * 1.2
    box(f"step{i}", (40, 2.2, 0.4), (0, y, z - 0.2), "#9A8F86") if i < 3 else None
    n = character(f"npc{i}", loc=(x, y, z), shirt=sh, pants="#3A3A48", hat="#FFD43B", hat_style="party",
                  pattern=pat, expr=["happy", "laugh", "grin", "happy", "calm", "laugh"][i])
for st in range(3):
    box(f"bleach{st}", (40, 2.2, 1.2 * st + 0.01), (0, 6 + st * 2.2, (1.2 * st) / 2), "#9A8F86")
house((-6, 22, 0), wall="#2E4C9A", roof="#1E2E5A", w=7, h=4.5); house((7, 24, 0), wall="#F4E3C1", roof="#C8553D")
# bunting
cols = ["#E8553A", "#FFD43B", "#3A6FE8", "#3BB273", "#8E5AC8", "#FF8C3A"]
for k in range(14):
    x = -9 + k * 1.4
    box(f"flag{k}", (0.7, 0.05, 0.8), (x, 12, 8.6 - 0.25 * math.sin(k / 13 * math.pi) * 2), cols[k % 6])
cam = camera(sc, (0.4, -4.3, 5.0), (0, 2, 4.6), lens=30)
cam.data.dof.use_dof = True; cam.data.dof.focus_object = hero['neck']; cam.data.dof.aperture_fstop = 1.8
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], ramp.inputs[0])
ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[0].color = hexcol("#F7C9A0")
ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = hexcol("#7FA7D9")
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs[1].default_value = 1.0
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.rotation_euler = (1.0, 0.1, -0.7); sun.data.energy = 3.0; sun.data.angle = 0.3; sun.data.color = (1.0, 0.88, 0.72)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3
sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 0
sc.render.resolution_x = 720; sc.render.resolution_y = 1280
sc.render.filepath = '/home/claude/tests/closeup.png'
t = time.time(); bpy.ops.render.render(write_still=True); print("s", round(time.time() - t, 1))
