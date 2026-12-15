"""Phase 1 operators: analysis, smart camera generation, multi-camera
coverage, rig management and camera preview / comparison."""

import math

import bpy
from mathutils import Vector

from .core import analysis, rig as rigmod, scene_org, focus, composition, compat
from .core.presets_data import SHOTS, COVERAGE


def settings(context):
    return context.scene.cca


def _report_warnings(op, warnings):
    for w in warnings:
        op.report({'WARNING'}, w)


def finish_camera(context, cam, st, fstop=None):
    """Post-creation setup shared by every generator: DoF, guides, activation."""
    composition.sync_native_guides(cam.data, st)
    if st.auto_dof:
        parts = rigmod.parts_for_camera(cam)
        dof = cam.data.dof
        dof.use_dof = True
        dof.focus_object = parts['AIM'] if parts else None
        dof.aperture_blades = st.aperture_blades
        if fstop is not None:
            dof.aperture_fstop = fstop
        # never leave a subject accidentally mushy: open up only as far as the subject allows
        context.view_layer.update()
        rep = focus.report(context.scene, cam)
        if rep["subject_depth_m"] > 0 and rep["far_m"] - rep["near_m"] < rep["subject_depth_m"] * 0.35:
            n = focus.fstop_for_depth(rep["focus_m"], cam.data.lens, rep["coc_mm"],
                                      rep["subject_depth_m"] * 0.5)
            dof.aperture_fstop = max(dof.aperture_fstop, n)


def generate_shot(context, st, shot_key, coverage=None, label=None, activate=True, reanalyze=True):
    info = analysis.analyze_or_cached(context, st, force=reanalyze)
    params = rigmod.build_params(st, context.scene, shot_key, coverage, info=info)
    cam, fr, created = rigmod.build_rig(context, info, shot_key, params, st, label=label,
                                        reuse=st.reuse_existing)
    finish_camera(context, cam, st, params.get("fstop"))
    if activate:
        context.scene.camera = cam
    return cam, fr, created


_REQUIRED_PARAMS = {"azimuth", "elevation", "roll", "lens", "sensor_width", "sensor_height", "sensor_fit",
                    "margin_x", "margin_y", "place_x", "place_y", "aim_offset", "fit_mode"}


def _params_from_camera(context, cam, st, info):
    """Framing parameters that match a camera as it is now (view angle, lens and sensor)."""
    import math
    params = rigmod.build_params(st, context.scene, rigmod.active_shot_key(st))
    d = cam.matrix_world.translation - info.center
    if d.length > 1e-6:
        d.normalize()
        params["azimuth"] = math.degrees(math.atan2(d.dot(info.right), d.dot(info.front)))
        params["elevation"] = math.degrees(math.asin(max(-1.0, min(1.0, d.dot(info.up)))))
    data = cam.data
    params.update(roll=0.0, lens=data.lens, sensor_width=data.sensor_width, sensor_height=data.sensor_height,
                  sensor_fit=data.sensor_fit, place_x=0.0, place_y=0.0, aim_offset=(0.0, 0.0, 0.0),
                  fit_mode='DISTANCE', region=None, shot="CUSTOM")
    return params


def reframe_from_settings(context, cam, st, use_current_shot=True):
    """Re-solve an existing Cinematic camera (used by Reframe and Live Preview)."""
    meta = rigmod.read_meta(cam)
    parts = rigmod.parts_for_camera(cam)
    if meta is None or parts is None:
        raise RuntimeError("Not a Cinematic camera rig.")
    shot_key = meta["shot"] if use_current_shot else rigmod.active_shot_key(st)
    info = analysis.cached(context)
    if info is None or rigmod.subject_key(info) != meta.get("subject_key"):
        info = analysis.subject_info_from_dict(meta["subject"])
    if use_current_shot:
        params = dict(meta["params"])
        params["region"] = meta.get("region")
        if not _REQUIRED_PARAMS <= params.keys():
            # camera made from the viewport or converted from a user camera: it has no stored shot
            # settings, so keep its current angle, lens and sensor and only re-solve the framing
            params = dict(_params_from_camera(context, cam, st, info), **params)
    else:
        params = rigmod.build_params(st, context.scene, shot_key, info=info)
    fr = rigmod.solve(info, params, context.scene)
    rigmod.apply_frame(context, cam, parts, fr, info, params, shot_key, meta.get("label"))
    return fr


# ---------------------------------------------------------------------------
# Analysis & generation
# ---------------------------------------------------------------------------

class CCA_OT_analyze(bpy.types.Operator):
    """Analyse the subject: dimensions, orientation, proportions and focus point"""
    bl_idname = "cca.analyze"
    bl_label = "Analyze Subject"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        try:
            info = analysis.analyze(context, st)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"Analysed {len(info.objects)} object(s): "
                              f"{info.width:.3g} x {info.depth:.3g} x {info.height:.3g}")
        return {'FINISHED'}


class CCA_OT_generate_camera(bpy.types.Operator):
    """Create (or update) a professionally framed camera rig for the chosen shot"""
    bl_idname = "cca.generate_camera"
    bl_label = "Generate Smart Camera"
    bl_options = {'REGISTER', 'UNDO'}

    shot: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        st = settings(context)
        key = self.shot or rigmod.active_shot_key(st)
        if key not in SHOTS:
            self.report({'ERROR'}, f"Unknown shot '{key}'")
            return {'CANCELLED'}
        try:
            cam, fr, created = generate_shot(context, st, key)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        _report_warnings(self, fr.warnings)
        verb = "Created" if created else "Updated"
        self.report({'INFO'}, f"{verb} '{cam.name}' - {fr.lens:.0f} mm at {fr.distance:.3g} m")
        return {'FINISHED'}


class CCA_OT_reframe(bpy.types.Operator):
    """Re-analyse the subject and re-solve the active Cinematic camera with its own shot settings"""
    bl_idname = "cca.reframe"
    bl_label = "Reframe Active Camera"
    bl_options = {'REGISTER', 'UNDO'}

    apply_panel_settings: bpy.props.BoolProperty(
        name="Use Panel Settings", default=False,
        description="Use the shot and adjustments currently set in the panel instead of the camera's own")

    @classmethod
    def poll(cls, context):
        return rigmod.is_cca_camera(context.scene.camera)

    def execute(self, context):
        st = settings(context)
        cam = context.scene.camera
        meta = rigmod.read_meta(cam)
        try:
            # refresh the subject analysis if the camera's subject is the current target
            info = analysis.analyze_or_cached(context, st, force=True)
            if rigmod.subject_key(info) == meta.get("subject_key"):
                rigmod.ensure_subject_target(context, info, st.follow_subject)
        except analysis.AnalysisError:
            pass
        try:
            fr = reframe_from_settings(context, cam, st, use_current_shot=not self.apply_panel_settings)
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if rigmod.rig_is_animated(rigmod.parts_for_camera(cam)):
            self.report({'WARNING'}, "Rig is animated: keyed channels override the new rest pose. "
                                     "Re-apply the movement to update it.")
        _report_warnings(self, fr.warnings)
        self.report({'INFO'}, f"Reframed '{cam.name}' ({fr.lens:.0f} mm, {fr.distance:.3g} m)")
        return {'FINISHED'}


class CCA_OT_multi_camera(bpy.types.Operator):
    """Generate a full multi-camera coverage set around the subject"""
    bl_idname = "cca.multi_camera"
    bl_label = "Generate Camera Coverage"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        try:
            analysis.analyze(context, st)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if st.coverage == 'CUSTOM':
            plan = []
            n = st.custom_count
            closed = st.custom_arc >= 359.9
            for i in range(n):
                t = i / n if closed else (i / (n - 1) if n > 1 else 0.0)
                az = st.custom_start_az + st.custom_arc * t
                plan.append({"preset": st.custom_ring_shot, "azimuth": az,
                             "elevation": st.custom_elevation, "label": f"Ring {i + 1:02d}"})
        else:
            plan = COVERAGE[st.coverage]

        cams = []
        warnings = set()
        for entry in plan:
            label = entry.get("label") or (f"Az{entry['azimuth']:+.0f}" if entry.get("azimuth") is not None else None)
            cam, fr, _created = generate_shot(context, st, entry["preset"], coverage=entry, label=label,
                                              activate=False, reanalyze=False)
            warnings.update(fr.warnings)
            cams.append((cam, entry))

        if st.multi_animate:
            from .core import animation
            keep = st.movement
            for cam, entry in cams:
                st.movement = SHOTS[entry["preset"]]["move"]
                try:
                    animation.apply_movement(context, cam, st)
                except animation.MoveError as exc:
                    self.report({'WARNING'}, str(exc))
            st.movement = keep

        if st.multi_add_shots:
            from . import operators_shots
            start = scene.frame_start
            for cam, entry in cams:
                operators_shots.add_or_update_shot(scene, cam, start, start + st.multi_shot_length - 1)
                start += st.multi_shot_length
        if cams:
            scene.camera = cams[0][0]
        for w in sorted(warnings):
            self.report({'WARNING'}, w)
        self.report({'INFO'}, f"Coverage ready: {len(cams)} camera(s) in 'CINEMATIC_PRODUCTION'.")
        return {'FINISHED'}


class CCA_OT_one_click(bpy.types.Operator):
    """Analyse, frame a hero camera, add DoF, guides and matching studio lighting"""
    bl_idname = "cca.one_click"
    bl_label = "One-Click Cinematic Setup"
    bl_options = {'REGISTER', 'UNDO'}

    with_lighting: bpy.props.BoolProperty(name="Add Lighting", default=True)

    def execute(self, context):
        st = settings(context)
        steps = []
        try:
            info = analysis.analyze(context, st)
            steps.append("analysed")
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, f"Analysis failed: {exc}")
            return {'CANCELLED'}
        key = rigmod.active_shot_key(st)
        cam, fr, _c = generate_shot(context, st, key)
        steps.append(f"camera '{cam.name}'")
        if self.with_lighting:
            from .core import lighting
            try:
                lighting.build(context, info, SHOTS[key]["light"], st, cam)
                steps.append(f"lighting '{SHOTS[key]['light']}'")
            except Exception as exc:
                self.report({'WARNING'}, f"Lighting skipped: {exc}")
        _report_warnings(self, fr.warnings)
        self.report({'INFO'}, "Done: " + ", ".join(steps))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Rig management
# ---------------------------------------------------------------------------

class CCA_OT_convert_camera(bpy.types.Operator):
    """Wrap the active scene camera in a Cinematic rig so movements and shake can drive it.
The camera's existing action is kept (fake user), never deleted"""
    bl_idname = "cca.convert_camera"
    bl_label = "Convert to Cinematic Rig"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and cam.type == 'CAMERA' and not rigmod.is_cca_camera(cam)

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        st = settings(context)
        cam = context.scene.camera
        context.scene.frame_set(context.scene.frame_current)  # evaluate animation first
        if cam.constraints:
            self.report({'WARNING'}, "The camera has constraints; they stay on the camera and may override the rig.")
        try:
            info = analysis.analyze(context, st)
            aim = info.center
        except analysis.AnalysisError:
            info = None
            dist = cam.data.dof.focus_distance or 5.0
            aim = cam.matrix_world @ Vector((0.0, 0.0, -dist))
        kept = rigmod.convert_camera(context, cam, aim)
        if info is not None:
            dist = (cam.matrix_world.translation - aim).length
            meta = {"version": 1, "shot": "CUSTOM", "label": None, "subject_key": rigmod.subject_key(info),
                    "subject": analysis.subject_info_to_dict(info), "params": {}, "region": None,
                    "distance": dist, "subject_depth": info.depth, "warnings": []}
            rigmod.write_meta(cam, meta)
        msg = f"'{cam.name}' is now driven by a Cinematic rig."
        if kept is not None:
            msg += f" Its previous action '{kept.name}' was kept with a fake user."
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class CCA_OT_delete_rig(bpy.types.Operator):
    """Delete the active Cinematic camera and its rig controls (only add-on objects)"""
    bl_idname = "cca.delete_rig"
    bl_label = "Delete Cinematic Camera"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return rigmod.is_cca_camera(context.scene.camera)

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        scene = context.scene
        cam = scene.camera
        name = cam.name
        for i in reversed(range(len(scene.cca_shots))):
            if scene.cca_shots[i].camera == cam:
                scene.cca_shots.remove(i)
        n = rigmod.delete_rig(cam)
        others = [o for o in scene.objects if o.type == 'CAMERA']
        scene.camera = others[0] if others else None
        self.report({'INFO'}, f"Deleted '{name}' ({n} rig objects).")
        return {'FINISHED'}


class CCA_OT_select_rig_control(bpy.types.Operator):
    """Select a control of the active camera rig for manual adjustment"""
    bl_idname = "cca.select_rig_control"
    bl_label = "Select Rig Control"
    bl_options = {'REGISTER', 'UNDO'}

    role: bpy.props.EnumProperty(items=[
        ('PIVOT', "Pivot", "Orbit / truck / pedestal control"),
        ('BASE', "Base", "Camera position (dolly / crane)"),
        ('AIM', "Aim", "Look-at point"),
        ('CAMERA', "Camera", "Camera object (roll, lens)"),
        ('TARGET', "Subject Target", "Shared subject target")])

    @classmethod
    def poll(cls, context):
        return rigmod.is_cca_camera(context.scene.camera)

    def execute(self, context):
        cam = context.scene.camera
        parts = rigmod.parts_for_camera(cam)
        if parts is None:
            return {'CANCELLED'}
        obj = parts.get(self.role)
        if self.role == 'TARGET':
            con = parts['PIVOT'].constraints.get("CCA Follow Target")
            obj = con.target if con else None
        if obj is None:
            self.report({'WARNING'}, "Control not found.")
            return {'CANCELLED'}
        vl = context.view_layer
        if obj.name not in vl.objects or not obj.visible_get():
            self.report({'WARNING'}, f"'{obj.name}' is hidden or excluded from the view layer.")
            return {'CANCELLED'}
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        vl.objects.active = obj
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Preview & comparison
# ---------------------------------------------------------------------------

def look_through(context, cam):
    context.scene.camera = cam
    win, area, region, space = compat.find_view3d(context)
    if space is not None:
        if space.use_local_camera:
            space.camera = cam
        space.region_3d.view_perspective = 'CAMERA'
        area.tag_redraw()
        return True
    return False


class CCA_OT_set_active_camera(bpy.types.Operator):
    """Make this camera the scene camera and look through it"""
    bl_idname = "cca.set_active_camera"
    bl_label = "View Camera"
    bl_options = {'REGISTER', 'UNDO'}

    camera_name: bpy.props.StringProperty()

    def execute(self, context):
        cam = bpy.data.objects.get(self.camera_name)
        if cam is None or cam.type != 'CAMERA':
            self.report({'ERROR'}, "Camera not found.")
            return {'CANCELLED'}
        look_through(context, cam)
        return {'FINISHED'}


class CCA_OT_cycle_camera(bpy.types.Operator):
    """Switch to the next / previous camera in the scene"""
    bl_idname = "cca.cycle_camera"
    bl_label = "Cycle Cameras"
    bl_options = {'REGISTER', 'UNDO'}

    step: bpy.props.IntProperty(default=1)

    def execute(self, context):
        cams = sorted([o for o in context.scene.objects if o.type == 'CAMERA'], key=lambda o: o.name)
        if not cams:
            self.report({'WARNING'}, "No cameras in the scene.")
            return {'CANCELLED'}
        cur = context.scene.camera
        i = cams.index(cur) if cur in cams else -1
        look_through(context, cams[(i + self.step) % len(cams)])
        return {'FINISHED'}


class CCA_OT_compare_toggle(bpy.types.Operator):
    """Toggle the view between comparison cameras A and B"""
    bl_idname = "cca.compare_toggle"
    bl_label = "A/B Toggle"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        st = context.scene.cca
        return st.compare_a is not None and st.compare_b is not None

    def execute(self, context):
        st = settings(context)
        nxt = st.compare_b if context.scene.camera == st.compare_a else st.compare_a
        look_through(context, nxt)
        self.report({'INFO'}, f"Viewing {nxt.name} ({nxt.data.lens:.0f} mm)")
        return {'FINISHED'}


class CCA_OT_compare_split(bpy.types.Operator):
    """Split the 3D view and show camera A and camera B side by side (local cameras, no render needed)"""
    bl_idname = "cca.compare_split"
    bl_label = "Side-by-Side Compare"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        st = context.scene.cca
        return (not bpy.app.background and st.compare_a is not None and st.compare_b is not None)

    def execute(self, context):
        st = settings(context)
        win, area, region, space = compat.find_view3d(context)
        if area is None:
            self.report({'ERROR'}, "No 3D Viewport found.")
            return {'CANCELLED'}
        before = set(win.screen.areas[:])
        with context.temp_override(window=win, area=area, region=region):
            bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
        new_areas = [a for a in win.screen.areas if a not in before]
        if not new_areas:
            self.report({'ERROR'}, "Could not split the viewport.")
            return {'CANCELLED'}
        for a, cam in ((area, st.compare_a), (new_areas[0], st.compare_b)):
            sp = a.spaces.active
            sp.use_local_camera = True
            sp.camera = cam
            sp.region_3d.view_perspective = 'CAMERA'
            a.tag_redraw()
        self.report({'INFO'}, "Left: camera A, right: camera B. Join the areas to finish.")
        return {'FINISHED'}


class CCA_OT_preview_path(bpy.types.Operator):
    """Draw the active camera's animated path as an editable-reference curve (CP Camera Paths)"""
    bl_idname = "cca.preview_path"
    bl_label = "Preview Camera Path"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None

    def execute(self, context):
        from .core import animation
        scene = context.scene
        cam = scene.camera
        pts = animation.rig_motion_path_points(context, cam, scene.frame_start, scene.frame_end, 2)
        coll = scene_org.production_collection(scene, 'CAMERA_PATHS')
        name = f"PATH_{cam.name}"
        for obj in list(coll.objects):
            if scene_org.role_of(obj) == 'PATH' and obj.get("cca_camera") == cam.name:
                scene_org.remove_object_safely(obj)
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '3D'
        spline = curve.splines.new('POLY')
        spline.points.add(len(pts) - 1)
        for p, v in zip(spline.points, pts):
            p.co = (v.x, v.y, v.z, 1.0)
        obj = bpy.data.objects.new(scene_org.unique_name(name), curve)
        scene_org.tag(obj, 'PATH')
        obj["cca_camera"] = cam.name
        obj.hide_render = True
        coll.objects.link(obj)
        self.report({'INFO'}, f"Path preview with {len(pts)} samples (frames {scene.frame_start}-{scene.frame_end}).")
        return {'FINISHED'}


class CCA_OT_quick_menu(bpy.types.Operator):
    """Floating Cinematic Camera quick menu"""
    bl_idname = "cca.quick_menu"
    bl_label = "Cinematic Camera Assistant Pro"
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=360)

    def draw(self, context):
        from . import ui
        ui.draw_quick(self.layout, context)

    def execute(self, context):
        return {'FINISHED'}


classes = (
    CCA_OT_analyze, CCA_OT_generate_camera, CCA_OT_reframe, CCA_OT_multi_camera, CCA_OT_one_click,
    CCA_OT_convert_camera, CCA_OT_delete_rig, CCA_OT_select_rig_control, CCA_OT_set_active_camera,
    CCA_OT_cycle_camera, CCA_OT_compare_toggle, CCA_OT_compare_split, CCA_OT_preview_path,
    CCA_OT_quick_menu,
)
