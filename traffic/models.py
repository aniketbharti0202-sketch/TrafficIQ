
from django.db import models
from django.conf import settings


class Job(models.Model):
    """Ek upload kiya hua video + usse chalne wala counting kaam."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="traffic_jobs"
    )

    video = models.FileField(upload_to="videos/")
    lane_config = models.FileField(
        upload_to="lane_configs/",
        null=True,
        blank=True
    )
    line = models.FloatField(default=0.6)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.RUNNING
    )
    pid = models.IntegerField(null=True, blank=True)
    error = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"Job {self.id}"
