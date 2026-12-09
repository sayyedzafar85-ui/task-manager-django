from django.core.management.base import BaseCommand

from tasks.services import OverdueService


class Command(BaseCommand):
    help = "Mark every TODO / IN_PROGRESS task past its due date as OVERDUE."

    def handle(self, *args, **options):
        count = OverdueService.mark_overdue_tasks()
        self.stdout.write(self.style.SUCCESS(f"{count} task(s) marked as OVERDUE."))
