import csv
from io import BytesIO, StringIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)


def line_count(intervals, side):
    by_file = {}
    for match in intervals:
        loc = match[side]
        by_file.setdefault(loc["file"], []).append((loc["start_line"], loc["end_line"]))
    count = 0
    for ranges in by_file.values():
        previous = 0
        for start, end in sorted(ranges):
            count += max(0, end - max(previous, start - 1))
            previous = max(end, previous)
    return count


def csv_report(rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(
        ["Mahasiswa A", "Mahasiswa B", "Skor (%)", "Baris cocok A", "Baris cocok B"]
    )

    def cell(value):
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value

    for row in rows:
        writer.writerow(
            [
                cell(row["student_a"]),
                cell(row["student_b"]),
                row["score"],
                row["lines_a"],
                row["lines_b"],
            ]
        )
    return stream.getvalue().encode("utf-8-sig")


def pdf_report(rows, course, title, run, threshold, students, total, average, maximum):
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        title="Laporan kemiripan kode",
        author="CodeGuardMu",
        leftMargin=42,
        rightMargin=42,
        topMargin=54,
        bottomMargin=48,
    )
    styles = getSampleStyleSheet()
    small = ParagraphStyle(
        "cell", fontName="Helvetica", fontSize=9, leading=12, wordWrap="CJK"
    )

    def paragraph(value, style):
        return Paragraph(escape(str(value)), style)

    contents = [
        Paragraph("Laporan kemiripan kode", styles["Title"]),
        Spacer(1, 12),
        paragraph(course, styles["Heading2"]),
        paragraph(title, styles["Heading3"]),
        paragraph(
            f"Analisis #{run.id} | {run.language.value} | {run.finished_at:%Y-%m-%d %H:%M UTC}",
            styles["Normal"],
        ),
        Spacer(1, 10),
        paragraph(
            f"{students} mahasiswa | {total} pasangan | Rata-rata {average:.2f}% | Tertinggi {maximum:.2f}%",
            styles["Normal"],
        ),
        Spacer(1, 5),
        paragraph(
            f"{len(rows)} pasangan dengan skor minimal {threshold:.2f}%",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]
    data = [["Mahasiswa A", "Mahasiswa B", "Skor", "Baris A", "Baris B"]]
    for row in rows:
        data.append(
            [
                paragraph(row["student_a"], small),
                paragraph(row["student_b"], small),
                f"{row['score']:.2f}%",
                str(row["lines_a"]),
                str(row["lines_b"]),
            ]
        )
    table = LongTable(
        data, colWidths=[168, 168, 65, 48, 48], repeatRows=1, hAlign="LEFT"
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#154338")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#eef4f1")],
                ),
            ]
        )
    )
    contents.append(table)

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.drawString(42, 26, "CodeGuardMu")
        canvas.drawRightString(A4[0] - 42, 26, f"Halaman {doc.page}")

    doc.build(contents, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
