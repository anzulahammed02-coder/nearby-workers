from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


def _role_required(check, login_name, message):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.is_authenticated and check(request.user):
                return view(request, *args, **kwargs)
            messages.warning(request, message)
            return redirect(login_name)
        return wrapper
    return decorator


worker_required = _role_required(
    lambda u: hasattr(u, "worker_profile") and not u.is_staff,
    "workforceweb:worker", "Please log in as a worker to continue.")
client_required = _role_required(
    lambda u: hasattr(u, "client_profile") and not u.is_staff,
    "workforceweb:client", "Please log in as a client to continue.")
admin_required = _role_required(
    lambda u: u.is_staff, "workforceweb:admin_login", "Admin login required.")


def member_required(view):
    """Any logged-in worker or client (used for shared pages like feedback)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        u = request.user
        if u.is_authenticated and (hasattr(u, "worker_profile") or hasattr(u, "client_profile")):
            return view(request, *args, **kwargs)
        messages.warning(request, "Please log in to continue.")
        return redirect("workforceweb:index")
    return wrapper
