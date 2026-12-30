from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),

    # Authentication
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),

    # Existing job routes
    path("job/<int:job_id>/", views.job_detail, name="job"),
    path("job/<int:job_id>/file/<str:name>/", views.download, name="download"),
    path("job/<int:job_id>/report/", views.download_report, name="download_report"),
    path("job/<int:job_id>/excel/", views.download_excel, name="download_excel"),
]

