"""ReportLab-based Pre-Screening Summary PDF generator (FR-G03).

Uses pure-Python ReportLab (no Cairo/Pango/GTK system libraries) to keep the backend
Docker image lean for 8 GB RAM reviewer laptops (AC-07) and portable across OSes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.app.models.entities import Patient, Referral, ScreeningRun, Trial, User

# TrialMatch warm editorial clinical palette
_INK = colors.HexColor("#1c2321")
_INK_2 = colors.HexColor("#4a5552")
_INK_3 = colors.HexColor("#5d6865")
_RULE = colors.HexColor("#d7d3c8")
_RULE_SOFT = colors.HexColor("#e6e3db")
_WELL = colors.HexColor("#f5f3ee")
_CLINICAL = colors.HexColor("#0f5c52")
_CLINICAL_SOFT = colors.HexColor("#ebf4f2")
_POSITIVE = colors.HexColor("#146c43")
_POSITIVE_SOFT = colors.HexColor("#e9f6ef")
_CAUTION = colors.HexColor("#9a5b00")
_CAUTION_SOFT = colors.HexColor("#fdf5e6")
_CRITICAL = colors.HexColor("#b42318")
_CRITICAL_SOFT = colors.HexColor("#fef1f0")

# Glyphs outside Helvetica WinAnsiEncoding mapped cleanly to readable ASCII
_UNICODE_REPLACEMENTS = str.maketrans(
    {
        "\u2265": ">=",
        "\u2264": "<=",
        "\u2260": "!=",
        "\u2248": "~=",
        "\u2192": "->",
        "\u2190": "<-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00d7": "x",
        "\u00a0": " ",
        "\u2026": "...",
    }
)


def _safe_text(value: Any, *, max_len: int | None = None) -> str:
    """Normalize unsupported glyphs and escape XML entities for ReportLab Paragraph."""
    text = "" if value is None else str(value)
    text = text.translate(_UNICODE_REPLACEMENTS)
    # Strip remaining control chars except newline/tab
    text = "".join(ch if ch in ("\n", "\t") or ord(ch) >= 32 else " " for ch in text)
    if max_len is not None and len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return escape(text, {"'": "&apos;", '"': "&quot;"}).replace("\n", "<br/>")


def _status_colors(status: str) -> tuple[colors.Color, colors.Color]:
    norm = status.strip().upper()
    if norm in {"MET", "REFER", "REFERRED", "COMPLETED", "LIKELY_ELIGIBLE"}:
        return _POSITIVE, _POSITIVE_SOFT
    if norm in {"NOT_MET", "DO_NOT_REFER", "REJECTED", "FAILED", "INELIGIBLE"}:
        return _CRITICAL, _CRITICAL_SOFT
    if norm in {"UNKNOWN", "REVIEW", "PENDING_APPROVAL", "TIMEOUT"}:
        return _CAUTION, _CAUTION_SOFT
    return _INK_2, _WELL


class _NumberedCanvas(canvas.Canvas):
    """Two-pass canvas that stamps 'Page X of Y' and running footer on every page."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int) -> None:
        width, _ = A4
        self.saveState()
        self.setStrokeColor(_RULE)
        self.setLineWidth(0.5)
        self.line(15 * mm, 13 * mm, width - 15 * mm, 13 * mm)
        self.setFont("Helvetica", 7)
        self.setFillColor(_INK_3)
        self.drawString(
            15 * mm,
            8.5 * mm,
            "TrialMatch (UBI-EC27-01) | Synthetic patient data only | Requires explicit approver confirmation before referral",
        )
        self.drawRightString(width - 15 * mm, 8.5 * mm, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle(
            "tm_eyebrow",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=_CLINICAL,
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "tm_title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=_INK,
            alignment=0,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "tm_subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=_INK_2,
        ),
        "section": ParagraphStyle(
            "tm_section",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=_CLINICAL,
            spaceBefore=6,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "tm_body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.6,
            leading=10.5,
            textColor=_INK,
        ),
        "muted": ParagraphStyle(
            "tm_muted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7,
            leading=9.5,
            textColor=_INK_3,
        ),
        "mono": ParagraphStyle(
            "tm_mono",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=6.8,
            leading=8.8,
            textColor=_INK_2,
        ),
        "th": ParagraphStyle(
            "tm_th",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=_INK_2,
        ),
        "disclaimer": ParagraphStyle(
            "tm_disclaimer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9.8,
            textColor=_CAUTION,
        ),
    }


def _collect_missing_labs(evaluations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for ev in evaluations:
        label = ev.get("missing_lab")
        if not label:
            continue
        key = ev.get("missing_lab_key") or ""
        dedupe_id = key.strip().lower() or str(label).strip().lower()
        if dedupe_id in seen:
            seen[dedupe_id]["count"] += 1
        else:
            seen[dedupe_id] = {"label": str(label), "key": key, "count": 1}
    return list(seen.values())


def _format_age_bounds(trial: Trial) -> str:
    lo = trial.min_age_years
    hi = trial.max_age_years
    if lo is not None and hi is not None:
        return f"{lo:g} - {hi:g} yrs"
    if lo is not None:
        return f">= {lo:g} yrs"
    if hi is not None:
        return f"<= {hi:g} yrs"
    return "No limit"


def build_prescreening_pdf(
    *,
    run: ScreeningRun,
    patient: Patient,
    trial: Trial,
    referral: Referral | None = None,
    requested_by_user: User | None = None,
    approver_email: str | None = None,
) -> bytes:
    """Render a print-ready clinical Pre-Screening Summary PDF as raw bytes."""
    buffer = BytesIO()
    usable_width = A4[0] - 30 * mm  # 180 mm
    styles = _build_styles()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=18 * mm,
        title=f"TrialMatch Screening Run #{run.id} - {trial.nct_id}",
        author="TrialMatch (UBI-EC27-01)",
        subject=f"Pre-screening summary for {patient.external_code} against {trial.nct_id}",
    )

    evaluations: list[dict[str, Any]] = list(run.criteria_evaluation or [])
    tool_trace: list[dict[str, Any]] = list(run.tool_trace or [])
    missing_labs = _collect_missing_labs(evaluations)

    met_n = sum(1 for e in evaluations if str(e.get("status", "")).lower() == "met")
    not_met_n = sum(1 for e in evaluations if str(e.get("status", "")).lower() == "not_met")
    unknown_n = sum(1 for e in evaluations if str(e.get("status", "")).lower() == "unknown")
    missing_n = sum(1 for e in evaluations if e.get("missing_lab"))

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    exported_by = requested_by_user.email if requested_by_user else "authenticated user"
    run_created = run.created_at.strftime("%Y-%m-%d %H:%M UTC") if run.created_at else "N/A"

    story: list[Any] = []

    # 1) Header Banner
    header_tbl = Table(
        [
            [
                [
                    Paragraph("TRIALMATCH | UBI-EC27-01 | PRE-SCREENING SUMMARY", styles["eyebrow"]),
                    Paragraph(f"Screening Run #{run.id} - {_safe_text(trial.nct_id)}", styles["title"]),
                    Paragraph(
                        f"Generated {_safe_text(generated_at)} by {_safe_text(exported_by)} "
                        f"| Run recorded {_safe_text(run_created)}",
                        styles["subtitle"],
                    ),
                ],
                Paragraph(
                    f"<b>{_safe_text(trial.nct_id)}</b><br/>"
                    f"<font size='7' color='#4a5552'>Phase: {_safe_text(trial.primary_phase)}<br/>"
                    f"Status: {_safe_text(trial.overall_status)}</font>",
                    ParagraphStyle(
                        "tm_nct_badge",
                        parent=styles["body"],
                        alignment=1,
                        fontSize=9,
                        textColor=_CLINICAL,
                    ),
                ),
            ]
        ],
        colWidths=[usable_width * 0.76, usable_width * 0.24],
    )
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (1, 0), (1, 0), _CLINICAL_SOFT),
                ("BOX", (1, 0), (1, 0), 0.7, _CLINICAL),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 8),
                ("TOPPADDING", (1, 0), (1, 0), 6),
                ("BOTTOMPADDING", (1, 0), (1, 0), 6),
                ("LEFTPADDING", (1, 0), (1, 0), 6),
                ("RIGHTPADDING", (1, 0), (1, 0), 6),
            ]
        )
    )
    story.append(header_tbl)
    story.append(Spacer(1, 3.5 * mm))

    # 2) Mandatory Synthetic Data & Human Approval Disclaimer
    disclaimer_tbl = Table(
        [
            [
                Paragraph(
                    "<b>SAFETY NOTICE:</b> Synthetic patient data only - de-identified test profile. "
                    "This pre-screening summary is decision support generated by an automated agent "
                    "and does <b>not</b> constitute a referral or medical advice. Explicit <b>approver</b>-role "
                    "human confirmation in TrialMatch is required before any referral is saved as <b>REFERRED</b>.",
                    styles["disclaimer"],
                )
            ]
        ],
        colWidths=[usable_width],
    )
    disclaimer_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _CAUTION_SOFT),
                ("BOX", (0, 0), (-1, -1), 0.6, _CAUTION),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(disclaimer_tbl)
    story.append(Spacer(1, 4 * mm))

    # 3) Verdict & Linked Referral Approval Card
    rec_fg, rec_bg = _status_colors(run.recommendation)
    fit_text = f"{run.fit_score:.1f} / 100" if run.fit_score is not None else "N/A"

    if referral is None:
        ref_html = "<b>Referral Gate:</b> No referral draft linked to this run."
    else:
        approved_info = ""
        if referral.approved_at:
            approved_str = referral.approved_at.strftime("%Y-%m-%d %H:%M UTC")
            by_str = f" by {_safe_text(approver_email)}" if approver_email else ""
            approved_info = f"<br/>Reviewed: {_safe_text(approved_str)}{by_str}"
        ref_html = (
            f"<b>Linked Referral #{referral.id}:</b> {_safe_text(referral.status)}"
            f"{approved_info}"
        )

    verdict_tbl = Table(
        [
            [
                [
                    Paragraph("AGENT RECOMMENDATION", styles["eyebrow"]),
                    Spacer(1, 1.5),
                    Paragraph(
                        f"<font size='12' color='{rec_fg.hexval()}'><b>{_safe_text(run.recommendation)}</b></font>",
                        ParagraphStyle("tm_v_rec", parent=styles["body"], leading=14.5),
                    ),
                    Spacer(1, 1.5),
                    Paragraph(
                        f"{_safe_text(run.status)} | {run.duration_ms or 0}&nbsp;ms",
                        styles["muted"],
                    ),
                ],
                [
                    Paragraph("FIT SCORE", styles["eyebrow"]),
                    Spacer(1, 1.5),
                    Paragraph(
                        f"<font size='12' color='#1c2321'><b>{_safe_text(fit_text)}</b></font>",
                        ParagraphStyle("tm_v_fit", parent=styles["body"], leading=14.5),
                    ),
                    Spacer(1, 1.5),
                    Paragraph("Non-demographic", styles["muted"]),
                ],
                [
                    Paragraph(f"CRITERIA TALLY ({len(evaluations)})", styles["eyebrow"]),
                    Spacer(1, 2),
                    Paragraph(
                        f"<font color='#146c43'><b>{met_n} Met</b></font> &nbsp; "
                        f"<font color='#b42318'><b>{not_met_n} Not Met</b></font><br/>"
                        f"<font color='#9a5b00'><b>{unknown_n} Unknown</b> ({missing_n} missing lab)</font>",
                        styles["body"],
                    ),
                ],
                Paragraph(ref_html, styles["body"]),
            ]
        ],
        colWidths=[
            usable_width * 0.28,
            usable_width * 0.18,
            usable_width * 0.26,
            usable_width * 0.28,
        ],
    )
    verdict_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), rec_bg),
                ("BOX", (0, 0), (-1, -1), 0.7, rec_fg),
                ("LINEBEFORE", (1, 0), (-1, -1), 0.4, _RULE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(verdict_tbl)
    story.append(Spacer(1, 4 * mm))

    # 4) Patient Profile & Trial Metadata Side-by-Side
    labs = patient.lab_flags or {}
    if labs:
        lab_pairs = [
            f"<b>{_safe_text(k)}</b>: {_safe_text(v)}"
            for k, v in list(labs.items())[:12]
        ]
        if len(labs) > 12:
            lab_pairs.append(f"<i>(+{len(labs) - 12} more)</i>")
        labs_html = ", ".join(lab_pairs)
    else:
        labs_html = "<i>No lab values recorded.</i>"

    diagnoses_str = ", ".join(str(d) for d in (patient.diagnoses or [])) or "None recorded"
    meds_str = ", ".join(str(m) for m in (patient.current_medications or [])) or "None recorded"
    location_str = ", ".join(part for part in [patient.city, patient.country] if part) or "Unknown"

    patient_box = [
        Paragraph("SYNTHETIC PATIENT PROFILE", styles["eyebrow"]),
        Paragraph(
            f"<b>{_safe_text(patient.display_name)}</b> "
            f"(<font name='Courier' size='7'>{_safe_text(patient.external_code)}</font>)<br/>"
            f"<b>Age / Sex:</b> {patient.age} yrs | {_safe_text(patient.sex)}<br/>"
            f"<b>Location:</b> {_safe_text(location_str)}<br/>"
            f"<b>Diagnoses:</b> {_safe_text(diagnoses_str, max_len=160)}<br/>"
            f"<b>Medications:</b> {_safe_text(meds_str, max_len=160)}<br/>"
            f"<b>Recorded Lab Flags:</b> {labs_html}",
            styles["body"],
        ),
    ]

    site_list = list(trial.sites or [])
    if site_list:
        sample_sites = [
            f"{s.facility} ({', '.join(p for p in [s.city, s.country] if p)})"
            for s in site_list[:3]
        ]
        site_preview = "; ".join(sample_sites)
        if len(site_list) > 3:
            site_preview += f" (+{len(site_list) - 3} more)"
    else:
        site_preview = "None loaded"

    trial_box = [
        Paragraph("TRIAL PROTOCOL SUMMARY", styles["eyebrow"]),
        Paragraph(
            f"<b>{_safe_text(trial.brief_title, max_len=150)}</b><br/>"
            f"<b>Condition:</b> {_safe_text(trial.primary_condition)} | "
            f"<b>Phase:</b> {_safe_text(trial.phases)}<br/>"
            f"<b>Protocol Gates:</b> Age {_safe_text(_format_age_bounds(trial))} | "
            f"Sex {_safe_text(trial.sex)}<br/>"
            f"<b>Enrollment Target:</b> {_safe_text(trial.enrollment_count if trial.enrollment_count is not None else 'N/A')} | "
            f"<b>Updated:</b> {_safe_text(trial.last_update_post_date or 'N/A')}<br/>"
            f"<b>Sites ({len(site_list)}):</b> {_safe_text(site_preview, max_len=180)}",
            styles["body"],
        ),
    ]

    info_tbl = Table([[patient_box, trial_box]], colWidths=[usable_width * 0.49, usable_width * 0.51])
    info_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, 0), _WELL),
                ("BACKGROUND", (1, 0), (1, 0), _WELL),
                ("BOX", (0, 0), (0, 0), 0.5, _RULE),
                ("BOX", (1, 0), (1, 0), 0.5, _RULE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(info_tbl)

    # 5) Consolidated Missing Labs Box (FR-G02)
    if missing_labs:
        story.append(Spacer(1, 3.5 * mm))
        chips = []
        for item in missing_labs:
            count_tag = f" (x{item['count']})" if item["count"] > 1 else ""
            key_tag = f" [{item['key']}]" if item["key"] else ""
            chips.append(f"<b>{_safe_text(item['label'])}</b>{_safe_text(key_tag)}{count_tag}")
        miss_tbl = Table(
            [
                [
                    Paragraph(
                        f"<b>MISSING PROFILE LABS ({len(missing_labs)} unique, {missing_n} criteria affected):</b><br/>"
                        + " &nbsp;|&nbsp; ".join(chips),
                        styles["disclaimer"],
                    )
                ]
            ],
            colWidths=[usable_width],
        )
        miss_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _CAUTION_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.6, _CAUTION),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(miss_tbl)

    # 6) Criterion-by-Criterion Evaluation Table (FR-M06 / AC-04)
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Criterion-by-Criterion Eligibility Evaluation", styles["section"]))

    if not evaluations:
        story.append(Paragraph("No eligibility criteria were evaluated in this run.", styles["muted"]))
    else:
        rows: list[list[Any]] = [
            [
                Paragraph("#", styles["th"]),
                Paragraph("CRITERION &amp; CITATION", styles["th"]),
                Paragraph("STATUS", styles["th"]),
                Paragraph("METHOD", styles["th"]),
                Paragraph("RATIONALE / MISSING LAB", styles["th"]),
            ]
        ]
        row_style_cmds: list[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), _WELL),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, _RULE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("GRID", (0, 0), (-1, -1), 0.35, _RULE_SOFT),
            ("BOX", (0, 0), (-1, -1), 0.6, _RULE),
        ]

        for r_idx, ev in enumerate(evaluations, start=1):
            st_raw = str(ev.get("status", "unknown")).upper()
            st_fg, st_bg = _status_colors(st_raw)
            citation = ev.get("citation") or f"{trial.nct_id} | #{ev.get('criterion_index', r_idx)}"
            criterion_cell = [
                Paragraph(_safe_text(ev.get("criterion_text", ""), max_len=500), styles["body"]),
                Paragraph(f"{_safe_text(citation)}", styles["mono"]),
            ]
            rationale_html = _safe_text(ev.get("rationale", ""), max_len=420)
            if ev.get("missing_lab"):
                rationale_html += (
                    f"<br/><font color='#9a5b00'><b>Missing lab:</b> "
                    f"{_safe_text(ev['missing_lab'])}</font>"
                )
            rows.append(
                [
                    Paragraph(str(ev.get("criterion_index", r_idx)), styles["mono"]),
                    criterion_cell,
                    Paragraph(
                        f"<font color='{st_fg.hexval()}'><b>{_safe_text(st_raw.replace('_', ' '))}</b></font>",
                        ParagraphStyle("tm_st", parent=styles["body"], fontSize=6.8, alignment=1),
                    ),
                    Paragraph(
                        _safe_text(str(ev.get("evaluation_method", "rule")).upper()),
                        ParagraphStyle("tm_mt", parent=styles["mono"], alignment=1),
                    ),
                    Paragraph(rationale_html, styles["body"]),
                ]
            )
            row_style_cmds.append(("BACKGROUND", (2, r_idx), (2, r_idx), st_bg))
            if r_idx % 2 == 0:
                for c_idx in (0, 1, 3, 4):
                    row_style_cmds.append(
                        ("BACKGROUND", (c_idx, r_idx), (c_idx, r_idx), colors.HexColor("#faf9f6"))
                    )

        crit_tbl = Table(
            rows,
            colWidths=[
                usable_width * 0.05,
                usable_width * 0.39,
                usable_width * 0.12,
                usable_width * 0.10,
                usable_width * 0.34,
            ],
            repeatRows=1,
            splitByRow=1,
        )
        crit_tbl.setStyle(TableStyle(row_style_cmds))
        story.append(crit_tbl)

    # 7) Agent Tool-Call Trace Summary (AC-13)
    if tool_trace:
        trace_block: list[Any] = [
            Spacer(1, 3.5 * mm),
            HRFlowable(width="100%", thickness=0.5, color=_RULE_SOFT, spaceAfter=2),
            Paragraph("Agent Tool-Call Trace (Audit Summary - AC-13)", styles["section"]),
        ]
        trace_rows: list[list[Any]] = [
            [
                Paragraph("STEP", styles["th"]),
                Paragraph("TOOL", styles["th"]),
                Paragraph("MS", styles["th"]),
                Paragraph("OUTPUT SUMMARY", styles["th"]),
            ]
        ]
        for step in tool_trace:
            out_txt = _safe_text(step.get("output_summary", ""), max_len=240)
            if step.get("error"):
                out_txt += f"<br/><font color='#b42318'><b>Error:</b> {_safe_text(step['error'])}</font>"
            trace_rows.append(
                [
                    Paragraph(str(step.get("step", "")), styles["mono"]),
                    Paragraph(f"<b>{_safe_text(step.get('tool_name', ''))}</b>", styles["mono"]),
                    Paragraph(f"{float(step.get('duration_ms') or 0):.1f}", styles["mono"]),
                    Paragraph(out_txt, styles["body"]),
                ]
            )
        trace_tbl = Table(
            trace_rows,
            colWidths=[
                usable_width * 0.07,
                usable_width * 0.22,
                usable_width * 0.09,
                usable_width * 0.62,
            ],
            repeatRows=1,
        )
        trace_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), _WELL),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.7, _RULE),
                    ("GRID", (0, 0), (-1, -1), 0.35, _RULE_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.5, _RULE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        trace_block.append(trace_tbl)
        story.append(KeepTogether(trace_block))

    # Optional note if coordinator notes exist on linked referral
    if referral and referral.coordinator_notes:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("Coordinator / Reviewer Notes", styles["section"]))
        story.append(Paragraph(_safe_text(referral.coordinator_notes, max_len=1000), styles["body"]))

    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()
