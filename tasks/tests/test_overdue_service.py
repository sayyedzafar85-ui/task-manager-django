from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from tasks.constants import TaskStatus
from tasks.services import OverdueService

from .factories import make_project, make_task, make_user


class MarkOverdueTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.project = make_project()

    def status_of(self, task):
        task.refresh_from_db()
        return task.status

    def test_past_due_todo_and_in_progress_become_overdue(self):
        todo = make_task(self.project, self.user, TaskStatus.TODO, days_until_due=-1)
        wip = make_task(self.project, self.user, TaskStatus.IN_PROGRESS, days_until_due=-5)

        self.assertEqual(OverdueService.mark_overdue_tasks(), 2)
        self.assertEqual(self.status_of(todo), TaskStatus.OVERDUE)
        self.assertEqual(self.status_of(wip), TaskStatus.OVERDUE)

    def test_done_closed_and_on_time_tasks_are_untouched(self):
        done = make_task(self.project, self.user, TaskStatus.DONE, days_until_due=-1)
        closed = make_task(self.project, self.user, TaskStatus.CLOSED, days_until_due=-1)
        due_today = make_task(self.project, self.user, TaskStatus.TODO, days_until_due=0)
        future = make_task(self.project, self.user, TaskStatus.IN_PROGRESS, days_until_due=2)

        self.assertEqual(OverdueService.mark_overdue_tasks(), 0)
        self.assertEqual(self.status_of(done), TaskStatus.DONE)
        self.assertEqual(self.status_of(closed), TaskStatus.CLOSED)
        self.assertEqual(self.status_of(due_today), TaskStatus.TODO)
        self.assertEqual(self.status_of(future), TaskStatus.IN_PROGRESS)

    def test_is_idempotent(self):
        make_task(self.project, self.user, TaskStatus.TODO, days_until_due=-1)
        self.assertEqual(OverdueService.mark_overdue_tasks(), 1)
        self.assertEqual(OverdueService.mark_overdue_tasks(), 0)

    def test_management_command(self):
        task = make_task(self.project, self.user, TaskStatus.TODO, days_until_due=-2)
        out = StringIO()
        call_command("mark_overdue", stdout=out)
        self.assertIn("1 task(s) marked as OVERDUE", out.getvalue())
        self.assertEqual(self.status_of(task), TaskStatus.OVERDUE)
