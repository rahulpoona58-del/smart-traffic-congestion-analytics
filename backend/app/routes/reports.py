import io
import json
import logging
import os
import time
import pandas as pd
from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.database import db
from app.auth import role_required

logger = logging.getLogger("traffic.reports")

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")

_SCOPE_DAYS = {
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
}


@reports_bp.route("", methods=["GET"])
@jwt_required()
@role_required("owner")
def list_reports():
    query = """
        SELECT r.id, r.user_id, u.name, r.title, r.type, r.filepath, r.created_at
        FROM reports r
        LEFT JOIN users u ON r.user_id = u.id
        ORDER BY r.created_at DESC
        LIMIT 50
    """
    rows = db.execute_query(query, fetch=True)

    reports = [
        {
            "id": r[0],
            "user_id": r[1],
            "author": r[2] or "System Agent",
            "title": r[3],
            "type": r[4],
            "filepath": r[5],
            "created_at": r[6].isoformat() if r[6] else None,
        }
        for r in rows
    ]

    return jsonify(reports), 200


@reports_bp.route("/generate", methods=["POST"])
@jwt_required()
@role_required("owner")
def generate_report():
    user = get_jwt_identity()
    if isinstance(user, str):
        user = json.loads(user)
    user_id = user.get("id")

    data = request.get_json() or {}
    report_type = data.get("type", "daily")
    if report_type not in _SCOPE_DAYS:
        return jsonify({"msg": "Invalid report type"}), 400

    days = _SCOPE_DAYS[report_type]
    title = f"Smart City Traffic - {report_type.capitalize()} Audit"
    filename = f"traffic_report_{report_type}_{int(time.time())}.pdf"

    reports_dir = os.path.join(os.getcwd(), "reports")
    os.makedirs(reports_dir, exist_ok=True)
    filepath = os.path.join(reports_dir, filename)

    stats_rows = db.execute_query(
        """
        SELECT
            COUNT(DISTINCT camera_id),
            ROUND(AVG(congestion_score), 2),
            ROUND(MAX(congestion_score), 2),
            SUM(vehicle_count),
            ROUND(AVG(average_speed), 1)
        FROM traffic_data
        WHERE timestamp >= NOW() - MAKE_INTERVAL(days => %s)
        """,
        (days,),
        fetch=True,
    )
    total_juncs, avg_dens, max_dens, total_veh, avg_speed = stats_rows[0] if stats_rows else (0, 0.0, 0.0, 0, 0.0)
    total_juncs = total_juncs or 0
    avg_dens = float(avg_dens) if avg_dens is not None else 0.0
    max_dens = float(max_dens) if max_dens is not None else 0.0
    total_veh = int(total_veh) if total_veh is not None else 0
    avg_speed = float(avg_speed) if avg_speed is not None else 0.0

    splits_rows = db.execute_query(
        """
        SELECT
            COALESCE(SUM(car_count), 0),
            COALESCE(SUM(bike_count), 0),
            COALESCE(SUM(bus_count), 0),
            COALESCE(SUM(truck_count), 0),
            COALESCE(SUM(auto_rickshaw_count), 0)
        FROM traffic_data
        WHERE timestamp >= NOW() - MAKE_INTERVAL(days => %s)
        """,
        (days,),
        fetch=True,
    )
    cars, bikes, buses, trucks, rickshaws = splits_rows[0] if splits_rows else (0, 0, 0, 0, 0)

    alert_rows = db.execute_query(
        """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (WHERE severity = 'critical')
        FROM alerts
        WHERE timestamp >= NOW() - MAKE_INTERVAL(days => %s)
        """,
        (days,),
        fetch=True,
    )
    incidents, critical_incidents = alert_rows[0] if alert_rows else (0, 0)

    if HAS_REPORTLAB:
        try:
            doc = SimpleDocTemplate(
                filepath, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
            )
            styles = getSampleStyleSheet()

            title_style = ParagraphStyle(
                "ReportTitle",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=24,
                leading=28,
                textColor=colors.HexColor("#0F172A"),
                spaceAfter=15,
            )
            sub_style = ParagraphStyle(
                "ReportSubtitle",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=11,
                textColor=colors.HexColor("#64748B"),
                spaceAfter=25,
            )
            h2_style = ParagraphStyle(
                "Heading2",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=15,
                leading=18,
                textColor=colors.HexColor("#1E293B"),
                spaceBefore=15,
                spaceAfter=10,
            )
            body_style = ParagraphStyle(
                "Body",
                parent=styles["BodyText"],
                fontName="Helvetica",
                fontSize=10.5,
                leading=15,
                textColor=colors.HexColor("#334155"),
                spaceAfter=10,
            )

            story = [
                Paragraph(title, title_style),
                Paragraph(f"Generated by: {user.get('name')} | Scope: Last {days} day(s)", sub_style),
                Spacer(1, 10),
                Paragraph("1. Executive Summary", h2_style),
                Paragraph(
                    f"During the analyzed {report_type} period, the platform recorded data across <b>{total_juncs} junctions</b>. "
                    f"Average traffic density was <b>{avg_dens}%</b>, peaking at <b>{max_dens}%</b>. "
                    f"An aggregate total of <b>{total_veh:,} vehicles</b> were logged at an average speed of <b>{avg_speed} km/h</b>. "
                    f"Alerts recorded: <b>{incidents}</b> (<b>{critical_incidents} critical</b>).",
                    body_style,
                ),
                Spacer(1, 12),
                Paragraph("2. Performance Aggregates Matrix", h2_style),
            ]

            matrix_data = [
                ["KPI Metrics Description", "Measured Value"],
                ["Active Monitored Junctions", f"{total_juncs} nodes"],
                ["Average Traffic Flow Density", f"{avg_dens}%"],
                ["Peak Flow Bottleneck Density", f"{max_dens}%"],
                ["Average Network Flow Velocity", f"{avg_speed} km/h"],
                ["Total Incidents Flagged", f"{incidents} incidents"],
                ["Critical Safety Alerts Logged", f"{critical_incidents} events"],
            ]
            t1 = Table(matrix_data, colWidths=[280, 200])
            t1.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]))
            story.extend([t1, Spacer(1, 18), Paragraph("3. Vehicle Distribution Audit", h2_style)])

            total_sum = max(1, cars + bikes + buses + trucks + rickshaws)
            comp_data = [
                ["Vehicle Classification", "Total Detections Count", "Percentage Split"],
                ["Passenger Cars", f"{cars:,}", f"{round(cars / total_sum * 100, 1)}%"],
                ["Two-Wheelers (Bikes)", f"{bikes:,}", f"{round(bikes / total_sum * 100, 1)}%"],
                ["City Buses", f"{buses:,}", f"{round(buses / total_sum * 100, 1)}%"],
                ["Commercial Trucks", f"{trucks:,}", f"{round(trucks / total_sum * 100, 1)}%"],
                ["Auto-rickshaws", f"{rickshaws:,}", f"{round(rickshaws / total_sum * 100, 1)}%"],
            ]
            t2 = Table(comp_data, colWidths=[180, 150, 150])
            t2.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (2, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (2, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            story.extend([
                t2,
                Spacer(1, 20),
                Paragraph(
                    "<i>Generated by Smart Traffic Congestion Analytics Platform (TRAFFIC.AI).</i>",
                    ParagraphStyle("Foot", parent=styles["Italic"], fontSize=8.5, textColor=colors.HexColor("#94A3B8")),
                ),
            ])

            doc.build(story)
            logger.info("ReportLab compiled PDF at %s", filepath)
        except Exception as e:
            logger.warning("ReportLab PDF build failed (%s); writing fallback PDF.", e)
            _write_fallback_pdf(filepath, title, report_type, total_juncs, avg_dens, max_dens, total_veh)
    else:
        _write_fallback_pdf(filepath, title, report_type, total_juncs, avg_dens, max_dens, total_veh)

    rows = db.execute_query(
        "INSERT INTO reports (user_id, title, type, filepath) VALUES (%s, %s, %s, %s) RETURNING id",
        (user_id, title, report_type, filepath),
        fetch=True,
    )
    report_id = rows[0][0] if rows else 0

    return jsonify({
        "msg": "Report generated successfully",
        "report_id": report_id,
        "filename": filename,
    }), 201


@reports_bp.route("/export", methods=["GET"])
@jwt_required()
def export_report_file():
    scope = request.args.get("scope", "daily")
    export_format = request.args.get("format", "excel")

    if scope not in _SCOPE_DAYS:
        return jsonify({"msg": "Invalid scope parameter"}), 400
    days = _SCOPE_DAYS[scope]

    rows = db.execute_query(
        """
        SELECT
            td.timestamp, c.name AS camera_name, c.zone,
            td.vehicle_count, td.car_count, td.bike_count,
            td.bus_count, td.truck_count, td.auto_rickshaw_count,
            td.congestion_score, td.average_speed, td.incident_flag
        FROM traffic_data td
        JOIN cameras c ON td.camera_id = c.id
        WHERE td.timestamp >= NOW() - MAKE_INTERVAL(days => %s)
        ORDER BY td.timestamp DESC
        LIMIT 5000
        """,
        (days,),
        fetch=True,
    )

    columns = [
        "Timestamp", "Junction Node", "Zone", "Vehicle Count",
        "Cars", "Bikes", "Buses", "Trucks", "Auto-rickshaws",
        "Congestion Score (%)", "Average Speed (km/h)", "Incident Flag",
    ]
    df_logs = pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=columns)
    if not df_logs.empty:
        df_logs["Timestamp"] = df_logs["Timestamp"].apply(lambda t: t.strftime("%Y-%m-%d %H:%M:%S") if t else "")

    if export_format == "csv":
        csv_buffer = io.BytesIO()
        df_logs.to_csv(csv_buffer, index=False, encoding="utf-8")
        csv_buffer.seek(0)
        return send_file(
            csv_buffer,
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"smart_traffic_telemetry_{scope}.csv",
        )

    if export_format == "excel":
        cam_rows = db.execute_query(
            "SELECT name, location, zone, status, ip_address, uptime FROM cameras ORDER BY id ASC",
            fetch=True,
        )
        cam_cols = ["Junction Node", "Location Sector", "Zone", "Status", "IP Address", "Uptime (%)"]
        df_cams = pd.DataFrame(cam_rows, columns=cam_cols) if cam_rows else pd.DataFrame(columns=cam_cols)

        alert_rows = db.execute_query(
            """
            SELECT c.name, a.type, a.description, a.severity, a.status, a.timestamp
            FROM alerts a
            JOIN cameras c ON a.camera_id = c.id
            WHERE a.timestamp >= NOW() - MAKE_INTERVAL(days => %s)
            ORDER BY a.timestamp DESC
            """,
            (days,),
            fetch=True,
        )
        alert_cols = ["Junction Node", "Alert Type", "Incident Description", "Severity", "Status", "Timestamp"]
        df_alerts = pd.DataFrame(alert_rows, columns=alert_cols) if alert_rows else pd.DataFrame(columns=alert_cols)
        if not df_alerts.empty:
            df_alerts["Timestamp"] = df_alerts["Timestamp"].apply(lambda t: t.strftime("%Y-%m-%d %H:%M:%S") if t else "")

        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
            df_logs.to_excel(writer, sheet_name="Telemetry Logs", index=False)
            df_cams.to_excel(writer, sheet_name="Surveillance Nodes", index=False)
            df_alerts.to_excel(writer, sheet_name="Alarms History", index=False)

        excel_buffer.seek(0)
        return send_file(
            excel_buffer,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=f"smart_traffic_audit_{scope}.xlsx",
        )

    return jsonify({"msg": "Unsupported format option"}), 400


@reports_bp.route("/download/<int:report_id>", methods=["GET"])
@jwt_required()
@role_required("owner")
def download_report(report_id):
    rows = db.execute_query("SELECT filepath, title FROM reports WHERE id = %s", (report_id,), fetch=True)
    if not rows:
        return jsonify({"msg": "Report not found"}), 404

    filepath, _ = rows[0]
    if not filepath or not os.path.exists(filepath):
        return jsonify({"msg": "Physical report PDF file missing from disk"}), 410

    return send_file(
        filepath,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=os.path.basename(filepath),
    )


def _write_fallback_pdf(filepath, title, r_type, juncs, avg_d, max_d, vehicles):
    pdf_content = (
        "%PDF-1.4\n"
        "1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n"
        "2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj\n"
        "3 0 obj <</Type/Page/Parent 2 0 R/Resources<<>>/Contents 4 0 R>> endobj\n"
        "4 0 obj <</Length 220>> stream\n"
        f"BT /F1 18 Tf 50 700 Td ({title}) Tj\n"
        f"0 -40 Td /F1 12 Tf (Report Scope: {r_type}) Tj\n"
        f"0 -30 Td (Monitored Nodes: {juncs} nodes) Tj\n"
        f"0 -20 Td (Average Congestion: {avg_d} percent) Tj\n"
        f"0 -20 Td (Max Congestion Bottleneck: {max_d} percent) Tj\n"
        f"0 -20 Td (Total Vehicles: {vehicles} count) Tj\n"
        "ET\n"
        "endstream\n"
        "endobj\n"
        "xref\n"
        "0 5\n"
        "0000000000 65535 f\n"
        "0000000009 00000 n\n"
        "0000000056 00000 n\n"
        "0000000111 00000 n\n"
        "0000000186 00000 n\n"
        "trailer <</Size 5/Root 1 0 R>>\n"
        "startxref\n"
        "420\n"
        "%%EOF"
    )
    with open(filepath, "wb") as f:
        f.write(pdf_content.encode("latin1"))
    logger.info("Fallback PDF written to %s", filepath)
