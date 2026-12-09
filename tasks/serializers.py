from rest_framework import serializers

from .constants import TaskStatus
from .models import Task


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=TaskStatus.choices)


class CloseOverdueSerializer(serializers.Serializer):
    project_id = serializers.IntegerField(required=False, min_value=1)
    task_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, allow_empty=False, max_length=500
    )


class TaskSerializer(serializers.ModelSerializer):
    project = serializers.SerializerMethodField()
    assignee = serializers.SerializerMethodField()
    closed_by = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "project",
            "assignee",
            "closed_at",
            "closed_by",
            "updated_at",
        ]

    def get_project(self, task):
        return {"id": task.project_id, "name": task.project.name}

    def get_assignee(self, task):
        user = task.assigned_to
        return {"id": user.pk, "name": user.name, "email": user.email}

    def get_closed_by(self, task):
        if task.closed_by_id is None:
            return None
        return {"id": task.closed_by.pk, "name": task.closed_by.name}
