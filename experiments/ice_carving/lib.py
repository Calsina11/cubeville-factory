"""Shared pieces of the ice-carving scene: ice material, chisel, sky, trees, snow, chips, camera, render settings."""
import bpy, bmesh, math, os, sys, numpy as np
from mathutils import Vector, Matrix, Euler
sys.path.insert(0, os.path.dirname(__file__))

rng = np.random.default_rng(3)
SKY_STRENGTH = 0.14
TREE_DIST = 1.0
ABSORB = 0.6
SUN_ROT = 62


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    return sc


def nt(mat):
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    return t, t.nodes, t.links


def ice_material(carved=True):
    m = bpy.data.materials.new('ice')
    t, N, L = nt(m)
    out = N.new('ShaderNodeOutputMaterial')
    fr = N.new('ShaderNodeAttribute'); fr.attribute_name = 'frost'
    rw = N.new('ShaderNodeAttribute'); rw.attribute_name = 'raw'
    geo = N.new('ShaderNodeNewGeometry')
    tc = N.new('ShaderNodeTexCoord')
    # saw marks: fine vertical ridges + a few deeper ones (raw faces only)
    w1 = N.new('ShaderNodeTexWave'); w1.wave_type = 'BANDS'; w1.bands_direction = 'X'
    w1.inputs['Scale'].default_value = 190; w1.inputs['Distortion'].default_value = 0.6
    w1.inputs['Detail'].default_value = 3; w1.inputs['Detail Scale'].default_value = 0.4
    w2 = N.new('ShaderNodeTexWave'); w2.wave_type = 'BANDS'; w2.bands_direction = 'X'
    w2.inputs['Scale'].default_value = 37; w2.inputs['Distortion'].default_value = 2.5
    w2.inputs['Detail Scale'].default_value = 0.3
    L.new(tc.outputs['Object'], w1.inputs['Vector']); L.new(tc.outputs['Object'], w2.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9; nz.inputs['Detail'].default_value = 6
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    nf = N.new('ShaderNodeTexNoise'); nf.inputs['Scale'].default_value = 260; nf.inputs['Detail'].default_value = 3
    L.new(tc.outputs['Object'], nf.inputs['Vector'])

    def math_(op, a, b=None, clamp=False):
        n = N.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[0]

    saw = math_('ADD', math_('MULTIPLY', w1.outputs['Color'], 0.5), math_('MULTIPLY', w2.outputs['Color'], 0.8))
    sawmask = math_('MULTIPLY', saw, rw.outputs['Fac'])
    b1 = N.new('ShaderNodeBump'); b1.inputs['Strength'].default_value = 0.55; b1.inputs['Distance'].default_value = 0.0012
    L.new(sawmask, b1.inputs['Height'])
    b2 = N.new('ShaderNodeBump'); b2.inputs['Strength'].default_value = 0.25; b2.inputs['Distance'].default_value = 0.004
    L.new(nz.outputs['Fac'], b2.inputs['Height']); L.new(b1.outputs['Normal'], b2.inputs['Normal'])
    # ice
    g = N.new('ShaderNodeBsdfPrincipled')
    g.inputs['Base Color'].default_value = (1, 1, 1, 1)
    g.inputs['Transmission Weight'].default_value = 1.0
    g.inputs['IOR'].default_value = 1.31
    rough = math_('ADD', 0.015, math_('MULTIPLY', rw.outputs['Fac'], math_('ADD', 0.02, math_('MULTIPLY', saw, 0.07))))
    rough = math_('ADD', rough, math_('MULTIPLY', fr.outputs['Fac'], 0.35))
    L.new(rough, g.inputs['Roughness']); L.new(b2.outputs['Normal'], g.inputs['Normal'])
    # crushed-ice / snow dust
    s = N.new('ShaderNodeBsdfPrincipled')
    s.inputs['Base Color'].default_value = (0.90, 0.94, 0.98, 1)
    s.inputs['Roughness'].default_value = 0.7
    s.inputs['Subsurface Weight'].default_value = 1.0
    s.inputs['Subsurface Radius'].default_value = (0.02, 0.03, 0.04)
    s.inputs['Subsurface Scale'].default_value = 0.4
    b3 = N.new('ShaderNodeBump'); b3.inputs['Strength'].default_value = 0.8; b3.inputs['Distance'].default_value = 0.0015
    L.new(nf.outputs['Fac'], b3.inputs['Height']); L.new(b3.outputs['Normal'], s.inputs['Normal'])
    # frost factor broken up by fine noise so it looks granular, not painted
    ff = math_('MULTIPLY', math_('MULTIPLY', fr.outputs['Fac'], math_('ADD', 0.5, nf.outputs['Fac'])), 1.25, clamp=True)
    ff = math_('SMOOTHSTEP', ff, None) if False else ff
    mix = N.new('ShaderNodeMixShader'); L.new(ff, mix.inputs[0]); L.new(g.outputs[0], mix.inputs[1]); L.new(s.outputs[0], mix.inputs[2])
    # let light through for shadow rays (cheap stand-in for caustics)
    lp = N.new('ShaderNodeLightPath')
    tr = N.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.80, 0.92, 1.0, 1)
    sh = N.new('ShaderNodeMixShader')
    L.new(math_('MULTIPLY', lp.outputs['Is Shadow Ray'], math_('SUBTRACT', 1.0, math_('MULTIPLY', ff, 0.8))), sh.inputs[0])
    L.new(mix.outputs[0], sh.inputs[1]); L.new(tr.outputs[0], sh.inputs[2])
    L.new(sh.outputs[0], out.inputs['Surface'])
    va = N.new('ShaderNodeVolumeAbsorption'); va.inputs['Color'].default_value = (0.80, 0.95, 1.0, 1)
    va.inputs['Density'].default_value = ABSORB
    L.new(va.outputs[0], out.inputs['Volume'])
    return m


def simple_mat(name, color, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for k, v in kw.items(): p.inputs[k].default_value = v
    return m


def add_chisel():
    """Flat ice chisel: steel blade + tang + octagonal wooden handle. Origin at the cutting edge centre,
    blade pointing along -local Y... (tool axis = +Y from edge to handle)."""
    steel = bpy.data.materials.new('steel'); t, N, L = nt(steel)
    o = N.new('ShaderNodeOutputMaterial'); p = N.new('ShaderNodeBsdfPrincipled')
    p.inputs['Metallic'].default_value = 1.0
    tc = N.new('ShaderNodeTexCoord')
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 40; n1.inputs['Detail'].default_value = 8
    mpg = N.new('ShaderNodeMapping'); mpg.inputs['Scale'].default_value = (30, 1, 30)
    L.new(tc.outputs['Object'], mpg.inputs[0])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 25; n2.inputs['Detail'].default_value = 4
    L.new(mpg.outputs[0], n2.inputs['Vector']); L.new(tc.outputs['Object'], n1.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.05, 0.05, 0.055, 1); cr.color_ramp.elements[1].color = (0.42, 0.42, 0.44, 1)
    cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[1].position = 0.7
    L.new(n1.outputs['Fac'], cr.inputs[0]); L.new(cr.outputs[0], p.inputs['Base Color'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[3].default_value = 0.22; mr.inputs[4].default_value = 0.55
    L.new(n2.outputs['Fac'], mr.inputs[0]); L.new(mr.outputs[0], p.inputs['Roughness'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.3; bp.inputs['Distance'].default_value = 0.0005
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], p.inputs['Normal'])
    L.new(p.outputs[0], o.inputs['Surface'])
    wood = bpy.data.materials.new('wood'); t, N, L = nt(wood)
    o = N.new('ShaderNodeOutputMaterial'); p = N.new('ShaderNodeBsdfPrincipled'); tc = N.new('ShaderNodeTexCoord')
    mpg = N.new('ShaderNodeMapping'); mpg.inputs['Scale'].default_value = (60, 3, 60); L.new(tc.outputs['Object'], mpg.inputs[0])
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 3; n1.inputs['Detail'].default_value = 10; n1.inputs['Distortion'].default_value = 1.5
    L.new(mpg.outputs[0], n1.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.035, 0.015, 0.008, 1); cr.color_ramp.elements[1].color = (0.20, 0.10, 0.045, 1)
    cr.color_ramp.elements[0].position = 0.3; cr.color_ramp.elements[1].position = 0.75
    L.new(n1.outputs['Fac'], cr.inputs[0]); L.new(cr.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.55
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.2; bp.inputs['Distance'].default_value = 0.0008
    L.new(n1.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], p.inputs['Normal'])
    L.new(p.outputs[0], o.inputs['Surface'])

    bm = bmesh.new()
    # blade: flared trapezoid, bevelled cutting edge at y=0
    w0, w1, ln, th = 0.030, 0.011, 0.085, 0.0042
    prof = [(-w0, 0.0, 0.0003), (w0, 0.0, 0.0003), (w0 * 0.96, 0.016, th), (w1, ln, th), (-w1, ln, th), (-w0 * 0.96, 0.016, th)]
    top = [bm.verts.new((x, y, t / 2)) for x, y, t in prof]; bot = [bm.verts.new((x, y, -t / 2)) for x, y, t in prof]
    bm.faces.new(top); bm.faces.new(bot[::-1])
    for i in range(6):
        j = (i + 1) % 6; bm.faces.new((top[i], bot[i], bot[j], top[j]))
    nb = len(bm.faces)
    # tang
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.0058, radius2=0.0068, depth=0.11,
                              matrix=Matrix.Translation((0, ln + 0.05, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'))
    # ferrule + handle (octagonal, slightly barrel shaped)
    r2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0135, radius2=0.019, depth=0.05,
                               matrix=Matrix.Translation((0, ln + 0.125, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Rotation(math.pi / 8, 4, 'Z'))
    r3 = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.019, radius2=0.0165, depth=0.42,
                               matrix=Matrix.Translation((0, ln + 0.36, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Rotation(math.pi / 8, 4, 'Z'))
    wood_faces = set()
    for rr in (r2, r3):
        for v in rr['verts']:
            for f in v.link_faces: wood_faces.add(f)
    me = bpy.data.meshes.new('chisel'); 
    for f in bm.faces: f.material_index = 1 if f in wood_faces else 0
    bm.to_mesh(me); bm.free()
    me.materials.append(steel); me.materials.append(wood)
    ob = bpy.data.objects.new('chisel', me); bpy.context.scene.collection.objects.link(ob)
    bv = ob.modifiers.new('bev', 'BEVEL'); bv.width = 0.0012; bv.segments = 2; bv.limit_method = 'ANGLE'
    return ob


def place_chisel(ob, tip, toward, roll=0.0, pitch=0.5, scale=1.0):
    """tip: world point of the cutting edge. toward: direction of travel on the face (x,z).
    The handle rises out of the face (-Y) by `pitch` radians and trails opposite to travel."""
    d = Vector((toward[0], 0, toward[1])).normalized()
    axis = (-d * math.cos(pitch) + Vector((0, -1, 0)) * math.sin(pitch)).normalized()   # edge -> handle
    side = Vector((0, -1, 0)).cross(d).normalized()                                       # blade width dir
    side = (Matrix.Rotation(roll, 3, axis) @ side)
    nrm = side.cross(axis).normalized()
    M = (Matrix((side, axis, nrm)).transposed() * scale).to_4x4(); M.translation = Vector(tip)
    ob.matrix_world = M


def add_environment(sc):
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    t = w.node_tree; N, L = t.nodes, t.links; N.clear()
    o = N.new('ShaderNodeOutputWorld'); bg = N.new('ShaderNodeBackground')
    sky = N.new('ShaderNodeTexSky')
    types = [e.identifier for e in sky.bl_rna.properties['sky_type'].enum_items]
    print('SKY TYPES', types)
    sky.sky_type = 'MULTIPLE_SCATTERING'
    for k, v in dict(sun_elevation=math.radians(17), sun_rotation=math.radians(SUN_ROT), sun_intensity=1.0, sun_size=math.radians(1.5),
                     air_density=1.0, aerosol_density=0.6, ozone_density=1.2).items():
        try: setattr(sky, k, v)
        except Exception as e: print('sky', k, e)
    L.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = SKY_STRENGTH
    L.new(bg.outputs[0], o.inputs[0])
    # dark tree line + a dark shed far behind: gives the ice something dark to refract
    dark = bpy.data.materials.new('tree'); tt_, NN_, LL_ = nt(dark)
    o_ = NN_.new('ShaderNodeOutputMaterial'); p_ = NN_.new('ShaderNodeBsdfPrincipled')
    p_.inputs['Base Color'].default_value = (0.012, 0.022, 0.016, 1); p_.inputs['Roughness'].default_value = 0.95
    geo_ = NN_.new('ShaderNodeNewGeometry'); sep_ = NN_.new('ShaderNodeSeparateXYZ'); LL_.new(geo_.outputs['Normal'], sep_.inputs[0])
    nz_ = NN_.new('ShaderNodeTexNoise'); nz_.inputs['Scale'].default_value = 1.3
    sn_ = NN_.new('ShaderNodeMapRange'); sn_.inputs[1].default_value = 0.25; sn_.inputs[2].default_value = 0.6     # snow on up-facing parts
    LL_.new(sep_.outputs['Z'], sn_.inputs[0])
    mxc = NN_.new('ShaderNodeMixRGB'); mxc.inputs[1].default_value = (0.012, 0.022, 0.016, 1); mxc.inputs[2].default_value = (0.75, 0.8, 0.86, 1)
    mul_ = NN_.new('ShaderNodeMath'); mul_.operation = 'MULTIPLY'; LL_.new(sn_.outputs[0], mul_.inputs[0]); LL_.new(nz_.outputs['Fac'], mul_.inputs[1])
    LL_.new(mul_.outputs[0], mxc.inputs[0]); LL_.new(mxc.outputs[0], p_.inputs['Base Color'])
    cd_ = NN_.new('ShaderNodeCameraData'); hz_ = NN_.new('ShaderNodeMapRange')                                   # distance haze
    hz_.inputs[1].default_value = 80; hz_.inputs[2].default_value = 300; hz_.inputs[3].default_value = 0.30; hz_.inputs[4].default_value = 0.85
    LL_.new(cd_.outputs['View Distance'], hz_.inputs[0])
    em_ = NN_.new('ShaderNodeEmission'); em_.inputs['Color'].default_value = (0.50, 0.62, 0.78, 1); em_.inputs['Strength'].default_value = 0.55
    ms_ = NN_.new('ShaderNodeMixShader'); LL_.new(hz_.outputs[0], ms_.inputs[0]); LL_.new(p_.outputs[0], ms_.inputs[1]); LL_.new(em_.outputs[0], ms_.inputs[2])
    LL_.new(ms_.outputs[0], o_.inputs['Surface'])
    bm = bmesh.new()
    for i in range(1700):
        a = rng.uniform(-3.14, 3.14); d = rng.uniform(105, 270) * TREE_DIST
        hgt = rng.uniform(9, 22); x0, y0 = math.sin(a) * d, math.cos(a) * d
        tiers = 7
        for k in range(tiers):
            f = k / tiers
            r1 = hgt * 0.17 * (1 - f) ** 0.8 * rng.uniform(0.8, 1.15) + 0.15
            bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=r1, radius2=r1 * 0.12, depth=hgt * 0.26,
                                  matrix=Matrix.Translation((x0 + rng.normal() * 0.08, y0 + rng.normal() * 0.08, hgt * (0.18 + 0.80 * f))))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.16, radius2=0.1, depth=hgt * 0.3, matrix=Matrix.Translation((x0, y0, hgt * 0.1)))
    me = bpy.data.meshes.new('trees'); bm.to_mesh(me); bm.free(); me.materials.append(dark)
    sc.collection.objects.link(bpy.data.objects.new('trees', me))
    # snow ground
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=400, y_subdivisions=400, size=700, location=(0, 3, -0.02))
    g = bpy.context.object
    snow = bpy.data.materials.new('snow'); tt, NN, LL = nt(snow)
    oo = NN.new('ShaderNodeOutputMaterial'); p = NN.new('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = (0.93, 0.95, 0.98, 1); p.inputs['Roughness'].default_value = 0.6
    p.inputs['Subsurface Weight'].default_value = 1; p.inputs['Subsurface Radius'].default_value = (0.05, 0.08, 0.12); p.inputs['Subsurface Scale'].default_value = 0.5
    n1 = NN.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 300; bp = NN.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.5
    LL.new(n1.outputs['Fac'], bp.inputs['Height']); LL.new(bp.outputs[0], p.inputs['Normal']); LL.new(p.outputs[0], oo.inputs['Surface'])
    g.data.materials.append(snow)
    tex = bpy.data.textures.new('sn', 'CLOUDS'); tex.noise_scale = 6.0
    d = g.modifiers.new('d', 'DISPLACE'); d.texture = tex; d.strength = 0.9
    bpy.ops.object.shade_smooth()
    return snow


def add_chips(mat_ice_plain, snow, where):
    """Loose shards and crushed ice lying on ledges / flying."""
    bm = bmesh.new()
    for (p, r) in where:
        M = Matrix.Translation(p) @ Euler(rng.uniform(0, 6.3, 3)).to_matrix().to_4x4() @ Matrix.Diagonal((1, rng.uniform(0.35, 0.8), rng.uniform(0.15, 0.5), 1))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=M)
        for v in res['verts']:
            v.co += Vector(rng.normal(size=3)) * r * 0.22
    me = bpy.data.meshes.new('chips'); bm.to_mesh(me); bm.free()
    me.materials.append(mat_ice_plain)
    ob = bpy.data.objects.new('chips', me); bpy.context.scene.collection.objects.link(ob)
    return ob


def chip_material():
    m = bpy.data.materials.new('chip'); t, N, L = nt(m)
    o = N.new('ShaderNodeOutputMaterial'); g = N.new('ShaderNodeBsdfPrincipled')
    g.inputs['Transmission Weight'].default_value = 1; g.inputs['IOR'].default_value = 1.31; g.inputs['Roughness'].default_value = 0.18
    s = N.new('ShaderNodeBsdfPrincipled'); s.inputs['Base Color'].default_value = (0.92, 0.95, 0.98, 1); s.inputs['Roughness'].default_value = 0.7
    s.inputs['Subsurface Weight'].default_value = 1; s.inputs['Subsurface Radius'].default_value = (0.01, 0.015, 0.02)
    mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = 0.6
    L.new(g.outputs[0], mx.inputs[1]); L.new(s.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs['Surface'])
    return m


def camera(sc, loc, look, lens=26, fstop=2.2, focus=None):
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = lens; cam.sensor_width = 24; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36
    co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.dof.use_dof = True; cam.dof.aperture_fstop = fstop
    cam.dof.focus_distance = (Vector(focus if focus else look) - Vector(loc)).length
    return co


def render_setup(sc, w=1080, h=1920, samples=96):
    r = sc.render; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100
    c = sc.cycles; c.samples = samples; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
    c.max_bounces = 14; c.transmission_bounces = 14; c.glossy_bounces = 6; c.transparent_max_bounces = 16; c.volume_bounces = 0
    c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 6
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.0
    r.image_settings.file_format = 'PNG'
    sc.render.threads_mode = 'AUTO'


