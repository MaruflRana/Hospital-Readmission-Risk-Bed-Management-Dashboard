from __future__ import annotations

from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect


class RoleBasedAccessMiddleware:
    """
    Simple RBAC based on URL prefixes + Django Groups.
    Designed to satisfy these rules:
      - /dashboard/  -> Manager only
      - /bed-board/  -> Nurse or Manager (Doctor allowed too)
      - /discharge/  -> Reception or Manager (Doctor allowed too)
      - Anonymous -> redirect to login for protected pages
    """

    PROTECTED_PREFIXES = ("/dashboard/", "/bed-board/", "/discharge/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or "/"

        # Allow public / auth / admin routes
        if (
            path.startswith("/admin/")
            or path.startswith("/accounts/")
            or path.startswith("/static/")
        ):
            return self.get_response(request)

        # If not protected, allow
        if not path.startswith(self.PROTECTED_PREFIXES):
            return self.get_response(request)

        # Protected routes: require login
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            login_url = getattr(settings, "LOGIN_URL", "/accounts/login/")
            qs = urlencode({"next": path})
            return redirect(f"{login_url}?{qs}")

        # Superusers can do everything
        if getattr(user, "is_superuser", False):
            return self.get_response(request)

        group_names = set(user.groups.values_list("name", flat=True))

        # Route rules
        if path.startswith("/dashboard/"):
            if "Manager" not in group_names:
                return HttpResponseForbidden("Forbidden")
            return self.get_response(request)

        if path.startswith("/bed-board/"):
            if not ({"Nurse", "Manager", "Doctor"} & group_names):
                return HttpResponseForbidden("Forbidden")
            return self.get_response(request)

        if path.startswith("/discharge/"):
            if not ({"Reception", "Manager", "Doctor"} & group_names):
                return HttpResponseForbidden("Forbidden")
            return self.get_response(request)

        # Default deny (shouldn't hit)
        return HttpResponseForbidden("Forbidden")
