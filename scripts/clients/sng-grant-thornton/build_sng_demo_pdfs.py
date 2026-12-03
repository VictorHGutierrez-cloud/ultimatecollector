#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera PDFs leves de demo SNG Grant Thornton (P&C welcome, Purple, SAICA checklist)."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[3]
ASSET_DIR = ROOT / "clients" / "sng-grant-thornton" / "sng-grant-thorntonasset"
PURPLE = "#51284F"


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle(
        "SngTitle",
        parent=base["Heading1"],
        fontSize=16,
        spaceAfter=10,
        textColor=PURPLE,
    )
    h2 = ParagraphStyle(
        "SngH2",
        parent=base["Heading2"],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=6,
        textColor=PURPLE,
    )
    body = ParagraphStyle(
        "SngBody",
        parent=base["BodyText"],
        fontSize=10,
        leading=14,
        spaceAfter=6,
    )
    note = ParagraphStyle(
        "SngNote",
        parent=base["BodyText"],
        fontSize=8,
        textColor="#666666",
        spaceBefore=12,
    )
    return title, h2, body, note


def _build(path: Path, story_parts: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
    )
    doc.build(story_parts)
    print(f"Wrote {path}")


def people_welcome() -> Path:
    title, h2, body, note = _styles()
    out = ASSET_DIR / "SNG_People_Culture_Welcome_Demo.pdf"
    parts = [
        Paragraph("SNG Grant Thornton — People & Culture Welcome", title),
        Paragraph("South Africa · Midrand National HQ · Demo document", body),
        Paragraph("Ubuntu Bethu — Our Humanity", h2),
        Paragraph(
            "Welcome to SNG Grant Thornton. We are a Level 1 B-BBEE professional services firm "
            "rooted in South Africa and connected to the Grant Thornton International network. "
            "This handbook snippet is a <b>demo sample</b> for Factorial presentations — not legal advice.",
            body,
        ),
        Paragraph("Our offices", h2),
        Paragraph(
            "• Midrand National HQ (Gauteng)<br/>"
            "• Cape Town · Durban · Bloemfontein<br/>"
            "• East London · Polokwane · Rustenburg · Thohoyandou",
            body,
        ),
        Paragraph("CARE values", h2),
        Paragraph(
            "Collaboration · Agility · Respect · Excellence — behaviours we recognise in Factorial "
            "and in every engagement with clients and colleagues.",
            body,
        ),
        Paragraph(
            "Demo only · Prepared for SNG Grant Thornton Factorial sandbox · 2026",
            note,
        ),
    ]
    _build(out, parts)
    return out


def discover_purple() -> Path:
    title, h2, body, note = _styles()
    out = ASSET_DIR / "SNG_Discover_Your_Purple_OnePager.pdf"
    parts = [
        Paragraph("Discover Your Purple", title),
        Paragraph("Graduate & trainee Employee Value Proposition · Demo one-pager", body),
        Paragraph("What PURPLE means", h2),
        Paragraph(
            "<b>P</b>urpose · <b>U</b>niqueness · <b>R</b>each · <b>P</b>otential · "
            "<b>L</b>egacy · <b>E</b>dge",
            body,
        ),
        Paragraph("SAICA articles pathway", h2),
        Paragraph(
            "36-month training contracts, ITC and APC study support, mentorship, and a clear path "
            "from bursary / campus activation into First-Year Trainee profiles on Factorial.",
            body,
        ),
        Paragraph("Where Factorial helps", h2),
        Paragraph(
            "Candidate experience messaging, onboarding checklists, leave categories for study, "
            "and continuous feedback once performance modules are configured (Wave 2).",
            body,
        ),
        Paragraph(
            "FICTIONAL DEMO DOCUMENT · Not a live recruitment brochure",
            note,
        ),
    ]
    _build(out, parts)
    return out


def saica_checklist() -> Path:
    title, h2, body, note = _styles()
    out = ASSET_DIR / "SNG_SAICA_Trainee_Onboarding_Checklist.pdf"
    parts = [
        Paragraph("SAICA Trainee onboarding checklist", title),
        Paragraph(
            "Example: Lerato Dlamini · First-Year Trainee Accountant · Manager: Thabo Molefe",
            body,
        ),
        Paragraph("Before day 1", h2),
        Paragraph(
            "☐ ID / passport copy<br/>"
            "☐ Tax number (SARS)<br/>"
            "☐ Banking details<br/>"
            "☐ Medical aid / beneficiary forms<br/>"
            "☐ Acknowledge People & Culture welcome pack",
            body,
        ),
        Paragraph("Week 1", h2),
        Paragraph(
            "☐ Welcome from People & Culture (Neridha / Fatima)<br/>"
            "☐ Meet Audit Manager Thabo Molefe<br/>"
            "☐ Confirm Midrand location and team membership in Factorial<br/>"
            "☐ Review CARE values and Ubuntu Bethu culture note<br/>"
            "☐ Bookmark Well-being Hub / EAP resources",
            body,
        ),
        Paragraph("Articles lifecycle (demo notes)", h2),
        Paragraph(
            "Track practical experience hours, ITC / APC study leave (future Time Off setup), "
            "and CA2025 feedback after engagements — not seeded in Wave 1 front-facing demo.",
            body,
        ),
        Paragraph(
            "Demo workflow sample for Factorial · Not a live HR form",
            note,
        ),
        Spacer(1, 8),
    ]
    _build(out, parts)
    return out


def main() -> int:
    people_welcome()
    discover_purple()
    saica_checklist()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
