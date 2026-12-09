from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from tasks.constants import Role, TaskStatus

from .factories import issue_token, make_project, make_task, make_user


class ApiTestCase(TestCase):
    def setUp(self):
        self.admin = make_user(Role.ADMIN, "admin@example.com")
        self.alice = make_user(Role.USER, "alice@example.com")
        self.bob = make_user(Role.USER, "bob@example.com")
        self.project = make_project()

    def client_for(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_token(user)}")
        return client

    def change_status(self, user, task, new_status):
        return self.client_for(user).patch(
            f"/api/tasks/{task.pk}/status", {"status": new_status}, format="json"
        )


class AuthenticationTests(ApiTestCase):
    def test_missing_token_is_401(self):
        task = make_task(self.project, self.alice)
        response = APIClient().patch(f"/api/tasks/{task.pk}/status", {"status": "DONE"}, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["success"])

    def test_tampered_token_is_401(self):
        token = issue_token(self.alice)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}x")
        self.assertEqual(client.post("/api/overdue/sync").status_code, 401)

    def test_expired_token_is_401(self):
        token = issue_token(self.alice, expires_at=timezone.now() - timedelta(minutes=1))
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = client.post("/api/overdue/sync")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["message"], "Token has expired.")

    def test_health_is_public(self):
        self.assertEqual(APIClient().get("/api/health").status_code, 200)

    def test_api_root_is_public(self):
        for url in ("/", "/api", "/api/"):
            response = APIClient().get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertIn("endpoints", response.json()["data"])


class StatusChangeTests(ApiTestCase):
    def test_assignee_moves_task_forward(self):
        task = make_task(self.project, self.alice, TaskStatus.TODO)

        response = self.change_status(self.alice, task, TaskStatus.IN_PROGRESS)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["status"], TaskStatus.IN_PROGRESS)
        self.assertEqual(body["data"]["assignee"]["email"], "alice@example.com")

        self.assertEqual(self.change_status(self.alice, task, TaskStatus.DONE).status_code, 200)

    def test_other_user_cannot_change_task(self):
        task = make_task(self.project, self.alice)
        self.assertEqual(self.change_status(self.bob, task, TaskStatus.IN_PROGRESS).status_code, 403)

    def test_admin_can_change_any_task(self):
        task = make_task(self.project, self.alice)
        self.assertEqual(self.change_status(self.admin, task, TaskStatus.IN_PROGRESS).status_code, 200)

    def test_overdue_task_cannot_return_to_in_progress(self):
        task = make_task(self.project, self.alice, TaskStatus.OVERDUE, days_until_due=-1)

        response = self.change_status(self.alice, task, TaskStatus.IN_PROGRESS)
        self.assertEqual(response.status_code, 422)
        self.assertIn("cannot return to IN_PROGRESS", response.json()["message"])
        task.refresh_from_db()
        self.assertEqual(task.status, TaskStatus.OVERDUE)

    def test_overdue_rule_applies_even_before_cron_runs(self):
        # Past due but still IN_PROGRESS in the database: the cron has not run yet.
        task = make_task(self.project, self.alice, TaskStatus.IN_PROGRESS, days_until_due=-1)

        response = self.change_status(self.alice, task, TaskStatus.DONE)
        self.assertEqual(response.status_code, 422)
        task.refresh_from_db()
        self.assertEqual(task.status, TaskStatus.OVERDUE)

    def test_overdue_and_closed_cannot_be_set_by_hand(self):
        task = make_task(self.project, self.alice)
        self.assertEqual(self.change_status(self.admin, task, TaskStatus.OVERDUE).status_code, 422)
        self.assertEqual(self.change_status(self.admin, task, TaskStatus.CLOSED).status_code, 422)

    def test_done_task_past_due_cannot_be_reopened(self):
        task = make_task(self.project, self.alice, TaskStatus.DONE, days_until_due=-1)
        self.assertEqual(self.change_status(self.alice, task, TaskStatus.IN_PROGRESS).status_code, 422)

    def test_invalid_status_value_is_validation_error(self):
        task = make_task(self.project, self.alice)
        response = self.change_status(self.alice, task, "FINISHED")
        self.assertEqual(response.status_code, 422)
        self.assertIn("status", response.json()["errors"])

    def test_unknown_task_is_404(self):
        response = self.client_for(self.admin).patch(
            "/api/tasks/9999/status", {"status": "DONE"}, format="json"
        )
        self.assertEqual(response.status_code, 404)


class CloseTests(ApiTestCase):
    def test_only_admin_can_close(self):
        task = make_task(self.project, self.alice, TaskStatus.OVERDUE, days_until_due=-1)
        response = self.client_for(self.alice).post(f"/api/tasks/{task.pk}/close")
        self.assertEqual(response.status_code, 403)

    def test_admin_closes_overdue_task(self):
        task = make_task(self.project, self.alice, TaskStatus.OVERDUE, days_until_due=-1)

        response = self.client_for(self.admin).post(f"/api/tasks/{task.pk}/close")
        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.status, TaskStatus.CLOSED)
        self.assertEqual(task.closed_by_id, self.admin.pk)
        self.assertIsNotNone(task.closed_at)

    def test_admin_can_close_past_due_task_before_cron_marks_it(self):
        task = make_task(self.project, self.alice, TaskStatus.TODO, days_until_due=-1)
        self.assertEqual(self.client_for(self.admin).post(f"/api/tasks/{task.pk}/close").status_code, 200)

    def test_task_that_is_not_overdue_cannot_be_closed(self):
        task = make_task(self.project, self.alice, TaskStatus.IN_PROGRESS)
        response = self.client_for(self.admin).post(f"/api/tasks/{task.pk}/close")
        self.assertEqual(response.status_code, 422)

    def test_bulk_close_by_project(self):
        other_project = make_project("Other")
        a = make_task(self.project, self.alice, TaskStatus.OVERDUE, days_until_due=-1)
        b = make_task(self.project, self.bob, TaskStatus.TODO, days_until_due=-3)
        untouched = make_task(other_project, self.bob, TaskStatus.OVERDUE, days_until_due=-1)
        on_time = make_task(self.project, self.alice, TaskStatus.TODO, days_until_due=2)

        response = self.client_for(self.admin).post(
            "/api/tasks/close-overdue", {"project_id": self.project.pk}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(sorted(response.json()["data"]["closed_task_ids"]), sorted([a.pk, b.pk]))
        for task, expected in [(untouched, TaskStatus.OVERDUE), (on_time, TaskStatus.TODO)]:
            task.refresh_from_db()
            self.assertEqual(task.status, expected)

    def test_overdue_list_is_admin_only(self):
        make_task(self.project, self.alice, TaskStatus.TODO, days_until_due=-1)
        self.assertEqual(self.client_for(self.alice).get("/api/tasks/overdue").status_code, 403)

        response = self.client_for(self.admin).get("/api/tasks/overdue")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["data"]), 1)


class CronTests(ApiTestCase):
    @override_settings(CRON_SECRET="s3cret")
    def test_cron_requires_secret(self):
        make_task(self.project, self.alice, TaskStatus.TODO, days_until_due=-1)
        self.assertEqual(APIClient().get("/api/cron/mark-overdue").status_code, 403)

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer s3cret")
        response = client.get("/api/cron/mark-overdue")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["marked_overdue"], 1)

    @override_settings(CRON_SECRET="")
    def test_cron_disabled_without_secret(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer ")
        self.assertEqual(client.get("/api/cron/mark-overdue").status_code, 403)
