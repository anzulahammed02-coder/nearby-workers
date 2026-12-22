"""Create demo accounts and sample data so the site has something to show.

    python manage.py seed_demo

Demo passwords are deliberately simple, so this command refuses to run when
DEBUG is off unless you pass --force.
"""
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from workforceweb.models import (
    ClientProfile, Feedback, Work, WorkRequest, WorkReview, WorkerProfile,
)

User = get_user_model()

PASSWORD = "demo12345"
ADMIN_PASSWORD = "admin12345"

WORKERS = [
    ("ravi", "Ravi Kumar", "Electrician", "Kozhikode", 250, 8, "Wiring, fittings and repairs for homes and shops."),
    ("anita", "Anita Joseph", "Painter", "Kozhikode", 200, 5, "Interior and exterior painting, neat finish."),
    ("suresh", "Suresh Nair", "Mason", "Feroke", 300, 12, "Brickwork, plastering and small renovations."),
    ("meera", "Meera Das", "Plumber", "Calicut Beach", 220, 4, "Leak repairs, bathroom fittings, pipe work."),
    ("john", "John Mathew", "Carpenter", "Ramanattukara", 280, 10, "Custom furniture, doors and window frames."),
]
CLIENTS = [
    ("arun", "Arun Menon", "Menon Constructions"),
    ("sara", "Sara Thomas", ""),
]


class Command(BaseCommand):
    help = "Create demo admin, workers, clients and sample requests/reviews."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Run even when DEBUG is off.")

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts["force"]:
            raise CommandError("Refusing to create demo accounts with DEBUG off (use --force).")

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "admin@example.com", ADMIN_PASSWORD,
                                          first_name="Site Admin")

        workers = []
        for i, (u, name, trade, place, wage, yrs, about) in enumerate(WORKERS):
            user, created = User.objects.get_or_create(
                username=u, defaults={"first_name": name, "email": f"{u}@example.com"})
            if created:
                user.set_password(PASSWORD)
                user.save()
                WorkerProfile.objects.create(
                    user=user, gender="F" if u in ("anita", "meera") else "M", age=25 + i * 3,
                    address=f"{place}, Kerala", contact_no=f"98470000{i:02d}", designation=trade,
                    location=place, has_experience=True, years_of_experience=yrs,
                    wage_per_hour=Decimal(wage), job_description=about)
            workers.append(user.worker_profile)

        clients = []
        for i, (u, name, org) in enumerate(CLIENTS):
            user, created = User.objects.get_or_create(
                username=u, defaults={"first_name": name, "email": f"{u}@example.com"})
            if created:
                user.set_password(PASSWORD)
                user.save()
                ClientProfile.objects.create(
                    user=user, gender="M" if u == "arun" else "F", age=34 + i,
                    address="Kozhikode, Kerala", contact_no=f"90480000{i:02d}", organization=org)
            clients.append(user.client_profile)

        if not WorkRequest.objects.exists():
            arun, sara = clients
            Work.objects.create(client=arun, subject="Wiring for a new shop", designation="Electrician",
                                details="Full wiring and fittings for a 600 sq ft shop.",
                                no_of_hiring=2, location="Kozhikode")
            done = WorkRequest.objects.create(client=arun, worker=workers[0], designation="Electrician",
                                              work_location="Kozhikode", hours=8,
                                              status=WorkRequest.Status.COMPLETED)
            WorkReview.objects.create(work_request=done, author=arun.user, about=workers[0].user,
                                      rating=5, review="Neat work, on time and fairly priced.")
            WorkReview.objects.create(work_request=done, author=workers[0].user, about=arun.user,
                                      rating=5, review="Clear instructions and prompt payment.")
            WorkRequest.objects.create(client=sara, worker=workers[1], designation="Painter",
                                       work_location="Kozhikode", hours=16)
            WorkRequest.objects.create(client=arun, worker=workers[2], designation="Mason",
                                       work_location="Feroke", hours=24,
                                       status=WorkRequest.Status.ACCEPTED)
            Feedback.objects.create(user=sara.user, feedback="Easy to find workers nearby. Great idea!")

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"  Admin  : admin / {ADMIN_PASSWORD}   -> /Workforceweb/admin")
        self.stdout.write(f"  Client : arun / {PASSWORD}          -> /Workforceweb/client")
        self.stdout.write(f"  Worker : ravi / {PASSWORD}          -> /Workforceweb/worker")
