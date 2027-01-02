from playwright.sync_api import sync_playwright,expect
from urllib.parse import urlparse
import json,re,os,tempfile
from pathlib import Path
BASE='http://127.0.0.1:8875'; PASSWORD='Makolo-E2E-2026!'
def login(p,email='participant@e2e.makolo.test'):
 p.goto(BASE+'/login/');p.locator('input[name=username],input[name=login],input[name=identifier],input[name=email]').first.fill(email);p.locator('input[type=password]').first.fill(PASSWORD);p.get_by_role('button',name='Se connecter').first.click();p.locator('#main-content').wait_for()
def go(p,path):return p.goto(BASE+path,wait_until='domcontentloaded')
def context(b,w=1440):
 c=b.new_context(viewport={'width':w,'height':900}); c.route('**/*',lambda r:r.continue_() if urlparse(r.request.url).port==8875 else r.abort()); return c
out={}
def step(name,fun):
 try: out[name]={'result':'PASS','evidence':fun()}
 except Exception as e:out[name]={'result':'FAIL_REVIEW','evidence':str(e)[:500]}
 print(name,out[name],flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('MAKOLO_HEADLESS_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-zygote'])
 c=context(b); p=c.new_page()
 def w01():
  go(p,'/discover/possibilities/activity/5e5c8fbf-eff1-47c7-9841-8e9b744d94d9/')
  a=p.get_by_role('link',name='Makolo E2E Events',exact=True)
  href=a.get_attribute('href');a.click();p.wait_for_url('**'+href)
  expect(p.get_by_role('heading',name='Makolo E2E Events').first).to_be_visible()
  p.go_back();expect(p.get_by_role('heading',name='Festival Makolo E2E')).to_be_visible()
  return {'owner':href,'return':urlparse(p.url).path}
 step('W01',w01)
 def w04():
  go(p,'/discover/?place=Lubumbashi&when=tomorrow')
  p.get_by_label('Type',exact=True).select_option('transport')
  p.get_by_role('button',name='Appliquer').first.click()
  expect(p.get_by_role('heading',name='Lubumbashi → Kolwezi E2E')).to_be_visible()
  expect(p.get_by_role('heading',name='Discovery Event E2E')).to_have_count(0)
  a=p.get_by_role('link',name='Je réserve');href=a.get_attribute('href');a.click();p.wait_for_url('**'+href)
  assert '/transport/departures/' in p.url
  return href
 step('W04',w04)
 c.close();c=context(b);p=c.new_page();login(p)
 def w03():
  go(p,'/me/');p.locator('#desktop-sidebar').get_by_role('link',name='En cours',exact=True).click()
  p.wait_for_url('**/me/ongoing/')
  expect(p.locator('main').get_by_role('heading',name='En cours',exact=True)).to_be_visible()
  expect(p.get_by_role('heading',name='Inscription communautaire E2E').first).to_be_visible()
  p.locator('#desktop-sidebar').get_by_role('link',name='Moi',exact=True).click();p.wait_for_url('**/me/moi/')
  expect(p.get_by_role('heading',name='Passeport Makolo')).to_be_visible();expect(p.get_by_role('heading',name='Mes ressources')).to_be_visible()
  return urlparse(p.url).path
 step('W03',w03)
 def w05():
  go(p,'/discover/?q=Lubumbashi+%E2%86%92+Kolwezi+E2E')
  article=p.locator('article').filter(has_text='Lubumbashi → Kolwezi E2E').first
  action=article.locator('button[aria-pressed]'); expect(action).to_have_count(1)
  if action.get_attribute('aria-pressed')=='true': action.click();expect(action).to_have_attribute('aria-pressed','false')
  original_label=action.get_attribute('aria-label');action.click();expect(action).to_have_attribute('aria-pressed','true')
  go(p,'/discover/bookmarks/');expect(p.get_by_role('heading',name='Lubumbashi → Kolwezi E2E')).to_be_visible()
  return {'button':original_label,'persisted':True}
 step('W05',w05)
 def w06():
  go(p,'/me/journeys/9a358404-f52a-422e-bfdc-f1f57536816d/')
  expect(p.get_by_role('heading',name='Documents et ressources')).to_be_visible()
  expect(p.get_by_text('Guide de préparation E2E')).to_be_visible()
  expect(p.get_by_text('Soumis',exact=True)).to_be_visible()
  go(p,'/me/');assert p.get_by_role('link',name=re.compile('Compléter.*Informations de préparation E2E',re.I)).count()==0
  return 'already submitted from original scenario; resource and Now attention independently verified on fixture copy'
 step('W06',w06)
 def r12():
  go(p,'/subscription/')
  card=p.locator('article').filter(has_text='Makolo E2E Profil Plus').first
  card.get_by_role('link',name='Voir les détails').click()
  expect(p.get_by_role('heading',name='Ce qui changerait')).to_be_visible()
  expect(p.get_by_text('Aperçu sans engagement',exact=True)).to_be_visible()
  p.get_by_role('button',name='Confirmer le changement').click();p.wait_for_url('**/subscription/')
  expect(p.get_by_text('Confirmer votre choix',exact=False).first).to_be_visible()
  return 'preview then owner confirmation redirected; outstanding condition visible'
 step('R12a',r12)
 def w13():
  results=[]
  for w in [320,360,390,430,480,768,1440]:
   p.set_viewport_size({'width':w,'height':900});go(p,'/me/ongoing/')
   expect(p.get_by_role('link',name='Créer un financement')).to_be_visible()
   p.wait_for_timeout(100);over=p.evaluate('document.documentElement.scrollWidth-innerWidth')
   results.append([w,over])
  assert all(n<=1 for w,n in results),results
  return results
 step('W13',w13)
 c.close();c=context(b);p=c.new_page();login(p,'owner@e2e.makolo.test')
 def w12():
  go(p,'/spaces/makolo-e2e-events/')
  p.locator('#desktop-sidebar').get_by_role('link',name='Découvrir',exact=True).click();p.wait_for_url('**/spaces/makolo-e2e-events/discover/')
  p.go_back();p.wait_for_url('**/spaces/makolo-e2e-events/')
  go(p,'/spaces/makolo-e2e-events/us/');expect(p.get_by_role('heading',name=re.compile('Qui sommes-nous'))).to_be_visible();return p.url
 step('W12',w12);c.close();b.close()
# Keep explicit operator output; otherwise use an exclusive private directory.
OUTPUT=Path(os.environ['MAKOLO_RECIPE_OUTPUT']) if 'MAKOLO_RECIPE_OUTPUT' in os.environ else Path(tempfile.mkdtemp(prefix='makolo-recipe-'))
(OUTPUT/'retest-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print('Recipe evidence directory:', OUTPUT, flush=True)
