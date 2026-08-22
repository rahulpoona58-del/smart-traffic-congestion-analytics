import os
import time
import io
import pandas as pd
from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.database import db
from app.auth import role_required

# ReportLab libraries for professional PDF generation
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")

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
    
    reports = []
    for r in rows:
        reports.append({
            "id": r[0],
            "user_id": r[1],
            "author": r[2] or "System Agent",
            "title": r[3],
            "type": r[4],
            "filepath": r[5],
            "created_at": r[6].isoformat() if r[6] else None
        })
        
    return jsonify(reports), 200

@reports_bp.route("/generate", methods=["POST"])
@jwt_required()
@role_required("owner")
def generate_report():
    user = get_jwt_identity()
    if isinstance(user, str):
        import json
        user = json.loads(user)
    user_id = user.get("id")
    
    data = request.get_json() or {}
    report_type = data.get("type", "daily") # 'daily', 'weekly', 'monthly'
    
    if report_type not in ["daily", "weekly", "monthly"]:
        return jsonify({"msg": "Invalid report type"}), 400

    interval_sql = {
        "daily": "1 day",
        "weekly": "7 days",
        "monthly": "30 days"
    }.get(report_type)

    title = f"Smart City Traffic - {report_type.capitalize()} Audit"
    filename = f"traffic_report_{report_type}_{int(time.time())}.pdf"
    
    reports_dir = os.path.join(os.getcwd(), 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    filepath = os.path.join(reports_dir, filename)

    # 1. Database aggregations
    stats_query = f"""
        SELECT 
            COUNT(DISTINCT camera_id) AS total_monitored_junctions,
            ROUND(AVG(congestion_score), 2) AS avg_density,
            ROUND(MAX(congestion_score), 2) AS max_density,
            SUM(vehicle_count) AS total_vehicles,
            ROUND(AVG(average_speed), 1) AS avg_speed
        FROM traffic_data
        WHERE timestamp >= NOW() - INTERVAL '{interval_sql}'
    """
    stats_rows = db.execute_query(stats_query, fetch=True)
    total_juncs, avg_dens, max_dens, total_veh, avg_speed = stats_rows[0] if stats_rows else (0, 0.0, 0.0, 0, 50.0)
    
    total_juncs = total_juncs or 0
    avg_dens = float(avg_dens) if avg_dens is not None else 0.0
    max_dens = float(max_dens) if max_dens is not None else 0.0
    total_veh = int(total_veh) if total_veh is not None else 0
    avg_speed = float(avg_speed) if avg_speed is not None else 50.0

    # Fetch vehicle type splits
    splits_query = f"""
        SELECT 
            COALESCE(SUM(car_count), 0) as car,
            COALESCE(SUM(bike_count), 0) as bike,
            COALESCE(SUM(bus_count), 0) as bus,
            COALESCE(SUM(truck_count), 0) as truck,
            COALESCE(SUM(auto_rickshaw_count), 0) as rickshaw
        FROM traffic_data
        WHERE timestamp >= NOW() - INTERVAL '{interval_sql}'
    """
    splits_rows = db.execute_query(splits_query, fetch=True)
    cars, bikes, buses, trucks, rickshaws = splits_rows[0] if splits_rows else (0, 0, 0, 0, 0)
    
    # Resolve alerts count
    alert_query = f"""
        SELECT 
            COUNT(*), 
            COUNT(*) FILTER (WHERE severity = 'critical')
        FROM alerts
        WHERE timestamp >= NOW() - INTERVAL '{interval_sql}'
    """
    alert_rows = db.execute_query(alert_query, fetch=True)
    incidents, critical_incidents = alert_rows[0] if alert_rows else (0, 0)

    # 2. Compile PDF
    if HAS_REPORTLAB:
        try:
            doc = SimpleDocTemplate(filepath, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
            styles = getSampleStyleSheet()
            
            title_style = ParagraphStyle(
                'ReportTitle',
                parent=styles['Heading1'],
                fontName='Helvetica-Bold',
                fontSize=24,
                leading=28,
                textColor=colors.HexColor('#0F172A'),
                spaceAfter=15
            )
            
            sub_style = ParagraphStyle(
                'ReportSubtitle',
                parent=styles['Normal'],
                fontName='Helvetica',
                fontSize=11,
                textColor=colors.HexColor('#64748B'),
                spaceAfter=25
            )
            
            h2_style = ParagraphStyle(
                'Heading2',
                parent=styles['Heading2'],
                fontName='Helvetica-Bold',
                fontSize=15,
                leading=18,
                textColor=colors.HexColor('#1E293B'),
                spaceBefore=15,
                spaceAfter=10
            )
            
            body_style = ParagraphStyle(
                'Body',
                parent=styles['BodyText'],
                fontName='Helvetica',
                fontSize=10.5,
                leading=15,
                textColor=colors.HexColor('#334155'),
                spaceAfter=10
            )

            story = []
            
            story.append(Paragraph(title, title_style))
            story.append(Paragraph(f"Generated by: {user.get('name')} | Scope: Last {interval_sql} | System Status: Production-Ready", sub_style))
            story.append(Spacer(1, 10))

            story.append(Paragraph("1. Executive Summary", h2_style))
            summary_p = (
                f"During the analyzed {report_type} period, the platform monitored a total of <b>{total_juncs} active junctions</b>. "
                f"The overall traffic density maintained a stable running average of <b>{avg_dens}%</b>, peaking at a maximum bottleneck "
                f"density score of <b>{max_dens}%</b>. An aggregate total of <b>{total_veh:,} vehicles</b> traversed the grid lines "
                f"at an average network flow speed of <b>{avg_speed} km/h</b>. Incident detection triggers flagged <b>{incidents} alerts</b> (<b>{critical_incidents} of critical severity</b>)."
            )
            story.append(Paragraph(summary_p, body_style))
            story.append(Spacer(1, 12))

            story.append(Paragraph("2. Performance Aggregates Matrix", h2_style))
            matrix_data = [
                ["KPI Metrics Description", "Measured Value"],
                ["Total Active Monitored Junctions", f"{total_juncs} nodes"],
                ["Average Traffic Flow Density", f"{avg_dens}%"],
                ["Peak Flow Bottleneck Density", f"{max_dens}%"],
                ["Average Network Flow Velocity", f"{avg_speed} km/h"],
                ["Total Dynamic Incidents Flagged", f"{incidents} incidents"],
                ["Critical Safety Alerts Logged", f"{critical_incidents} events"]
            ]
            
            t1 = Table(matrix_data, colWidths=[280, 200])
            t1.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#0F172A')),
                ('TEXTCOLOR', (0, 0), (1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F8FAFC')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')]),
                ('PADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(t1)
            story.append(Spacer(1, 18))

            story.append(Paragraph("3. Vehicle Distribution Audit", h2_style))
            total_sum = max(1, cars + bikes + buses + trucks + rickshaws)
            comp_data = [
                ["Vehicle Classification", "Total Detections count", "Percentage Split"],
                ["Passenger Cars", f"{cars:,}", f"{round(cars/total_sum*100, 1)}%"],
                ["Two-Wheelers (Bikes)", f"{bikes:,}", f"{round(bikes/total_sum*100, 1)}%"],
                ["City Buses", f"{buses:,}", f"{round(buses/total_sum*100, 1)}%"],
                ["Commercial Trucks", f"{trucks:,}", f"{round(trucks/total_sum*100, 1)}%"],
                ["Auto-rickshaws", f"{rickshaws:,}", f"{round(rickshaws/total_sum*100, 1)}%"],
            ]
            t2 = Table(comp_data, colWidths=[180, 150, 150])
            t2.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (2, 0), colors.HexColor('#1E293B')),
                ('TEXTCOLOR', (0, 0), (2, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F1F5F9')]),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(t2)
            story.append(Spacer(1, 20))
            
            story.append(Paragraph("<i>Authorized by Department of Transportation Traffic Control Center. Platform running in Smart-Grid Enterprise mode.</i>", ParagraphStyle('Foot', parent=styles['Italic'], fontSize=8.5, textColor=colors.HexColor('#94A3B8'))))

            doc.build(story)
            print(f"ReportLab successfully built PDF at {filepath}")
        except Exception as e:
            print(f"PDF creation failure: {e}. Writing mock text PDF.")
            _write_mock_pdf(filepath, title, report_type, total_juncs, avg_dens, max_dens, total_veh)
    else:
        _write_mock_pdf(filepath, title, report_type, total_juncs, avg_dens, max_dens, total_veh)

    # 3. Log report in database
    insert_report = """
        INSERT INTO reports (user_id, title, type, filepath)
        VALUES (%s, %s, %s, %s) RETURNING id
    """
    rows = db.execute_query(insert_report, (user_id, title, report_type, filepath), fetch=True)
    report_id = rows[0][0] if rows else 0

    return jsonify({
        "msg": "Report generated successfully",
        "report_id": report_id,
        "filename": filename
    }), 201

@reports_bp.route("/export", methods=["GET"])
@jwt_required()
def export_report_file():
    """
    Enterprise Tri-Format Exporter Endpoint.
    Dynamically generates Excel or CSV representation of the requested report scope
    and returns a direct binary download buffer.
    """
    scope = request.args.get("scope", "daily") # daily, weekly, monthly
    export_format = request.args.get("format", "excel") # excel, csv
    
    if scope not in ["daily", "weekly", "monthly"]:
        return jsonify({"msg": "Invalid scope parameter"}), 400
        
    interval_sql = {
        "daily": "1 day",
        "weekly": "7 days",
        "monthly": "30 days"
    }.get(scope)
    
    # 1. Fetch historical analytics telemetry logs
    logs_query = f"""
        SELECT 
            td.timestamp,
            c.name AS camera_name,
            c.zone,
            td.vehicle_count,
            td.car_count,
            td.bike_count,
            td.bus_count,
            td.truck_count,
            td.auto_rickshaw_count,
            td.congestion_score,
            td.average_speed,
            td.incident_flag
        FROM traffic_data td
        JOIN cameras c ON td.camera_id = c.id
        WHERE td.timestamp >= NOW() - INTERVAL '{interval_sql}'
        ORDER BY td.timestamp DESC
        LIMIT 5000 -- safeguard to prevent memory flooding in excel downloads
    """
    rows = db.execute_query(logs_query, fetch=True)
    
    # Construct Pandas DataFrame
    columns = [
        "Timestamp", "Junction Node", "Zone", "Vehicle Count", 
        "Cars", "Bikes", "Buses", "Trucks", "Auto-rickshaws", 
        "Congestion Score (%)", "Average Speed (km/h)", "Incident Flag"
    ]
    df_logs = pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=columns)
    
    # Add custom string conversions
    if not df_logs.empty:
        df_logs["Timestamp"] = df_logs["Timestamp"].apply(lambda t: t.strftime("%Y-%m-%d %H:%M:%S") if t else "")

    if export_format == "csv":
        # Stream CSV attachment
        csv_buffer = io.BytesIO()
        df_logs.to_csv(csv_buffer, index=False, encoding="utf-8")
        csv_buffer.seek(0)
        
        return send_file(
            csv_buffer,
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"smart_traffic_telemetry_{scope}.csv"
        )
        
    elif export_format == "excel":
        # Stream Excel attachment with multi-sheets
        # Query camera health lists
        cam_query = """
            SELECT name, location, zone, status, ip_address, uptime 
            FROM cameras 
            ORDER BY id ASC
        """
        cam_rows = db.execute_query(cam_query, fetch=True)
        cam_cols = ["Junction Node", "Location Sector", "Zone", "Status", "IP Address", "Uptime (%)"]
        df_cams = pd.DataFrame(cam_rows, columns=cam_cols) if cam_rows else pd.DataFrame(columns=cam_cols)
        
        # Query alert list
        alert_query = f"""
            SELECT c.name, a.type, a.description, a.severity, a.status, a.timestamp 
            FROM alerts a
            JOIN cameras c ON a.camera_id = c.id
            WHERE a.timestamp >= NOW() - INTERVAL '{interval_sql}'
            ORDER BY a.timestamp DESC
        """
        alert_rows = db.execute_query(alert_query, fetch=True)
        alert_cols = ["Junction Node", "Alert Type", "Incident Description", "Severity", "Status", "Timestamp"]
        df_alerts = pd.DataFrame(alert_rows, columns=alert_cols) if alert_rows else pd.DataFrame(columns=alert_cols)
        if not df_alerts.empty:
            df_alerts["Timestamp"] = df_alerts["Timestamp"].apply(lambda t: t.strftime("%Y-%m-%d %H:%M:%S") if t else "")

        # Write multi-sheets to openpyxl byte buffer
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
            df_logs.to_excel(writer, sheet_name="Telemetry logs", index=False)
            df_cams.to_excel(writer, sheet_name="surveillance Nodes", index=False)
            df_alerts.to_excel(writer, sheet_name="Alarms History", index=False)
            
        excel_buffer.seek(0)
        return send_file(
            excel_buffer,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=f"smart_traffic_audit_{scope}.xlsx"
        )
        
    return jsonify({"msg": "Unsupported format option"}), 400

@reports_bp.route("/download/<int:report_id>", methods=["GET"])
@jwt_required()
@role_required("owner")
def download_report(report_id):
    query = "SELECT filepath, title FROM reports WHERE id = %s"
    rows = db.execute_query(query, (report_id,), fetch=True)
    
    if not rows:
        return jsonify({"msg": "Report not found"}), 404
        
    filepath, title = rows[0]
    
    if not os.path.exists(filepath):
        return jsonify({"msg": "Physical report PDF file missing from disk"}), 410
        
    return send_file(
        filepath,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=os.path.basename(filepath)
    )

def _write_mock_pdf(filepath, title, r_type, juncs, avg_d, max_d, vehicles):
    pdf_content = (
        f"%PDF-1.4\n"
        f"1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n"
        f"2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj\n"
        f"3 0 obj <</Type/Page/Parent 2 0 R/Resources<<>>/Contents 4 0 R>> endobj\n"
        f"4 0 obj <</Length 150>> stream\n"
        f"BT /F1 18 Tf 50 700 Td ({title}) Tj\n"
        f"0 -40 Td /F1 12 Tf (Report Scope: {r_type}) Tj\n"
        f"0 -30 Td (Monitored Nodes: {juncs} nodes) Tj\n"
        f"0 -20 Td (Average Congestion: {avg_d} percent) Tj\n"
        f"0 -20 Td (Max Congestion Bottleneck: {max_d} percent) Tj\n"
        f"0 -20 Td (Total Vehicles: {vehicles} count) Tj\n"
        f"ET\n"
        f"endstream\n"
        f"endobj\n"
        f"xref\n"
        f"0 5\n"
        f"0000000000 65535 f\n"
        f"0000000009 00000 n\n"
        f"0000000056 00000 n\n"
        f"0000000111 00000 n\n"
        f"0000000186 00000 n\n"
        f"trailer <</Size 5/Root 1 0 R>>\n"
        f"startxref\n"
        f"380\n"
        f"%%EOF"
    )
    with open(filepath, 'wb') as f:
        f.write(pdf_content.encode('latin1'))
    print(f"Fallback dummy PDF written to {filepath}")
