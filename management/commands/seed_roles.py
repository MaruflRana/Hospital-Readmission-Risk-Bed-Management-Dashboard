from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

DEMO_PREFIX = "demo_"
DEFAULT_PASSWORD = "demo12345"


class Command(BaseCommand):
    help = "Create demo Groups and demo Users (Reception/Nurse/Manager/Doctor)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete demo_* users first, then recreate.")
        parser.add_argument("--password", type=str, default=DEFAULT_PASSWORD, help="Password for demo users.")

    @transaction.atomic
    def handle(self, *args, **opts):
        reset = bool(opts["reset"])
        pwd = str(opts["password"])

        # 1) Groups (RBAC roles)
        group_names = ["Reception", "Nurse", "Manager", "Doctor"]
        groups = {name: Group.objects.get_or_create(name=name)[0] for name in group_names}

        User = get_user_model()

        # 2) Optional reset
        if reset:
            User.objects.filter(username__startswith=DEMO_PREFIX).delete()

        # 3) Create/update users
        def upsert_user(username: str, *, is_staff: bool = False, is_superuser: bool = False):
            u, created = User.objects.get_or_create(
                username=username,
                defaults={"is_staff": is_staff, "is_superuser": is_superuser},
            )
            if not created:
                u.is_staff = is_staff
                u.is_superuser = is_superuser
            u.is_active = True
            u.set_password(pwd)
            u.save()
            return u

        # NOTE:
        # - Keep doctor NOT staff so /admin/ is not accessible.
        # - If you want manager to use /admin/, set is_staff=True for manager.
        demo_reception = upsert_user("demo_reception", is_staff=False)
        demo_nurse = upsert_user("demo_nurse", is_staff=False)
        demo_manager = upsert_user("demo_manager", is_staff=False)
        demo_doctor = upsert_user("demo_doctor", is_staff=False)

        # 4) Assign groups
        demo_reception.groups.set([groups["Reception"]])
        demo_nurse.groups.set([groups["Nurse"]])
        demo_manager.groups.set([groups["Manager"]])
        demo_doctor.groups.set([groups["Doctor"]])

        self.stdout.write(self.style.SUCCESS("Roles seed complete"))
        self.stdout.write(f"Password set to: {pwd}")
        self.stdout.write("Users: demo_reception, demo_nurse, demo_manager, demo_doctor")
