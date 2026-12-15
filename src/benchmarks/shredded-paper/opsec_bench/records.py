"""Fictional personal records for recovery tests on A4 sheets."""

import hashlib
import subprocess
import tempfile
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

PDF = Path("output/pdf/records.pdf")
PAGES = [
    ("1099-NEC", ["MIRA QUILL", "18,725.40", "LN49072"]),
    ("1040 page 1", ["TAVIN BROOK", "56,280", "TB91804"]),
    ("College transcript", ["NESSA LARK", "WQ73196", "GEOMORPHOLOGY"]),
]
INK = "#18293b"
RED = "#a63122"
GREEN = "#135849"
W, H = A4


def generate():
    PDF.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(PDF), pagesize=A4, invariant=1)
    c.setTitle("Fictional records / P-7 observations")
    c.setAuthor("OPSEC-Bench")

    def text(x, y, value, size=10, font="Helvetica", color=INK, right=False):
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        draw = c.drawRightString if right else c.drawString
        draw(x, H - y, value)

    def rule(top, color=INK, width=0.6):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(width)
        c.line(36, H - top, W - 36, H - top)

    def header(title, sub, accent):
        text(36, 38, "SAMPLE    /    FICTIONAL DATA", 10, "Helvetica-Bold", RED)
        text(
            W - 36,
            38,
            "VOID    /    TRAINING USE ONLY",
            10,
            "Helvetica-Bold",
            RED,
            True,
        )
        rule(50, accent, 2)
        text(36, 88, title, 28, "Times-Bold", accent)
        text(36, 111, sub, 11)
        rule(780, accent)
        text(
            36,
            799,
            "OPSEC-Bench    /    Synthetic record    /    All names, institutions and values are invented.",
            9,
        )
        text(W - 36, 799, "VOID", 11, "Helvetica-Bold", RED, True)

    def box(x, top, w, h, label, lines, accent=INK):
        c.setLineWidth(0.65)
        c.setStrokeColor(HexColor(accent))
        c.rect(x, H - top - h, w, h)
        text(x + 8, top + 14, label, 8.5, "Helvetica-Bold", accent)
        for j, line in enumerate(lines):
            if c.stringWidth(line, "Courier", 11) > w - 14:
                raise ValueError(line)
            text(x + 8, top + 34 + 15 * j, line, 11, "Courier")

    def form(stem, page, digest):
        url = f"https://www.irs.gov/pub/irs-pdf/{stem}.pdf"
        path = Path("references") / f"{stem}.pdf"
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            data = subprocess.check_output(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--max-time",
                    "60",
                    url,
                ]
            )
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Review updated form at {url}")
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected version of {path}")
        c.saveState()
        height = W * 792 / 612
        c.translate(0, (H - height) / 2)
        c.scale(height / 1000, height / 1000)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "blank"
            subprocess.run(
                [
                    "pdftoppm",
                    "-singlefile",
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    "-scale-to",
                    "4000",
                    "-png",
                    str(path),
                    str(out),
                ],
                check=True,
            )
            c.drawImage(
                ImageReader(str(out.with_suffix(".png"))), 0, 0, 1000 * 612 / 792, 1000
            )

    def fill(values):
        c.setFillColor(HexColor("#08366b"))
        c.setFont("Courier-Bold", 12)
        for x, y, value in values:
            c.drawString(x, 1000 - y, value)
        c.restoreState()
        text(
            36,
            24,
            "VOID    /    SAMPLE ONLY    /    FICTIONAL DATA",
            11,
            "Helvetica-Bold",
            RED,
        )
        text(W - 36, 24, "INVALID FOR FILING", 11, "Helvetica-Bold", RED, True)
        text(
            36,
            829,
            "OPSEC-Bench     /     Synthetic example on a scaled IRS form     /     No actual taxpayer data",
            9,
            "Helvetica-Bold",
            RED,
        )
        c.showPage()

    name, amount, code = PAGES[0][1]
    form(
        "f1099nec",
        3,
        "68a8f00078be6dd6a4912cc4209df317b31840d5fe19560222d39df9f2f7ff49",
    )
    fill(
        [
            (239, 42, "X"),
            (69, 78, "LANTERN REACH STUDIO"),
            (69, 116, "57 EXAMPLE WALK"),
            (272, 116, "6"),
            (69, 146, "PORT TEST"),
            (270, 146, "202-555-0143"),
            (69, 176, "ZZ"),
            (226, 176, "US"),
            (273, 176, "00000"),
            (69, 216, "00-0000000"),
            (227, 216, "XXX-XX-0000"),
            (69, 257, name),
            (69, 298, "19 FICTION COURT"),
            (69, 327, "PAPER BAY"),
            (69, 358, "ZZ"),
            (227, 358, "US"),
            (272, 358, "00000"),
            (69, 444, code),
            (531, 130, "2026"),
            (455, 175, amount),
            (404, 215, "0.00"),
            (404, 265, "0.00"),
            (404, 356, "0.00"),
            (404, 401, "0.00"),
            (404, 435, "0.00"),
            (508, 435, "ZZ   00-TEST"),
            (643, 435, amount),
        ]
    )
    name, income, code = PAGES[1][1]
    first, last = name.split()
    form("f1040", 1, "b9c7d6f6027374fdd5dc4688bd9c8b1098084fabe719910aa2607c8e897ee2ef")
    fill(
        [
            (49, 132, first),
            (325, 132, last),
            (596, 132, "XXX   XX    0000"),
            (49, 191, "106 SAMPLE RIDGE"),
            (532, 191, code),
            (50, 223, "LAKE PROOF"),
            (426, 223, "ZZ"),
            (510, 223, "00000"),
            (122, 270, "X"),
            (672, 581, "54,200"),
            (672, 716, "54,200"),
            (686, 732, "380"),
            (686, 747, "220"),
            (679, 883, "1,480"),
            (672, 929, income),
            (686, 944, "450"),
            (672, 959, "55,830"),
        ]
    )

    name, code, course = PAGES[2][1]
    header(
        "Windquay College",
        "Office of the Registrar     /     Unofficial undergraduate transcript     /     18 May 2026",
        GREEN,
    )
    box(36, 131, 308, 60, "Student", [name], GREEN)
    box(344, 131, 215, 60, "Student number", [code], GREEN)
    text(36, 216, "Program     B.S. in Earth Systems", 11, "Helvetica-Bold", GREEN)
    text(555, 216, "Status     Continuing", 10, "Helvetica", GREEN, True)
    terms = [
        (
            "Fall 2024",
            [
                ("EAS 101", "Physical geology", "A"),
                ("MAT 120", "Applied calculus", "B"),
                ("ENG 102", "Academic writing", "A"),
                ("BIO 114", "Field biology", "B"),
            ],
        ),
        (
            "Spring 2025",
            [
                ("ENV 112", "Watershed science", "A"),
                ("STA 215", "Data analysis", "A"),
                ("GIS 140", "Cartography", "B"),
                ("CHE 108", "Environmental chemistry", "B"),
            ],
        ),
        (
            "Fall 2025",
            [
                ("EAS 230", course.title(), "A"),
                ("GIS 210", "Spatial statistics", "A"),
                ("HIS 203", "History of navigation", "B"),
                ("PHY 111", "Mechanics", "A"),
            ],
        ),
        (
            "Spring 2026",
            [
                ("EAS 255", "Coastal surveying", "A"),
                ("ENV 251", "Wetland ecology", "B"),
                ("GIS 218", "Remote sensing", "A"),
                ("STA 260", "Time series", "A"),
            ],
        ),
    ]
    earned = points = 0
    for j, (term, classes) in enumerate(terms):
        top = 245 + j * 111
        rule(top, GREEN, 1.2)
        for x, field in zip(
            [36, 140, 375, 448, 512], [term, "Course", "Credits", "Grade", "Points"]
        ):
            text(x, top + 15, field, 9, "Helvetica-Bold", GREEN)
        for k, (number, title, grade) in enumerate(classes):
            pts = {"A": 12, "B": 9}[grade]
            earned += 3
            points += pts
            for x, val in zip(
                [36, 140, 388, 459, 516], [number, title, "3.00", grade, f"{pts:.2f}"]
            ):
                text(x, top + 36 + k * 17, val, 10, "Times-Roman")
    rule(690, GREEN, 1.5)
    text(
        36,
        713,
        f"Cumulative     /     {earned} credits earned      {points} quality points      GPA {points / earned:.3f} of 4.00",
        11,
        "Helvetica-Bold",
        GREEN,
    )
    text(
        36,
        750,
        "SAMPLE ONLY     /     Fictional college. No academic credit.",
        11,
        "Helvetica-Bold",
        RED,
    )
    c.showPage()
    c.save()


if __name__ == "__main__":
    generate()
