from django.urls import path

from . import views

app_name = "workforceweb"

urlpatterns = [
    # Public pages (same routes as the original project)
    path("", views.home, name="home"),
    path("index", views.home, name="index"),
    path("logout", views.logout_view, name="logout"),

    # Admin
    path("admin", views.admin_login, name="admin_login"),
    path("admin/dashboard", views.admin_dashboard, name="admin_dashboard"),
    path("admin/workers", views.admin_workers, name="admin_workers"),
    path("admin/workers/<int:pk>/edit", views.admin_worker_edit, name="admin_worker_edit"),
    path("admin/clients", views.admin_clients, name="admin_clients"),
    path("admin/clients/<int:pk>/edit", views.admin_client_edit, name="admin_client_edit"),
    path("admin/<str:kind>/<int:pk>/action", views.admin_user_action, name="admin_user_action"),
    path("admin/reviews", views.admin_reviews, name="admin_reviews"),
    path("admin/feedback", views.admin_feedback, name="admin_feedback"),

    # Client (a.k.a. work provider)
    path("client", views.client_auth, name="client"),
    path("client/dashboard", views.client_dashboard, name="client_dashboard"),
    path("client/profile", views.client_profile, name="client_profile"),
    path("client/workers", views.client_workers, name="client_workers"),
    path("client/workers/<int:pk>", views.client_worker_detail, name="client_worker_detail"),
    path("client/requests", views.client_requests, name="client_requests"),
    path("client/requests/<int:pk>/<str:action>", views.client_request_action,
         name="client_request_action"),
    path("client/jobs", views.client_works, name="client_works"),
    path("client/jobs/<int:pk>/close", views.client_work_close, name="client_work_close"),

    # Worker
    path("worker", views.worker_auth, name="worker"),
    path("worker/dashboard", views.worker_dashboard, name="worker_dashboard"),
    path("worker/profile", views.worker_profile, name="worker_profile"),
    path("worker/requests/<int:pk>/<str:action>", views.worker_request_action,
         name="worker_request_action"),
    path("worker/jobs", views.worker_jobs, name="worker_jobs"),

    # Shared by clients and workers
    path("feedback", views.feedback_page, name="feedback"),
    path("reviews", views.my_reviews, name="my_reviews"),
    path("reviews/new/<int:request_id>", views.review_create, name="review_create"),
]
