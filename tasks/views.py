from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from .exceptions import error_body
from .models import Task
from .permissions import HasCronSecret, IsAdmin, IsAdminOrAssignee
from .responses import success
from .serializers import CloseOverdueSerializer, StatusUpdateSerializer, TaskSerializer
from .services import OverdueService, TaskStatusService


class ApiInfoView(APIView):
    """What you see when you open / or /api in a browser."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        return success(
            {
                "name": "Task Manager - task status service",
                "health": request.build_absolute_uri("/api/health"),
                "docs": "https://github.com/sayyedzafar85-ui/task-manager-django#readme",
                "endpoints": [
                    "POST /api/overdue/sync",
                    "PATCH /api/tasks/{id}/status",
                    "GET /api/tasks/overdue (admin)",
                    "POST /api/tasks/{id}/close (admin)",
                    "POST /api/tasks/close-overdue (admin)",
                ],
            }
        )


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        return success({"service": "task-lifecycle", "status": "ok"})


class SyncOverdueView(APIView):
    def post(self, request):
        count = OverdueService.mark_overdue_tasks()
        return success({"marked_overdue": count}, f"{count} task(s) marked as OVERDUE.")


class CronMarkOverdueView(APIView):
    authentication_classes = []
    permission_classes = [HasCronSecret]
    throttle_classes = []

    def get(self, request):
        count = OverdueService.mark_overdue_tasks()
        return success({"marked_overdue": count}, f"{count} task(s) marked as OVERDUE.")


class OverdueTaskListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        project_id = request.query_params.get("project_id", "")
        tasks = OverdueService.overdue_tasks(project_id=int(project_id) if project_id.isdigit() else None)
        return success(TaskSerializer(tasks, many=True).data)


class TaskStatusView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrAssignee]

    def patch(self, request, task_id):
        task = get_object_or_404(Task, pk=task_id)
        self.check_object_permissions(request, task)

        serializer = StatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        task = TaskStatusService.change_status(task.pk, serializer.validated_data["status"])
        return success(TaskSerializer(task).data, f"Task moved to {task.get_status_display()}.")


class CloseTaskView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, task_id):
        get_object_or_404(Task, pk=task_id)
        task = TaskStatusService.close_task(task_id, request.user)
        return success(TaskSerializer(task).data, "Task closed.")


class CloseOverdueTasksView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        serializer = CloseOverdueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        ids = TaskStatusService.close_overdue_tasks(request.user, **serializer.validated_data)
        return success(
            {"closed_count": len(ids), "closed_task_ids": ids},
            f"{len(ids)} overdue task(s) closed.",
        )


def not_found(request, exception=None):
    return JsonResponse(error_body("Endpoint not found."), status=404)


def server_error(request):
    return JsonResponse(error_body("Server error."), status=500)
