"""Secure downloadable complaint reports (printable HTML/PDF & CSV export)."""
from __future__ import annotations

import csv
import html
import io
from datetime import datetime, timezone
from typing import Iterable, List

from backend.models import Complaint, ComplaintTimeline


def _esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return "—"
    return dt.strftime("%d %b %Y, %H:%M UTC")


def build_complaint_html_report(
    complaint: Complaint,
    timeline: List[ComplaintTimeline],
    requester_role: str,
    hide_identity: bool,
) -> str:
    """Generate a dignified, print-ready HTML grievance dossier (printable as PDF)."""
    student_display = (
        "Anonymous Reporter (Identity Protected)"
        if hide_identity
        else f"{complaint.student.full_name} ({complaint.student.register_number or 'Student'})"
    )
    dept_name = complaint.assigned_authority.name if complaint.assigned_authority else "Pending Assignment"
    demo_banner = (
        '<div class="demo-banner">DEMONSTRATION RECORD — Sample data for portal demonstration only.</div>'
        if complaint.is_demo
        else ""
    )

    timeline_rows = []
    for entry in timeline:
        timeline_rows.append(
            f"""
            <tr>
              <td>{_esc(_fmt_dt(entry.created_at))}</td>
              <td><span class="pill">{_esc(entry.status)}</span></td>
              <td><strong>{_esc(entry.action_title)}</strong><br><span class="muted">{_esc(entry.note)}</span></td>
              <td>{_esc(entry.actor_label)}</td>
            </tr>
            """
        )

    evidence_rows = []
    for ev in complaint.evidence_files:
        evidence_rows.append(
            f"<li>{_esc(ev.original_filename)} <span class='muted'>({ev.size_bytes // 1024 or 1} KB • SHA-256: {_esc(ev.sha256_hash[:12])}...)</span></li>"
        )
    evidence_html = "<ul>" + "".join(evidence_rows) + "</ul>" if evidence_rows else "<p class='muted'>No supporting files attached.</p>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Justice Campus Report — {_esc(complaint.complaint_code)}</title>
<style>
  body {{ font-family: "Segoe UI", system-ui, sans-serif; background: #f7f5f0; color: #1f2124; margin: 0; padding: 32px; }}
  .sheet {{ max-width: 820px; margin: 0 auto; background: #fcfbf8; border: 1px solid #dfd7ce; border-top: 6px solid #1f2124; padding: 36px 40px; }}
  .header {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #dfd7ce; padding-bottom: 18px; margin-bottom: 22px; }}
  .brand {{ font-family: Georgia, serif; font-size: 22px; letter-spacing: 0.08em; color: #1f2124; }}
  .tagline {{ color: #8c7e72; font-size: 12px; margin-top: 4px; }}
  .code {{ font-family: Consolas, monospace; font-size: 16px; font-weight: 700; color: #9a7b43; }}
  .demo-banner {{ background: #f5eedb; border: 1px solid #c9ac74; color: #6e5525; padding: 8px 12px; font-size: 12px; margin-bottom: 18px; font-weight: 600; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px 24px; margin-bottom: 22px; }}
  .field label {{ display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: #6b6056; margin-bottom: 2px; }}
  .field .val {{ font-size: 14px; font-weight: 600; color: #1f2124; }}
  h2 {{ font-family: Georgia, serif; font-size: 16px; border-bottom: 1px solid #dfd7ce; padding-bottom: 6px; margin: 22px 0 10px; }}
  p {{ line-height: 1.55; font-size: 14px; }}
  .muted {{ color: #6b6056; font-size: 12px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }}
  th, td {{ border-bottom: 1px solid #dfd7ce; padding: 9px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #efece4; font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: #6b6056; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; background: #efece4; color: #1f2124; font-size: 11px; font-weight: 600; }}
  .footer {{ margin-top: 28px; padding-top: 12px; border-top: 1px solid #dfd7ce; font-size: 11px; color: #6b6056; display: flex; justify-content: space-between; }}
  .print-btn {{ background: #1f2124; color: #f7f5f0; border: 0; padding: 8px 16px; border-radius: 4px; cursor: pointer; font-size: 12px; margin-bottom: 16px; }}
  @media print {{ .print-btn {{ display: none; }} body {{ background: #fff; padding: 0; }} .sheet {{ border: none; }} }}
</style>
</head>
<body>
<div class="sheet">
  <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  {demo_banner}
  <div class="header">
    <div>
      <div class="brand">JUSTICE CAMPUS</div>
      <div class="tagline">Your Voice, Our Responsibility. • Official Grievance Report</div>
    </div>
    <div style="text-align:right">
      <div class="code">{_esc(complaint.complaint_code)}</div>
      <div class="muted">Generated {_esc(_fmt_dt(datetime.now(timezone.utc)))}</div>
    </div>
  </div>

  <div class="grid">
    <div class="field"><label>Title</label><div class="val">{_esc(complaint.title)}</div></div>
    <div class="field"><label>Current Status</label><div class="val">{_esc(complaint.status)}{' • ESCALATED' if complaint.is_escalated else ''}</div></div>
    <div class="field"><label>Category</label><div class="val">{_esc(complaint.category)}</div></div>
    <div class="field"><label>Priority</label><div class="val">{_esc(complaint.priority)}</div></div>
    <div class="field"><label>Submitted By</label><div class="val">{_esc(student_display)}</div></div>
    <div class="field"><label>Assigned Authority</label><div class="val">{_esc(dept_name)}</div></div>
    <div class="field"><label>Location</label><div class="val">{_esc(complaint.location or 'Not specified')}</div></div>
    <div class="field"><label>Submitted On</label><div class="val">{_esc(_fmt_dt(complaint.created_at))}</div></div>
  </div>

  <h2>Grievance Description</h2>
  <p>{_esc(complaint.description).replace(chr(10), '<br>')}</p>

  <h2>Supporting Evidence</h2>
  {evidence_html}

  <h2>Action Timeline</h2>
  <table>
    <thead><tr><th>Date & Time</th><th>Status</th><th>Action & Remarks</th><th>Actor</th></tr></thead>
    <tbody>{''.join(timeline_rows)}</tbody>
  </table>

  {f'<h2>Resolution Notes</h2><p>{_esc(complaint.resolution_notes)}</p>' if complaint.resolution_notes else ''}

  <div class="footer">
    <span>Confidential — Prepared for authorized {_esc(requester_role)} access only.</span>
    <span>Team Justice Minds • Justice Campus</span>
  </div>
</div>
</body>
</html>"""


def _csv_safe(value: object) -> str:
    """Neutralize spreadsheet formula injection in exported CSV cells."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def build_complaints_csv(complaints: Iterable[Complaint]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Complaint ID",
        "Demo Data",
        "Title",
        "Category",
        "Priority",
        "Status",
        "Escalated",
        "Anonymous",
        "Reporter",
        "Assigned Authority",
        "Submitted At (UTC)",
        "Resolved At (UTC)",
    ])
    for c in complaints:
        reporter = "Anonymous" if c.is_anonymous else (c.student.full_name if c.student else "Unknown")
        authority = c.assigned_authority.name if c.assigned_authority else "Unassigned"
        writer.writerow([
            _csv_safe(c.complaint_code),
            "YES" if c.is_demo else "NO",
            _csv_safe(c.title),
            _csv_safe(c.category),
            _csv_safe(c.priority),
            _csv_safe(c.status),
            "YES" if c.is_escalated else "NO",
            "YES" if c.is_anonymous else "NO",
            _csv_safe(reporter),
            _csv_safe(authority),
            _csv_safe(c.created_at.isoformat() if c.created_at else ""),
            _csv_safe(c.resolved_at.isoformat() if c.resolved_at else ""),
        ])
    return buf.getvalue()
