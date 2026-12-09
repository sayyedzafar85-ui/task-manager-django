import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from tasks.constants import Role, TaskStatus
from tasks.models import PersonalAccessToken, Project, Task, User


def make_user(role=Role.USER, email=None):
    email = email or f"{secrets.token_hex(4)}@example.com"
    return User.objects.create(name=email.split("@")[0], email=email, role=role)


def issue_token(user, expires_at=None):
    """Create a token exactly as Laravel Sanctum would and return the plain text."""
    plain = secrets.token_hex(20)
    record = PersonalAccessToken.objects.create(
        tokenable_type=settings.SANCTUM_TOKENABLE_TYPE,
        tokenable_id=user.pk,
        name="api-token",
        token=hashlib.sha256(plain.encode()).hexdigest(),
        expires_at=expires_at,
    )
    return f"{record.pk}|{plain}"


def make_project(name="Website relaunch"):
    return Project.objects.create(name=name)


def make_task(project, assignee, status=TaskStatus.TODO, days_until_due=3, **extra):
    return Task.objects.create(
        project=project,
        title=extra.pop("title", "Write copy"),
        status=status,
        priority=extra.pop("priority", "MEDIUM"),
        due_date=timezone.localdate() + timedelta(days=days_until_due),
        assigned_to=assignee,
        **extra,
    )
