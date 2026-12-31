"""Make the Bambu Studio project for a P1S from the print meshes.

    python make_plates.py <.3mf files from the 3D Builds export, one per material> <work folder> <output.3mf>

Each part keeps the walls and infill set in the design. The front is cut into a
blue piece and a beige piece, kept together as one object. Bambu Studio's command
line writes the project from its own presets, then slices every plate as a check.

Needs manifold3d for the cut: .venv\\Scripts\\python -m pip install manifold3d"""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

import manifold3d
import numpy as np

*SRCS, WORK, FINAL = (os.path.abspath(p) for p in sys.argv[1:])
STUDIO = r"C:\Program Files\Bambu Studio"
BBL = os.path.join(STUDIO, "resources", "profiles", "BBL")
MACHINE = "Bambu Lab P1S 0.4 nozzle"
PROCESS = "0.20mm Standard @BBL X1C"  # Studio's own default for the P1S
PLA, PETG = "Bambu PLA Basic @BBL P1S 0.4 nozzle", "Bambu PETG Basic @BBL X1C"  # the PETG one covers the P1S too
MATERIALS = [PLA, PLA, PETG, PLA]
COLOURS = ["#1479FF", "#D6C7A6", "#FFFFFF", "#24452F"]
BLUE, BEIGE, WHITE, GREEN = 1, 2, 3, 4
BAND, LAYER = 2.4, 0.2  # the front is blue up to here, see `band` in front.part

# name, filament, [(part, centre on the bed)]
PLATES = [
    ("1 Front - blue then beige", BLUE, [("Front", (128, 128))]),
    ("2 Back cover - beige", BEIGE, [("Back cover", (128, 128))]),
    ("3 Screen frame - dark green", GREEN, [("Screen frame", (128, 128))]),
    ("4 Clips and pads - white", WHITE,
     [("Clip", (128, 80)), ("Clip", (128, 160)), ("Pad", (100, 215)), ("Pad", (156, 215))]),
    ("5 Thumbscrews and button clamp - blue", BLUE,
     [("Thumbscrew", (100, 100)), ("Thumbscrew", (156, 100)), ("Button clamp", (128, 150))]),
    ("6 Button block - blue", BLUE, [("Button block", (128, 128))]),
    ("7 Panel - beige", BEIGE, [("Panel", (128, 128))]),
]


def read_parts():
    """Each part's mesh, centred on the bed origin, and its own print settings."""
    parts = {}
    for src in SRCS:
        with zipfile.ZipFile(src) as z:
            root = ET.fromstring(z.read("3D/3dmodel.model"))
            cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
        q = "{" + root.tag.split("}")[0][1:] + "}"
        sets = {o.get("id"): {m.get("key"): m.get("value") for m in o.findall("metadata")} for o in cfg.iter("object")}
        for o in root.iter(q + "object"):
            v = [[float(a.get(k)) for k in "xyz"] for a in o.iter(q + "vertex")]
            t = [[int(a.get(k)) for k in ("v1", "v2", "v3")] for a in o.iter(q + "triangle")]
            mid = [(min(c) + max(c)) / 2 for c in list(zip(*v))[:2]]
            v = [(p[0] - mid[0], p[1] - mid[1], p[2]) for p in v]
            extra = dict(sets[o.get("id")])
            extra.pop("name", None)
            parts.setdefault(o.get("name"), (v, t, extra))
    return parts


def cut_front(v, t):
    """The front below and above the end of the band."""
    mesh = manifold3d.Mesh(np.array(v, np.float32), np.array(t, np.uint32))
    mesh.merge()
    solid = manifold3d.Manifold(mesh)
    assert solid.status() == manifold3d.Error.NoError, solid.status()
    above, below = solid.split_by_plane((0, 0, 1), BAND)
    assert abs(above.volume() + below.volume() - solid.volume()) < 0.1
    out = []
    for m in (below, above):
        m = m.to_mesh()
        out.append((m.vert_properties[:, :3].tolist(), m.tri_verts.tolist()))
    return out


def write_stl(path, v, t):
    with open(path, "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(t)))
        for tri in t:
            f.write(struct.pack("<12fH", 0, 0, 0, *(c for i in tri for c in v[i]), 0))


def preset(kind, name):
    """A preset with everything it inherits and includes written out."""
    with open(os.path.join(BBL, kind, name + ".json"), encoding="utf-8") as f:
        own = json.load(f)
    full = preset(kind, own["inherits"]) if own.get("inherits") else {}
    for inc in own.get("include", []):
        full.update({k: v for k, v in preset(kind, inc).items() if k not in ("name", "type", "instantiation")})
    full.update(own)
    full.pop("inherits", None)
    full.pop("include", None)
    return full


def studio(*args):
    """Run Studio away from the user's own settings and return its result file."""
    res = os.path.join(WORK, "result.json")
    if os.path.exists(res):
        os.remove(res)
    r = subprocess.run([os.path.join(STUDIO, "bambu-studio.exe"), "--datadir", os.path.join(WORK, "data"),
                        "--debug", "2", "--outputdir", WORK, *args], capture_output=True, text=True,
                       errors="replace", timeout=1500)
    out = json.load(open(res, encoding="utf-8")) if os.path.exists(res) else {}
    print("studio exit", r.returncode, out.get("error_string"))
    if r.returncode:
        print((r.stdout + r.stderr)[-3000:])
        raise SystemExit(1)
    return out


def save(name, data):
    path = os.path.join(WORK, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    return path


def finish(src, dst, names, front):
    """Give the parts plain names and the front's two pieces their filaments."""
    with zipfile.ZipFile(src) as z:
        # Without the pictures, which Studio drew before the front had its two colours. It draws new ones
        files = {n: z.read(n) for n in z.namelist() if not n.endswith(".png")}
    cfg = files["Metadata/model_settings.config"].decode("utf-8")
    for n, nice in names.items():
        cfg = re.sub(r'value="%s(_\d+)?"' % n, 'value="%s"' % nice, cfg)
    root = ET.fromstring(cfg)

    def put(node, key, value):
        m = next((m for m in node.findall("metadata") if m.get("key") == key), None)
        if m is None:
            m = ET.Element("metadata", key=key)
            node.insert(0, m)
        m.set("value", str(value))

    two = [o for o in root.findall("object") if len(o.findall("part")) == 2]
    assert len(two) == 1, "the front's two pieces aren't one object"
    for key, value in {"name": "Front", "extruder": BEIGE, **front}.items():
        put(two[0], key, value)
    for part in two[0].findall("part"):
        name = next(m.get("value") for m in part.findall("metadata") if m.get("key") == "name")
        put(part, "extruder", {"Front, blue": BLUE, "Front, beige": BEIGE}[name])
    files["Metadata/model_settings.config"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)


def check(res):
    """Stop unless every plate uses the filaments it should and the front changes at the right height."""
    want = [[BLUE, BEIGE]] + [[fil] for _, fil, _ in PLATES[1:]]
    for i, p in enumerate(res["sliced_plates"]):
        g = open(os.path.join(WORK, "plate_%d.gcode" % (i + 1)), encoding="utf-8", errors="replace").read()
        used = [int(n) for n in re.search(r"^; filament: (.*)$", g, re.M).group(1).split(",")]
        print(PLATES[i][0], "| filament", used, "| %d min" % (p["total_predication"] / 60),
              "| %.0f g" % sum(f["total_used_g"] for f in p["filaments"]), "|", p["warning_message"] or "no warnings")
        assert used == want[i], "wrong filament on plate %d" % (i + 1)
        if i == 0:
            z = re.findall(r"^; Z_HEIGHT: ([\d.]+)", g[:re.search(r"^T1\s*$", g, re.M).start()], re.M)[-1]
            print("  colour change at the layer ending", z, "mm")
            assert abs(float(z) - BAND - LAYER) < 0.01


def main():
    os.makedirs(os.path.join(WORK, "data"), exist_ok=True)
    machine, process = save("machine.json", preset("machine", MACHINE)), preset("process", PROCESS)
    process["curr_bed_type"] = "Textured PEI Plate"
    process = save("process.json", process)
    fils = []
    for i, (colour, material) in enumerate(zip(COLOURS, MATERIALS)):
        f = preset("filament", material)
        f["filament_colour"] = [colour]
        fils.append(save("filament%d.json" % i, f))
    parts, plates, names = read_parts(), [], {}
    front = parts["Front"][2]
    for (v, t), name in zip(cut_front(*parts["Front"][:2]), ("Front, blue", "Front, beige")):
        parts[name] = (v, t, front)
    for title, fil, objects in PLATES:
        objs = []
        if objects[0][0] == "Front":
            objects = [("Front, blue", objects[0][1]), ("Front, beige", objects[0][1])]
        for name, (x, y) in objects:
            v, t, extra = parts[name]
            both = name.startswith("Front")
            key = "part%d" % len(names)
            names[key] = name
            path = os.path.join(WORK, key + ".stl")
            write_stl(path, v, t)
            objs.append({"path": path, "count": 1, "filaments": [fil], "assemble_index": [1 if both else 0],
                         "pos_x": [x], "pos_y": [y], "pos_z": [0], "print_params": extra})
        plates.append({"plate_name": title, "need_arrange": False, "objects": objs})
    lst = save("assemble.json", {"plates": plates})
    studio("--load-settings", machine + ";" + process, "--load-filaments", ";".join(fils),
           "--load-assemble-list", lst, "--export-3mf", "step1.3mf")
    finish(os.path.join(WORK, "step1.3mf"), os.path.join(WORK, "step2.3mf"), names, front)
    studio("--export-3mf", "plates.3mf", os.path.join(WORK, "step2.3mf"))  # Studio reads it and writes its own
    res = studio("--slice", "0", "--export-3mf", "sliced.3mf", os.path.join(WORK, "plates.3mf"))
    check(res)
    shutil.copy(os.path.join(WORK, "plates.3mf"), FINAL)


if __name__ == "__main__":
    main()
