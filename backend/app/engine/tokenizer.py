"""Tokenisasi statis. Baris berbasis satu, kolom offset byte UTF-8 berbasis nol."""

from dataclasses import dataclass
from pathlib import PurePosixPath

import tree_sitter_cpp
import tree_sitter_java
import tree_sitter_python
from tree_sitter import Language, Node, Parser

GRAMMARS = {
    "PYTHON": Language(tree_sitter_python.language()),
    "JAVA": Language(tree_sitter_java.language()),
    "CPP": Language(tree_sitter_cpp.language()),
}
EXTENSIONS = {"PYTHON": {".py"}, "JAVA": {".java"}, "CPP": {".cpp", ".cc", ".h"}}
COMMENTS = {"comment", "line_comment", "block_comment", "line_continuation"}
IDENTIFIERS = {
    "identifier",
    "type_identifier",
    "field_identifier",
    "namespace_identifier",
    "statement_identifier",
    "literal_suffix",
}
STRINGS = {
    "string",
    "string_literal",
    "raw_string_literal",
    "character_literal",
    "char_literal",
    "system_lib_string",
}
NUMBERS = {
    "integer",
    "float",
    "number_literal",
    "decimal_integer_literal",
    "hex_integer_literal",
    "octal_integer_literal",
    "binary_integer_literal",
    "decimal_floating_point_literal",
    "hex_floating_point_literal",
}


@dataclass(frozen=True, slots=True)
class Token:
    value: str
    start_line: int
    start_column: int
    end_line: int
    end_column: int


class SourceSyntaxError(ValueError):
    """Input yang ditolak grammar, beserta lokasi untuk pengunggah."""


def check_extension(language: str, path: str) -> None:
    if PurePosixPath(path).suffix not in EXTENSIONS[language]:
        raise ValueError(f"Ekstensi tidak sesuai dengan {language}: {path}")


def _value(node: Node) -> str | None:
    kind = node.type
    if kind in IDENTIFIERS:
        return "IDENTIFIER"
    if kind in NUMBERS:
        return "NUMBER_LITERAL"
    if kind in STRINGS:
        if kind == "string" and any(c.type == "interpolation" for c in node.children):
            return None
        return "STRING_LITERAL"
    if kind in {"string_start", "string_content", "string_end"}:
        return kind.upper()
    if kind in {"true", "false"}:
        return "BOOL_LITERAL"
    if kind in {"null_literal", "null", "none", "nullptr"}:
        return "NULL_LITERAL"
    if node.child_count:
        return None
    if kind.startswith("#"):
        return kind.upper()
    return node.text.decode("utf-8").strip().upper()


def tokenize(language: str, source: str, *, filename: str = "<source>") -> list[Token]:
    if language not in GRAMMARS:
        raise ValueError(f"Bahasa tidak didukung: {language}")
    parser = Parser(GRAMMARS[language])
    root = parser.parse(source.encode("utf-8")).root_node
    if root.has_error:
        problem = root
        while child := next((n for n in problem.children if n.has_error), None):
            problem = child
        row, col = problem.start_point
        raise SourceSyntaxError(
            f"{filename}: kesalahan sintaks pada baris {row + 1}, kolom byte {col}"
        )

    tokens: list[Token] = []

    def collect(
        subtree: Node, row_offset: int = 0, col_offset: int = 0, macro: bool = False
    ):
        stack: list[Node | None] = [subtree]
        while stack:
            node = stack.pop()
            if node is None:
                last = tokens[-1]
                tokens.append(
                    Token(
                        "END_BLOCK",
                        last.end_line,
                        last.end_column,
                        last.end_line,
                        last.end_column,
                    )
                )
                continue
            if node.type in COMMENTS or node.start_byte == node.end_byte:
                continue
            row, col = node.start_point
            end_row, end_col = node.end_point
            if node.type == "preproc_arg" and not macro:
                # The C++ grammar exposes a macro replacement as one opaque node.
                # Parse the fragment separately without expanding the macro.
                fragment = parser.parse(node.text).root_node
                collect(fragment, row, col, macro=True)
                continue
            value = _value(node)
            if value is None:
                if language == "PYTHON" and node.type == "block":
                    stack.append(None)
                stack.extend(reversed(node.children))
            elif value:
                tokens.append(
                    Token(
                        value,
                        row_offset + row + 1,
                        col + (col_offset if row == 0 else 0),
                        row_offset + end_row + 1,
                        end_col + (col_offset if end_row == 0 else 0),
                    )
                )

    collect(root)
    return tokens
