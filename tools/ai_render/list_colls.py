import bpy
def walk(c, d=0):
    n = len(c.objects); tot = len(c.all_objects)
    print("COLL", "  " * d + c.name, n, tot, "hr" if c.hide_render else "")
    for ch in c.children:
        walk(ch, d + 1)
walk(bpy.context.scene.collection)
for o in bpy.data.objects:
    if o.type == "MESH" and any(m.type in ("NODES", "PARTICLE_SYSTEM") for m in o.modifiers):
        print("MODOBJ", o.name, [m.type for m in o.modifiers], o.users_collection[0].name if o.users_collection else "")
