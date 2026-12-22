from django.contrib import admin

from .models import ClientProfile, Feedback, Work, WorkRequest, WorkReview, WorkerProfile


@admin.register(WorkerProfile)
class WorkerAdmin(admin.ModelAdmin):
    list_display = ("name", "designation", "location", "wage_per_hour", "is_available")
    list_filter = ("is_available", "designation")
    search_fields = ("user__first_name", "user__username", "designation", "location")


@admin.register(ClientProfile)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "contact_no")
    search_fields = ("user__first_name", "user__username", "organization")


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin):
    list_display = ("subject", "client", "designation", "status", "created_at")
    list_filter = ("status",)


@admin.register(WorkRequest)
class WorkRequestAdmin(admin.ModelAdmin):
    list_display = ("client", "worker", "request_date", "status", "total_wage")
    list_filter = ("status",)


admin.site.register(WorkReview)
admin.site.register(Feedback)
