from django.urls import include, path

urlpatterns = [
    path("api/", include("tasks.urls")),
]

handler404 = "tasks.views.not_found"
handler500 = "tasks.views.server_error"
