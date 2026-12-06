from django.utils import timezone


def clinic_date(request):
    return {"current_date": timezone.localdate()}
