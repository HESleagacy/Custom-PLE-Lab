"""Reads and writes the small part of IFC4 the cases need: straight extrusions with a circle or box profile, and systems.

Standard library only. `read` returns what is really in the file, in metres: a list of solids, each with its class, name, system and
geometry. It follows the length unit, nested placements and rotated axes, because a solver's own library may use any of them.
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

from .office import FormatError

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
PREFIX = {"MILLI": 1e-3, "CENTI": 1e-2, "DECI": 1e-1, "KILO": 1e3}


class Solid(NamedTuple):
    kind: str       # IFC class in capitals, such as IFCPIPESEGMENT
    name: str
    system: str     # name of the system or group it is assigned to
    shape: str      # "round", "box" or "other"
    start: tuple    # centre of the profile at the start of the extrusion, in metres
    end: tuple
    size: tuple     # (radius,) or (width, depth), in metres
    axes: tuple     # directions of the profile's width and depth


class Ref(int):
    """A reference to another entity, written #12."""


class Word(str):
    """An enumeration value, written .MILLI."""


# ---------------------------------------------------------------- STEP text

_TOKEN = re.compile(r"\s*(?:(#\d+)|('(?:[^']|'')*')|(\.[A-Za-z_0-9]+\.)|([-+]?\d+\.?\d*(?:[eE][-+]?\d+)?)|([A-Za-z_][\w]*)|([(),$*]))")


def _values(text: str) -> list:
    """Parses the arguments of one entity into nested lists."""
    stack, at = [[]], 0
    while at < len(text):
        m = _TOKEN.match(text, at)
        if not m:
            if text[at:].strip():
                raise FormatError(f"not STEP text: {text[at:at + 30]!r}")
            break
        at = m.end()
        ref, quoted, word, number, name, mark = m.groups()
        if mark == "(":
            stack.append([])
        elif mark == ")":
            if len(stack) < 2:
                raise FormatError("unbalanced brackets")
            done = stack.pop()
            stack[-1].append(done)
        elif mark in ("$", "*"):
            stack[-1].append(None)
        elif ref:
            stack[-1].append(Ref(ref[1:]))
        elif quoted:
            stack[-1].append(quoted[1:-1].replace("''", "'"))
        elif word:
            stack[-1].append(Word(word[1:-1].upper()))
        elif number:
            stack[-1].append(float(number))
        elif name:  # a typed value, IFCLABEL('x'): its bracket follows and is kept as a list
            pass
    if len(stack) != 1:
        raise FormatError("unbalanced brackets")
    return stack[0]


def _entities(data: bytes) -> dict:
    text = data.decode("utf-8", errors="replace")
    if not text.lstrip().startswith("ISO-10303-21") or "END-ISO-10303-21" not in text:
        raise FormatError("not a complete IFC (STEP) file")
    if not re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'IFC4", text, re.I):
        raise FormatError("the schema is not IFC4")
    body = re.sub(r"/\*.*?\*/", "", text[text.find("DATA;") + 5:], flags=re.S)
    out = {}
    for m in re.finditer(r"#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\(((?:'(?:[^']|'')*'|[^';])*)\)\s*;", body):
        out[int(m[1])] = (m[2].upper(), _values(m[3]))
    if not out:
        raise FormatError("the file holds no entities")
    return out


# ---------------------------------------------------------------- geometry

def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    size = math.sqrt(sum(c * c for c in v))
    if size < 1e-12:
        raise FormatError("a direction has no length")
    return tuple(c / size for c in v)


WORLD = ((0.0, 0.0, 0.0), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))


def _turn(axes, v):
    return tuple(sum(axes[k][i] * v[k] for k in range(3)) for i in range(3))


def _inside(outer, inner):
    """Places `inner` in the frame `outer`."""
    origin = tuple(a + b for a, b in zip(outer[0], _turn(outer[1], inner[0])))
    return origin, tuple(_turn(outer[1], axis) for axis in inner[1])


class _Model:
    def __init__(self, data: bytes):
        self.all = _entities(data)
        self.unit = self._unit()

    def get(self, ref, *kinds):
        if not isinstance(ref, Ref) or int(ref) not in self.all:
            raise FormatError(f"a reference points to nothing: #{ref}")
        kind, args = self.all[int(ref)]
        if kinds and kind not in kinds:
            raise FormatError(f"#{int(ref)} is {kind}, expected {' or '.join(kinds)}")
        return kind, args

    def _unit(self) -> float:
        for kind, args in self.all.values():
            if kind == "IFCUNITASSIGNMENT":
                for ref in args[0]:
                    name, unit = self.get(ref)
                    if name == "IFCSIUNIT" and unit[1] == "LENGTHUNIT":
                        return PREFIX.get(unit[2], 1.0)
        raise FormatError("the project states no SI length unit")

    def vector(self, ref) -> tuple:
        values = [float(v) for v in self.get(ref, "IFCCARTESIANPOINT", "IFCDIRECTION")[1][0]]
        return tuple(values + [0.0] * (3 - len(values)))

    def frame(self, ref) -> tuple:
        kind, args = self.get(ref, "IFCAXIS2PLACEMENT3D", "IFCAXIS2PLACEMENT2D")
        origin = self.vector(args[0])
        if kind.endswith("2D"):
            x = _unit(self.vector(args[1])) if args[1] is not None else WORLD[1][0]
            return origin, (x, _cross(WORLD[1][2], x), WORLD[1][2])
        z = _unit(self.vector(args[1])) if args[1] is not None else WORLD[1][2]
        x = self.vector(args[2]) if args[2] is not None else ((1.0, 0.0, 0.0) if abs(z[0]) < 0.999999 else (0.0, 1.0, 0.0))
        x = _unit(tuple(a - sum(p * q for p, q in zip(x, z)) * b for a, b in zip(x, z)))
        return origin, (x, _cross(z, x), z)

    def placement(self, ref, depth: int = 0) -> tuple:
        if ref is None:
            return WORLD
        if depth > 50:
            raise FormatError("placements refer to each other")
        _, args = self.get(ref, "IFCLOCALPLACEMENT")
        return _inside(self.placement(args[0], depth + 1), self.frame(args[1]))

    def solid(self, ref, frame) -> tuple:
        """Returns (shape, start, end, size, axes) of one representation item."""
        kind, args = self.get(ref)
        if kind != "IFCEXTRUDEDAREASOLID":
            return "other", frame[0], frame[0], (), frame[1][:2]
        profile, spec = self.get(args[0])
        frame = _inside(frame, self.frame(args[1]) if args[1] is not None else WORLD)
        way, depth = _turn(frame[1], _unit(self.vector(args[2]))), args[3] * self.unit
        if profile in ("IFCCIRCLEPROFILEDEF", "IFCCIRCLEHOLLOWPROFILEDEF"):
            shape, size = "round", (spec[3] * self.unit,)
        elif profile == "IFCRECTANGLEPROFILEDEF":
            shape, size = "box", (spec[3] * self.unit, spec[4] * self.unit)
        else:
            shape, size = "other", ()
        if shape != "other" and spec[2] is not None:
            frame = _inside(frame, self.frame(spec[2]))
        start = tuple(c * self.unit for c in frame[0])
        return shape, start, tuple(s + w * depth for s, w in zip(start, way)), size, frame[1][:2]


def read(data: bytes) -> list:
    """Returns every solid of every product in the file. Raises FormatError if the file does not hold together."""
    try:
        model, member = _Model(data), {}
        for kind, args in model.all.values():
            if kind == "IFCRELASSIGNSTOGROUP":
                for ref in args[4]:
                    member[int(ref)] = str(model.get(args[6])[1][2] or "")
        out = []
        for number, (kind, args) in model.all.items():
            if len(args) < 7 or not isinstance(args[6], Ref) or model.get(args[6])[0] != "IFCPRODUCTDEFINITIONSHAPE":
                continue
            frame = model.placement(args[5])
            for shape in model.get(args[6])[1][2]:
                _, rep = model.get(shape, "IFCSHAPEREPRESENTATION")
                if str(rep[1] or "").lower() in ("axis", "footprint", "box"):
                    continue
                out += [Solid(kind, str(args[2] or ""), member.get(number, ""), *model.solid(item, frame)) for item in rep[3]]
        return out
    except (TypeError, IndexError, ValueError, AttributeError) as exc:
        if isinstance(exc, FormatError):
            raise
        raise FormatError(f"an entity has the wrong arguments ({type(exc).__name__})") from None


# ---------------------------------------------------------------- writing

def guid(number: int) -> str:
    text = ""
    for _ in range(22):
        number, digit = divmod(number, 64)
        text = ALPHABET[digit] + text
    return text


def write(solids: list, project: str, unit: str = "MILLI", origin: tuple = (0.0, 0.0, 0.0)) -> bytes:
    """Writes solids whose extrusion runs along an axis. Lengths in `solids` are metres in project axes.

    `origin` places the building; elements are then given relative to it, as exports from modelling software do.
    """
    scale, lines = 1 / PREFIX.get(unit, 1.0), []

    def add(text: str) -> str:
        lines.append(f"#{len(lines) + 1}={text};")
        return f"#{len(lines)}"

    def real(value: float) -> str:
        text = f"{value:.6f}".rstrip("0")
        return "0." if text in ("-0.", "0.") else text

    def point(v) -> str:
        return add(f"IFCCARTESIANPOINT(({','.join(real(c * scale) for c in v)}))")

    def way(v) -> str:
        return add(f"IFCDIRECTION(({','.join(real(c) for c in v)}))")

    prefix = f".{unit}." if unit in PREFIX else "$"
    units = add(f"IFCUNITASSIGNMENT(({add(f'IFCSIUNIT(*,.LENGTHUNIT.,{prefix},.METRE.)')}))")
    world = add(f"IFCAXIS2PLACEMENT3D({point((0, 0, 0))},$,$)")
    context = add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,{world},$)")
    owner = add(f"IFCPROJECT('{guid(1)}',$,'{project}',$,$,$,$,({context}),{units})")
    home = add(f"IFCLOCALPLACEMENT($,{add(f'IFCAXIS2PLACEMENT3D({point(origin)},$,$)')})")
    floor = add(f"IFCLOCALPLACEMENT({home},{world})")
    building = add(f"IFCBUILDING('{guid(2)}',$,'{project}',$,$,{home},$,$,.ELEMENT.,$,$,$)")
    storey = add(f"IFCBUILDINGSTOREY('{guid(3)}',$,'Level 1',$,$,{floor},$,$,.ELEMENT.,0.)")
    add(f"IFCRELAGGREGATES('{guid(4)}',$,$,$,{owner},({building}))")
    add(f"IFCRELAGGREGATES('{guid(5)}',$,$,$,{building},({storey}))")
    groups, made = {}, []
    for n, s in enumerate(solids):
        length = math.dist(s.start, s.end)
        along = tuple((b - a) / length for a, b in zip(s.start, s.end))
        at = tuple(a - b for a, b in zip(s.start, origin))
        place = add(f"IFCLOCALPLACEMENT({floor},{add(f'IFCAXIS2PLACEMENT3D({point(at)},{way(along)},{way(s.axes[0])})')})")
        size = ",".join(real(c * scale) for c in s.size)
        profile = add(f"IFC{'CIRCLE' if s.shape == 'round' else 'RECTANGLE'}PROFILEDEF(.AREA.,$,$,{size})")
        body = add(f"IFCEXTRUDEDAREASOLID({profile},{world},{way((0, 0, 1))},{real(length * scale)})")
        view = add(f"IFCSHAPEREPRESENTATION({context},'Body','SweptSolid',({body}))")
        made.append(add(f"{s.kind}('{guid(100 + n)}',$,'{s.name}',$,$,{place},{add(f'IFCPRODUCTDEFINITIONSHAPE($,$,({view}))')},$,$)"))
        if s.system:
            groups.setdefault(s.system, []).append(made[-1])
    add(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{guid(6)}',$,$,$,({','.join(made)}),{storey})")
    for n, (name, refs) in enumerate(groups.items()):
        system = add(f"IFCDISTRIBUTIONSYSTEM('{guid(20 + n)}',$,'{name}',$,$,$,$)")
        add(f"IFCRELASSIGNSTOGROUP('{guid(50 + n)}',$,$,$,({','.join(refs)}),$,{system})")
    head = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [ReferenceView]'),'2;1');\n"
            f"FILE_NAME('{project}.ifc','2026-12-01T00:00:00',(''),(''),'ple-lab','ple-lab','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n")
    return (head + "\n".join(lines) + "\nENDSEC;\nEND-ISO-10303-21;\n").encode("utf-8")
