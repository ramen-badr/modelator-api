"""Тестовый генератор для разработки: собирает корректный 3MF с параллелепипедом."""

import io
import zipfile
from hashlib import sha256
from xml.sax.saxutils import escape

from modelator_api.generation.ports import GeneratedModel

_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

#: Вершины и грани параллелепипеда; обход треугольников против часовой стрелки снаружи.
_VERTICES = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
_TRIANGLES = (
    (0, 3, 2),
    (0, 2, 1),  # низ
    (4, 5, 6),
    (4, 6, 7),  # верх
    (0, 1, 5),
    (0, 5, 4),  # перед
    (3, 7, 6),
    (3, 6, 2),  # зад
    (0, 4, 7),
    (0, 7, 3),  # лево
    (1, 2, 6),
    (1, 6, 5),  # право
)


def _box_3mf(title: str, size: tuple[float, float, float]) -> bytes:
    half = [round(side / 2, 3) for side in size]
    vertices = "\n".join(
        f'          <vertex x="{round(x * size[0] - half[0], 3)}"'
        f' y="{round(y * size[1] - half[1], 3)}" z="{round(z * size[2] - half[2], 3)}"/>'
        for x, y, z in _VERTICES
    )
    triangles = "\n".join(
        f'          <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in _TRIANGLES
    )
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="ru-RU"'
        ' xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        '  <metadata name="Title">' + escape(title) + "</metadata>\n"
        "  <resources>\n"
        '    <object id="1" type="model">\n'
        "      <mesh>\n"
        "        <vertices>\n" + vertices + "\n"
        "        </vertices>\n"
        "        <triangles>\n" + triangles + "\n"
        "        </triangles>\n"
        "      </mesh>\n"
        "    </object>\n"
        "  </resources>\n"
        "  <build>\n"
        '    <item objectid="1"/>\n'
        "  </build>\n"
        "</model>\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _TYPES)
        archive.writestr("_rels/.rels", _RELS)
        archive.writestr("3D/3dmodel.model", model)
    return buffer.getvalue()


class MockGenerator:
    """Создаёт параллелепипед 20–80 мм по каждой оси; размеры берутся из хеша запроса."""

    def process(self, prompt: str, current_model: bytes | None = None) -> GeneratedModel:
        digest = sha256(prompt.encode("utf-8")).digest()
        a, b, c = (20 + value % 61 for value in digest[:3])
        return GeneratedModel(
            file=_box_3mf(prompt, (a, b, c)),
            message=(
                "Модель изменена (тестовый генератор)"
                if current_model is not None
                else "Модель сохранена (тестовый генератор)"
            ),
        )
