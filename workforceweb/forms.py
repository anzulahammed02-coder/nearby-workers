from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from .models import (
    ClientProfile, Feedback, Work, WorkRequest, WorkReview, WorkerProfile,
    GENDER_CHOICES, phone_validator,
)

User = get_user_model()


class StyledFormMixin:
    """Adds placeholders and CSS hooks so every form matches the site theme."""

    def _style(self):
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                continue
            if isinstance(widget, (forms.TextInput, forms.EmailInput, forms.NumberInput,
                                   forms.PasswordInput, forms.Textarea, forms.DateInput)):
                widget.attrs.setdefault(
                    "placeholder", field.label or name.replace("_", " ").capitalize())


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="User name", widget=forms.TextInput(
        attrs={"autofocus": True, "autocomplete": "username"}))
    password = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput(
        attrs={"autocomplete": "current-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class BaseRegisterForm(StyledFormMixin, forms.Form):
    name = forms.CharField(max_length=100)
    username = forms.CharField(max_length=30, label="User name")
    email = forms.EmailField()
    gender = forms.ChoiceField(choices=[("", "--Select--")] + GENDER_CHOICES)
    age = forms.IntegerField(min_value=18, max_value=80)
    address = forms.CharField(max_length=200)
    contact_no = forms.CharField(max_length=20, label="Contact number",
                                 validators=[phone_validator])
    password = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That user name is already taken.")
        return username

    def clean(self):
        cleaned = super().clean()
        pw, pw2 = cleaned.get("password"), cleaned.get("confirm_password")
        if pw and pw2 and pw != pw2:
            self.add_error("confirm_password", "Passwords do not match.")
        elif pw:
            try:
                validate_password(pw, User(username=cleaned.get("username", ""),
                                           email=cleaned.get("email", "")))
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return cleaned

    def _create_user(self):
        d = self.cleaned_data
        return User.objects.create_user(
            username=d["username"], email=d["email"], password=d["password"],
            first_name=d["name"],
        )

    def _common(self):
        d = self.cleaned_data
        return dict(gender=d["gender"], age=d["age"], address=d["address"],
                    contact_no=d["contact_no"])


class WorkerRegisterForm(BaseRegisterForm):
    designation = forms.CharField(max_length=200, help_text="e.g. Electrician, Mason, Painter")
    location = forms.CharField(max_length=200, label="Area you work in")
    has_experience = forms.BooleanField(required=False, label="I have previous experience")
    years_of_experience = forms.IntegerField(min_value=0, max_value=60, initial=0)
    wage_per_hour = forms.DecimalField(min_value=Decimal("1"), max_digits=8, decimal_places=2,
                                       label="Wage per hour")
    job_description = forms.CharField(required=False, max_length=1000, label="About my work",
                                      widget=forms.Textarea(attrs={"rows": 3}))
    resume = forms.FileField(required=False)

    field_order = ["name", "age", "gender", "username", "email", "address", "contact_no",
                   "designation", "location", "has_experience", "years_of_experience",
                   "wage_per_hour", "job_description", "resume", "password", "confirm_password"]

    def clean_resume(self):
        f = self.cleaned_data.get("resume")
        if f:
            if f.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Resume must be 2 MB or smaller.")
            if not f.name.lower().endswith((".pdf", ".doc", ".docx")):
                raise forms.ValidationError("Upload a PDF or Word document.")
        return f

    @transaction.atomic
    def save(self):
        d = self.cleaned_data
        user = self._create_user()
        return WorkerProfile.objects.create(
            user=user, designation=d["designation"], location=d["location"],
            has_experience=d["has_experience"], years_of_experience=d["years_of_experience"],
            wage_per_hour=d["wage_per_hour"], job_description=d["job_description"],
            resume=d.get("resume") or "", **self._common(),
        )


class ClientRegisterForm(BaseRegisterForm):
    organization = forms.CharField(required=False, max_length=200, label="Organisation / details")

    field_order = ["name", "gender", "age", "username", "email", "address", "contact_no",
                   "organization", "password", "confirm_password"]

    @transaction.atomic
    def save(self):
        user = self._create_user()
        return ClientProfile.objects.create(
            user=user, organization=self.cleaned_data["organization"], **self._common()
        )


class ProfileFormMixin(StyledFormMixin):
    """Edit a profile together with the name/email stored on the linked User.

    The extra `name` and `email` fields are added in __init__ because Django only
    collects declared fields from Form classes, not from a plain mixin.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.instance.user if self.instance.pk else None
        self.fields["name"] = forms.CharField(
            max_length=100, initial=user.first_name if user else "")
        self.fields["email"] = forms.EmailField(initial=user.email if user else "")
        self.order_fields(["name", "email"] + [f for f in self.fields if f not in ("name", "email")])
        self._style()

    def save(self, commit=True):
        profile = super().save(commit=commit)
        user = profile.user
        user.first_name = self.cleaned_data["name"]
        user.email = self.cleaned_data["email"]
        user.save(update_fields=["first_name", "email"])
        return profile


class WorkerProfileForm(ProfileFormMixin, forms.ModelForm):
    class Meta:
        model = WorkerProfile
        fields = ["gender", "age", "address", "contact_no", "designation", "location",
                  "has_experience", "years_of_experience", "wage_per_hour", "job_description",
                  "resume", "is_available"]
        widgets = {"job_description": forms.Textarea(attrs={"rows": 3})}

    def clean_resume(self):
        f = self.cleaned_data.get("resume")
        if f and hasattr(f, "size"):
            if f.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Resume must be 2 MB or smaller.")
            if not f.name.lower().endswith((".pdf", ".doc", ".docx")):
                raise forms.ValidationError("Upload a PDF or Word document.")
        return f


class ClientProfileForm(ProfileFormMixin, forms.ModelForm):
    class Meta:
        model = ClientProfile
        fields = ["gender", "age", "address", "contact_no", "organization"]


class WorkForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Work
        fields = ["subject", "designation", "details", "no_of_hiring", "location"]
        widgets = {"details": forms.Textarea(attrs={"rows": 3})}
        labels = {"subject": "Job title"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class WorkRequestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = WorkRequest
        fields = ["work", "work_location", "request_date", "hours"]
        widgets = {"request_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Work.objects.filter(client=client, status=Work.Status.OPEN) if client \
            else Work.objects.none()
        self.fields["work"].queryset = qs
        self.fields["work"].required = False
        self.fields["work"].label = "Related job post (optional)"
        self._style()

    def clean_request_date(self):
        from django.utils import timezone
        d = self.cleaned_data["request_date"]
        if d < timezone.localdate():
            raise forms.ValidationError("The date can't be in the past.")
        return d


class ReviewForm(StyledFormMixin, forms.ModelForm):
    rating = forms.TypedChoiceField(choices=[(i, f"{i} ★") for i in range(5, 0, -1)],
                                    coerce=int)

    class Meta:
        model = WorkReview
        fields = ["rating", "review"]
        widgets = {"review": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class FeedbackForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["feedback"]
        widgets = {"feedback": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
