from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlparse
from pathlib import Path
import os,json,sqlite3,uuid
BASE="http://127.0.0.1:8875"
ID="c2002950-0e05-42ec-8117-38475878a63b"
D=Path(os.environ["MAKOLO_RECIPE_OUTPUT"]).resolve()
assert (D/"db.sqlite3").is_file(), "Use only the isolated synthetic recipe database."
def state():
    with sqlite3.connect((D/"db.sqlite3").as_uri()+"?mode=ro",uri=True) as c:
        return c.execute("select a.status,u.email from access_access a join accounts_user u on a.beneficiary_id=u.id where a.id=?",(uuid.UUID(ID).hex,)).fetchone()
assert state()==("valid","empty.participant@e2e.makolo.test"),state()
def login(p,email):
    p.goto(BASE+"/login/",wait_until="domcontentloaded",timeout=15000)
    p.locator('input[name=username],input[name=login],input[name=identifier],input[name=email]').first.fill(email)
    p.locator('input[type=password]').first.fill("Makolo-E2E-2026!")
    p.get_by_role("button",name="Se connecter").first.click()
    p.locator("#main-content").wait_for(timeout=15000)
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ["MAKOLO_HEADLESS_CHROMIUM"],headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--no-zygote"])
    c=b.new_context(viewport={"width":1440,"height":900})
    c.route("**/*",lambda r:r.continue_() if urlparse(r.request.url).port==8875 else r.abort())
    p=c.new_page();p.set_default_timeout(15000)
    login(p,"empty.participant@e2e.makolo.test")
    resp=p.goto(BASE+"/me/accesses/"+ID+"/",wait_until="domcontentloaded")
    assert resp.status==200
    valid=p.get_by_text("Valide",exact=True).first;expect(valid).to_be_visible()
    c.clear_cookies();login(p,"owner@e2e.makolo.test")
    p.goto(BASE+"/spaces/makolo-e2e-events/access/?q=empty.participant%40e2e.makolo.test",wait_until="domcontentloaded")
    form=p.locator('form[action*="'+ID+'"]')
    expect(form).to_have_count(1)
    form.get_by_role("button",name="Révoquer").click()
    expect(p.get_by_text("Accès révoqué",exact=False).first).to_be_visible()
    assert state()==("revoked","empty.participant@e2e.makolo.test")
    c.clear_cookies();login(p,"empty.participant@e2e.makolo.test")
    p.goto(BASE+"/discover/?q=Festival+Makolo+E2E",wait_until="domcontentloaded")
    expect(p.locator("article").filter(has_text="Festival Makolo E2E").first).to_contain_text("Accès révoqué")
    print(json.dumps({"scenario":"W10 continuation","id":ID,"synthetic":True,"grant_valid_from_first_run":True,"beneficiary_detail_valid":True,"exact_owner_revocation":True,"beneficiary_discovery_revoked":True,"result":"PASS"}))
    c.close();b.close()
