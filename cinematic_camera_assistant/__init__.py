bl_info = {
    "name": "Cinematic Camera Assistant Pro - Ultimate Edition",
    "author": "180LVL",
    "version": (1, 0, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Cinematic Cam  |  F7 quick menu",
    "description": "Subject-aware camera framing, camera rigs, cinematic movement, lens & focus, "
                   "lighting, composition, compositor looks, shot management and production export.",
    "doc_url": "https://github.com/180LVL/Cinematic-Camera-Assistant-Blender-Extension",
    "category": "Camera",
}

import bpy

from . import props, operators_camera, operators_production, operators_shots, operators_io, operators_studio, \
    operators_extras, operators_commercial, ui, translations
from .core import composition, analysis, render_jobs, history

_MODULE_CLASSES = (
    operators_camera.classes,
    operators_production.classes,
    operators_shots.classes,
    operators_io.classes,
    operators_studio.classes,
    operators_extras.classes,
    operators_commercial.classes,
    ui.classes,
)

addon_keymaps = []

# operators that change nothing in the scene, or manage the journal themselves
_NOT_JOURNALED = {"quick_menu", "undo", "redo", "reset_all", "reset_settings", "open_export_folder",
                  "noop", "tour_step", "spin_loop", "export_ae", "export_unreal",
                  "quality_estimate", "template_save", "template_delete"}


def _register_keymaps():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm is not None else None
    if kc is None:
        return
    km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
    kmi = km.keymap_items.new("cca.quick_menu", 'F7', 'PRESS')
    addon_keymaps.append((km, kmi))


def _unregister_keymaps():
    for km, kmi in addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    addon_keymaps.clear()


@bpy.app.handlers.persistent
def _on_load(_dummy):
    analysis.clear_cache()


def register():
    translations.register()
    props.register()
    for group in _MODULE_CLASSES:
        for cls in group:
            if issubclass(cls, bpy.types.Operator):
                history.instrument(cls, skip=_NOT_JOURNALED)
            bpy.utils.register_class(cls)
    _register_keymaps()
    composition.register_overlay()
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    render_jobs.unregister()
    composition.unregister_overlay()
    _unregister_keymaps()
    for group in reversed(_MODULE_CLASSES):
        for cls in reversed(group):
            bpy.utils.unregister_class(cls)
    props.unregister()
    translations.unregister()
    analysis.clear_cache()
