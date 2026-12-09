from django.db import models

from .constants import Role, TaskStatus

# These tables are created by the Laravel migrations, so the models are
# unmanaged and only map the columns this service needs.


class User(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)

    is_authenticated = True
    is_anonymous = False

    class Meta:
        managed = False
        db_table = "users"

    def __str__(self):
        return self.email

    @property
    def is_admin(self):
        return self.role == Role.ADMIN


class PersonalAccessToken(models.Model):
    tokenable_type = models.CharField(max_length=255)
    tokenable_id = models.BigIntegerField()
    name = models.CharField(max_length=255)
    token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "personal_access_tokens"

    def __str__(self):
        return f"{self.name} (user {self.tokenable_id})"


class Project(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = "projects"

    def __str__(self):
        return self.name


class Task(models.Model):
    project = models.ForeignKey(Project, on_delete=models.DO_NOTHING, related_name="tasks")
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)  # noqa: DJ001 - nullable in the Laravel schema
    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.TODO)
    priority = models.CharField(max_length=10)
    due_date = models.DateField()
    assigned_to = models.ForeignKey(
        User, on_delete=models.DO_NOTHING, db_column="assigned_to", related_name="assigned_tasks"
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        User, on_delete=models.DO_NOTHING, db_column="closed_by", null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        managed = False
        db_table = "tasks"

    def __str__(self):
        return f"#{self.pk} {self.title} ({self.status})"
