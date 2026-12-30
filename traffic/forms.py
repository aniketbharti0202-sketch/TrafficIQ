
import json

from django import forms
from lanes import LaneSet

from .models import Job

ALLOWED = (".mp4", ".avi", ".mov", ".mkv")
MAX_MB = 500


class UploadForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = ["video", "line", "lane_config"]

    def clean_video(self):
        f = self.cleaned_data["video"]

        if not f.name.lower().endswith(ALLOWED):
            raise forms.ValidationError(
                "Sirf video file upload karo: " + ", ".join(ALLOWED)
            )

        if f.size > MAX_MB * 1024 * 1024:
            raise forms.ValidationError(
                f"Video {MAX_MB} MB se chhota hona chahiye."
            )

        return f

    def clean_line(self):
        line = self.cleaned_data["line"]

        if not 0.1 <= line <= 0.95:
            raise forms.ValidationError(
                "Line 0.1 se 0.95 ke beech honi chahiye."
            )

        return line

    def clean_lane_config(self):
        f = self.cleaned_data.get("lane_config")

        if not f:
            return f

        try:
            data = json.loads(f.read().decode("utf-8-sig"))

            dividers = data["dividers"]

            if not isinstance(dividers, list) or not dividers:
                raise ValueError("Kam se kam ek lane divider hona chahiye.")

            LaneSet([
                (tuple(a), tuple(b))
                for a, b in dividers
            ])

        except (UnicodeDecodeError, json.JSONDecodeError,
                KeyError, TypeError, ValueError, IndexError) as exc:
            raise forms.ValidationError(
                f"Invalid lane configuration JSON: {exc}"
            )

        finally:
            f.seek(0)

        return f
