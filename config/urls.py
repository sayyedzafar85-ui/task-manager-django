from django.urls import include, path

from tasks.views import ApiInfoView

urlpatterns = [
    path("", ApiInfoView.as_view()),
    path("api", ApiInfoView.as_view()),
    path("api/", include("tasks.urls")),
]

handler404 = "tasks.views.not_found"
handler500 = "tasks.views.server_error"
