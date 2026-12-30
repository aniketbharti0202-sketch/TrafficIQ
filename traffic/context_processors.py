
from django.contrib.auth import get_user_model
from .models import Job


def admin_job_stats(request):
    if not request.path.startswith("/admin/"):
        return {}

    User = get_user_model()

    return {
        "admin_job_stats": {
            "total": Job.objects.count(),
            "completed": Job.objects.filter(
                status=Job.Status.DONE
            ).count(),
            "running": Job.objects.filter(
                status=Job.Status.RUNNING
            ).count(),
            "failed": Job.objects.filter(
                status=Job.Status.FAILED
            ).count(),
        },

        "recent_jobs": Job.objects.select_related(
            "user"
        ).order_by("-created")[:5],

        "admin_user_stats": {
            "total": User.objects.count(),
            "active": User.objects.filter(
                is_active=True
            ).count(),
            "superusers": User.objects.filter(
                is_superuser=True
            ).count(),
        },

        "recent_users": User.objects.order_by(
            "-date_joined"
        )[:5],
    }
