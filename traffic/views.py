from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from io import BytesIO
from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.views.decorators.http import require_POST
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from . import services
from .forms import UploadForm
from .models import Job


DOWNLOADABLE = {
    "result.mp4",
    "events.csv",
    "congestion.csv",
    "stopped.csv",
    "speeds.csv",
    "summary.json",
    "log.txt",
}

@login_required
def home(request):
    form = UploadForm()

    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        busy = services.running_job()

        if busy:
            messages.error(
                request,
                f"Job {busy.id} abhi chal raha hai. "
                "Khatam hone ka intezaar karo (ek baar mein ek hi video)."
            )

        elif form.is_valid():
            job = form.save(commit=False)
            job.user = request.user
            job.save()
            services.start_job(job)
            return redirect("job", job_id=job.id)

    # User-wise job filtering
    if request.user.is_superuser:
        user_jobs = Job.objects.all()
    else:
         user_jobs = Job.objects.filter(user=request.user)

    # Refresh recent job statuses
    jobs = user_jobs[:20]

    for job in jobs:
        services.refresh_status(job)
    # Historical analytics (user-wise)
    completed_jobs = user_jobs.filter(
        status=Job.Status.DONE
    ).order_by("-created")

    total_jobs = user_jobs.count()
    completed_count = completed_jobs.count()
    failed_count = user_jobs.filter(
        status=Job.Status.FAILED
    ).count()
    running_count = user_jobs.filter(
        status=Job.Status.RUNNING
    ).count()
    total_vehicles = 0

    vehicle_totals = {
        "car": 0,
        "motorcycle": 0,
        "bus": 0,
        "truck": 0,
    }

    direction_totals = {
        "down": 0,
        "up": 0,
    }

    # Read summaries from all completed jobs
    for job in completed_jobs:
        summary = services.read_summary(job)

        if not summary:
            continue

        total_vehicles += summary.get("total", 0)

        for direction in ["down", "up"]:
            counts = summary.get(direction) or {}

            for vehicle in vehicle_totals:
                count = counts.get(vehicle, 0)
                vehicle_totals[vehicle] += count
                direction_totals[direction] += count

    # Latest 10 completed jobs for comparison chart
    history_jobs = list(completed_jobs[:10])
    history_jobs.reverse()

    history_labels = []
    history_totals = []

    for job in history_jobs:
        summary = services.read_summary(job)

        if summary:
            filename = job.video.name.rsplit("/", 1)[-1]

            history_labels.append(
                f"Job {job.id}: {filename[:18]}"
            )

            history_totals.append(
                summary.get("total", 0)
            )

    analytics = {
        "total_jobs": total_jobs,
        "completed_count": completed_count,
        "failed_count": failed_count,
        "running_count": running_count,
        "total_vehicles": total_vehicles,
        "vehicle_totals": vehicle_totals,
        "direction_totals": direction_totals,
        "history_labels": history_labels,
        "history_totals": history_totals,
    }

    context = {
        "form": form,
        "jobs": jobs,
        "msgs": messages.get_messages(request),
        "analytics": analytics,
    }

    return render(request, "traffic/home.html", context)
def get_user_job(request, job_id):
    if request.user.is_superuser:
        jobs = Job.objects.all()
    else:
        jobs = Job.objects.filter(user=request.user)

    return get_object_or_404(jobs, pk=job_id)


@login_required
def job_detail(request, job_id):
    job = get_user_job(request, job_id)
    services.refresh_status(job)

    ctx = {
        "job": job,
        "progress": services.read_progress(job),
        "progress_details": services.read_progress_details(job),
        "summary": None,
        "files": [],
        
    }

    if job.status == Job.Status.DONE:
        summary = services.read_summary(job)

        if summary:
            vehicle_types = ["car", "motorcycle", "bus", "truck"]

            for direction in ["down", "up"]:
                counts = summary.get(direction) or {}

                summary[direction] = {
                    vehicle: counts.get(vehicle, 0)
                    for vehicle in vehicle_types
                }

            ctx["summary"] = summary
            ctx["speed"] = summary.get("speed") or {}

            # Prepare congestion data for dashboard
            congestion = summary.get("congestion") or {}

            ctx["congestion_rows"] = []

            for lane in summary.get("lanes", []):
                key = f"L{lane['lane']}"
                data = congestion.get(key, {})

                pct = data.get("pct", {})

                ctx["congestion_rows"].append({
                    "lane": lane["lane"],
                    "avg_count": data.get("avg_count", 0),
                    "peak": data.get("peak", 0),
                    "low": pct.get("LOW", 0),
                    "moderate": pct.get("MODERATE", 0),
                    "high": pct.get("HIGH", 0),
                    "severe": pct.get("SEVERE", 0),
                })

            overall = congestion.get("ALL", {})
            ctx["congestion_overall"] = overall


        folder = services.job_folder(job)

        ctx["files"] = [
            name for name in sorted(DOWNLOADABLE)
            if (folder / name).exists()
        ]

    return render(request, "traffic/job.html", ctx)

@login_required
def download(request, job_id, name):
    job = get_user_job(request, job_id)

    if name not in DOWNLOADABLE:
        raise Http404

    path = services.job_folder(job) / name

    if not path.is_file():
        raise Http404

    return FileResponse(
        open(path, "rb"),
        as_attachment=True,
        filename=f"job{job.id}_{name}",
    )


@login_required
def download_report(request, job_id):
    job = get_user_job(request, job_id)
    services.refresh_status(job)

    if job.status != Job.Status.DONE:
        raise Http404("Report is available only for completed jobs.")

    summary = services.read_summary(job)
    if not summary:
        raise Http404("Summary data not found.")

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TrafficIQTitle",
        parent=styles["Title"],
        fontSize=24,
        textColor=colors.HexColor("#0877c9"),
        alignment=TA_CENTER,
        spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#0877c9"),
        spaceBefore=14,
        spaceAfter=8,
    )

    story = [
        Paragraph("TrafficIQ", title_style),
        Paragraph(
            "Vehicle Detection & Traffic Analytics Report",
            styles["Heading3"],
        ),
        Spacer(1, 12),
        Paragraph("Job Information", heading_style),
    ]

    job_data = [
        ["Job ID", str(job.id)],
        ["Video", str(summary.get("video", "N/A"))],
        ["Total Vehicles", str(summary.get("total", 0))],
        ["Total Frames", str(summary.get("frames", 0))],
        ["Video Duration", f'{summary.get("seconds", 0)} seconds'],
        ["Average FPS", str(summary.get("avg_fps", 0))],
        ["Report Generated", timezone.localtime().strftime("%d-%m-%Y %H:%M")],
    ]

    story.append(Table(
        job_data,
        colWidths=[55 * mm, 105 * mm],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f1fa")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]),
    ))
    # Speed Analytics
    speed = summary.get("speed") or {}

    story.append(Paragraph("Speed Analytics", heading_style))

    speed_data = [
        ["Metric", "Value"],
        ["Average Speed", f'{speed.get("average_kmh", 0)} km/h'],
        ["Maximum Speed", f'{speed.get("max_kmh", 0)} km/h'],
        ["Minimum Speed", f'{speed.get("min_kmh", 0)} km/h'],
        ["Speed Readings", str(speed.get("readings", 0))],
    ]

    story.append(Table(
        speed_data,
        colWidths=[55 * mm, 105 * mm],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f1fa")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
        ]),
    ))
    # Vehicle statistics
    story.append(Paragraph("Vehicle Statistics", heading_style))
    vehicle_types = ["car", "motorcycle", "bus", "truck"]
    down = summary.get("down") or {}
    up = summary.get("up") or {}

    vehicle_data = [["Vehicle Type", "Downward", "Upward", "Total"]]
    for vehicle in vehicle_types:
        down_count = down.get(vehicle, 0)
        up_count = up.get(vehicle, 0)
        vehicle_data.append([
            vehicle.title(),
            str(down_count),
            str(up_count),
            str(down_count + up_count),
        ])

    vehicle_data.append([
        "TOTAL",
        str(sum(down.get(v, 0) for v in vehicle_types)),
        str(sum(up.get(v, 0) for v in vehicle_types)),
        str(summary.get("total", 0)),
    ])

    story.append(Table(
        vehicle_data,
        repeatRows=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0877c9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8f1fa")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ALIGN", (1, 1), (-1, -1), "CENTER"),
            ("PADDING", (0, 0), (-1, -1), 8),
        ]),
    ))

    # Lane-wise traffic statistics
    story.append(Paragraph("Lane-wise Traffic Statistics", heading_style))
    lane_data = [["Lane", "Downward", "Upward", "Total"]]

    for lane in summary.get("lanes", []):
        lane_down = lane.get("down", 0)
        lane_up = lane.get("up", 0)
        lane_data.append([
            f'Lane {lane.get("lane", "-")}',
            str(lane_down),
            str(lane_up),
            str(lane_down + lane_up),
        ])

    if len(lane_data) == 1:
        lane_data.append(["No data", "-", "-", "-"])

    story.append(Table(
        lane_data,
        repeatRows=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0877c9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ALIGN", (1, 1), (-1, -1), "CENTER"),
            ("PADDING", (0, 0), (-1, -1), 8),
        ]),
    ))

    # Congestion analysis
    story.append(Paragraph("Congestion Analysis", heading_style))
    congestion = summary.get("congestion") or {}
    overall = congestion.get("ALL") or {}
    pct = overall.get("pct") or {}

    congestion_data = [
        ["Metric", "Value"],
        ["Average Vehicle Count", str(overall.get("avg_count", 0))],
        ["Peak Vehicle Count", str(overall.get("peak", 0))],
        ["LOW Congestion", f'{pct.get("LOW", 0)}%'],
        ["MODERATE Congestion", f'{pct.get("MODERATE", 0)}%'],
        ["HIGH Congestion", f'{pct.get("HIGH", 0)}%'],
        ["SEVERE Congestion", f'{pct.get("SEVERE", 0)}%'],
    ]

    story.append(Table(
        congestion_data,
        colWidths=[80 * mm, 80 * mm],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0877c9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
        ]),
    ))

    story.append(Spacer(1, 18))
    story.append(Paragraph(
        "Generated by TrafficIQ - AI-powered Traffic Analytics System",
        styles["Italic"],
    ))

    doc.build(story)
    buffer.seek(0)

    return FileResponse(
        buffer,
        as_attachment=True,
        filename=f"TrafficIQ_Job_{job.id}_Report.pdf",
        content_type="application/pdf",
    )


@login_required
def download_excel(request, job_id):
    job = get_user_job(request, job_id)
    services.refresh_status(job)

    if job.status != Job.Status.DONE:
        raise Http404("Excel report is available only for completed jobs.")

    summary = services.read_summary(job)

    if not summary:
        raise Http404("Summary data not found.")

    wb = Workbook()

    header_fill = PatternFill(
        "solid", fgColor="0877C9"
    )
    header_font = Font(
        bold=True, color="FFFFFF"
    )
    bold_font = Font(bold=True)
    thin = Side(style="thin", color="D1D5DB")

    def format_sheet(ws):
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

        for row in ws.iter_rows():
            for cell in row:
                cell.border = Border(bottom=thin)
                cell.alignment = Alignment(vertical="center")

        for column in ws.columns:
            max_length = max(
                len(str(cell.value or ""))
                for cell in column
            )
            letter = get_column_letter(column[0].column)
            ws.column_dimensions[letter].width = min(max_length + 4, 35)

    # 1. Overview sheet
    ws = wb.active
    ws.title = "Overview"

    ws.append(["Metric", "Value"])
    ws.append(["Job ID", job.id])
    ws.append(["Video", summary.get("video", "N/A")])
    ws.append(["Total Vehicles", summary.get("total", 0)])
    ws.append(["Total Frames", summary.get("frames", 0)])
    ws.append(["Duration (seconds)", summary.get("seconds", 0)])
    ws.append(["Average FPS", summary.get("avg_fps", 0)])
    # Speed Analytics
    speed = summary.get("speed") or {}

    ws.append(["Average Speed (km/h)", speed.get("average_kmh", 0)])
    ws.append(["Maximum Speed (km/h)", speed.get("max_kmh", 0)])
    ws.append(["Minimum Speed (km/h)", speed.get("min_kmh", 0)])
    ws.append(["Speed Readings", speed.get("readings", 0)])



    ws.append([
        "Generated On",
        timezone.localtime().strftime("%d-%m-%Y %H:%M")
    ])

    format_sheet(ws)

    # 2. Vehicle Statistics sheet
    ws = wb.create_sheet("Vehicle Statistics")
    ws.append(["Vehicle Type", "Downward", "Upward", "Total"])

    down = summary.get("down") or {}
    up = summary.get("up") or {}

    vehicle_types = ["car", "motorcycle", "bus", "truck"]

    for vehicle in vehicle_types:
        down_count = down.get(vehicle, 0)
        up_count = up.get(vehicle, 0)

        ws.append([
            vehicle.title(),
            down_count,
            up_count,
            down_count + up_count
        ])

    ws.append([
        "TOTAL",
        sum(down.get(v, 0) for v in vehicle_types),
        sum(up.get(v, 0) for v in vehicle_types),
        summary.get("total", 0)
    ])

    format_sheet(ws)
    for cell in ws[ws.max_row]:
        cell.font = bold_font

    # 3. Lane Statistics sheet
    ws = wb.create_sheet("Lane Statistics")
    ws.append(["Lane", "Downward", "Upward", "Total"])

    for lane in summary.get("lanes", []):
        lane_down = lane.get("down", 0)
        lane_up = lane.get("up", 0)

        ws.append([
            f"Lane {lane.get('lane', '-')}",
            lane_down,
            lane_up,
            lane_down + lane_up
        ])

    format_sheet(ws)

    # 4. Congestion Analysis sheet
    ws = wb.create_sheet("Congestion Analysis")
    ws.append(["Lane", "Average Count", "Peak Count",
               "Average Still", "LOW %", "MODERATE %",
               "HIGH %", "SEVERE %"])

    congestion = summary.get("congestion") or {}

    for lane_name, data in congestion.items():
        pct = data.get("pct") or {}

        ws.append([
            lane_name,
            data.get("avg_count", 0),
            data.get("peak", 0),
            data.get("avg_still", 0),
            pct.get("LOW", 0),
            pct.get("MODERATE", 0),
            pct.get("HIGH", 0),
            pct.get("SEVERE", 0),
        ])

    format_sheet(ws)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return FileResponse(
        buffer,
        as_attachment=True,
        filename=f"TrafficIQ_Job_{job.id}_Analytics.xlsx",
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

# ==========================
# USER AUTHENTICATION
# ==========================

def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = AuthenticationForm(request, data=request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            login(request, form.get_user())
            return redirect("home")

    return render(request, "traffic/login.html", {"form": form})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = UserCreationForm(request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("home")

    return render(request, "traffic/register.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")
