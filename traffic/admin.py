
from django.contrib import admin
from django.utils.html import format_html
from .models import Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "video",
        "status_badge",
        "created",
    )

    list_filter = (
        "status",
        "created",
    )

    search_fields = (
        "video",
        "user__username",
    )

    ordering = ("-created",)

    readonly_fields = ("created",)

    list_per_page = 20

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        colors = {
            "done": "#16a34a",
            "running": "#d97706",
            "failed": "#dc2626",
        }
        

        color = colors.get(obj.status, "#64748b")
        label = obj.get_status_display()

        return format_html(
            '<span style="background:{}; color:white; '
            'padding:5px 12px; border-radius:12px; '
            'font-weight:bold;">{}</span>',
            color,
            label,
        )
admin.site.index_template = "admin/traffic_index.html"
