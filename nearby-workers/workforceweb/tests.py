from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import ClientProfile, Feedback, WorkRequest, WorkReview, WorkerProfile

User = get_user_model()
PW = "S3cure-pass-99"


def make_worker(username="w1", wage=200, **kw):
    u = User.objects.create_user(username, f"{username}@x.com", PW, first_name=username.title())
    return WorkerProfile.objects.create(
        user=u, gender="M", age=30, address="Addr", contact_no="9847000000",
        designation=kw.get("designation", "Electrician"), location=kw.get("location", "Kozhikode"),
        wage_per_hour=Decimal(wage), years_of_experience=3, has_experience=True)


def make_client(username="c1"):
    u = User.objects.create_user(username, f"{username}@x.com", PW, first_name=username.title())
    return ClientProfile.objects.create(
        user=u, gender="F", age=40, address="Addr", contact_no="9847000001")


class RegistrationAndLoginTests(TestCase):
    def reg_data(self, **extra):
        d = {"action": "register", "reg-name": "Test Person", "reg-username": "tester",
             "reg-email": "t@x.com", "reg-gender": "M", "reg-age": "30", "reg-address": "Somewhere",
             "reg-contact_no": "9847012345", "reg-password": PW, "reg-confirm_password": PW}
        d.update(extra)
        return d

    def test_client_registration_creates_profile_and_logs_in(self):
        r = self.client.post(reverse("workforceweb:client"), self.reg_data())
        self.assertRedirects(r, reverse("workforceweb:client_dashboard"))
        self.assertTrue(ClientProfile.objects.filter(user__username="tester").exists())
        self.assertNotEqual(User.objects.get(username="tester").password, PW)  # hashed

    def test_worker_registration(self):
        data = self.reg_data(**{"reg-designation": "Mason", "reg-location": "Feroke",
                                "reg-years_of_experience": "2", "reg-wage_per_hour": "250"})
        r = self.client.post(reverse("workforceweb:worker"), data)
        self.assertRedirects(r, reverse("workforceweb:worker_dashboard"))
        self.assertEqual(WorkerProfile.objects.get().wage_per_hour, Decimal("250"))

    def test_duplicate_username_and_password_mismatch_rejected(self):
        make_client("tester")
        r = self.client.post(reverse("workforceweb:client"),
                             self.reg_data(**{"reg-confirm_password": "other"}))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "already taken")
        self.assertContains(r, "do not match")

    def test_login_wrong_role_rejected(self):
        make_client("c1")
        r = self.client.post(reverse("workforceweb:worker"), {
            "action": "login", "login-username": "c1", "login-password": PW})
        self.assertContains(r, "not a worker account")

    def test_login_ok(self):
        make_worker("w1")
        r = self.client.post(reverse("workforceweb:worker"), {
            "action": "login", "login-username": "w1", "login-password": PW})
        self.assertRedirects(r, reverse("workforceweb:worker_dashboard"))


class AccessControlTests(TestCase):
    def test_dashboards_require_matching_role(self):
        make_worker("w1"); make_client("c1")
        for name in ("client_dashboard", "worker_dashboard", "admin_dashboard", "feedback"):
            self.assertEqual(self.client.get(reverse(f"workforceweb:{name}")).status_code, 302)
        self.client.login(username="w1", password=PW)
        self.assertEqual(self.client.get(reverse("workforceweb:client_dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("workforceweb:worker_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("workforceweb:admin_dashboard")).status_code, 302)

    def test_non_staff_cannot_use_admin_login(self):
        make_worker("w1")
        r = self.client.post(reverse("workforceweb:admin_login"),
                             {"username": "w1", "password": PW})
        self.assertContains(r, "does not have admin access")

    def test_logout_requires_post(self):
        make_worker("w1"); self.client.login(username="w1", password=PW)
        self.assertEqual(self.client.get(reverse("workforceweb:logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("workforceweb:logout")).status_code, 302)


class RequestWorkflowTests(TestCase):
    def setUp(self):
        self.worker = make_worker("w1", wage=250)
        self.cp = make_client("c1")

    def send_request(self, hours=8, date=None):
        self.client.login(username="c1", password=PW)
        date = date or timezone.localdate()
        return self.client.post(
            reverse("workforceweb:client_worker_detail", args=[self.worker.pk]),
            {"work_location": "Site A", "request_date": date.isoformat(), "hours": hours})

    def test_request_wage_is_calculated(self):
        self.send_request(hours=6)
        self.assertEqual(WorkRequest.objects.get().total_wage, Decimal("1500.00"))

    def test_past_date_rejected(self):
        r = self.send_request(date=timezone.localdate() - timedelta(days=2))
        self.assertEqual(WorkRequest.objects.count(), 0)
        self.assertContains(r, "in the past")

    def test_full_lifecycle_and_reviews(self):
        self.send_request()
        req = WorkRequest.objects.get()
        # worker accepts
        self.client.login(username="w1", password=PW)
        self.client.post(reverse("workforceweb:worker_request_action", args=[req.pk, "accept"]))
        req.refresh_from_db(); self.assertEqual(req.status, "accepted")
        # a worker can't accept twice / reject after accepting
        self.client.post(reverse("workforceweb:worker_request_action", args=[req.pk, "reject"]))
        req.refresh_from_db(); self.assertEqual(req.status, "accepted")
        # review is blocked until completed
        r = self.client.get(reverse("workforceweb:review_create", args=[req.pk]))
        self.assertEqual(WorkReview.objects.count(), 0); self.assertEqual(r.status_code, 302)
        # client completes and reviews
        self.client.login(username="c1", password=PW)
        self.client.post(reverse("workforceweb:client_request_action", args=[req.pk, "complete"]))
        self.client.post(reverse("workforceweb:review_create", args=[req.pk]),
                         {"rating": 4, "review": "Good job"})
        rv = WorkReview.objects.get()
        self.assertEqual((rv.about, rv.rating), (self.worker.user, 4))
        self.assertEqual(self.worker.average_rating(), 4)
        # duplicate review blocked
        self.client.post(reverse("workforceweb:review_create", args=[req.pk]),
                         {"rating": 1, "review": "again"})
        self.assertEqual(WorkReview.objects.count(), 1)

    def test_other_worker_cannot_touch_request(self):
        self.send_request()
        make_worker("w2")
        self.client.login(username="w2", password=PW)
        req = WorkRequest.objects.get()
        r = self.client.post(reverse("workforceweb:worker_request_action", args=[req.pk, "accept"]))
        self.assertEqual(r.status_code, 404)


class SearchAndAdminTests(TestCase):
    def test_worker_search_filters(self):
        # Distinctive names: short strings could appear by chance in the CSRF token.
        make_worker("sparky", wage=200, designation="Electrician", location="Kozhikode")
        make_worker("brushy", wage=400, designation="Painter", location="Kochi")
        make_client("c1"); self.client.login(username="c1", password=PW)
        url = reverse("workforceweb:client_workers")
        self.assertContains(self.client.get(url, {"q": "painter"}), "Brushy")
        self.assertNotContains(self.client.get(url, {"q": "painter"}), "Sparky")
        self.assertNotContains(self.client.get(url, {"location": "kozhikode"}), "Brushy")
        self.assertNotContains(self.client.get(url, {"max_wage": "250"}), "Brushy")
        self.assertEqual(self.client.get(url, {"max_wage": "abc"}).status_code, 200)

    def test_admin_can_manage_users(self):
        w = make_worker("w1")
        User.objects.create_superuser("boss", "b@x.com", PW)
        self.client.login(username="boss", password=PW)
        for name in ("admin_dashboard", "admin_workers", "admin_clients", "admin_reviews",
                     "admin_feedback"):
            self.assertEqual(self.client.get(reverse(f"workforceweb:{name}")).status_code, 200)
        act = reverse("workforceweb:admin_user_action", args=["worker", w.pk])
        self.client.post(act, {"do": "toggle"})
        w.user.refresh_from_db(); self.assertFalse(w.user.is_active)
        self.client.post(act, {"do": "delete"})
        self.assertFalse(WorkerProfile.objects.exists())

    def test_feedback_flow(self):
        make_client("c1"); self.client.login(username="c1", password=PW)
        self.client.post(reverse("workforceweb:feedback"), {"feedback": "Nice site"})
        self.assertEqual(Feedback.objects.get().feedback, "Nice site")


class SmokeTests(TestCase):
    def test_public_pages(self):
        for name in ("home", "index", "admin_login", "client", "worker"):
            self.assertEqual(self.client.get(reverse(f"workforceweb:{name}")).status_code, 200)

    def test_root_redirects(self):
        self.assertRedirects(self.client.get("/"), "/Workforceweb/", fetch_redirect_response=False)

    @override_settings(DEBUG=True)
    def test_seed_demo_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)
        self.assertEqual(WorkerProfile.objects.count(), 5)
        self.assertEqual(ClientProfile.objects.count(), 2)


class RoleBarTests(TestCase):
    def test_logged_out_visitor_never_sees_role_bar(self):
        for name in ("client", "worker", "admin_login", "home"):
            r = self.client.get(reverse(f"workforceweb:{name}"))
            self.assertNotContains(r, "role-bar")
            self.assertNotContains(r, "Log out")


class ProfileEditTests(TestCase):
    """Regression: the profile pages used to crash with KeyError: 'name'."""

    def test_worker_can_open_and_edit_profile(self):
        w = make_worker("w1")
        self.client.login(username="w1", password=PW)
        url = reverse("workforceweb:worker_profile")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'name="name"')
        data = {"name": "New Name", "email": "new@x.com", "gender": "M", "age": 31,
                "address": "New addr", "contact_no": "9847000009", "designation": "Mason",
                "location": "Feroke", "has_experience": "on", "years_of_experience": 4,
                "wage_per_hour": "275", "job_description": "", "is_available": "on"}
        self.assertRedirects(self.client.post(url, data), url)
        w.refresh_from_db(); w.user.refresh_from_db()
        self.assertEqual((w.user.first_name, w.user.email, w.designation),
                         ("New Name", "new@x.com", "Mason"))

    def test_client_can_open_and_edit_profile(self):
        c = make_client("c1")
        self.client.login(username="c1", password=PW)
        url = reverse("workforceweb:client_profile")
        self.assertEqual(self.client.get(url).status_code, 200)
        data = {"name": "Renamed", "email": "r@x.com", "gender": "F", "age": 41,
                "address": "Addr", "contact_no": "9847000002", "organization": "Acme"}
        self.assertRedirects(self.client.post(url, data), url)
        c.user.refresh_from_db()
        self.assertEqual(c.user.first_name, "Renamed")

    def test_admin_can_open_edit_pages(self):
        w, c = make_worker("w1"), make_client("c1")
        User.objects.create_superuser("boss", "b@x.com", PW)
        self.client.login(username="boss", password=PW)
        for name, obj in (("admin_worker_edit", w), ("admin_client_edit", c)):
            self.assertEqual(
                self.client.get(reverse(f"workforceweb:{name}", args=[obj.pk])).status_code, 200)
