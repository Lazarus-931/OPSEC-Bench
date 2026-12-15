"""Five synthetic A4 specimens with increasing printed area."""

import math
import random
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

PDF = Path("output/pdf/table-series.pdf")
PAGES = [
    ("Notice", ["RETURN BOX", "CYPRESS", "840513"]),
    ("Invitation", ["SOUND WALK", "14 JUNE", "614092"]),
    ("Invoice", ["HERON SUPPLY", "891457", "RIVER QUAY"]),
    ("Bulletin", ["TIDELINE", "727093", "WINTER WATCH"]),
    ("Map", ["DELTA ATLAS", "310786", "SAND POINT"]),
]
INK = "#152d48"
BLUE = "#316692"
RED = "#da5528"
W, H = A4


def generate():
    rng = random.Random(8592)
    PDF.parent.mkdir(exist_ok=True, parents=True)
    c = Canvas(str(PDF), pagesize=A4, invariant=1)
    c.setTitle("Field papers / P-7 tabletop series")
    c.setAuthor("OPSEC-Bench")

    def label(x, y, s, size=10, color=INK, font="Helvetica-Bold"):
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, H - y, s)

    def rect(x, y, w, h, color):
        c.setFillColor(HexColor(color))
        c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def end():
        c.showPage()

    title, location, code = PAGES[0][1]
    label(62, 339, "Equipment notice", 13, BLUE)
    label(60, 402, title, 49)
    rect(62, 420, 463, 1.5, INK)
    label(
        62,
        456,
        "Leave borrowed instruments at the desk marked " + location + ".",
        14,
        INK,
        "Helvetica",
    )
    label(62, 507, "Reference  " + code, 12, BLUE, "Courier-Bold")
    end()

    title, day, code = PAGES[1][1]
    label(43, 60, "Listening club", 18)
    rect(44, 90, 508, 3, INK)
    label(38, 206, title, 68)
    for j in range(65):
        x = 47 + 7.76 * j
        h = 10 + 140 * (0.5 + 0.5 * math.sin(j * 0.32)) * abs(math.sin(j * 0.071))
        rect(x, 359 - h / 2, 3.5, h, RED if j < 31 else BLUE)
    label(44, 549, day, 35)
    label(314, 549, "5 PM", 35)
    label(
        44,
        612,
        "Meet at the south entrance to the public gardens.",
        16,
        INK,
        "Times-Roman",
    )
    label(
        44,
        636,
        "Bring headphones and a notebook. Admission is free.",
        16,
        INK,
        "Times-Roman",
    )
    rect(44, 716, 508, 1.5, INK)
    label(44, 753, "Reserved place   /   " + code, 16, BLUE, "Courier-Bold")
    end()

    title, code, client = PAGES[2][1]
    label(40, 69, title, 30)
    label(405, 64, "INVOICE", 18, BLUE)
    label(405, 92, code, 17, BLUE, "Courier-Bold")
    label(40, 134, "Bill to    " + client, 14)
    rect(40, 161, 515, 32, INK)
    anchors = (50, 135, 342, 391, 475)
    for x, value in zip(anchors, ("Item", "Description", "Qty", "Rate", "Amount")):
        label(x, 182, value, 11, "#ffffff")
    total = 0
    for j in range(23):
        qty, rate = rng.randrange(1, 13), rng.randrange(2, 56)
        total += qty * rate
        y = 216 + j * 23
        desc = rng.choice(
            [
                "Archive box",
                "Survey notebook",
                "Weather cover",
                "Canvas bag",
                "Storage rack",
                "Paper roll",
            ]
        )
        for x, v in zip(
            anchors,
            [
                str(rng.randrange(1000, 9999)),
                desc,
                str(qty),
                f"{rate:.2f}",
                f"{qty * rate:.2f}",
            ],
        ):
            label(x, y, v, 11, INK, "Helvetica")
        rect(40, y + 7, 515, 0.65, "#9badc1")
    label(40, 778, "Due in thirty days", 12)
    label(340, 778, f"Total     $ {total:,.2f}", 18, BLUE)
    end()

    title, code, feature = PAGES[3][1]
    label(34, 87, title, 63)
    label(396, 59, "COASTAL BULLETIN", 12, BLUE)
    label(396, 82, "Issue   " + code, 12, INK, "Courier-Bold")
    rect(35, 107, 525, 4, RED)
    label(34, 151, feature, 24)
    sentences = [
        "The first frost coated the reeds along the inlet. Volunteers counted birds at dawn and recorded each passing flock.",
        "Survey teams returned before high tide. The water had reached the second marker and covered the western trail.",
        "On the hill above the bay a new station measures wind speed and direction. The readings are available at the library.",
        "Dark clouds drifted east during the morning. Along the sandbar a small group of seals gathered near the channel.",
        "The harbor crew repaired the footbridge last week. A second route remains open to walkers approaching from the north.",
        "Students gathered samples at the edge of the salt marsh. They will compare salinity with readings from early spring.",
        "Our field notebooks document changes in the shoreline. A photo taken from the same spot each month helps trace erosion.",
        "When the tide retreats, fine ridges form in the sand. The team measured their length and spacing before dusk.",
    ]
    second_column = [
        "After high winds the crew checked the nesting platforms. Two need fresh supports before the spring migration.",
        "The school will open its new bird hide on Saturday. A volunteer will be there to lend binoculars and maps.",
        "Freshwater springs feed small pools near the beach. A blue flag now marks each inlet along the footpath.",
        "Local artists have donated sketches of the bay at night. Visit the gallery on a weekday to see the collection.",
        "The old tide gauge is back in service. Its painted scale is easy to read from the stone steps beside the pier.",
        "Morning walkers reported fox tracks near the dune. The ranger asks visitors to stay on the designated trails.",
        "At the next meeting we will review the year in photographs and select a cover for the spring issue.",
        "Our thanks go to the ferry staff who carried supplies to the island throughout the winter season.",
    ]
    for k in range(2):
        x = 35 + 270 * k
        y = 180
        lines = []
        for s in rng.sample(second_column if k else sentences, len(sentences)):
            current = ""
            for word in s.split():
                joined = (current + " " + word).strip()
                if c.stringWidth(joined, "Times-Roman", 11.5) > 247:
                    lines.append(current)
                    current = word
                else:
                    current = joined
            lines.extend([current, ""])
        for line in lines:
            if y > 787:
                break
            label(x, y, line, 11.5, INK, "Times-Roman")
            y += 14.3
    rect(35, 681, 525, 95, "#dce7f4")
    label(50, 709, "Field calendar", 14)
    label(
        50,
        734,
        "Tuesday   /   06:45     Meet the survey group at the east gate.",
        11,
        INK,
        "Helvetica",
    )
    label(
        50,
        752,
        "Friday       /   17:30     Bring field notes to the public archive.",
        11,
        INK,
        "Helvetica",
    )
    rect(35, 800, 525, 1, INK)
    end()

    title, code, point = PAGES[4][1]
    label(32, 68, title, 36)
    label(426, 62, "Sheet " + code, 14, BLUE, "Courier-Bold")
    c.saveState()
    frame = c.beginPath()
    frame.rect(35, H - 717, 525, 616)
    c.clipPath(frame, stroke=0)
    for j in range(36):
        t = j / 35
        rgb = bytes([int(151 - 129 * t), int(192 - 135 * t), int(213 - 120 * t)])
        p = c.beginPath()
        p.moveTo(30, 0)
        for x in range(30, 567, 2):
            y = (
                9
                + j * 24
                + 42 * math.sin(0.014 * x + j * 0.26)
                + 32 * math.sin(0.029 * x - 0.19 * j)
            )
            p.lineTo(x, H - y)
        p.lineTo(566, 0)
        p.close()
        c.setFillColor(HexColor("#" + rgb.hex()))
        c.setStrokeColor(HexColor("#ffffff"))
        c.setLineWidth(0.7)
        c.drawPath(p, stroke=1, fill=1)
    for i in range(45):
        x, y = rng.uniform(48, 534), rng.uniform(128, 698)
        label(x, y, str(rng.randrange(15, 330)), 8, "#ffffff", "Courier-Bold")
    rect(80, 382, 145, 34, "#ffffff")
    label(91, 405, point, 18)
    c.restoreState()
    label(35, 758, "Estimated basin depth in meters", 13)
    for j in range(8):
        rect(
            35 + j * 66,
            776,
            62,
            9,
            f"#{148 - 16 * j:02x}{191 - 17 * j:02x}{210 - 14 * j:02x}",
        )
        label(35 + j * 66, 802, str(j * 50), 9)
    end()
    c.save()


if __name__ == "__main__":
    generate()
