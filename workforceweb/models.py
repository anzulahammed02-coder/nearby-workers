"""
Data model for NearBy Workers.

Mapping from the original MySQL design (see docs/original-documentation):

    WORKER            -> WorkerProfile   (linked to Django's User for login)
    Work Provider     -> ClientProfile   (linked to Django's User for login)
    Works             -> Work            (a job posted by a client)
    Work Request      -> WorkRequest     (a client asking a specific worker)
    Work_review       -> WorkReview
    Feedbacks         -> Feedback

Improvements over the original schema: passwords are hashed by Django's auth
system (the old table stored a plain varchar), phone numbers are strings (an
INT cannot hold leading zeros or '+'), and requests link to both client and
worker so each side can see them.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

User = get_user_model()

phone_validator = RegexValidator(
    r"^\+?[0-9 \-]{7,15}$", "Enter a valid phone number (7-15 digits, optional leading +)."
)

GENDER_CHOICES = [("M", "Male"), ("F", "Female"), ("O", "Other")]


class PersonProfile(models.Model):
    """Fields shared by workers and clients."""

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    age = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(18), MaxValueValidator(80)]
    )
    address = models.CharField(max_length=200)
    contact_no = models.CharField("contact number", max_length=20, validators=[phone_validator])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    @property
    def name(self):
        return self.user.first_name or self.user.username

    @property
    def email(self):
        return self.user.email

    def __str__(self):
        return self.name


class WorkerProfile(PersonProfile):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="worker_profile")
    designation = models.CharField(
        max_length=200, help_text="Your trade or role, e.g. Electrician, Mason, Painter."
    )
    location = models.CharField(
        "area you stay / work in", max_length=200,
        help_text="Town or neighbourhood. Clients search on this to find workers near them.",
    )
    has_experience = models.BooleanField("I have previous experience", default=False)
    years_of_experience = models.PositiveSmallIntegerField(default=0)
    job_description = models.TextField("about my work", max_length=1000, blank=True)
    wage_per_hour = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("1"))]
    )
    resume = models.FileField(upload_to="resumes/", blank=True)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def average_rating(self):
        return self.user.reviews_received.aggregate(avg=models.Avg("rating"))["avg"]


class ClientProfile(PersonProfile):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="client_profile")
    organization = models.CharField(
        "organisation / details", max_length=200, blank=True,
        help_text="Company or a short description of who you are (optional).",
    )

    class Meta:
        ordering = ["-created_at"]


class Work(models.Model):
    """A job a client has posted for workers to see."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name="works")
    subject = models.CharField(max_length=200)
    designation = models.CharField("worker type needed", max_length=200)
    details = models.TextField(max_length=1000)
    no_of_hiring = models.PositiveSmallIntegerField("workers needed", default=1,
                                                    validators=[MinValueValidator(1)])
    location = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.subject


class WorkRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name="requests")
    worker = models.ForeignKey(WorkerProfile, on_delete=models.CASCADE, related_name="requests")
    work = models.ForeignKey(Work, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="requests")
    designation = models.CharField(max_length=200)
    work_location = models.CharField(max_length=200)
    request_date = models.DateField("date needed", default=timezone.localdate)
    hours = models.PositiveSmallIntegerField(
        "estimated hours", default=8, validators=[MinValueValidator(1), MaxValueValidator(240)]
    )
    total_wage = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        # Wage is always derived from the worker's hourly rate at request time.
        if self._state.adding:
            self.total_wage = self.worker.wage_per_hour * self.hours
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.client} -> {self.worker} ({self.get_status_display()})"


class WorkReview(models.Model):
    """A review one party leaves about the other after a completed request."""

    work_request = models.ForeignKey(WorkRequest, on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_written")
    about = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    review = models.CharField(max_length=200)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review_date = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-review_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["work_request", "author"], name="one_review_per_side")
        ]

    def __str__(self):
        return f"{self.rating}/5 by {self.author}"


class Feedback(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedbacks")
    feedback = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user}: {self.feedback[:40]}"
