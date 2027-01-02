"""Synthetic actual Django GET routes rendered in headless Chromium.

Use an isolated SQLite fixture and explicit synthetic accounts only.
Tests do not send real interventions, use production, or certify unimplemented roles.
"""
import os
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse
from playwright.sync_api import sync_playwright
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate

class PlatformVisualRevision(TestCase):
    def test_authorized_navigation_and_rendering(self):
        if settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
            raise AssertionError("Synthetic SQLite only")
        User = get_user_model()
        admin = User.objects.create_user(username="recette-plateforme", first_name="Marie",last_name="Recette")
        curator = User.objects.create_user(username="recette-curation")
        visitor = User.objects.create_user(username="recette-utilisateur")
        staff = User.objects.create_user(username="recette-technique", is_staff=True)
        grant = grant_platform_role(profile=admin, role=SystemRoleCode.PLATFORM_ADMIN)
        grant_platform_role(profile=curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        output = Path(os.environ["PLATFORM_VISUAL_OUTPUT"])
        output.mkdir(parents=True,exist_ok=True)
        errors, checks = [], []
        route_name = reverse("platform_web:home")
        snapshots = {}
        def snapshot(actor, name, routes):
            self.client.force_login(actor)
            data = {}
            for route in routes:
                response = self.client.get(route)
                headers = {k:v for k,v in response.items() if k.lower() not in {
                    "content-length","connection","transfer-encoding","set-cookie","content-encoding"}}
                data[route] = (response.status_code, headers, response.content)
            snapshots[name] = data

        operation_path = reverse("platform_web:operations")
        paths = [route_name, operation_path, reverse("platform_web:investigate"),
                 reverse("platform_web:trust"), reverse("platform_web:curation"),
                 reverse("platform_web:subscriptions"), reverse("platform_web:system"),
                 reverse("platform_web:audit"),reverse("platform_web:recognition")]
        snapshot(admin,"admin",paths)
        snapshot(curator,"curateur",[route_name, reverse("platform_web:curation"),operation_path])
        snapshot(visitor,"ordinary",[route_name])
        snapshot(staff,"staff-without-authority",[route_name])
        role_permissions=list(RolePermission.objects.filter(role=grant.role).values_list("permission_id",flat=True))
        for name,code,path in (
            ("operations-limite",PermissionCode.PLATFORM_MANAGE,operation_path),
            ("trust-limite",PermissionCode.PLATFORM_TRUST_REVIEW,reverse("platform_web:trust")),
            ("grants-limite",PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,reverse("platform_web:subscriptions")),
        ):
            RolePermission.objects.filter(role=grant.role).exclude(permission__code=code).delete()
            snapshot(admin,name,[route_name,path])
            for permission_id in role_permissions:
                RolePermission.objects.get_or_create(role=grant.role,permission_id=permission_id)
        revoke_mandate(mandate=grant)
        snapshot(admin,"revoked",[route_name])

        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ["NOW_CHROMIUM"],headless=True)
            def render_page(name,width,label,route=route_name,expected=200):
                responses=snapshots[name]
                page=browser.new_page(viewport={"width":width,"height":900})
                page.on("pageerror",lambda e:errors.append(str(e)))
                def intercept(req):
                    u=urlsplit(req.request.url)
                    if u.hostname!="testserver": return req.abort()
                    if u.path.startswith(settings.STATIC_URL):
                        asset=finders.find(u.path[len(settings.STATIC_URL):])
                        if asset:
                            mime=mimetypes.guess_type(asset)[0] or "application/octet-stream"
                            if mime.startswith("text/") or mime=="application/javascript":
                                mime += "; charset=utf-8"
                            return req.fulfill(status=200,content_type=mime,body=Path(asset).read_bytes())
                        return req.fulfill(status=404,body="Not fixture asset")
                    if req.request.method!="GET": return req.abort()
                    path=u.path+("?" + u.query if u.query else "")
                    if path not in responses: return req.fulfill(status=404,body="Not fixture route")
                    code,headers,body=responses[path]
                    return req.fulfill(status=code,headers=headers,body=body)
                page.route("**/*",intercept)
                response=page.goto("http://testserver"+route,wait_until="domcontentloaded")
                assert response.status==expected,(label,response.status)
                checks.append({"scenario":label,"width":width,"status":response.status})
                if expected==200:
                    page.locator(".operator-who strong").wait_for(state="visible")
                    assert page.evaluate("document.documentElement.scrollWidth")<=width+1,(label,width)
                    page.screenshot(path=str(output/(label+".png")),full_page=True)
                return page
            for width in (390,820,1280,1680):
                page=render_page("admin",width,"admin-"+str(width))
                nav=page.get_by_role("navigation",name="Navigation Platform")
                if width<=800:
                    assert not nav.is_visible()
                    page.locator(".platform-navigation-disclosure > summary").click()
                assert nav.is_visible()
                assert page.get_by_text("Marie Recette",exact=True).is_visible()
                if width==1280:
                    page.get_by_role("navigation",name="Navigation Platform").get_by_role("link",name="Opérations").click()
                    assert "/platform/operations/" in page.url
                    page.screenshot(path=str(output/"operations.png"),full_page=True)
                page.close()
            page=render_page("curateur",390,"curateur")
            assert page.get_by_role("navigation",name="Navigation Platform").get_by_role("link",name="Opérations").count()==0
            page.close()
            for label in ("ordinary","staff-without-authority","revoked"):
                render_page(label,390,label,expected=403).close()
            for name,path in (
                ("operations-limite",operation_path),("trust-limite",reverse("platform_web:trust")),
                ("grants-limite",reverse("platform_web:subscriptions")),
            ):
                render_page(name,390,name,path).close()
            browser.close()
        self.assertEqual(errors,[])
        (output/"results.json").write_text(json.dumps({"scenarios":checks,"page_errors":errors},indent=2),encoding="utf-8")
