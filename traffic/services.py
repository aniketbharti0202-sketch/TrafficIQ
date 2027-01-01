"""Counter ko background mein chalana, uski progress aur result padhna."""
import json
import os
import subprocess
import sys
from pathlib import Path

import psutil
from django.conf import settings


def job_folder(job):
    return Path(settings.OUTPUTS_DIR) / f"job_{job.id}"


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None



def start_job(job):
    """Traffic counter ko background process mein start karo."""

    folder = job_folder(job)
    folder.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        str(settings.COUNTER_SCRIPT),
        "--video", job.video.path,
        "--out", str(folder),
        "--no-show",
        "--line", str(job.line),
        "--summary-json", str(folder / "summary.json"),
        "--progress-file", str(folder / "progress.json"),

        # Congestion monitoring
        "--congestion",

        # Vehicle 3 seconds tak stationary rahe to report karo
        "--stopped-seconds", "3",
    ]
        # Speed calibration
    calibration_file = Path(settings.BASE_DIR) / "calibration.json"
    if calibration_file.exists():
        cmd += ["--calib", str(calibration_file)]

    # Per-video lane configuration
    if job.lane_config:
        cmd += ["--lanes", str(job.lane_config.path)]

    log = open(folder / "log.txt", "ab")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}

    proc = subprocess.Popen(
        cmd,
        cwd=str(settings.BASE_DIR),
        stdout=log,
        stderr=subprocess.STDOUT,
        env=env
    )

    job.pid = proc.pid
    job.save(update_fields=["pid"])



def _alive(pid):
    if not pid:
        return False
    try:
        p = psutil.Process(pid)
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def log_tail(job, lines=12):
    try:
        text = (job_folder(job) / "log.txt").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.strip().splitlines()[-lines:])


def refresh_status(job):
    """Chalte hue job ko dekho: khatam hua (summary.json mili) ya mar gaya (process nahi hai)."""
    if job.status != job.Status.RUNNING:
        return job
    if read_summary(job) is not None:
        job.status = job.Status.DONE
    elif not _alive(job.pid):
        job.status = job.Status.FAILED
        job.error = log_tail(job) or "Counter band ho gaya par koi result nahi mila."
    else:
        return job
    job.save(update_fields=["status", "error"])
    return job


def read_progress(job):
    """0 se 100 percent."""
    p = _read_json(job_folder(job) / "progress.json")
    if not p or not p.get("total"):
        return 0
    return min(100, round(100 * p["frame"] / p["total"]))

def read_progress_details(job):
    p = _read_json(job_folder(job) / "progress.json")

    if not p:
        return {
            "frame": 0,
            "total": 0,
            "fps": 0
        }

    return {
        "frame": p.get("frame", 0),
        "total": p.get("total", 0),
        "fps": p.get("fps", 0)
    }


def read_summary(job):
    return _read_json(job_folder(job) / "summary.json")


def running_job():
    from .models import Job
    for j in Job.objects.filter(status=Job.Status.RUNNING):
        refresh_status(j)
    return Job.objects.filter(status=Job.Status.RUNNING).first()
