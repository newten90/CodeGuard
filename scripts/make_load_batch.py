"""Buat ZIP uji deterministik di .local/load menggunakan pustaka standar."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = {"PYTHON": "py", "JAVA": "java", "CPP": "cpp"}
STUDENTS = 100
LINES = 500


def source(language: str, student: int) -> str:
    value, acc = f"value{student}", f"acc{student}"
    if language == "PYTHON":
        head = [f"def checksum{student}({value}):", f"    {acc} = {value}"]
        tail = [f"    return {acc}"]
        indent, suffix = "    ", ""
    elif language == "JAVA":
        head = [
            f"class Submission{student} {{",
            f"    static long checksum(long {value}) {{",
            f"        long {acc} = {value};",
        ]
        tail = [f"        return {acc};", "    }", "}"]
        indent, suffix = "        ", ";"
    else:
        head = [f"unsigned checksum{student}(unsigned {value}) {{", f"    unsigned {acc} = {value};"]
        tail = [f"    return {acc};", "}"]
        indent, suffix = "    ", ";"

    # Lima keluarga ekspresi. Nama dan literal berubah di tiap submission.
    statements = []
    for step in range(LINES - len(head) - len(tail)):
        salt = 1 + (student * 17 + step * 13) % 251
        expressions = (
            f"({acc} + {salt}) % 65521",
            f"({acc} ^ {value}) + {salt}",
            f"({acc} * {salt}) & 65535",
            f"({acc} >> 1) | {salt}",
            f"({value} - {acc}) ^ {salt}",
        )
        statements.append(f"{indent}{acc} = {expressions[(student-1) % len(expressions)]}{suffix}")
    return "\n".join([*head, *statements, *tail]) + "\n"


def generate(language: str) -> Path:
    directory = ROOT / ".local" / "load"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"batch-{language.lower()}.zip"
    with ZipFile(path, "w") as archive:
        for student in range(1, STUDENTS + 1):
            entry = ZipInfo(f"S{student:03}/main.{EXTENSIONS[language]}")
            archive.writestr(entry, source(language, student).encode("utf-8"), compress_type=ZIP_DEFLATED)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=EXTENSIONS, type=str.upper)
    print(generate(parser.parse_args().language))
