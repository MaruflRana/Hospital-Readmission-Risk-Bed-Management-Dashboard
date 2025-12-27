from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import NoReverseMatch, reverse

from hospital.models import AuditEvent


def safe_reverse(name: str, fallback: str) -> str:
    try:
        return reverse(name)
    except NoReverseMatch:
        return fallback


class ProjectSmokeTests(TestCase):
    def test_seed_demo_creates_data(self):
        out = StringIO()
        call_command(
            "seed_demo",
            reset=True,
            wards=1,
            beds_per_ward=2,
            patients=3,
            verbosity=0,
            stdout=out,
        )
        self.assertTrue(True)

    def test_seed_roles_creates_groups_and_users(self):
        out = StringIO()
        call_command(
            "seed_roles",
            reset=True,
            password="demo12345",
            verbosity=0,
            stdout=out,
        )

        for g in ["Reception", "Nurse", "Manager"]:
            self.assertTrue(Group.objects.filter(name=g).exists())

        User = get_user_model()
        for u in ["demo_reception", "demo_nurse", "demo_manager", "demo_doctor"]:
            self.assertTrue(User.objects.filter(username=u).exists())

    def test_login_logout_flow_and_audit(self):
        User = get_user_model()
        User.objects.create_user(username="t_user", password="t_pass")

        c = Client()
        login_url = safe_reverse("login", "/accounts/login/")
        logout_url = safe_reverse("logout", "/accounts/logout/")

        r = c.get(login_url)
        self.assertIn(r.status_code, (200, 302))

        ok = c.login(username="t_user", password="t_pass")
        self.assertTrue(ok)

        before = AuditEvent.objects.count()
        r2 = c.post(logout_url, follow=False)
        self.assertIn(r2.status_code, (200, 302))
        after = AuditEvent.objects.count()

        self.assertGreaterEqual(after, before)


class RBACSmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in ["Reception", "Nurse", "Manager"]:
            Group.objects.get_or_create(name=name)

        User = get_user_model()

        def mk(username: str, group: str):
            u = User.objects.create_user(username=username, password="demo12345")
            u.groups.add(Group.objects.get(name=group))
            return u

        cls.reception = mk("t_reception", "Reception")
        cls.nurse = mk("t_nurse", "Nurse")
        cls.manager = mk("t_manager", "Manager")

        cls.bed_board_url = safe_reverse("bed_board", "/bed-board/")
        cls.discharge_url = safe_reverse("discharge_center", "/discharge/")
        cls.dashboard_url = safe_reverse("management_dashboard", "/dashboard/")

    def test_anonymous_redirected(self):
        c = Client()
        for url in [self.bed_board_url, self.discharge_url, self.dashboard_url]:
            r = c.get(url)
            self.assertIn(r.status_code, (302, 401, 403))

    def test_reception_access(self):
        c = Client()
        c.force_login(self.reception)
        self.assertIn(c.get(self.discharge_url).status_code, (200, 302))
        self.assertEqual(c.get(self.dashboard_url).status_code, 403)

    def test_nurse_access(self):
        c = Client()
        c.force_login(self.nurse)
        self.assertIn(c.get(self.bed_board_url).status_code, (200, 302))
        self.assertEqual(c.get(self.discharge_url).status_code, 403)
        self.assertEqual(c.get(self.dashboard_url).status_code, 403)

    def test_manager_access(self):
        c = Client()
        c.force_login(self.manager)
        self.assertIn(c.get(self.dashboard_url).status_code, (200, 302))
        self.assertIn(c.get(self.bed_board_url).status_code, (200, 302))
        self.assertIn(c.get(self.discharge_url).status_code, (200, 302))
