import pytest
from app.engine import SourceSyntaxError, tokenize


def values(language, source):
    return [t.value for t in tokenize(language, source)]


@pytest.mark.parametrize(
    "language, original, changed",
    [
        ("PYTHON", "msg='hello'; x=0x42", 'text = "world" ; amount = 2.5 # tail'),
        (
            "JAVA",
            'class A { String x="a"; double n=2.0; }',
            'class B { /* comment */ String msg="bb"; double val=0xff; }',
        ),
        (
            "CPP",
            "auto f(){ char c='x'; return 42U; }",
            "auto g() { char ch='y'; /* note */ return 0b10; }",
        ),
    ],
)
def test_normalizes_names_and_literals(language, original, changed):
    first = values(language, original)
    assert first == values(language, changed)
    assert {"IDENTIFIER", "STRING_LITERAL", "NUMBER_LITERAL"} <= set(first)


def test_utf8_byte_columns_and_original_lines():
    tokens = tokenize("PYTHON", '# komentar\r\nπ = """A\r\nB"""\r\n')
    name, operator, string = tokens
    assert (name.start_line, name.start_column, name.end_line, name.end_column) == (
        2,
        0,
        2,
        2,
    )
    assert (operator.start_line, operator.start_column) == (2, 3)
    assert (
        string.start_line,
        string.start_column,
        string.end_line,
        string.end_column,
    ) == (2, 5, 3, 4)


def test_indentation_preserves_control_flow():
    nested = "while ready:\n    if ok:\n        work()\n        stop()\n"
    flat = "while ready:\n    if ok:\n        work()\n    stop()\n"
    assert values("PYTHON", flat) != values("PYTHON", nested)
    assert {"WHILE", "IF", "END_BLOCK"} <= set(values("PYTHON", nested))
    assert values("PYTHON", flat.replace("    ", "  ")) == values("PYTHON", flat)


def test_python_interpolation_and_continuation():
    original = 'message = f"size {n + 1}"'
    assert values("PYTHON", original) == values("PYTHON", 'x = f"length {size + 3}"')
    assert "+" in values("PYTHON", original)
    assert values("PYTHON", "total = 1 + " + chr(92) + "\n 2") == values(
        "PYTHON", "n=3+4"
    )


def test_macro_body_retains_operators_and_offsets():
    tokens = tokenize("CPP", "#define INC(foo) ((foo)+2)\n")
    assert tokens[-5].value == "IDENTIFIER"
    assert (tokens[-3].value, tokens[-3].start_column) == ("+", 23)
    assert [t.value for t in tokens] == values(
        "CPP", "#  define ADD(n) (( n ) + 123)\n"
    )


def test_structured_type_names_keep_scope_operators():
    assert "::" in values("CPP", "namespace demo { struct Box {}; } demo::Box b;")
    assert values("CPP", 'auto t=R"(abc)";') == values("CPP", 'auto name="short";')
    assert (
        values("JAVA", "class X { boolean on=true; Object p=null; }").count(
            "BOOL_LITERAL"
        )
        == 1
    )
    assert "NULL_LITERAL" in values("PYTHON", "x=None")


@pytest.mark.parametrize(
    "language,source",
    [
        ("PYTHON", "def broken(:\n"),
        ("JAVA", "class X { int ; ! }"),
        ("CPP", "int f( {"),
    ],
)
def test_invalid_input_reports_path(language, source):
    with pytest.raises(SourceSyntaxError, match="student-05.*baris"):
        tokenize(language, source, filename="student-05")


def test_parser_only_reads_source():
    assert values("PYTHON", 'raise RuntimeError("kode mahasiswa")')[0] == "RAISE"
    with pytest.raises(ValueError, match="Bahasa"):
        tokenize("RUST", "fn main() {}")
