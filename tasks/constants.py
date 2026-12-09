from django.db import models


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Admin"
    USER = "USER", "User"


class TaskStatus(models.TextChoices):
    TODO = "TODO", "To do"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    DONE = "DONE", "Done"
    OVERDUE = "OVERDUE", "Overdue"
    CLOSED = "CLOSED", "Closed"


# statuses that turn into OVERDUE once the due date has passed
OVERDUE_ELIGIBLE = (TaskStatus.TODO, TaskStatus.IN_PROGRESS)

ALLOWED_TRANSITIONS = {
    TaskStatus.TODO: {TaskStatus.IN_PROGRESS, TaskStatus.DONE},
    TaskStatus.IN_PROGRESS: {TaskStatus.TODO, TaskStatus.DONE},
    TaskStatus.DONE: {TaskStatus.TODO, TaskStatus.IN_PROGRESS},
    TaskStatus.OVERDUE: set(),
    TaskStatus.CLOSED: set(),
}
