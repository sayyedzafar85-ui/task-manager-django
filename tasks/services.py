from django.db import transaction
from django.utils import timezone

from .constants import ALLOWED_TRANSITIONS, OVERDUE_ELIGIBLE, TaskStatus
from .exceptions import TaskTransitionError
from .models import Task


class OverdueService:
    @staticmethod
    def today():
        return timezone.localdate()

    @classmethod
    def mark_overdue_tasks(cls, task_ids=None):
        """Moves every TODO / IN_PROGRESS task with a due date before today to OVERDUE."""
        queryset = Task.objects.filter(status__in=OVERDUE_ELIGIBLE, due_date__lt=cls.today())
        if task_ids is not None:
            queryset = queryset.filter(pk__in=task_ids)
        return queryset.update(status=TaskStatus.OVERDUE, updated_at=timezone.now())

    @classmethod
    def overdue_tasks(cls, project_id=None):
        cls.mark_overdue_tasks()
        queryset = (
            Task.objects.filter(status=TaskStatus.OVERDUE)
            .select_related("project", "assigned_to", "closed_by")
            .order_by("due_date", "pk")
        )
        if project_id is not None:
            queryset = queryset.filter(project_id=project_id)
        return queryset


class TaskStatusService:
    @staticmethod
    def _lock(task_id):
        return Task.objects.select_for_update().get(pk=task_id)

    @staticmethod
    def _get(task_id):
        return Task.objects.select_related("project", "assigned_to", "closed_by").get(pk=task_id)

    @classmethod
    def validate_transition(cls, task, new_status):
        current = task.status

        if current == TaskStatus.OVERDUE:
            if new_status == TaskStatus.IN_PROGRESS:
                raise TaskTransitionError(
                    "Overdue tasks cannot return to IN_PROGRESS. Only an admin can close an overdue task."
                )
            raise TaskTransitionError("Overdue tasks can only be closed by an admin.")
        if current == TaskStatus.CLOSED:
            raise TaskTransitionError("Closed tasks cannot be changed.")
        if new_status == TaskStatus.OVERDUE:
            raise TaskTransitionError("OVERDUE is set automatically when a task passes its due date.")
        if new_status == TaskStatus.CLOSED:
            raise TaskTransitionError("Only overdue tasks can be closed, and only by an admin.")
        if new_status == current:
            raise TaskTransitionError(f"Task is already {current}.")
        if new_status not in ALLOWED_TRANSITIONS[current]:
            raise TaskTransitionError(f"Cannot change status from {current} to {new_status}.")
        if current == TaskStatus.DONE and task.due_date < OverdueService.today():
            raise TaskTransitionError("This task is past its due date and cannot be reopened.")

    @classmethod
    def change_status(cls, task_id, new_status):
        # the cron may not have run yet, so check this task first
        OverdueService.mark_overdue_tasks(task_ids=[task_id])

        with transaction.atomic():
            task = cls._lock(task_id)
            cls.validate_transition(task, new_status)
            task.status = new_status
            task.save(update_fields=["status", "updated_at"])

        return cls._get(task_id)

    @classmethod
    def close_task(cls, task_id, admin):
        OverdueService.mark_overdue_tasks(task_ids=[task_id])

        with transaction.atomic():
            task = cls._lock(task_id)
            if task.status != TaskStatus.OVERDUE:
                raise TaskTransitionError(f"Only overdue tasks can be closed (this task is {task.status}).")
            task.status = TaskStatus.CLOSED
            task.closed_at = timezone.now()
            task.closed_by = admin
            task.save(update_fields=["status", "closed_at", "closed_by", "updated_at"])

        return cls._get(task_id)

    @classmethod
    def close_overdue_tasks(cls, admin, project_id=None, task_ids=None):
        OverdueService.mark_overdue_tasks()

        queryset = Task.objects.filter(status=TaskStatus.OVERDUE)
        if project_id is not None:
            queryset = queryset.filter(project_id=project_id)
        if task_ids is not None:
            queryset = queryset.filter(pk__in=task_ids)

        now = timezone.now()
        with transaction.atomic():
            ids = list(queryset.select_for_update().order_by("pk").values_list("pk", flat=True))
            Task.objects.filter(pk__in=ids).update(
                status=TaskStatus.CLOSED, closed_at=now, closed_by=admin, updated_at=now
            )
        return ids
