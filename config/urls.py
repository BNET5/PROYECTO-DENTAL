from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, reverse_lazy

from config.reports import report_csv, report_dashboard
from config.views import clinic_location, dashboard

admin.site.site_header = "Clínica Odontológica Niño Jesús"
admin.site.site_title = "Administración SADiR"
admin.site.index_title = "Panel de administración"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "accounts/password_reset/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            email_template_name="registration/password_reset_email.html",
            subject_template_name="registration/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "accounts/password_reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "accounts/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "accounts/reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("", dashboard, name="dashboard"),
    path("ubicacion/", clinic_location, name="clinic_location"),
    path("reportes/", report_dashboard, name="report_dashboard"),
    path("reportes/exportar.csv", report_csv, name="report_csv"),
    path("whatsapp/", include("whatsapp.urls")),
    path("radiographs/", include("radiographs.urls")),
    path("patients/", include("patients.urls")),
    path("records/", include("medical_records.urls")),
    path("appointments/", include("appointments.urls")),
    path("odontograms/", include("odontograms.urls")),
    path("treatments/", include("treatments.urls")),
]
