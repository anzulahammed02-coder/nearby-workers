from django.conf import settings


def site_info(request):
    user = request.user
    role = None
    if user.is_authenticated:
        if user.is_staff:
            role = "admin"
        elif hasattr(user, "worker_profile"):
            role = "worker"
        elif hasattr(user, "client_profile"):
            role = "client"
    return {
        "SITE_PHONE": settings.SITE_PHONE,
        "SITE_EMAIL": settings.SITE_EMAIL,
        "SITE_HOURS": settings.SITE_HOURS,
        "role": role,
    }
