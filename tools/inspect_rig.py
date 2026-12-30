"""Count authoring data in the active Blender scene. Read-only, no export."""
import bpy
import json


def inventory(scene):
    armatures = []
    shapes = []
    seen = set()
    for ob in scene.objects:
        if ob.type == "ARMATURE":
            bones = ob.data.bones
            armatures.append({
                "object": ob.name,
                "bones": len(bones),
                "use_deform": sum(b.use_deform for b in bones),
            })
        if ob.type != "MESH":
            continue
        keys = ob.data.shape_keys
        if keys is None or keys.as_pointer() in seen:
            continue
        seen.add(keys.as_pointer())
        shapes.append({
            "object": ob.name,
            "entries_excluding_reference": sum(
                block != keys.reference_key for block in keys.key_blocks
            ),
        })
    shapes.sort(key=lambda x: -x["entries_excluding_reference"])
    return {
        "armatures": armatures,
        "mesh_shape_key_sets": len(shapes),
        "non_basis_entries": sum(s["entries_excluding_reference"] for s in shapes),
        "by_mesh": shapes,
    }


if __name__ == "__main__":
    print(json.dumps(inventory(bpy.context.scene), indent=2, ensure_ascii=False))

