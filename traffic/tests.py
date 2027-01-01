
import json
import tempfile
import textwrap
import time
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Job


TMP = Path(tempfile.mkdtemp())


# Fake counter: YOLO ki jagah ek chhoti script

FAKE_OK = textwrap.dedent('''
    import argparse, json, time
    from pathlib import Path

    ap = argparse.ArgumentParser()

    for a in (
        "--video",
        "--out",
        "--line",
        "--summary-json",
        "--progress-file",
        "--lanes",
        "--calib",
        "--stopped-seconds"
    ):
        ap.add_argument(a)

    ap.add_argument("--congestion", action="store_true")
    ap.add_argument("--no-show", action="store_true")

    a = ap.parse_args()

    Path(a.out).mkdir(parents=True, exist_ok=True)

    time.sleep(0.6)

    Path(a.progress_file).write_text(
        json.dumps({"frame": 50, "total": 100})
    )

    time.sleep(0.6)

    (Path(a.out) / "result.mp4").write_bytes(b"video")

    (Path(a.out) / "events.csv").write_text(
        "video_time_sec,track_id,vehicle,direction,lane,speed_kmh\\n"
    )

    Path(a.summary_json).write_text(json.dumps({
        "total": 7,
        "frames": 100,
        "seconds": 4.0,
        "avg_fps": 30.0,
        "video": "x.mp4",
        "down": {"car": 5, "bus": 1},
        "up": {"truck": 1},
        "lanes": [
            {"lane": 1, "down": 0, "up": 0},
            {"lane": 2, "down": 6, "up": 1}
        ],
        "congestion": None,
        "stopped": []
    }))
''')


FAKE_FAIL = (
    "import sys\n"
    "print('CUDA out of memory (nakli error)')\n"
    "sys.exit(1)\n"
)


def make_script(name, code):
    p = TMP / name
    p.write_text(code, encoding="utf-8")
    return p


def video(name="traffic.mp4", size=1000):
    return SimpleUploadedFile(
        name,
        b"x" * size,
        content_type="video/mp4"
    )


def wait_for(client, job_id, want, timeout=15):
    end = time.time() + timeout

    while time.time() < end:
        html = client.get(
            reverse("job", args=[job_id])
        ).content.decode()

        if want in html:
            return html

        time.sleep(0.3)
    raise AssertionError(
        f"'{want}' nahi aaya. Aakhri page:\n{html[:1500]}"
    )


@override_settings(
    MEDIA_ROOT=TMP / "media",
    OUTPUTS_DIR=TMP / "outputs",
    LANES_FILE=TMP / "no_lanes.json"
)
class WebsiteTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="testuser",
            password="testpass123"
        )

        self.client.login(
            username="testuser",
            password="testpass123"
        )

    def test_home_page_loads(self):
        r = self.client.get("/")

        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Upload Traffic Video")

    def test_rejects_non_video_and_bad_line(self):
        with override_settings(
            COUNTER_SCRIPT=make_script("ok.py", FAKE_OK)
        ):
            r = self.client.post("/", {
                "video": SimpleUploadedFile(
                    "notes.txt",
                    b"hello"
                ),
                "line": 0.6
            })

            self.assertContains(r, "Sirf video file")

            r = self.client.post("/", {
                "video": video(),
                "line": 5
            })

            self.assertContains(r, "0.1 se 0.95")

        self.assertEqual(Job.objects.count(), 0)

    def test_upload_runs_counter_and_shows_result(self):
        with override_settings(
            COUNTER_SCRIPT=make_script("ok.py", FAKE_OK)
        ):
            r = self.client.post("/", {
                "video": video(),
                "line": 0.55
            })

            self.assertEqual(r.status_code, 302)

            job = Job.objects.get()

            self.assertEqual(job.status, "running")
            self.assertEqual(job.line, 0.55)
            self.assertEqual(job.user, self.user)

            html = wait_for(
                self.client,
                job.id,
                "Total Vehicles"
            )

            self.assertIn("Lane-wise", html)

            job.refresh_from_db()
            self.assertEqual(job.status, "done")

            d = self.client.get(
                reverse("download", args=[job.id, "result.mp4"])
            )

            self.assertEqual(d.status_code, 200)

            self.assertEqual(
                b"".join(d.streaming_content),
                b"video"
            )

    def test_running_page_shows_progress_and_blocks_second_job(self):
        with override_settings(
            COUNTER_SCRIPT=make_script("ok.py", FAKE_OK)
        ):
            self.client.post("/", {
                "video": video(),
                "line": 0.6
            })

            job = Job.objects.get()

            html = wait_for(
                self.client,
                job.id,
                "50%",
                timeout=10
            )

            self.assertIn(
                'http-equiv="refresh"',
                html
            )

            r = self.client.post("/", {
                "video": video("b.mp4"),
                "line": 0.6
            })

            self.assertContains(r, "abhi chal raha hai")
            self.assertEqual(Job.objects.count(), 1)

            wait_for(
                self.client,
                job.id,
                "Total Vehicles"
            )

            job.refresh_from_db()
            self.assertEqual(job.status, "done")

    def test_failed_job_shows_error(self):
        with override_settings(
            COUNTER_SCRIPT=make_script("fail.py", FAKE_FAIL)
        ):
            self.client.post("/", {
                "video": video(),
                "line": 0.6
            })

            job = Job.objects.get()

            html = wait_for(
                self.client,
                job.id,
                "Job Failed"
            )

            self.assertIn(
                "CUDA out of memory",
                html
            )

            job.refresh_from_db()
            self.assertEqual(job.status, "failed")

    def test_download_only_allowed_files(self):
        job = Job.objects.create(
            user=self.user,
            video="videos/x.mp4",
            status="done"
        )

        folder = TMP / "outputs" / f"job_{job.id}"
        folder.mkdir(parents=True, exist_ok=True)

        (folder / "secret.txt").write_text("nahi dena")
        (folder / "events.csv").write_text("a,b")

        self.assertEqual(
            self.client.get(
                reverse("download", args=[job.id, "events.csv"])
            ).status_code,
            200
        )

        self.assertEqual(
            self.client.get(
                reverse("download", args=[job.id, "secret.txt"])
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.get(
                f"/job/{job.id}/file/..%2F..%2Fmanage.py/"
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.get(
                reverse("download", args=[job.id, "result.mp4"])
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.get("/job/9999/").status_code,
            404
        )

        
