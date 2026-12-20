"""Furnishings rebuilt from the live plan instead of the clipped shell export."""


def connector(f):
    return (f["zone"] == "bridge" or
            (f["level"] == "F1" and f["zone"] in ("deck", "gallery", "lockers", "wash", "wc", "lobby")))


def shell_replacements(items):
    """Identify old glTF roots even when insertions have shifted their IDs."""
    # Installed clearances changed since the original export. Only
    # suppress an old root if its replacement is part of this build.
    previous = {
        "table_setting-595": ("table_setting", 1.32, 1.115, -10.75),
        "table_setting-597": ("table_setting", 3.02, 1.126, -10.75),
        "table_setting-599": ("table_setting", 4.72, 1.137, -10.75),
        "table_setting-609": ("table_setting", -4.12, 1.081, 11.95),
        "table_setting-611": ("table_setting", 1.88, 1.12, 11.95),
        "table_setting-613": ("table_setting", 3.58, 1.131, 11.95),
        "boot_bench-667": ("boot_bench", -14.15, 0.0, 1.6),
        "shoe_cubbies-668": ("shoe_cubbies", -13.38, 0.0, 0.625),
        "towel_shelf-669": ("towel_shelf", -12.67, 0.0, 1.45),
        "grooming_bar-670": ("grooming_bar", -27.0, 0.0, 0.45),
        "grooming_bar-686": ("grooming_bar", -27.0, 0.0, -3.45),
        "vaskebjorn-736": ("vaskebjorn", -24.6, 0.0, -9.2),
        "robot_dock-739": ("robot_dock", -18.0, 0.0, 4.275),
        "robot_dock-751": ("robot_dock", -13.088, 0.0, -7.725),
        "slipper_cabinet-754": ("slipper_cabinet", -14.7, 0.0, -7.725),
    }
    positions = set()
    for f in items:
        if connector(f):
            if f["id"] in previous:
                positions.add(previous[f["id"]])
            x, y = f["at"]
            positions.add((f["kind"],round(x,3),round(f["z"],3),round(-y,3)))
    # The gallery exit sign moved 350 mm with its door after the shell export.
    if ("exit_sign",-9.15,0.,-12.225) in positions:
        positions.add(("exit_sign",-9.5,0.,-12.225))
    return positions


# The frozen N34 landing is under today's Atlas stones. Replace the cut
# through all five floor layers together with the obsolete east stair.
DEN_SHELL = {
    "S-F3-west", "IN-F3-gym-impact", "IN-F3-gym-screed", "IN-F3-gym-pad",
    "IN-F3-gym-floor", "IN-F3-carry-lane", "IN-N34-spine", "IN-F4-ceiling",
    "IN-N34-landing-e", "IN-N34-landing-w", "ST3-landing-N34-F3-floor",
    "ST3-stair-N34-F4-1",
}


def replaced(node, positions):
    kind, _, index = node.get("name","").rpartition("-")
    xyz = tuple(round(x,3) for x in node.get("translation",(0,0,0)))
    if node.get("name") in DEN_SHELL:
        return True
    if kind == "glass_fence" and xyz[1] == -9.77 and -22 < xyz[0] < -15 and xyz[2] < -8:
        return True
    return index.isdigit() and (kind, *xyz) in positions


def room_item(f):
    stair = ((f["zone"] == "gym-f3" and f["kind"] in ("edge_guard", "floor_strip", "pictogram")
              and f["at"][0] < -21 and f["at"][1] > 6) or
             (f["zone"] == "stair" and f["level"] == "F4" and f["kind"] in ("stair_rail", "stair_finish")))
    return f["kind"] != "light_only" and (stair or connector(f) or f["zone"] in ("cafe", "reception", "daycare", "garden"))
