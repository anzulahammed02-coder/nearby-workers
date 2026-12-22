from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(url="/Workforceweb/", permanent=False)),
    # Same URL prefix the original project used (127.0.0.1:8000/Workforceweb/).
    path("Workforceweb/", include("workforceweb.urls")),
    # Django's built-in admin, for raw data management.
    path("django-admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
