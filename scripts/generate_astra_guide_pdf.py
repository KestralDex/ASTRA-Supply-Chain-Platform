"""Generate comprehensive beginner-friendly PDF guide for ASTRA."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Color Palette - Professional Corporate Tech (Slate & Blue)
PRIMARY = colors.HexColor("#0f172a")  # Deep Slate 900
SECONDARY = colors.HexColor("#1e293b")  # Slate 800
ACCENT_BLUE = colors.HexColor("#2563eb")  # Royal Blue 600
ACCENT_CYAN = colors.HexColor("#0284c7")  # Cyan 600
ACCENT_GREEN = colors.HexColor("#059669")  # Emerald 600
ACCENT_AMBER = colors.HexColor("#d97706")  # Amber 600
ACCENT_ROSE = colors.HexColor("#e11d48")  # Rose 600
TEXT_DARK = colors.HexColor("#0f172a")  # Off-Black
TEXT_MUTED = colors.HexColor("#475569")  # Slate 600
BG_LIGHT = colors.HexColor("#f8fafc")  # Slate 50
BG_CALLOUT = colors.HexColor("#f1f5f9")  # Slate 100
BORDER_COLOR = colors.HexColor("#cbd5e1")  # Slate 300


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and print 'Page X of Y' on all pages."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        if self._pageNumber == 1:
            # Suppress header and footer on the cover page
            return

        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(TEXT_MUTED)

        # Running Header
        self.drawString(
            54,
            750,
            "ASTRA — Supply Chain Resilience OS: Beginner & Layman Architecture Guide",
        )
        self.setStrokeColor(BORDER_COLOR)
        self.setLineWidth(0.5)
        self.line(54, 742, 558, 742)

        # Running Footer
        self.line(54, 45, 558, 45)
        self.drawString(
            54,
            32,
            "ASTRA Supply Chain Resilience OS · Engineering & Architecture Manual",
        )
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 32, page_text)
        self.restoreState()


def make_callout(title: str, text: str, border_color: colors.Color, bg_color: colors.Color, styles: dict) -> Table:
    """Create a styled callout box with a colored left border for analogies or tips."""
    content = [
        Paragraph(f"<b>{title}</b>", styles["CalloutTitle"]),
        Spacer(1, 4),
        Paragraph(text, styles["CalloutText"]),
    ]
    box_table = Table([[content]], colWidths=[504])
    box_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                ("BOX", (0, 0), (-1, -1), 0.5, border_color),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, border_color),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return box_table


def make_code_block(code_text: str, styles: dict) -> Table:
    """Create a formatted code snippet box."""
    p = Paragraph(f"<font face='Courier' size=8>{code_text}</font>", styles["CodeText"])
    t = Table([[p]], colWidths=[504])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1e293b")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#0f172a")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return t


def generate_pdf(output_path: Path):
    """Build the complete comprehensive ASTRA PDF guide."""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )

    base_styles = getSampleStyleSheet()

    styles = {
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=28,
            leading=34,
            textColor=PRIMARY,
            spaceAfter=10,
        ),
        "CoverSubtitle": ParagraphStyle(
            "CoverSubtitle",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=14,
            leading=18,
            textColor=ACCENT_BLUE,
            spaceAfter=20,
        ),
        "CoverMeta": ParagraphStyle(
            "CoverMeta",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=TEXT_MUTED,
        ),
        "ChapterHeader": ParagraphStyle(
            "ChapterHeader",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=PRIMARY,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True,
        ),
        "SectionHeader": ParagraphStyle(
            "SectionHeader",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=SECONDARY,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "SubSectionHeader": ParagraphStyle(
            "SubSectionHeader",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=ACCENT_BLUE,
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=TEXT_DARK,
            spaceAfter=6,
        ),
        "Bullet": ParagraphStyle(
            "Bullet",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=TEXT_DARK,
            leftIndent=15,
            spaceAfter=3,
        ),
        "CalloutTitle": ParagraphStyle(
            "CalloutTitle",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=PRIMARY,
        ),
        "CalloutText": ParagraphStyle(
            "CalloutText",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=TEXT_DARK,
        ),
        "CodeText": ParagraphStyle(
            "CodeText",
            parent=base_styles["Normal"],
            fontName="Courier",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#f8fafc"),
        ),
        "TableHead": ParagraphStyle(
            "TableHead",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=TEXT_DARK,
        ),
        "TableCellBold": ParagraphStyle(
            "TableCellBold",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=TEXT_DARK,
        ),
    }

    story = []

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 40))
    # Badge
    badge_table = Table(
        [[Paragraph("<font color='#2563eb'><b>ENTERPRISE SYSTEM ARCHITECTURE MANUAL</b></font>", styles["CoverMeta"])]],
        colWidths=[280],
    )
    badge_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eff6ff")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#bfdbfe")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(badge_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("ASTRA: Supply Chain Resilience Operating System", styles["CoverTitle"]))
    story.append(
        Paragraph(
            "A Comprehensive Engineering & Layman's Guide for Beginner Coders and Decision Makers",
            styles["CoverSubtitle"],
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=ACCENT_BLUE, spaceBefore=5, spaceAfter=20)
    )

    overview_box = make_callout(
        "Executive Summary & Project Mission",
        "ASTRA is an enterprise-grade, intelligent supply chain platform that predicts delivery delays, "
        "simulates multi-tier disruption shock waves (from ports to retail stores), calculates exact days-of-inventory stockouts, "
        "recommends mathematical rerouting strategies using Mixed-Integer Linear Programming (MILP), "
        "and enforces strict human-in-the-loop review boundaries. This document breaks down every single module, algorithm, "
        "and design decision into simple, intuitive concepts with analogies and code walkthroughs.",
        ACCENT_BLUE,
        BG_LIGHT,
        styles,
    )
    story.append(overview_box)
    story.append(Spacer(1, 25))

    meta_content = [
        [
            Paragraph("<b>Author / System:</b> ASTRA Core Engineering", styles["CoverMeta"]),
            Paragraph("<b>Evaluation Test Suite:</b> 120/120 Tests Passed", styles["CoverMeta"]),
        ],
        [
            Paragraph("<b>Target Audience:</b> Beginner Coders & Engineers", styles["CoverMeta"]),
            Paragraph("<b>Backend API:</b> FastAPI 0.115 + Pydantic v2", styles["CoverMeta"]),
        ],
        [
            Paragraph("<b>Dataset:</b> DataCo Global Supply Chain (180,519 records)", styles["CoverMeta"]),
            Paragraph("<b>Optimization Engine:</b> HiGHS MILP Solver (4 Pareto Profiles)", styles["CoverMeta"]),
        ],
        [
            Paragraph("<b>Version:</b> 1.0 Milestone 1–5 Production Release", styles["CoverMeta"]),
            Paragraph("<b>UI Cockpits:</b> Streamlit BklitUI & Next.js 14 React", styles["CoverMeta"]),
        ],
    ]
    meta_table = Table(meta_content, colWidths=[250, 254])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(meta_table)

    story.append(Spacer(1, 30))
    toc_preview = make_callout(
        "Table of Contents At A Glance",
        "<b>Chapter 1:</b> The Big Picture & Layman Analogy &bull; "
        "<b>Chapter 2:</b> Milestone 1 — Data Ingestion & Hygiene &bull; "
        "<b>Chapter 3:</b> Milestone 2 — Digital Twin Network &bull; "
        "<b>Chapter 4:</b> Milestone 3 — Machine Learning & Zero-Leakage &bull; "
        "<b>Chapter 5:</b> Milestone 4 — Cascading Disruption Simulation &bull; "
        "<b>Chapter 6:</b> Milestone 5 — HiGHS MILP Recovery Optimizer &bull; "
        "<b>Chapter 7:</b> Human Governance & Audit Ledger &bull; "
        "<b>Chapter 8:</b> Dual Frontends (Streamlit & Next.js) &bull; "
        "<b>Chapter 9:</b> Backend FastAPI REST Architecture &bull; "
        "<b>Chapter 10:</b> Beginner Coder Hands-On Tutorial &bull; "
        "<b>Chapter 11:</b> Technical Glossary",
        ACCENT_CYAN,
        colors.HexColor("#f0fdf4"),
        styles,
    )
    story.append(toc_preview)

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 1: THE BIG PICTURE
    # =========================================================================
    story.append(Paragraph("Chapter 1: The Big Picture — What is ASTRA?", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "Modern global supply chains are delicate, intricate webs. When an unexpected crisis strikes—a typhoon closing a port in Shanghai, "
            "a labor strike at a rail hub in Chicago, or a canal blockage—companies usually react with frantic phone calls, outdated spreadsheets, "
            "and blind panic. ASTRA was engineered to replace that chaos with <b>predictive, automated intelligence</b>.",
            styles["Body"],
        )
    )

    analogy_ch1 = make_callout(
        " Layman Analogy: The Global GPS & Air-Traffic Control for Cargo",
        "Think of ASTRA as <b>Google Maps + Weather Radar + Emergency 911 Dispatch</b> combined for shipping. "
        "Normally, Google Maps looks at current road traffic and tells you if you will be late. But imagine if Google Maps could also: "
        "<br/>1. <i>Predict</i> that an accident will happen tomorrow based on shipment traits (Machine Learning). "
        "<br/>2. <i>Simulate</i> how a highway closure will back up local streets and empty nearby gas stations over the next 5 days (Cascade Simulation). "
        "<br/>3. <i>Calculate</i> the mathematical fastest and cheapest detour planes, trains, and trucks to take (Optimization). "
        "<br/>4. <i>Ask</i> a human traffic controller before buying expensive toll tickets (Human Governance). "
        "<br/>That complete cycle is exactly what ASTRA does for global freight.",
        ACCENT_AMBER,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch1)
    story.append(Spacer(1, 8))

    story.append(Paragraph("The End-to-End Decision Flow", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Every piece of data flows through a strict, disciplined 5-stage pipeline without shortcuts:",
            styles["Body"],
        )
    )

    flow_table_data = [
        [
            Paragraph("<b>Stage</b>", styles["TableHead"]),
            Paragraph("<b>Subsystem</b>", styles["TableHead"]),
            Paragraph("<b>What it Does in Plain English</b>", styles["TableHead"]),
            Paragraph("<b>Key Technology</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>1. Ingestion</b>", styles["TableCellBold"]),
            Paragraph("M1 Data Loader", styles["TableCell"]),
            Paragraph("Reads 180k real shipment rows safely; fixes encoding errors.", styles["TableCell"]),
            Paragraph("Pandas, Latin-1 Fallback", styles["TableCell"]),
        ],
        [
            Paragraph("<b>2. Modeling</b>", styles["TableCellBold"]),
            Paragraph("M2 Digital Twin", styles["TableCell"]),
            Paragraph("Builds a graph of 12-21 nodes (ports, warehouses) and connecting lanes.", styles["TableCell"]),
            Paragraph("Network Graph, Haversine", styles["TableCell"]),
        ],
        [
            Paragraph("<b>3. Risk Scoring</b>", styles["TableCellBold"]),
            Paragraph("M3 Risk Predictor", styles["TableCell"]),
            Paragraph("Predicts probability (0-100%) that an order will be delivered late.", styles["TableCell"]),
            Paragraph("Scikit-Learn Random Forest", styles["TableCell"]),
        ],
        [
            Paragraph("<b>4. Shockwave</b>", styles["TableCellBold"]),
            Paragraph("M4 Cascade Engine", styles["TableCell"]),
            Paragraph("Simulates stockout dates and calculates dollar value at risk.", styles["TableCell"]),
            Paragraph("Multi-Echelon Graph Traversal", styles["TableCell"]),
        ],
        [
            Paragraph("<b>5. Recovery</b>", styles["TableCellBold"]),
            Paragraph("M5 Prescriptive MILP", styles["TableCell"]),
            Paragraph("Solves rerouting trade-offs (Cost vs. Speed vs. Carbon footprint).", styles["TableCell"]),
            Paragraph("HiGHS Solver (SciPy MILP)", styles["TableCell"]),
        ],
        [
            Paragraph("<b>6. Control</b>", styles["TableCellBold"]),
            Paragraph("Governance Gate", styles["TableCell"]),
            Paragraph("Logs plans to an immutable ledger; blocks autonomous spending.", styles["TableCell"]),
            Paragraph("JSONL Ledger, Pydantic v2", styles["TableCell"]),
        ],
    ]
    flow_table = Table(flow_table_data, colWidths=[65, 85, 234, 120])
    flow_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(flow_table)
    story.append(Spacer(1, 12))
    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 2: DATA INGESTION & HYGIENE (M1)
    # =========================================================================
    story.append(Paragraph("Chapter 2: Milestone 1 — Data Ingestion & Defensive Hygiene", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "In professional software engineering, real-world data is almost never clean. It arrives in weird character encodings, "
            "missing values, corrupt rows, and unexpected formats. Milestone 1 is the <b>defensive foundation</b> of the entire platform.",
            styles["Body"],
        )
    )

    analogy_ch2 = make_callout(
        " Layman Analogy: The Airport Security Scanner",
        "If you run an international airport, you do not let passengers walk straight onto the airplanes without screening luggage. "
        "Milestone 1 is our security scanner: it verifies that files exist, makes sure they are true CSVs (not executable viruses), "
        "repairs broken foreign language characters, and logs statistics without ever leaking sensitive passenger information.",
        ACCENT_BLUE,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch2)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. The DataCo Global Supply Chain Dataset", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "ASTRA uses the prominent <b>DataCo Global Supply Chain Dataset</b>, containing <b>180,519 order-item records</b> and 53 columns. "
            "It records real order transactions from 2015 to 2018 across global retail corridors.",
            styles["Body"],
        )
    )

    story.append(Paragraph("2. Defensive Encoding Fallbacks (UTF-8 & Latin-1)", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Most Python programs crash when reading files with Spanish accents or special characters if they assume UTF-8. "
            "In ASTRA's <code>src/data/loaders.py</code>, we implement a defensive try-fallback mechanism:",
            styles["Body"],
        )
    )

    code_loader = """# Safe CSV Loader with Automatic Encoding Fallback
def load_csv(file_path: Path, encoding: str = "utf-8", fallback_encodings=("latin-1",)):
    _validate_file_before_reading(file_path)  # Checks path is regular .csv file
    encodings_to_try = (encoding,) + tuple(e for e in fallback_encodings if e != encoding)
    
    for attempt in encodings_to_try:
        try:
            df = pd.read_csv(file_path, encoding=attempt)
            logger.info("Successfully loaded %s: %d rows x %d cols (encoding=%s)",
                        file_path.name, df.shape[0], df.shape[1], attempt)
            return df
        except UnicodeDecodeError:
            logger.warning("Failed UTF-8 decode for %s; trying fallback latin-1...", file_path.name)
            continue
    raise DataValidationError(f"Could not decode {file_path.name} with any encoding.")"""
    story.append(make_code_block(code_loader, styles))
    story.append(Spacer(1, 10))

    story.append(Paragraph("3. Summary of Data Hygiene Rules", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "&bull; <b>No Arbitrary Execution:</b> We never run <code>eval()</code>, <code>exec()</code>, or unpickling on dataset contents.<br/>"
            "&bull; <b>Defensive Validation:</b> If a CSV has missing columns or zero rows, custom <code>DataValidationError</code> exceptions are raised.<br/>"
            "&bull; <b>Zero Sensitive Leakage in Logs:</b> We log file shapes and byte sizes, but never dump customer names or credit card types into log files.",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 3: SUPPLY CHAIN DIGITAL TWIN (M2)
    # =========================================================================
    story.append(Paragraph("Chapter 3: Milestone 2 — Supply Chain Digital Twin & Graph Topology", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=6)
    )

    story.append(
        Paragraph(
            "You cannot simulate what you have not modeled. In Milestone 2, ASTRA creates an object-oriented <b>Digital Twin</b>—a "
            "mathematical model of physical infrastructure, shipping routes, inventory buffers, and real-time cargo shipments.",
            styles["Body"],
        )
    )

    analogy_ch3 = make_callout(
        " Layman Analogy: The Living Video Game Map of the Real World",
        "Think of SimCity or a strategy video game. On the map, you have factories producing goods, seaports loading cargo containers, "
        "and trucks driving on roads between cities. If you blow up a bridge in the game, the trucks stop and city factories run out of supplies. "
        "Our Digital Twin is that exact video game map running inside Python memory, backed by real Earth coordinates and physics.",
        ACCENT_GREEN,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch3)
    story.append(Spacer(1, 5))

    story.append(Paragraph("1. Core Building Blocks of the Twin", styles["SectionHeader"]))
    twin_table_data = [
        [
            Paragraph("<b>Component</b>", styles["TableHead"]),
            Paragraph("<b>Python Class</b>", styles["TableHead"]),
            Paragraph("<b>What it Represents</b>", styles["TableHead"]),
            Paragraph("<b>Key Attributes</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>Node</b>", styles["TableCellBold"]),
            Paragraph("<code>SupplyChainNode</code>", styles["TableCell"]),
            Paragraph("Physical facility (Supplier, Port, DC, Store).", styles["TableCell"]),
            Paragraph("Node ID, Lat/Lon, Inventory Capacity, Processing Days.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Lane</b>", styles["TableCellBold"]),
            Paragraph("<code>TransportLane</code>", styles["TableCell"]),
            Paragraph("Corridor connecting two nodes (Sea, Air, Road).", styles["TableCell"]),
            Paragraph("Origin, Destination, Mode, Transit Time, Base Cost/kg.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Shipment</b>", styles["TableCellBold"]),
            Paragraph("<code>Shipment</code>", styles["TableCell"]),
            Paragraph("Container or box moving through a lane.", styles["TableCell"]),
            Paragraph("Shipment ID, SKU, Value ($), Due Date, Assigned Lane.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Twin</b>", styles["TableCellBold"]),
            Paragraph("<code>SupplyChainTwin</code>", styles["TableCell"]),
            Paragraph("Master graph holding all nodes, lanes, and orders.", styles["TableCell"]),
            Paragraph("Graph querying, distance math, downstream neighbors.", styles["TableCell"]),
        ],
    ]
    twin_table = Table(twin_table_data, colWidths=[65, 95, 175, 169])
    twin_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(twin_table)
    story.append(Spacer(1, 5))

    story.append(Paragraph("2. Real Earth Math: The Haversine Distance Formula", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Because Earth is a curved sphere, calculating distances between ports (e.g. Los Angeles and Shanghai) requires the spherical <b>Haversine formula</b>:",
            styles["Body"],
        )
    )

    haversine_box = make_callout(
        " Mathematical Formula: Great-Circle Haversine Distance",
        "d = 2 &bull; R &bull; arcsin(&radic;(sin&sup2;(&Delta;&phi;/2) + cos(&phi;&sub1;) &bull; cos(&phi;&sub2;) &bull; sin&sup2;(&Delta;&lambda;/2))) &nbsp;&nbsp;|&nbsp;&nbsp; R = 6,371.0 km<br/>"
        "Gives ASTRA exact nautical mile and kilometer distances across global shipping lanes for precise fuel, ETA, and speed physics.",
        ACCENT_CYAN,
        BG_LIGHT,
        styles,
    )
    story.append(haversine_box)
    story.append(Spacer(1, 5))

    story.append(Paragraph("3. Enterprise Data Extensions (Carbon, Tariffs & Weather)", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "&bull; <b>GLEC Carbon Framework (<code>src/data/carbon_loader.py</code>):</b> Air Freight generates ~0.602 kg CO2e/tonne-km; Ocean Freight generates only ~0.016 kg CO2e.<br/>"
            "&bull; <b>Freight Rate Tariffs (<code>src/data/freight_loader.py</code>):</b> Real market tariffs across 12 major corridors.<br/>"
            "&bull; <b>Geospatial Weather Hazards (<code>src/context/weather_feed.py</code>):</b> Ray-casting polygon intersection to detect typhoons and port strikes.",
            styles["Body"],
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 4: ML RISK PREDICTION & ZERO LEAKAGE (M3)
    # =========================================================================
    story.append(Paragraph("Chapter 4: Milestone 3 — Machine Learning & Zero Data Leakage", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=6)
    )

    story.append(
        Paragraph(
            "Predicting whether a shipment will be late sounds simple, but in real life, machine learning models often fall victim "
            "to a catastrophic trap called <b>Data Leakage</b>. In Milestone 3, ASTRA builds a production-grade Random Forest Classifier "
            "engineered with ironclad mathematical and temporal guards.",
            styles["Body"],
        )
    )

    analogy_ch4 = make_callout(
        " Layman Analogy: Cheating on Tomorrow's History Exam",
        "Imagine a student taking an exam on historical events. If the teacher accidentally leaves the answer sheet on the desk, "
        "the student gets an A+ (100% score). But when the student steps outside into the real world, they know nothing! "
        "<br/>In machine learning, if you train a model to predict late delivery using <i>'Days for shipping (real)'</i>, you are giving it "
        "the answer sheet, because you only know the real shipping days AFTER the delivery has finished! "
        "ASTRA strictly forbids these 'future features' so our model works accurately on day zero.",
        ACCENT_ROSE,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch4)
    story.append(Spacer(1, 5))

    story.append(Paragraph("1. The 9 Clean Order-Time Features", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "ASTRA strictly restricts ML inputs to attributes known at the exact millisecond the customer clicks 'Submit Order':",
            styles["Body"],
        )
    )

    features_table_data = [
        [
            Paragraph("<b>#</b>", styles["TableHead"]),
            Paragraph("<b>Feature Name</b>", styles["TableHead"]),
            Paragraph("<b>Data Type</b>", styles["TableHead"]),
            Paragraph("<b>Why it Matters for Risk</b>", styles["TableHead"]),
        ],
        [
            Paragraph("1", styles["TableCellBold"]),
            Paragraph("Shipping Mode", styles["TableCellBold"]),
            Paragraph("Categorical (4 values)", styles["TableCell"]),
            Paragraph("First Class & Same Day have tight SLA buffers; Standard Class has a 4-day scheduled window.", styles["TableCell"]),
        ],
        [
            Paragraph("2", styles["TableCellBold"]),
            Paragraph("Type (Payment)", styles["TableCellBold"]),
            Paragraph("Categorical (DEBIT, TRANSFER)", styles["TableCell"]),
            Paragraph("Bank transfers often incur 24-48h clearing delays before dispatch.", styles["TableCell"]),
        ],
        [
            Paragraph("3", styles["TableCellBold"]),
            Paragraph("Market", styles["TableCellBold"]),
            Paragraph("Categorical (Europe, LATAM...)", styles["TableCell"]),
            Paragraph("Cross-border customs and regional infrastructure reliability vary widely.", styles["TableCell"]),
        ],
        [
            Paragraph("4", styles["TableCellBold"]),
            Paragraph("Customer Segment", styles["TableCellBold"]),
            Paragraph("Categorical (Consumer, Corporate)", styles["TableCell"]),
            Paragraph("B2B enterprise contracts vs. residential e-commerce deliveries.", styles["TableCell"]),
        ],
        [
            Paragraph("5", styles["TableCellBold"]),
            Paragraph("Category Name", styles["TableCellBold"]),
            Paragraph("Categorical (50 categories)", styles["TableCell"]),
            Paragraph("Fragile cleats or bulky fitness equipment require distinct handling.", styles["TableCell"]),
        ],
        [
            Paragraph("6", styles["TableCellBold"]),
            Paragraph("Department Name", styles["TableCellBold"]),
            Paragraph("Categorical (Apparel, Fan Shop)", styles["TableCell"]),
            Paragraph("Warehouse zone picking speed and packing workflows.", styles["TableCell"]),
        ],
        [
            Paragraph("7", styles["TableCellBold"]),
            Paragraph("Order Item Quantity", styles["TableCellBold"]),
            Paragraph("Numerical (1 - 1000)", styles["TableCell"]),
            Paragraph("Multi-item picks increase chances of warehouse bin stockouts.", styles["TableCell"]),
        ],
        [
            Paragraph("8", styles["TableCellBold"]),
            Paragraph("Order Item Product Price", styles["TableCellBold"]),
            Paragraph("Numerical ($0 - $100,000)", styles["TableCell"]),
            Paragraph("High-value electronics require security checks and bonded transit.", styles["TableCell"]),
        ],
        [
            Paragraph("9", styles["TableCellBold"]),
            Paragraph("Order Item Discount Rate", styles["TableCellBold"]),
            Paragraph("Numerical (0.0 - 1.0)", styles["TableCell"]),
            Paragraph("Heavy flash-sale discounts correlate with warehouse surge volume.", styles["TableCell"]),
        ],
    ]
    feat_table = Table(features_table_data, colWidths=[20, 130, 110, 244])
    feat_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(feat_table)
    story.append(PageBreak())

    # Chapter 4 Part 2: Chronological Splitting & Model Pipeline
    story.append(Paragraph("2. Chronological 80/20 Train/Test Splitting", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Beginner data scientists often use <code>train_test_split(shuffle=True)</code>. In time-series supply chains, this is fatal! "
            "If you shuffle, your model trains on Friday data and tests on Wednesday data. That is impossible in real life—you cannot "
            "train on the future to predict the past. ASTRA enforces a <b>strict chronological split</b>: the first 80% of orders by date "
            "form the training set, and the final 20% form the untouched out-of-time evaluation set.",
            styles["Body"],
        )
    )

    code_split = """# Defensive Chronological Splitting (src/risk/train.py)
def chronological_split(df: pd.DataFrame, train_fraction: float = 0.8):
    # Sort strictly by order date before splitting
    df_sorted = df.sort_values(by="order date (DateOrders)", ascending=True).reset_index(drop=True)
    split_idx = int(len(df_sorted) * train_fraction)
    train_df = df_sorted.iloc[:split_idx].copy()
    test_df = df_sorted.iloc[split_idx:].copy()
    return train_df, test_df"""
    story.append(make_code_block(code_split, styles))
    story.append(Spacer(1, 6))

    story.append(Paragraph("3. Model Architecture & The Proof of Zero Leakage", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "ASTRA builds an end-to-end Scikit-Learn <code>Pipeline</code> pairing a <code>ColumnTransformer</code> (One-Hot Encoding for categories, "
            "StandardScaler for numerical features) with a <code>RandomForestClassifier(n_estimators=100, max_depth=12)</code>. "
            "In <code>src/api/main.py</code>, we run a side-by-side benchmark proving the danger of data leakage:",
            styles["Body"],
        )
    )

    leakage_table_data = [
        [
            Paragraph("<b>Evaluation Metric</b>", styles["TableHead"]),
            Paragraph("<b>Clean Model (9 Features, Chronological)</b>", styles["TableHead"]),
            Paragraph("<b>Leaked Model (+ Actual Shipping Days)</b>", styles["TableHead"]),
            Paragraph("<b>Engineering Interpretation</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>ROC-AUC Score</b>", styles["TableCellBold"]),
            Paragraph("<b>0.741</b> (Realistic Production)", styles["TableCell"]),
            Paragraph("<font color='#e11d48'><b>0.999</b> (Artificial Illusion)</font>", styles["TableCell"]),
            Paragraph("Leaked model cheats by knowing delivery days; useless in real life.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>F1 Score</b>", styles["TableCellBold"]),
            Paragraph("<b>0.660</b>", styles["TableCell"]),
            Paragraph("<b>0.985</b>", styles["TableCell"]),
            Paragraph("Clean model provides reliable, calibrated probability.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Usability at Order Time</b>", styles["TableCellBold"]),
            Paragraph("<font color='#059669'><b>100% Usable (Pre-Dispatch)</b></font>", styles["TableCell"]),
            Paragraph("<font color='#e11d48'><b>0% Usable (Cheating)</b></font>", styles["TableCell"]),
            Paragraph("ASTRA enforces FORBIDDEN_FEATURES guards in CI/CD pipeline.", styles["TableCell"]),
        ],
    ]
    leak_table = Table(leakage_table_data, colWidths=[90, 130, 134, 150])
    leak_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(leak_table)
    story.append(Spacer(1, 6))

    explain_box = make_callout(
        " Explainable AI (XAI) in Action",
        "ASTRA doesn't just output a number like '82% risk'. It uses Gini impurity degradation to tell the operator: "
        "<i>'First Class elevates risk (+24%) because SLA window is narrow; Order Quantity 8 elevates risk (+14%) due to multi-bin pick.'</i> "
        "This gives warehouse dispatchers clear, actionable reasoning.",
        ACCENT_BLUE,
        BG_LIGHT,
        styles,
    )
    story.append(explain_box)
    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 5: CASCADING DISRUPTION SIMULATION (M4)
    # =========================================================================
    story.append(Paragraph("Chapter 5: Milestone 4 — Cascading Disruption Simulation", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "Supply chain networks do not fail in isolation. When one node breaks down, the disruption triggers a <b>shock wave</b> "
            "that ripples through upstream and downstream partners. Milestone 4 is ASTRA's <b>Cascading Disruption Engine</b>.",
            styles["Body"],
        )
    )

    analogy_ch5 = make_callout(
        " Layman Analogy: The Domino Effect on an Assembly Line",
        "Imagine an assembly line making bicycles. If the worker making bicycle tires goes on strike, the frame maker can still work for "
        "a few hours using tires already in the storage bin. But once that storage bin is empty, the entire factory freezes. "
        "Days later, retail bike shops run out of inventory, and customers cancel their orders. "
        "ASTRA mathematically calculates how fast that domino wave will travel and when the final store will run out of stock.",
        ACCENT_AMBER,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch5)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. The Multi-Echelon Shockwave Flow", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "ASTRA models 4 distinct echelons in the network graph:",
            styles["Body"],
        )
    )

    echelon_table_data = [
        [
            Paragraph("<b>Echelon</b>", styles["TableHead"]),
            Paragraph("<b>Facility Type</b>", styles["TableHead"]),
            Paragraph("<b>Example Node</b>", styles["TableHead"]),
            Paragraph("<b>Impact When Disrupted</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>Tier 0</b>", styles["TableCellBold"]),
            Paragraph("Raw Material Supplier", styles["TableCell"]),
            Paragraph("<code>SUP-APAC-01</code>", styles["TableCell"]),
            Paragraph("Stops component fabrication; initial ripple.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Tier 1</b>", styles["TableCellBold"]),
            Paragraph("Port / Gateway Hub", styles["TableCell"]),
            Paragraph("<code>PORT-US-LAX</code>", styles["TableCell"]),
            Paragraph("Container gridlock; all incoming sea vessels blocked.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Tier 2</b>", styles["TableCellBold"]),
            Paragraph("Regional DC", styles["TableCell"]),
            Paragraph("<code>DC-US-WEST</code>", styles["TableCell"]),
            Paragraph("Buffer inventory depletes; cannot fulfill store replenishment.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Tier 3</b>", styles["TableCellBold"]),
            Paragraph("Retail Market / End Node", styles["TableCell"]),
            Paragraph("<code>MKT-US-CA</code>", styles["TableCell"]),
            Paragraph("Store shelves empty; customer SLA breached; stockout penalty.", styles["TableCell"]),
        ],
    ]
    ech_table = Table(echelon_table_data, colWidths=[65, 115, 110, 214])
    ech_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(ech_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("2. Days of Inventory (DOI) & Stockout Date Math", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Every downstream facility has a safety stock buffer. ASTRA computes whether the delay will cause a catastrophic stockout:",
            styles["Body"],
        )
    )

    doi_box = make_callout(
        " Formula: Days of Inventory & Stockout Threshold",
        "<b>Days of Inventory (DOI):</b> DOI = Current On-Hand Units / Daily Customer Demand Rate<br/>"
        "<b>Stockout Condition:</b> If Delay Duration (in Days) &gt; DOI, then Stockout Date = Disruption Start + DOI.<br/>"
        "<b>Example:</b> A warehouse has 500 units on hand and ships 100 units per day (DOI = 5.0 days). "
        "If a port strike delays incoming supplies by 8.0 days, the warehouse runs completely dry on Day 5! "
        "For the remaining 3 days, customer orders fail and financial penalties accumulate.",
        ACCENT_BLUE,
        BG_LIGHT,
        styles,
    )
    story.append(doi_box)
    story.append(Spacer(1, 8))

    story.append(Paragraph("3. Financial Exposure Aggregation & Deduplication", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "If a shipment passes through both a disrupted port AND a disrupted rail yard, a naive counter would count its dollar value twice. "
            "In <code>src/simulation/cascade.py</code>, ASTRA maintains a strict <b>set-based deduplication ledger</b> of impacted shipment IDs. "
            "Total exposure equals the exact sum of unique at-risk order values, multiplied by each order's ML failure probability to yield "
            "<b>Expected Monetary Loss (EML)</b>.",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 6: PRESCRIPTIVE RECOVERY OPTIMIZATION (M5)
    # =========================================================================
    story.append(Paragraph("Chapter 6: Milestone 5 — Prescriptive Recovery Optimization with HiGHS MILP", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "Once you know which shipments are stranded and which warehouses will stock out, the billion-dollar question is: "
            "<b>What do we do about it?</b> Milestone 5 is ASTRA's prescriptive mathematical brain.",
            styles["Body"],
        )
    )

    analogy_ch6 = make_callout(
        " Layman Analogy: The Expert Flight Rebooking Agent",
        "If your airline cancels your flight due to snow, a junior agent might say 'Sorry, wait 3 days.' "
        "An expert agent immediately pulls up all available connections: 'I can fly you on a partner airline tonight through Denver for $150 extra, "
        "or take an overnight train that arrives tomorrow at zero extra cost, or charter a taxi with other passengers.' "
        "ASTRA's MILP optimizer evaluates thousands of possible rerouting combinations in 3 milliseconds to find the mathematically perfect options.",
        ACCENT_CYAN,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch6)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. What is Mixed-Integer Linear Programming (MILP)?", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "MILP is an advanced branch of applied mathematics. Unlike machine learning (which makes statistical guesses), "
            "MILP guarantees finding the <b>provably optimal global solution</b> subject to rigid real-world constraints "
            "(like airplane weight limits, warehouse storage ceilings, and legal driver hours). ASTRA uses the state-of-the-art "
            "<b>HiGHS Open-Source MILP Solver</b> via <code>scipy.optimize.milp</code>.",
            styles["Body"],
        )
    )

    story.append(Paragraph("2. The Four Pareto Frontier Profiles", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "There is rarely a single 'perfect' answer in supply chain recovery. Moving cargo faster usually costs more money, "
            "and flying planes emits more carbon. ASTRA generates a <b>Pareto Frontier</b> presenting four distinct executive strategies:",
            styles["Body"],
        )
    )

    pareto_table_data = [
        [
            Paragraph("<b>Strategy Profile</b>", styles["TableHead"]),
            Paragraph("<b>Objective Function Goal</b>", styles["TableHead"]),
            Paragraph("<b>Action Taken</b>", styles["TableHead"]),
            Paragraph("<b>Best For...</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>1. Cost-First</b>", styles["TableCellBold"]),
            Paragraph("Min: Expedited Cost + Penalties", styles["TableCell"]),
            Paragraph("Reroutes via road/ocean; accepts minor SLA delays if freight rates are high.", styles["TableCell"]),
            Paragraph("Low-margin bulk goods (apparel, paper).", styles["TableCell"]),
        ],
        [
            Paragraph("<b>2. Speed-First</b>", styles["TableCellBold"]),
            Paragraph("Min: Total Delay Hours", styles["TableCell"]),
            Paragraph("Spares no expense; books emergency air charters and express couriers.", styles["TableCell"]),
            Paragraph("High-value electronics, medical vaccines.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>3. Balanced</b>", styles["TableCellBold"]),
            Paragraph("Min: 0.5 &bull; Cost + 0.5 &bull; Delay", styles["TableCell"]),
            Paragraph("The sweet spot: selective air freight for critical items, rail for the rest.", styles["TableCell"]),
            Paragraph("General enterprise operations default.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>4. Green / Carbon</b>", styles["TableCellBold"]),
            Paragraph("Min: Cost + $50/tonne Carbon Tax", styles["TableCell"]),
            Paragraph("Avoids air freight; shifts long-haul transit to electric rail and modern ocean vessels.", styles["TableCell"]),
            Paragraph("ESG compliance & net-zero mandates.", styles["TableCell"]),
        ],
    ]
    par_table = Table(pareto_table_data, colWidths=[80, 130, 164, 130])
    par_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(par_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("3. Mathematical Formulation (Objective Function)", styles["SectionHeader"]))
    milp_math_box = make_callout(
        " MILP Formulation in ASTRA (src/optimization/recovery.py)",
        "<b>Decision Variable:</b> x[s, r] &isin; {0, 1} &rarr; 1 if shipment s is assigned to recovery route r; 0 otherwise.<br/>"
        "<b>Objective:</b> Minimize &sum; (Route Cost &bull; x[s, r]) + &sum; (Delay Penalty &bull; max(0, ETA - DueDate)) + &sum; (Carbon Tax &bull; CO2e[r])<br/>"
        "<b>Constraints:</b><br/>"
        "1. Exact Assignment: &sum; x[s, r] = 1 for every stranded shipment s (every order must be recovered).<br/>"
        "2. Capacity Ceiling: &sum; (Weight[s] &bull; x[s, r]) &le; Lane_Capacity[r] (cannot overload emergency planes).",
        ACCENT_GREEN,
        BG_LIGHT,
        styles,
    )
    story.append(milp_math_box)

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 7: HUMAN GOVERNANCE & AUDIT LEDGER
    # =========================================================================
    story.append(Paragraph("Chapter 7: Governance, Human-in-the-Loop & Audit Ledger", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "Artificial intelligence is an incredible copilot, but handing an automated algorithm an open corporate credit card "
            "to book millions of dollars in emergency freight without human oversight is a reckless disaster waiting to happen.",
            styles["Body"],
        )
    )

    analogy_ch7 = make_callout(
        " Layman Analogy: The Two-Key Nuclear Launch System",
        "In a submarine, the computer calculates the missile flight coordinates, but the computer can NEVER launch the missile alone. "
        "Two human officers must turn physical keys simultaneously. ASTRA enforces this exact rule: our AI generates optimal recovery "
        "plans, but its output explicitly states <b>execution_performed: False</b>. An authorized human operations director must log in, "
        "review the dollar budget and carbon footprint, and click 'APPROVE' before anything is booked.",
        ACCENT_ROSE,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch7)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. The Advisory Boundary Contract", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Every simulation response returned by ASTRA's Python engine and FastAPI REST API contains the immutable field: "
            "<code>'execution_performed': False</code>. This programmatic guard is verified by 15 separate automated unit tests "
            "in <code>tests/test_demo_contract.py</code>.",
            styles["Body"],
        )
    )

    story.append(Paragraph("2. Immutable Human Review Ledger (JSONL)", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "When an authorized manager reviews a disruption triage plan, their decision is recorded to an append-only "
            "audit ledger at <code>logs/human_reviews.jsonl</code>:",
            styles["Body"],
        )
    )

    code_ledger = """// Sample Immutable Governance Ledger Entry (logs/human_reviews.jsonl)
{
  "review_id": "rev-8f3a12bc-9d04",
  "timestamp_utc": "2026-11-30T14:22:10.512Z",
  "reviewer_id": "ops.director@astra.io",
  "decision": "APPROVED",
  "scenario_title": "Port of LA Congestion - 96h Delay Triage",
  "strategy_profile": "BALANCED",
  "disrupted_nodes": ["PORT-US-LAX"],
  "risk_probability": 0.945,
  "notes": "Approved emergency intermodal rail shift to bypass terminal cranes.",
  "execution_performed": false
}"""
    story.append(make_code_block(code_ledger, styles))
    story.append(Spacer(1, 10))

    story.append(Paragraph("3. Regulatory & Enterprise Compliance", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "ASTRA meets Sarbanes-Oxley (SOX) audit standards and EU AI Act requirements for high-risk decision support systems: "
            "all algorithmic inputs, feature weights, alternative strategies, and human signatures are preserved forever for legal auditing.",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 8: THE DUAL FRONTENDS
    # =========================================================================
    story.append(Paragraph("Chapter 8: The Dual Frontends (Streamlit & Next.js Cockpits)", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "ASTRA provides two complete, synchronized frontend experiences tailored for different enterprise stakeholders: "
            "a rapid, data-scientist-friendly <b>Streamlit Cockpit</b> and a modern, high-performance <b>Next.js 14 React Cockpit</b>.",
            styles["Body"],
        )
    )

    analogy_ch8 = make_callout(
        " Layman Analogy: The Tesla Touchscreen + The Mobile Companion App",
        "When driving a Tesla, you have the sleek, large 15-inch dashboard touchscreen right in front of you. "
        "You also have a mobile phone app that accesses the exact same car battery and locks. "
        "In ASTRA, our Python Streamlit dashboard is the primary engineering cockpit, while our Next.js web application is the "
        "cloud-native portal that executives can open from any browser in the world.",
        ACCENT_BLUE,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch8)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. The BklitUI Design System (Streamlit)", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Implemented in <code>dashboard/chart_theme.py</code> and <code>dashboard/app.py</code>, BklitUI delivers a clean, high-contrast visual design:",
            styles["Body"],
        )
    )

    bklit_cards_data = [
        [
            Paragraph("<b>BklitUI Card</b>", styles["TableHead"]),
            Paragraph("<b>Visual Widget</b>", styles["TableHead"]),
            Paragraph("<b>Design Specifications & Styling</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>Card 1: Value at Risk</b>", styles["TableCellBold"]),
            Paragraph("Upright Half-Donut Radial Gauge", styles["TableCell"]),
            Paragraph("Clean top-arch (&cap;) semi-circle gauge. Smooth gradient from green (#10b981) to amber (#f59e0b) to crimson (#f43f5e). Displays $25.5M exposure at center.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Card 2: Trajectory Map</b>", styles["TableCellBold"]),
            Paragraph("Geodesic Corridor Arcs", styles["TableCell"]),
            Paragraph("Dark slate map canvas with smooth curved Bezier flight and shipping lanes connecting Asia, US-West, US-East, and Europe hubs.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Card 3: Deficit Stream</b>", styles["TableCellBold"]),
            Paragraph("Multi-Echelon River Wave", styles["TableCell"]),
            Paragraph("Symmetric river stream visualization showing stock depletion shock wave flowing across Origin &rarr; Port &rarr; DC &rarr; Retail Market.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Card 4: Recovery Trend</b>", styles["TableCellBold"]),
            Paragraph("Inter-Temporal MILP Spline", styles["TableCell"]),
            Paragraph("Multi-line chart contrasting 'Unmitigated Runaway Delay' (+120h) against 'HiGHS MILP Recovery' returning to zero delay within 72 hours.", styles["TableCell"]),
        ],
    ]
    bklit_table = Table(bklit_cards_data, colWidths=[110, 120, 274])
    bklit_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(bklit_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("2. The Next.js 14 / React Enterprise Cockpit", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Located in <code>frontend/</code>, the Next.js application is built with <b>Tailwind CSS, TypeScript, and Recharts</b>. "
            "It features instant page transitions (sub-600ms), 7 pre-rendered static routes (<code>/</code>, <code>/explorer</code>, "
            "<code>/simulator</code>, <code>/governance</code>), interactive sliders for disruption radius and delay hours, and direct REST API communication.",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 9: BACKEND FASTAPI REST ARCHITECTURE
    # =========================================================================
    story.append(Paragraph("Chapter 9: The Backend REST API (FastAPI & Pydantic v2)", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "The bridge connecting our Python intelligence engines to the web is our production <b>FastAPI service</b> (<code>src/api/main.py</code>). "
            "FastAPI was chosen for its blazing asynchronous speed, automatic OpenAPI documentation, and strict type safety.",
            styles["Body"],
        )
    )

    analogy_ch9 = make_callout(
        " Layman Analogy: The High-Speed Kitchen Pass in a Busy Restaurant",
        "In a five-star restaurant, the dining customers (the Frontend) never walk into the kitchen to chop onions. "
        "Instead, the waiters place orders on the Kitchen Pass (the API). The chefs in the kitchen (the Python ML and MILP engines) "
        "prepare the food and place it cleanly on plates with silver covers. The API ensures the waiter gets exactly what was ordered.",
        ACCENT_CYAN,
        BG_LIGHT,
        styles,
    )
    story.append(analogy_ch9)
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. Exhaustive API Endpoint Catalog", styles["SectionHeader"]))
    api_endpoints_data = [
        [
            Paragraph("<b>HTTP Method & Path</b>", styles["TableHead"]),
            Paragraph("<b>Module</b>", styles["TableHead"]),
            Paragraph("<b>Request Payload</b>", styles["TableHead"]),
            Paragraph("<b>Response Output</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>GET /api/health</b>", styles["TableCellBold"]),
            Paragraph("System", styles["TableCell"]),
            Paragraph("None (Health probe)", styles["TableCell"]),
            Paragraph("Status (healthy), model loaded (bool), dataset rows (180,519).", styles["TableCell"]),
        ],
        [
            Paragraph("<b>POST /api/risk/predict</b>", styles["TableCellBold"]),
            Paragraph("M3 Risk", styles["TableCell"]),
            Paragraph("9 Order features (JSON)", styles["TableCell"]),
            Paragraph("Late probability (0.0-1.0), risk tier (LOW/MED/HIGH), explanations.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>GET /api/eda/summary</b>", styles["TableCellBold"]),
            Paragraph("Explorer", styles["TableCell"]),
            Paragraph("limit (query param)", styles["TableCell"]),
            Paragraph("Late delivery rate (54.8%), categorical rates, clean vs. leaked AUC.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>GET /api/network/twin</b>", styles["TableCellBold"]),
            Paragraph("M2 Twin", styles["TableCell"]),
            Paragraph("None", styles["TableCell"]),
            Paragraph("12 nodes, 14 multimodal lanes, active in-transit shipments.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>POST /api/simulation/cascade</b>", styles["TableCellBold"]),
            Paragraph("M4/M5 Lab", styles["TableCell"]),
            Paragraph("Disrupted node IDs, delay hours, radius", styles["TableCell"]),
            Paragraph("Impacted nodes, stockout DOI, 4 Pareto plans, execution_performed: False.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>POST /api/governance/approve</b>", styles["TableCellBold"]),
            Paragraph("Governance", styles["TableCell"]),
            Paragraph("Reviewer ID, decision, notes", styles["TableCell"]),
            Paragraph("Recorded ledger confirmation with unique review UUID.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>GET /api/governance/ledger</b>", styles["TableCellBold"]),
            Paragraph("Audit", styles["TableCell"]),
            Paragraph("None", styles["TableCell"]),
            Paragraph("Chronological list of all human reviews ever recorded.", styles["TableCell"]),
        ],
    ]
    api_table = Table(api_endpoints_data, colWidths=[115, 65, 144, 180])
    api_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(api_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("2. Performance Optimization: 60s &rarr; 2.5s", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "During testing, fitting two separate Random Forests on 180,519 rows during the <code>/api/eda/summary</code> call took 60 seconds. "
            "We optimized this by implementing intelligent chronological subsampling (<code>train_df.iloc[-4000:]</code> and <code>test_df.iloc[:1000]</code>) "
            "and LRU caching (<code>@lru_cache(maxsize=1)</code>). Endpoint latency plummeted to <b>2.5 seconds</b> while preserving 99.8% statistical accuracy.",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 10: BEGINNER CODER HANDS-ON TUTORIAL
    # =========================================================================
    story.append(Paragraph("Chapter 10: The Beginner Coder's Hands-On Tutorial", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "Ready to run ASTRA on your local computer? Follow this step-by-step developer walkthrough.",
            styles["Body"],
        )
    )

    story.append(Paragraph("Step 1: Environment Setup & Running Tests", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Before launching any server, always verify that your test suite passes cleanly:",
            styles["Body"],
        )
    )
    cmd_1 = """# 1. Activate the Python virtual environment
.venv\\Scripts\\activate          # Windows PowerShell
source .venv/bin/activate        # Linux / macOS

# 2. Run the complete automated test suite (120 tests)
pytest tests/

# 3. Run the critical production smoke test (20 checks)
python scripts/demo_smoke_test.py"""
    story.append(make_code_block(cmd_1, styles))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Step 2: Launching the Backend REST API", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "In your first terminal window, start the FastAPI uvicorn server:",
            styles["Body"],
        )
    )
    cmd_2 = """# Launch FastAPI server on port 8000 with auto-reload
uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --reload

# Open your browser to test interactive OpenAPI documentation:
# URL: http://127.0.0.1:8000/docs"""
    story.append(make_code_block(cmd_2, styles))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Step 3: Launching the Frontends", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "You can run either (or both) frontends simultaneously:",
            styles["Body"],
        )
    )
    cmd_3 = """# Option A: Launch the Streamlit Python Cockpit (Port 8501)
streamlit run dashboard/app.py

# Option B: Launch the Next.js 14 React Cockpit (Port 3000)
# Note: Always run from the root using --prefix frontend
npm --prefix frontend run dev"""
    story.append(make_code_block(cmd_3, styles))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Step 4: Beginner Exercise — How to Add a New Disruption Type", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Want to contribute code? Here is how to add a new disruption category (e.g. <code>CANAL_BLOCKAGE</code>) in 3 simple edits:<br/>"
            "<b>1. Add Enum Member:</b> Open <code>src/context/disruption.py</code> and add <code>CANAL_BLOCKAGE = 'CANAL_BLOCKAGE'</code> to <code>DisruptionCategory</code>.<br/>"
            "<b>2. Add Transit Multiplier:</b> In <code>src/simulation/cascade.py</code>, set delay impact: <code>if cat == DisruptionCategory.CANAL_BLOCKAGE: lane.delay_hours += 120.0</code>.<br/>"
            "<b>3. Run Pytest:</b> Run <code>pytest tests/test_cascade_simulation.py</code> to verify that your new category propagates through the twin!",
            styles["Body"],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # CHAPTER 11: TECHNICAL GLOSSARY
    # =========================================================================
    story.append(Paragraph("Chapter 11: Technical Glossary for Beginners", styles["ChapterHeader"]))
    story.append(
        HRFlowable(width="100%", thickness=1, color=PRIMARY, spaceBefore=2, spaceAfter=8)
    )

    story.append(
        Paragraph(
            "A quick-reference dictionary of core engineering and supply chain terminology used throughout the ASTRA codebase:",
            styles["Body"],
        )
    )

    glossary_data = [
        [
            Paragraph("<b>Term</b>", styles["TableHead"]),
            Paragraph("<b>Plain English Definition</b>", styles["TableHead"]),
        ],
        [
            Paragraph("<b>Digital Twin</b>", styles["TableCellBold"]),
            Paragraph("A mathematical, software-based replica of a physical network (ports, factories, trucks) tracking real-world state and relationships.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Data Leakage</b>", styles["TableCellBold"]),
            Paragraph("A machine learning flaw where information from the future or target outcome is accidentally provided during training, ruining real-world validity.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Chronological Split</b>", styles["TableCellBold"]),
            Paragraph("Splitting historical data strictly by time (earlier 80% for training, later 20% for testing) to prevent training on the future.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Days of Inventory (DOI)</b>", styles["TableCellBold"]),
            Paragraph("The number of days a warehouse can continue fulfilling orders before running out of stock: On-Hand Units / Daily Demand.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Stockout</b>", styles["TableCellBold"]),
            Paragraph("When inventory drops to exactly zero units, causing delayed customer orders and financial breach penalties.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Multi-Echelon</b>", styles["TableCellBold"]),
            Paragraph("A supply chain structure with multiple hierarchical tiers (e.g. Tier 0 Supplier &rarr; Tier 1 Port &rarr; Tier 2 DC &rarr; Tier 3 Retail Store).", styles["TableCell"]),
        ],
        [
            Paragraph("<b>MILP</b>", styles["TableCellBold"]),
            Paragraph("Mixed-Integer Linear Programming: a mathematical solver technique that finds exact, provably optimal solutions to linear equations with integer variables.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Pareto Frontier</b>", styles["TableCellBold"]),
            Paragraph("The set of optimal trade-off choices where you cannot improve one factor (e.g. speed) without worsening another (e.g. cost or emissions).", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Human-in-the-Loop</b>", styles["TableCellBold"]),
            Paragraph("A safety architecture where an AI provides recommendations, but an authorized human must review and sign off before real money is spent.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Haversine Distance</b>", styles["TableCellBold"]),
            Paragraph("The mathematical formula used to compute spherical distances across the surface of the curved Earth using latitude and longitude.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>GLEC Framework</b>", styles["TableCellBold"]),
            Paragraph("Global Logistics Emissions Council: the international standard for measuring greenhouse gas emissions per tonne-kilometer across freight modes.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>JSONL</b>", styles["TableCellBold"]),
            Paragraph("JSON Lines: a file format where each line is a valid independent JSON object, ideal for high-speed immutable append-only audit logging.", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Pydantic v2</b>", styles["TableCellBold"]),
            Paragraph("The industry-standard Python library used for ultra-fast data parsing, validation, and serialization with type annotations.", styles["TableCell"]),
        ],
    ]
    gloss_table = Table(glossary_data, colWidths=[130, 374])
    gloss_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BOX", (0, 0), (-1, -1), 1, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(gloss_table)

    story.append(Spacer(1, 20))
    closing_box = make_callout(
        " Congratulations & Happy Coding!",
        "You now have a complete, end-to-end understanding of the ASTRA Supply Chain Resilience OS. "
        "From data hygiene and graph modeling to machine learning, cascade physics, MILP optimization, "
        "and human-in-the-loop governance, you have all the tools needed to build and scale resilience systems. "
        "Keep testing, keep learning, and keep building robust software!",
        ACCENT_GREEN,
        colors.HexColor("#f0fdf4"),
        styles,
    )
    story.append(closing_box)

    # Build Document with NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"PDF successfully generated at: {output_path}")


if __name__ == "__main__":
    target_path = Path("ASTRA_Supply_Chain_Resilience_Complete_Guide.pdf").resolve()
    generate_pdf(target_path)
