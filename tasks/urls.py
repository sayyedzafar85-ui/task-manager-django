from django.urls import path

from . import views

urlpatterns = [
    path("", views.ApiInfoView.as_view()),
    path("health", views.HealthView.as_view()),
    path("overdue/sync", views.SyncOverdueView.as_view()),
    path("cron/mark-overdue", views.CronMarkOverdueView.as_view()),
    path("tasks/overdue", views.OverdueTaskListView.as_view()),
    path("tasks/close-overdue", views.CloseOverdueTasksView.as_view()),
    path("tasks/<int:task_id>/status", views.TaskStatusView.as_view()),
    path("tasks/<int:task_id>/close", views.CloseTaskView.as_view()),
]
