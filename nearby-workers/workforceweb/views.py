"""
Views for NearBy Workers, organised by the three roles in the original DFDs:
Admin, Client (the "Work Provider") and Worker.
"""
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import admin_required, client_required, member_required, worker_required
from .forms import (
    ClientProfileForm, ClientRegisterForm, FeedbackForm, LoginForm, ReviewForm,
    WorkForm, WorkRequestForm, WorkerProfileForm, WorkerRegisterForm,
)
from .models import ClientProfile, Feedback, Work, WorkRequest, WorkReview, WorkerProfile

User = get_user_model()

R = WorkRequest.Status


def paginate(request, queryset, per_page=10):
    page = Paginator(queryset, per_page).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page, params.urlencode()


def _rated_workers():
    return WorkerProfile.objects.select_related("user").annotate(
        avg_rating=Avg("user__reviews_received__rating"),
        review_count=Count("user__reviews_received"),
    )


# --------------------------------------------------------------------------- public

def home(request):
    featured = (_rated_workers().filter(is_available=True, user__is_active=True)
                .order_by("-avg_rating", "-created_at")[:6])
    context = {
        "featured": featured,
        "stats": {
            "workers": WorkerProfile.objects.count(),
            "clients": ClientProfile.objects.count(),
            "jobs": WorkRequest.objects.filter(status=R.COMPLETED).count(),
        },
    }
    return render(request, "workforceweb/home.html", context)


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("workforceweb:home")


def _auth_page(request, *, role, title, register_cls, role_check, dashboard):
    """Shared login + register page used by the Client and Worker tabs."""
    login_form = LoginForm(request, prefix="login")
    reg_form = register_cls(prefix="reg")
    active = "login"

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "login":
            login_form = LoginForm(request, data=request.POST, prefix="login")
            if login_form.is_valid():
                user = login_form.get_user()
                if role_check(user):
                    login(request, user)
                    messages.success(request, f"Welcome back, {user.first_name or user.username}!")
                    return redirect(dashboard)
                login_form.add_error(None, f"This account is not a {role} account.")
        elif action == "register":
            active = "register"
            reg_form = register_cls(request.POST, request.FILES, prefix="reg")
            if reg_form.is_valid():
                profile = reg_form.save()
                login(request, profile.user)
                messages.success(request, "Your account has been created. Welcome to NearBy!")
                return redirect(dashboard)

    return render(request, "workforceweb/auth.html", {
        "auth_role": role, "title": title, "login_form": login_form,
        "reg_form": reg_form, "active": active,
    })


def client_auth(request):
    if request.user.is_authenticated and hasattr(request.user, "client_profile"):
        return redirect("workforceweb:client_dashboard")
    return _auth_page(
        request, role="client", title="Clients", register_cls=ClientRegisterForm,
        role_check=lambda u: hasattr(u, "client_profile") and not u.is_staff,
        dashboard="workforceweb:client_dashboard")


def worker_auth(request):
    if request.user.is_authenticated and hasattr(request.user, "worker_profile"):
        return redirect("workforceweb:worker_dashboard")
    return _auth_page(
        request, role="worker", title="Workers", register_cls=WorkerRegisterForm,
        role_check=lambda u: hasattr(u, "worker_profile") and not u.is_staff,
        dashboard="workforceweb:worker_dashboard")


def admin_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("workforceweb:admin_dashboard")
    form = AuthenticationForm(request, data=request.POST or None)
    form.fields["username"].widget.attrs.update(placeholder="Your Name", autofocus=True)
    form.fields["password"].widget.attrs.update(placeholder="Your password")
    form.fields["username"].label = "User name"
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if user.is_staff:
            login(request, user)
            return redirect("workforceweb:admin_dashboard")
        form.add_error(None, "This account does not have admin access.")
    return render(request, "workforceweb/admin_login.html", {"form": form})


# --------------------------------------------------------------------------- shared

@member_required
def feedback_page(request):
    form = FeedbackForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        fb = form.save(commit=False)
        fb.user = request.user
        fb.save()
        messages.success(request, "Thanks! Your feedback was sent to the admin.")
        return redirect("workforceweb:feedback")
    mine = Feedback.objects.filter(user=request.user)
    return render(request, "workforceweb/feedback.html", {"form": form, "feedbacks": mine})


@member_required
def my_reviews(request):
    received = WorkReview.objects.filter(about=request.user).select_related("author")
    written = WorkReview.objects.filter(author=request.user).select_related("about")
    return render(request, "workforceweb/my_reviews.html", {
        "received": received, "written": written,
        "average": received.aggregate(a=Avg("rating"))["a"],
    })


@member_required
def review_create(request, request_id):
    work_request = get_object_or_404(
        WorkRequest.objects.select_related("client__user", "worker__user"), pk=request_id)
    user = request.user
    if user == work_request.client.user:
        about = work_request.worker.user
    elif user == work_request.worker.user:
        about = work_request.client.user
    else:
        messages.error(request, "You can only review work you took part in.")
        return redirect("workforceweb:home")

    if work_request.status != R.COMPLETED:
        messages.warning(request, "You can review once the work is marked completed.")
        return redirect("workforceweb:my_reviews")
    if WorkReview.objects.filter(work_request=work_request, author=user).exists():
        messages.info(request, "You've already reviewed this job.")
        return redirect("workforceweb:my_reviews")

    form = ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        review = form.save(commit=False)
        review.work_request, review.author, review.about = work_request, user, about
        review.save()
        messages.success(request, "Review posted.")
        return redirect("workforceweb:my_reviews")
    return render(request, "workforceweb/review_form.html",
                  {"form": form, "work_request": work_request, "about": about})


# --------------------------------------------------------------------------- client

@client_required
def client_dashboard(request):
    client = request.user.client_profile
    requests_ = client.requests.select_related("worker__user")
    return render(request, "workforceweb/client_dashboard.html", {
        "client": client,
        "requests": requests_[:8],
        "counts": {
            "pending": requests_.filter(status=R.PENDING).count(),
            "accepted": requests_.filter(status=R.ACCEPTED).count(),
            "completed": requests_.filter(status=R.COMPLETED).count(),
            "jobs": client.works.filter(status=Work.Status.OPEN).count(),
        },
    })


@client_required
def client_profile(request):
    form = ClientProfileForm(request.POST or None, instance=request.user.client_profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("workforceweb:client_profile")
    return render(request, "workforceweb/profile_form.html",
                  {"form": form, "heading": "My profile", "multipart": False})


@client_required
def client_workers(request):
    qs = _rated_workers().filter(is_available=True, user__is_active=True)
    q = request.GET.get("q", "").strip()
    place = request.GET.get("location", "").strip()
    max_wage = request.GET.get("max_wage", "").strip()
    sort = request.GET.get("sort", "rating")
    if q:
        qs = qs.filter(Q(designation__icontains=q) | Q(user__first_name__icontains=q)
                       | Q(job_description__icontains=q))
    if place:
        qs = qs.filter(Q(location__icontains=place) | Q(address__icontains=place))
    if max_wage:
        try:
            qs = qs.filter(wage_per_hour__lte=Decimal(max_wage))
        except InvalidOperation:
            messages.warning(request, "Maximum wage must be a number.")
    order = {"wage": "wage_per_hour", "experience": "-years_of_experience"}.get(
        sort, "-avg_rating")
    page, params = paginate(request, qs.order_by(order, "-created_at"), per_page=9)
    return render(request, "workforceweb/client_workers.html", {
        "page": page, "params": params,
        "filters": {"q": q, "location": place, "max_wage": max_wage, "sort": sort},
    })


@client_required
def client_worker_detail(request, pk):
    worker = get_object_or_404(_rated_workers(), pk=pk, user__is_active=True)
    client = request.user.client_profile
    initial = {"work_location": client.address}
    form = WorkRequestForm(request.POST or None, client=client, initial=initial)
    if request.method == "POST" and form.is_valid():
        req = form.save(commit=False)
        req.client, req.worker, req.designation = client, worker, worker.designation
        req.save()
        messages.success(request, f"Request sent to {worker.name}. Estimated wage: "
                                  f"₹{req.total_wage:.2f}.")
        return redirect("workforceweb:client_requests")
    reviews = WorkReview.objects.filter(about=worker.user).select_related("author")[:5]
    return render(request, "workforceweb/client_worker_detail.html",
                  {"worker": worker, "form": form, "reviews": reviews})


@client_required
def client_requests(request):
    qs = request.user.client_profile.requests.select_related("worker__user")
    status = request.GET.get("status", "")
    if status in R.values:
        qs = qs.filter(status=status)
    reviewed = set(WorkReview.objects.filter(author=request.user)
                   .values_list("work_request_id", flat=True))
    page, params = paginate(request, qs)
    return render(request, "workforceweb/client_requests.html", {
        "page": page, "params": params, "status": status, "statuses": R.choices,
        "reviewed": reviewed,
    })


@client_required
@require_POST
def client_request_action(request, pk, action):
    req = get_object_or_404(WorkRequest, pk=pk, client=request.user.client_profile)
    allowed = {
        "cancel": ({R.PENDING, R.ACCEPTED}, R.CANCELLED),
        "complete": ({R.ACCEPTED}, R.COMPLETED),
    }
    if action not in allowed or req.status not in allowed[action][0]:
        messages.error(request, "That action isn't available for this request.")
    else:
        req.status = allowed[action][1]
        req.save(update_fields=["status"])
        messages.success(request, f"Request marked as {req.get_status_display().lower()}.")
    return redirect("workforceweb:client_requests")


@client_required
def client_works(request):
    client = request.user.client_profile
    form = WorkForm(request.POST or None, initial={"location": client.address})
    if request.method == "POST" and form.is_valid():
        work = form.save(commit=False)
        work.client = client
        work.save()
        messages.success(request, "Job posted. Workers can now see it.")
        return redirect("workforceweb:client_works")
    return render(request, "workforceweb/client_works.html",
                  {"form": form, "works": client.works.all()})


@client_required
@require_POST
def client_work_close(request, pk):
    work = get_object_or_404(Work, pk=pk, client=request.user.client_profile)
    work.status = Work.Status.CLOSED
    work.save(update_fields=["status"])
    messages.success(request, "Job closed.")
    return redirect("workforceweb:client_works")


# --------------------------------------------------------------------------- worker

@worker_required
def worker_dashboard(request):
    worker = request.user.worker_profile
    requests_ = worker.requests.select_related("client__user")
    reviewed = set(WorkReview.objects.filter(author=request.user)
                   .values_list("work_request_id", flat=True))
    return render(request, "workforceweb/worker_dashboard.html", {
        "worker": worker,
        "requests": requests_[:10],
        "reviewed": reviewed,
        "rating": worker.average_rating(),
        "counts": {
            "pending": requests_.filter(status=R.PENDING).count(),
            "accepted": requests_.filter(status=R.ACCEPTED).count(),
            "completed": requests_.filter(status=R.COMPLETED).count(),
        },
    })


@worker_required
def worker_profile(request):
    form = WorkerProfileForm(request.POST or None, request.FILES or None,
                             instance=request.user.worker_profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("workforceweb:worker_profile")
    return render(request, "workforceweb/profile_form.html",
                  {"form": form, "heading": "My profile", "multipart": True})


@worker_required
@require_POST
def worker_request_action(request, pk, action):
    req = get_object_or_404(WorkRequest, pk=pk, worker=request.user.worker_profile)
    allowed = {"accept": R.ACCEPTED, "reject": R.REJECTED}
    if action not in allowed or req.status != R.PENDING:
        messages.error(request, "That action isn't available for this request.")
    else:
        req.status = allowed[action]
        req.save(update_fields=["status"])
        messages.success(request, f"Request {req.get_status_display().lower()}.")
    return redirect("workforceweb:worker_dashboard")


@worker_required
def worker_jobs(request):
    worker = request.user.worker_profile
    qs = Work.objects.filter(status=Work.Status.OPEN).select_related("client__user")
    if request.GET.get("mine") == "1":
        qs = qs.filter(designation__icontains=worker.designation)
    page, params = paginate(request, qs)
    return render(request, "workforceweb/worker_jobs.html",
                  {"page": page, "params": params, "mine": request.GET.get("mine") == "1"})


# --------------------------------------------------------------------------- admin

@admin_required
def admin_dashboard(request):
    return render(request, "workforceweb/admin_dashboard.html", {
        "counts": {
            "workers": WorkerProfile.objects.count(),
            "clients": ClientProfile.objects.count(),
            "requests": WorkRequest.objects.count(),
            "reviews": WorkReview.objects.count(),
            "feedback": Feedback.objects.count(),
        },
        "recent": WorkRequest.objects.select_related("client__user", "worker__user")[:6],
    })


@admin_required
def admin_workers(request):
    qs = _rated_workers().order_by("-created_at")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__username__icontains=q)
                       | Q(designation__icontains=q) | Q(location__icontains=q))
    page, params = paginate(request, qs)
    return render(request, "workforceweb/admin_workers.html",
                  {"page": page, "params": params, "q": q})


@admin_required
def admin_clients(request):
    qs = ClientProfile.objects.select_related("user").annotate(
        request_count=Count("requests")).order_by("-created_at")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__username__icontains=q)
                       | Q(organization__icontains=q))
    page, params = paginate(request, qs)
    return render(request, "workforceweb/admin_clients.html",
                  {"page": page, "params": params, "q": q})


def _admin_edit(request, model, form_cls, pk, back, heading, multipart):
    obj = get_object_or_404(model, pk=pk)
    form = form_cls(request.POST or None, request.FILES or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Saved.")
        return redirect(back)
    return render(request, "workforceweb/profile_form.html", {
        "form": form, "heading": heading, "multipart": multipart, "back": back})


@admin_required
def admin_worker_edit(request, pk):
    return _admin_edit(request, WorkerProfile, WorkerProfileForm, pk,
                       "workforceweb:admin_workers", "Edit worker", True)


@admin_required
def admin_client_edit(request, pk):
    return _admin_edit(request, ClientProfile, ClientProfileForm, pk,
                       "workforceweb:admin_clients", "Edit client", False)


@admin_required
@require_POST
def admin_user_action(request, kind, pk):
    model = {"worker": WorkerProfile, "client": ClientProfile}.get(kind)
    if model is None:
        messages.error(request, "Unknown action.")
        return redirect("workforceweb:admin_dashboard")
    profile = get_object_or_404(model, pk=pk)
    user = profile.user
    back = f"workforceweb:admin_{kind}s"
    if user.is_staff:
        messages.error(request, "Staff accounts can't be changed here.")
    elif request.POST.get("do") == "delete":
        name = profile.name
        user.delete()  # cascades to the profile and everything linked to it
        messages.success(request, f"{name} was deleted.")
    elif request.POST.get("do") == "toggle":
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        messages.success(request, f"{profile.name} is now "
                                  f"{'active' if user.is_active else 'deactivated'}.")
    return redirect(back)


@admin_required
def admin_reviews(request):
    """'Analyse Review' from the admin DFD: per-worker rating summary plus all reviews."""
    ranking = (_rated_workers().filter(review_count__gt=0).order_by("-avg_rating", "-review_count"))
    page, params = paginate(
        request, WorkReview.objects.select_related("author", "about", "work_request"))
    return render(request, "workforceweb/admin_reviews.html",
                  {"ranking": ranking[:10], "page": page, "params": params})


@admin_required
def admin_feedback(request):
    page, params = paginate(request, Feedback.objects.select_related("user"))
    return render(request, "workforceweb/admin_feedback.html", {"page": page, "params": params})
