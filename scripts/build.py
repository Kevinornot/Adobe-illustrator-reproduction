"""Validate a drawing plan and embed it in a standalone Illustrator script."""

import argparse
import json
import math
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys


TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "drawing.jsx"
MARKER = "__ILLUSTRATOR_PLAN__"
SHAPE = {"fill", "stroke", "width", "dash", "probe"}
FIELDS = {
    "rect": SHAPE | {"box"},
    "ellipse": SHAPE | {"box"},
    "path": SHAPE | {"points", "closed"},
    "arrow": {"start", "end", "head", "stroke", "width", "dash", "probe"},
    "group": {"items", "probe"},
    "text": {"at", "value", "font", "size", "align", "fill"},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def fields(obj, allowed, loc):
    require(isinstance(obj, dict), f"{loc} must be an object")
    unknown = obj.keys() - allowed
    require(not unknown, f"{loc} has unknown fields {sorted(unknown)}")


def string(value):
    return isinstance(value, str) and value.strip() and "\0" not in value


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def vector(value, *lengths):
    return isinstance(value, list) and len(value) in lengths and all(map(number, value))


def color(value):
    return isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)


def check_style(obj, loc):
    if "fill" in obj:
        fill = obj["fill"]
        if isinstance(fill, list) and obj["kind"] != "text":
            require(2 <= len(fill) <= 8 and all(map(color, fill)),
                    f"{loc}.fill needs 2 to 8 #RRGGBB colors")
        else:
            require(color(fill), f"{loc}.fill must be #RRGGBB")
    if "stroke" in obj:
        require(color(obj["stroke"]), f"{loc}.stroke must be #RRGGBB")
    else:
        require("dash" not in obj and "width" not in obj, f"{loc} needs a stroke")
    if "dash" in obj:
        dash = obj["dash"]
        require(isinstance(dash, list) and all(number(n) and n >= 0 for n in dash)
                and any(dash), f"{loc}.dash needs nonnegative lengths with a positive total")
    for key in ("width", "head", "size"):
        if key in obj:
            require(number(obj[key]) and obj[key] > 0, f"{loc}.{key} must be positive")
    opacity = obj.get("opacity", 100)
    require(number(opacity) and 0 <= opacity <= 100, f"{loc}.opacity must be 0 to 100")


def check_items(items, parent):
    require(isinstance(items, list) and items, f"{parent}.items must be a nonempty array")
    probes = 0
    for i, obj in enumerate(items):
        loc = f"{parent}.items[{i}]"
        kind = obj.get("kind") if isinstance(obj, dict) else None
        require(isinstance(kind, str) and kind in FIELDS, f"{loc}.kind is missing or invalid")
        fields(obj, FIELDS[kind] | {"kind", "name", "opacity"}, loc)
        if "name" in obj:
            require(string(obj["name"]), f"{loc}.name must be a nonempty string")
        probe = obj.get("probe", False)
        require(isinstance(probe, bool), f"{loc}.probe must be a boolean")
        probes += probe
        check_style(obj, loc)
        if kind in ("rect", "ellipse", "path"):
            require("fill" in obj or "stroke" in obj, f"{loc} needs fill or stroke")
        if kind in ("rect", "ellipse"):
            box = obj.get("box")
            require(vector(box, 4) and min(box[2:]) > 0,
                    f"{loc}.box needs [left, top, positive width, positive height]")
        elif kind == "path":
            points = obj.get("points")
            require(isinstance(points, list) and len(points) >= 2
                    and all(vector(p, 2, 6) for p in points),
                    f"{loc}.points needs at least two anchors of 2 or 6 numbers")
            closed = obj.get("closed", False)
            require(isinstance(closed, bool), f"{loc}.closed must be a boolean")
            require(not closed or points[0][:2] != points[-1][:2],
                    f"{loc} must omit the repeated final anchor on a closed path")
        elif kind == "arrow":
            start, end = obj.get("start"), obj.get("end")
            require(vector(start, 2) and vector(end, 2) and start != end,
                    f"{loc} needs distinct start and end points")
            require("stroke" in obj, f"{loc} needs a stroke")
            if "head" in obj:
                require(obj["head"] < math.dist(start, end), f"{loc}.head must be shorter than the arrow")
        elif kind == "text":
            require(vector(obj.get("at"), 2), f"{loc}.at needs [x, y]")
            require(string(obj.get("value")), f"{loc}.value must be a nonempty string")
            if "font" in obj:
                require(string(obj["font"]), f"{loc}.font must be a nonempty string")
            require(obj.get("align", "left") in ("left", "center", "right"),
                    f"{loc}.align must be left, center or right")
        elif kind == "group":
            probes += check_items(obj.get("items"), loc)
    return probes


def validate(plan):
    fields(plan, {"name", "width", "height", "layers"}, "plan")
    name = plan.get("name")
    require(string(name) and not re.search(r'[<>:"/\\|?*\x00-\x1f]|[. ]$', name)
            and not PureWindowsPath(name).suffix
            and not re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]",
                                 name, re.IGNORECASE),
            "plan.name must be a Windows filename without an extension")
    for key in ("width", "height"):
        require(number(plan.get(key)) and plan[key] > 0, f"plan.{key} must be positive")
    layers = plan.get("layers")
    require(isinstance(layers, list) and layers, "plan.layers must be a nonempty array")
    names, probes = set(), 0
    for i, layer in enumerate(layers):
        loc = f"layers[{i}]"
        fields(layer, {"name", "items"}, loc)
        name = layer.get("name")
        require(string(name) and name not in names, f"{loc}.name must be nonempty and unique")
        names.add(name)
        probes += check_items(layer.get("items"), loc)
    require(probes <= 1, "Only one graphic or group can have probe set to true")


def build(source, output):
    require(output.suffix.lower() == ".jsx", "Output must have a .jsx extension")
    plan = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    validate(plan)
    template = TEMPLATE.read_text(encoding="utf-8-sig")
    require(template.count(MARKER) == 1, f"Template needs exactly one {MARKER} marker")
    # ASCII escapes keep Unicode line separators inside ES3 string literals.
    literal = json.dumps(plan, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    script = template.replace(MARKER, literal)
    node = shutil.which("node")
    if node:
        # Node does not understand Illustrator's leading preprocessor directive.
        js = re.sub(r"^#target\b[^\n]*", "", script, count=1)
        result = subprocess.run([node, "--check", "-"], input=js.encode("utf-8"))
        require(result.returncode == 0, "Node syntax check failed")
    else:
        print("Node not found. Skipped JSX syntax check.", file=sys.stderr)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(script)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, metavar="plan.json")
    parser.add_argument("output", type=Path, metavar="Draw.jsx")
    args = parser.parse_args()
    try:
        build(args.plan, args.output)
    except (ValueError, OSError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    print(f"Created {args.output}. Illustrator has not been run.")


if __name__ == "__main__":
    main()
