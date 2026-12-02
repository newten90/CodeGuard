from io import BytesIO
from zipfile import ZipFile

import pytest
from app import uploads
from app.reports import line_count


@pytest.mark.parametrize(
    "name",
    [
        "../folder",
        "/file.py",
        "C:/file.py",
        "a\\b.py",
        "a//b.py",
        "x./y.py",
        "a\x00.py",
    ],
)
def test_rejects_unsafe_path_components(name):
    with pytest.raises(ValueError):
        uploads.safe_parts(name)


def test_expanded_limit_with_small_archive(monkeypatch):
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr("A.py", "pass")
        z.writestr("B.py", "pass")
    monkeypatch.setattr(uploads, "MAX_EXPANDED", 7)
    with pytest.raises(ValueError, match="ekstrak"):
        uploads.read_zip(stream, "PYTHON")


def test_unique_line_count_per_file():
    ranges = [
        {"left": {"file": f, "start_line": a, "end_line": b}}
        for f, a, b in [("a", 2, 5), ("b", 2, 4), ("a", 1, 3), ("a", 2, 3), ("a", 8, 8)]
    ]
    assert line_count(ranges, "left") == 9
