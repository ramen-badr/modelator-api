import io
import sys
import types
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET

import pytest

from modelator_api.generation import MockGenerator, StubGenerator, create_generator

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def parse(data: bytes) -> tuple[ET.Element, list, list]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        names = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
        assert names <= set(archive.namelist())
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    mesh = model.find(f"{CORE}resources/{CORE}object/{CORE}mesh")
    vertices = [
        tuple(float(p.get(axis)) for axis in "xyz")
        for p in mesh.findall(f"{CORE}vertices/{CORE}vertex")
    ]
    triangles = [
        tuple(int(t.get(key)) for key in ("v1", "v2", "v3"))
        for t in mesh.findall(f"{CORE}triangles/{CORE}triangle")
    ]
    return model, vertices, triangles


def sub(a, b):
    return [x - y for x, y in zip(a, b, strict=True)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def test_mock_3mf_is_closed_oriented_mesh_in_millimeters():
    model, vertices, triangles = parse(MockGenerator().process("Маг <с> посохом").file)
    assert model.tag == CORE + "model"
    assert model.get("unit") == "millimeter"
    assert len(vertices) == 8 and len(triangles) == 12

    edges: Counter = Counter()
    center = [sum(axis) / len(vertices) for axis in zip(*vertices, strict=True)]
    for a, b, c in triangles:
        for edge in ((a, b), (b, c), (c, a)):
            edges[frozenset(edge)] += 1
        # форма выпуклая: нормаль каждой грани смотрит от центра наружу
        normal = cross(sub(vertices[b], vertices[a]), sub(vertices[c], vertices[a]))
        assert dot(normal, sub(vertices[a], center)) > 0, (a, b, c)
    assert set(edges.values()) == {2}, "поверхность должна быть замкнутой"


def test_mock_depends_on_prompt_and_mode():
    generator = MockGenerator()
    first = generator.process("one")
    assert first.file == generator.process("one").file
    assert first.file != generator.process("two").file
    assert first.message != generator.process("one", b"source").message


def test_create_generator_variants(monkeypatch):
    assert isinstance(create_generator("stub"), StubGenerator)
    assert isinstance(create_generator("mock"), MockGenerator)
    assert isinstance(
        create_generator("modelator_api.generation.mock:MockGenerator"), MockGenerator
    )

    module = types.ModuleType("fake_generator_module")
    module.generator = MockGenerator()
    monkeypatch.setitem(sys.modules, "fake_generator_module", module)
    assert create_generator("fake_generator_module:generator") is module.generator


@pytest.mark.parametrize(
    "spec",
    [
        "no.such.module:Generator",
        "modelator_api.generation.mock:nothing",
        "modelator_api.config:Settings",
    ],
)
def test_create_generator_fails_fast_on_bad_spec(spec):
    with pytest.raises(RuntimeError):
        create_generator(spec)
