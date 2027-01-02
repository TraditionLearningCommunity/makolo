"""Headless visual qualification of genuine Django routes on synthetic data.
No server socket: Chromium is served exact Django test-client responses and
project static files via Playwright route interception. No production data.
"""
import os, sys, io, json, mimetypes
from pathlib import Path
from datetime import timedelta
from urllib.parse import urlsplit

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_ENV", "test")
import django
django.setup()
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test.runner import DiscoverRunner
from django.urls import reverse
from django.utils import timezone
from django.conf import settings
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from core.test_now_media_entry import NowMediaEntryTests, BODY
from journeys.collaboration_services import create_artifact
from journeys.collaboration_models import JourneyStep
from journeys.models import Journey, JourneyStatus, WorkflowKind, JourneyRequest
from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus
from organizations.models import Organization
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role, grant_activity_role
from django.contrib.auth import get_user_model
from recognition.economy import redeem_reward
from recognition.models import RewardDefinition
from recognition.services import get_or_create_account

OUTPUT=Path(os.environ["NOW_VISUAL_OUTPUT"])
OUTPUT.mkdir(parents=True, exist_ok=True)
CHROMIUM=os.environ["NOW_CHROMIUM"]
ORIGIN="http://testserver"

class NowVisualQualification(TestCase):
    def test_real_profile_space_routes_render_and_interact(self):
        NowMediaEntryTests.setUp(self)
        picture=Image.new("RGB",(720,440),"#FAF7F5")
        draw=ImageDraw.Draw(picture)
        draw.rounded_rectangle((40,70,680,370),radius=32,fill="#5232DB")
        draw.rounded_rectangle((95,130,625,310),radius=20,fill="#FF704D")
        draw.text((145,180),"IMAGE DE RECETTE SYNTHETIQUE",fill="#0F172A")
        buffer=io.BytesIO();picture.save(buffer,format="PNG")
        image=create_artifact(journey=self.journey,step=self.step,uploaded_by=self.user,
           kind="other",title="Aperçu de préparation",uploaded_file=SimpleUploadedFile("preview.png",buffer.getvalue(),content_type="image/png"))
        self.user.first_name="Recette";self.user.save(update_fields=["first_name"])
        now=timezone.now()
        second=Activity.objects.create(created_by=self.user,owner_profile=self.user,title="Démarche de formation")
        journey=Journey.objects.create(initiated_by=self.user,beneficiary=self.user,activity=second,workflow=WorkflowKind.REGISTRATION,status=JourneyStatus.APPROVED)
        JourneyStep.objects.create(journey=journey,title="Préparer inscription",is_required=True,due_at=now+timedelta(hours=2),created_by=self.user)
        waiting_activity=Activity.objects.create(created_by=self.user,owner_profile=self.user,title="Réponse attendue pour la formation")
        Journey.objects.create(initiated_by=self.user,beneficiary=self.user,activity=waiting_activity,
            workflow=WorkflowKind.REGISTRATION,status=JourneyStatus.PENDING_APPROVAL,expires_at=now-timedelta(minutes=1))
        space=Organization.objects.create(name="Espace de recette",slug="now-visual-space",created_by=self.user)
        grant_space_role(profile=self.user,space=space,role=SystemRoleCode.SPACE_OWNER,granted_by=self.user)
        activity=Activity.objects.create(title="Atelier collectif",slug="now-visual-atelier",created_by=self.user,space=space,status=ActivityStatus.PUBLISHED,visibility=ActivityVisibility.PUBLIC)
        Occurrence.objects.create(activity=activity,label="Atelier collectif en cours",start_at=now-timedelta(minutes=10),end_at=now+timedelta(hours=1),status=OccurrenceStatus.SCHEDULED)
        # A live occurrence alone is intentionally not a Now intervention.
        # Create a legitimate pending JourneyRequest for an authorized reviewer.
        grant_activity_role(profile=self.user, activity=activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.user)
        applicant=get_user_model().objects.create_user(username="now-visual-applicant",email="now-visual-applicant@example.test")
        pending=Journey.objects.create(initiated_by=applicant,beneficiary=applicant,activity=activity,workflow=WorkflowKind.REGISTRATION,status=JourneyStatus.SUBMITTED)
        JourneyRequest.objects.create(journey=pending,requester=applicant)
        sender=get_or_create_account(profile=applicant)
        sender.points_balance=100; sender.lifetime_earned=100; sender.save()
        reward=RewardDefinition.objects.create(code="visual-recipe-gift",version=1,name="Bénéfice de recette pour l’espace",
            points_cost=20,beneficiary_allowed=True,acceptance_required=True,fulfillment={"owner_domain":"external"})
        redeem_reward(owner_account=sender,reward=reward,idempotency_key="visual-recipe-gift-1",
            actor_profile=applicant,beneficiary_space=space)

        self.client.force_login(self.user)
        profile=reverse("core:participant-home")
        collective=reverse("organizations:console-entry",kwargs={"slug":space.slug})
        responses={}
        def save(url,**kwargs):
            resp=self.client.get(url,**kwargs)
            self.assertEqual(resp.status_code,200,url)
            body=b"".join(resp.streaming_content) if resp.streaming else resp.content
            headers={k:v for k,v in resp.items() if k.lower() not in {"content-length","connection","transfer-encoding","set-cookie"}}
            responses[url]=(resp.status_code,headers,body)
            return resp
        p=save(profile); s=save(collective)
        # Read authorized actual media routes; no private restricted fixture is published.
        for artifact in (self.doc,self.pdf,image):
            url=reverse("personal-projections:now-journey-artifact-media",kwargs={"artifact_id":artifact.pk})
            if artifact==self.doc:save(url+"?view=text",HTTP_ACCEPT="*/*")
            else:save(url)
        self.assertContains(p,"data-now-identity")
        self.assertContains(p,"data-now-image")
        self.assertContains(p,"data-now-text-preview")
        self.assertContains(p,"Aperçu de préparation")
        self.assertNotContains(p,"SECRET RESTREINT")
        self.assertContains(s,"data-now-identity")
        self.assertContains(s,"Atelier collectif")
        self.assertContains(s,"Demande reçue")
        self.assertNotContains(s,"SECRET RESTREINT")
        self.assertNotContains(s,"Aperçu de préparation")
        events=[];errors=[]
        def route_request(route):
            url=urlsplit(route.request.url)
            if url.netloc!="testserver":
                return route.abort()
            path=url.path+("?" + url.query if url.query else "")
            if path in responses:
                code,headers,body=responses[path]
                return route.fulfill(status=code,headers=headers,body=body)
            if url.path.startswith(settings.STATIC_URL):
                filename=url.path[len(settings.STATIC_URL):]
                asset=finders.find(filename)
                if asset:
                    return route.fulfill(status=200,content_type=mimetypes.guess_type(filename)[0] or "application/octet-stream",body=Path(asset).read_bytes())
            return route.fulfill(status=404,body="Not part of synthetic qualification")
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True)
            for width,height,label,path in [(1366,768,"profile-desktop",profile),(390,844,"profile-mobile",profile),(1366,768,"space-desktop",collective),(390,844,"space-mobile",collective)]:
                page=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
                page.on("pageerror",lambda ex:errors.append(str(ex)))
                page.route("**/*",route_request)
                page.goto(ORIGIN+path,wait_until="domcontentloaded")
                page.locator("[data-now-tools]").wait_for(state="visible")
                page.locator("[data-now-identity]").first.wait_for(state="visible")
                page.screenshot(path=str(OUTPUT/(label+".png")),full_page=True)
                n=page.locator("[data-now-identity]").count()
                assert n>0
                # Search cannot invent a business selection; all items return after clearing it.
                page.locator("[data-now-search]").fill("zzzz-absent-de-recette")
                assert page.locator("[data-now-identity]:visible").count()==0
                page.locator("[data-now-filter-status]").wait_for(state="visible")
                page.locator("[data-now-search]").fill("")
                assert page.locator("[data-now-identity]:visible").count()==n
                if label.startswith("profile"):
                    img=page.locator("[data-now-image]").first
                    img.click()
                    page.locator("#now-image-dialog").wait_for(state="visible")
                    assert not page.locator("#now-n2-focus").is_visible()
                    page.locator("[data-now-image-zoom]").click()
                    assert page.locator("[data-now-image-zoom]").get_attribute("aria-pressed")=="true"
                    if label=="profile-mobile":
                        page.screenshot(path=str(OUTPUT/"profile-mobile-image.png"))
                    page.locator("[data-now-image-close]").click()
                    page.locator("#now-image-dialog").wait_for(state="hidden")
                    details=page.locator("details[data-now-text-preview]").first
                    details.locator("summary").click()
                    details.locator("[data-now-text-output]").wait_for(state="visible")
                    assert BODY in details.locator("[data-now-text-output]").inner_text()
                    assert not details.locator("[data-now-text-output] img").count()
                focus=page.locator("[data-now-focus-trigger]").first
                focus.click()
                page.locator("#now-n2-focus").wait_for(state="visible")
                assert not page.locator("#now-image-dialog").is_visible()
                if label in ("space-desktop","profile-mobile"):
                    page.screenshot(path=str(OUTPUT/(label+"-depth.png")),full_page=True)
                page.locator("#now-n2-close").click()
                page.locator("#now-n2-focus").wait_for(state="hidden")
                events.append({"viewport":[width,height],"route":label,"situations":n,"search_clear":True,"depth":True,"image_text":label.startswith("profile")})
                page.close()
            browser.close()
        (OUTPUT/"resultats.json").write_text(json.dumps({"scenarios":events,"page_errors":errors,"transport":"Django test client real GET + Chromium route interception; no socket"},ensure_ascii=False,indent=2),encoding="utf-8")
        self.assertFalse(errors,errors)

if __name__=="__main__":
    assert settings.IS_TEST and settings.DATABASES["default"]["ENGINE"]=="django.db.backends.sqlite3"
    from django.db import connections
    connections["default"].settings_dict["TEST"]["NAME"]=str(OUTPUT.parent/"visual-test-only.sqlite3")
    sys.exit(bool(DiscoverRunner(verbosity=2,interactive=False,keepdb=True).run_tests(["__main__.NowVisualQualification", *sys.argv[1:]])))
