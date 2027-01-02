"""User-oriented headless qualification against isolated localhost only.
Real requests unless marked otherwise. No interaction with production or paid provider.
Source reference: 2683041703637dc749edd0ce3e0a8f563e3ad02f.
Replay with isolated synthetic seeded DB, server port 8875.
"""
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
from urllib.parse import urlparse
import re,json,base64,traceback,sys,os,tempfile
BASE='http://127.0.0.1:8875'; PASSWORD='Makolo-E2E-2026!'
ROOT=Path(os.environ.get('MAKOLO_RECIPE_ROOT','.'))
# Keep explicit operator output; otherwise use an exclusive private directory.
OUTPUT=Path(os.environ['MAKOLO_RECIPE_OUTPUT']) if 'MAKOLO_RECIPE_OUTPUT' in os.environ else Path(tempfile.mkdtemp(prefix='makolo-recipe-'))
print('Recipe evidence directory:', OUTPUT, flush=True)
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l0cAAAAASUVORK5CYII=')
results=[]
def nav(p,path):
    res=p.goto(path,wait_until='domcontentloaded')
    assert res is not None
    return res.status
def accessible(p,text):
    expect(p.get_by_text(text,exact=False).first).to_be_visible(timeout=3500)
def heading(p,text):expect(p.get_by_role('heading',name=text).first).to_be_visible(timeout=3500)
def click(p,role,name):p.get_by_role(role,name=name).first.click(timeout=3500)
def login(p,email='participant@e2e.makolo.test',at=None):
    nav(p,at or '/login/')
    field=p.locator('input[name="username"],input[name="login"],input[name="identifier"],input[name="email"]').first
    expect(field).to_be_visible()
    field.fill(email)
    p.locator('input[type="password"]').first.fill(PASSWORD)
    click(p,'button','Se connecter')
    expect(p.locator('#main-content')).to_be_visible()
    assert '/login/' not in p.url,p.url
def new_context(browser,width=1440):
    c=browser.new_context(base_url=BASE,viewport={'width':width,'height':900},locale='fr-FR',timezone_id='Africa/Lubumbashi')
    external=[]
    def route(r):
        u=urlparse(r.request.url)
        if u.hostname in ('127.0.0.1','localhost') and u.port==8875:r.continue_()
        elif u.hostname=='tile.openstreetmap.org':r.fulfill(status=200,content_type='image/png',body=(ROOT/'static/brand/apple-touch-icon.png').read_bytes())
        else:
            external.append(u.hostname);r.abort('blockedbyclient')
    c.route('**/*',route)
    return c,external
def scenario(browser,id,actor,f,source,width=1440):
    c,blocked=new_context(browser,width)
    p=c.new_page();p.set_default_timeout(4500)
    warnings=[];responses=[]
    p.on('pageerror',lambda error:warnings.append(str(error)[:200]))
    p.on('response',lambda r:responses.append([r.status,urlparse(r.url).path]) if urlparse(r.url).hostname in ('127.0.0.1','localhost') and r.status>=400 else None)
    result={'id':id,'actor':actor,'source':source,'proof':'headless UI against actual isolated Django','width':width}
    try:
        detail=f(p,c)
        result.update(status='PASS',observed=detail)
    except Exception as exc:
        result.update(status='FAIL_REVIEW',reason=str(exc).split('Call log:')[0][:500])
        try:
            result['observed_headings']=p.get_by_role('heading').all_text_contents()[:12]
            result['observed_fragment']=p.locator('#main-content').inner_text(timeout=1000)[:600]
        except Exception:pass
    finally:
        result.update(final_path=urlparse(p.url).path,server_responses=responses[-20:],js_errors=warnings,blocked_external=sorted(set(x for x in blocked if x)))
        c.close()
    results.append(result);print(id,result['status'],result.get('reason',''),flush=True)

def public(p,c):
    assert nav(p,'/')==200
    heading(p,re.compile('Ça vous intéresserait',re.I))
    p.get_by_label('Rechercher des possibilités').fill('Festival Makolo E2E')
    click(p,'button','Rechercher')
    heading(p,'Festival Makolo E2E')
    click(p,'link','Festival Makolo E2E')
    heading(p,'Festival Makolo E2E')
    click(p,'link','Makolo E2E Events');heading(p,'Makolo E2E Events')
    p.go_back();heading(p,'Festival Makolo E2E')
    return 'Search → event → organizer → return, anonymous public records'
def private_login(p,c):
    nav(p,'/tickets/')
    assert '/login/' in p.url and 'next=' in p.url
    login(p,at='/tickets/')
    assert '/tickets/' in p.url
    accessible(p,'Mes accès')
    return 'Visitor private link preserved across real login'
def personal(p,c):
    login(p);nav(p,'/me/')
    sidebar=p.locator('#desktop-sidebar')
    for label in ['Maintenant','Découvrir','Makolo Mark','En cours','Moi']:
        expect(sidebar.get_by_role('link',name=label,exact=True)).to_be_visible()
    sidebar.get_by_role('link',name='En cours',exact=True).click();heading(p,'Ce qui continue')
    accessible(p,'Inscription communautaire E2E')
    p.locator('#desktop-sidebar').get_by_role('link',name='Moi',exact=True).click()
    heading(p,'Passeport Makolo');heading(p,'Mes ressources')
    return 'Canonical navigation leads to real acquired personal context (ongoing, passport/resources)'
def discovery(p,c):
    nav(p,'/discover/?place=Lubumbashi&when=tomorrow')
    heading(p,'Discovery Event E2E');heading(p,'Lubumbashi → Kolwezi E2E')
    assert p.get_by_text('Discovery Private E2E').count()==0
    assert p.get_by_text('Discovery Unlisted E2E').count()==0
    p.get_by_label('Type').select_option('transport');click(p,'button','Appliquer')
    heading(p,'Lubumbashi → Kolwezi E2E');assert p.get_by_role('heading',name='Discovery Event E2E').count()==0
    click(p,'link','Réserver')
    assert '/transport/departures/' in p.url
    return 'Filter public event and route; private/unlisted excluded; owner handoff Transport'
def bookmark(p,c):
    login(p);nav(p,'/discover/?q=Lubumbashi+%E2%86%92+Kolwezi+E2E')
    article=p.locator('article').filter(has_text='Lubumbashi → Kolwezi E2E').first
    expect(article).to_be_visible()
    old=article.get_by_role('button',name='Enregistré')
    if old.count():old.click()
    article=p.locator('article').filter(has_text='Lubumbashi → Kolwezi E2E').first
    article.get_by_role('button',name='Enregistrer').click()
    nav(p,'/discover/bookmarks/');heading(p,'Lubumbashi → Kolwezi E2E')
    return 'Actual bookmark persisted; separate from action/purchase'
def mark_draft(p,c):
    login(p);nav(p,'/mark/');input=p.locator('[data-mk-mark-form] textarea')
    input.fill('Intention locale test')
    p.locator('[data-mk-mark-files]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':PNG})
    tiles=p.locator('[data-mk-mark-references] .mk-mark-file-tile')
    expect(tiles).to_have_count(1)
    c.set_offline(True);p.locator('[data-mk-mark-save]').click();expect(input).to_be_empty()
    input.fill('Second brouillon test');p.locator('[data-mk-mark-save]').click();expect(input).to_be_empty()
    c.set_offline(False);p.reload()
    p.locator('[data-mk-mark-drafts-open]').click()
    listing=p.locator('[data-mk-mark-drafts]')
    expect(listing.locator('.mk-mark-draft-row')).to_have_count(2)
    listing.locator('.mk-mark-draft-open').filter(has_text='Intention locale test').click()
    expect(input).to_have_value('Intention locale test');expect(tiles).to_have_count(1)
    p.reload();expect(input).to_have_value('Intention locale test');expect(tiles).to_have_count(1)
    return 'Offline saves 2 drafts, actual IndexedDB reload/resume including image; no backend receipt asserted'
def mark_text(p,c):
    login(p);nav(p,'/mark/')
    p.locator('[data-mk-mark-form] textarea').fill('Je cherche quelque chose à faire ce soir')
    p.locator('[data-mk-mark-send]').click()
    p.wait_for_url(re.compile('/discover/\\?q='),timeout=4500)
    return 'Mark text→actual existing discovery destination'
def mark_receipt(p,c):
    login(p);nav(p,'/mark/')
    p.locator('[data-mk-mark-form] textarea').fill('Préparer cette image de test')
    p.locator('[data-mk-mark-files]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':PNG})
    with p.expect_response(lambda r:'/mark/intake/' in r.url and r.request.method=='POST') as info:
        p.locator('[data-mk-mark-send]').click()
    result=info.value;assert result.status in (200,201),result.status
    d=result.json()['data']
    assert d['processing_state']=='staged' and not d['interpretation_confirmed'] and not d['action_confirmed']
    expect(p.locator('[data-mk-mark-feedback]')).to_contain_text('Demande reçue')
    expect(p.locator('[data-mk-mark-references] .mk-mark-file-tile')).to_have_count(0)
    assert p.locator('[data-mk-mark-form] textarea').input_value()==''
    return {'real_receipt_status':result.status,'processing_state':d['processing_state'],'interpretation_confirmed':False,'action_confirmed':False,'followup_ui_links':p.locator('main a').all_text_contents()[:10]}
def recognition_error(p,c):
    login(p);nav(p,'/mark/')
    res=p.evaluate("""async()=>{const fd=new FormData();fd.append('csrfmiddlewaretoken',document.querySelector('[name=csrfmiddlewaretoken]').value);Object.entries({intent:'Utiliser cet avantage',selected_kind:'recognition_reward',selected_id:'00000000-0000-4000-8000-000000000001',confirm_code:'redeem_recognition',confirm_target_id:'00000000-0000-4000-8000-000000000001',idempotency_key:'00000000000000000000000000000000'}).forEach(([k,v])=>fd.append(k,v));const z=await fetch('/mark/',{method:'POST',body:fd});return {status:z.status};}""")
    assert res['status']!=500,'500 on exact confirmation form shape; synthetic target deliberately unknown, before authorization'
    return res
def m2(p,c):
    login(p);nav(p,'/me/')
    click(p,'link',re.compile('Compléter.*Informations de préparation E2E',re.I))
    heading(p,'Informations de préparation E2E')
    p.get_by_label('Point de rendez-vous préféré').fill('Accueil principal')
    click(p,'button','Soumettre');accessible(p,'Formulaire soumis.')
    click(p,'link',re.compile('Retour à la démarche',re.I));heading(p,'Documents et instructions');accessible(p,'Guide de préparation E2E')
    nav(p,'/me/');assert p.get_by_role('link',name=re.compile('Compléter.*Informations de préparation E2E',re.I)).count()==0
    return 'Requirement form submitted, resource accessible, attention removed on Now'
def service_permission(p,c):
    login(p,'service.manager@e2e.makolo.test')
    jid='2ba34e06-cf8d-4e66-8a55-f7271bac6cf0'
    assert nav(p,f'/services/operator/journeys/{jid}/')==200;accessible(p,'Document complémentaire requis')
    assert p.get_by_text('Document restreint Services E2E').count()==0
    c.clear_cookies();login(p,'service.same-space@e2e.makolo.test')
    assert nav(p,f'/services/operator/journeys/{jid}/')==404
    return 'Authorized manager sees case not restricted document; member-only refused'
def dossier(p,c):
    login(p);nav(p,'/objectives/')
    heading(p,'Mes démarches');click(p,'link',re.compile('Créer un dossier',re.I))
    p.locator('input[name="title"]').fill('Dossier Qualification Web')
    p.locator('textarea[name="description"]').fill('Situation de test isolé')
    click(p,'button',re.compile('Créer le dossier',re.I));heading(p,'Dossier Qualification Web')
    p.locator('[data-dialog-open="dossier-link"]').click()
    p.locator('#dossier-link select[name="journey"]').select_option(label='Accompagnement Services V1 E2E')
    p.locator('#dossier-link button[type="submit"]').click()
    expect(p.locator('[data-dossier-content]')).to_contain_text('Accompagnement Services V1 E2E')
    p.reload();expect(p.locator('[data-dossier-content]')).to_contain_text('Accompagnement Services V1 E2E')
    return 'User created Dossier and linked real previously acquired Journey, persists reload'
def payment(p,c):
    nav(p,'/events/festival-makolo-e2e/')
    click(p,'link',re.compile('Acheter le billet|Obtenir des billets',re.I))
    assert '/login/' in p.url
    p.locator('input[name="username"],input[name="login"],input[name="identifier"],input[name="email"]').first.fill('participant@e2e.makolo.test')
    p.locator('input[type=password]').first.fill(PASSWORD);click(p,'button','Se connecter')
    assert '/tickets/buy/' in p.url
    p.get_by_label('Quantité').fill('1');click(p,'button',re.compile('Créer la commande',re.I))
    click(p,'link',re.compile('Payer maintenant',re.I))
    provider=p.locator('[name=provider]');expect(provider).to_have_value('sandbox')
    method=p.locator('[name=method]')
    if method.locator('option').count()>1:method.select_option(index=1)
    click(p,'button',re.compile('^Payer',re.I));click(p,'button',re.compile('Simuler un paiement réussi',re.I));accessible(p,'Paiement sandbox confirmé')
    nav(p,'/discover/?q=Festival+Makolo+E2E')
    card=p.locator('article').filter(has_text='Festival Makolo E2E').first
    expect(card).to_contain_text('Vous avez accès')
    assert card.get_by_role('link',name=re.compile('Acheter le billet',re.I)).count()==0
    card.get_by_role('link',name=re.compile('Voir mon billet|Voir mon accès',re.I)).first.click()
    accessible(p,'Valide')
    nav(p,'/notifications/');heading(p,'Paiement confirmé')
    return 'Anonymous purchase resumed after auth; sandbox only, actual access, notification'
def grants(p,c):
    login(p,'owner@e2e.makolo.test');nav(p,'/spaces/makolo-e2e-events/access/')
    click(p,'link','Accorder un accès')
    p.get_by_label('Adresse e-mail du bénéficiaire').fill('empty.participant@e2e.makolo.test')
    p.get_by_label('Activité').select_option(label='Festival Makolo E2E')
    opt=p.get_by_label('Session / date').locator('option').filter(has_text='Festival Makolo E2E').first
    p.get_by_label('Session / date').select_option(opt.get_attribute('value'))
    p.get_by_label('Motif interne').fill('Invitation qualification isolée')
    click(p,'button',re.compile('Accorder l’accès',re.I));accessible(p,'Accès accordé')
    c.clear_cookies();login(p,'empty.participant@e2e.makolo.test');nav(p,'/me/accesses/')
    click(p,'link',re.compile('Festival Makolo E2E'));accessible(p,'Valide')
    c.clear_cookies();login(p,'owner@e2e.makolo.test');nav(p,'/spaces/makolo-e2e-events/access/?q=empty.participant%40e2e.makolo.test')
    p.locator('article').filter(has_text='Festival Makolo E2E').first.get_by_role('button',name='Révoquer').click();accessible(p,'Accès révoqué')
    c.clear_cookies();login(p,'empty.participant@e2e.makolo.test');nav(p,'/discover/?q=Festival+Makolo+E2E')
    expect(p.locator('article').filter(has_text='Festival Makolo E2E').first).to_contain_text('Accès révoqué')
    return 'Owner grants/revokes canonical Access, beneficiary sees both facts'
def role_scanner(p,c):
    login(p,'scanner@e2e.makolo.test');assert nav(p,'/scanner/event/festival-makolo-e2e/')==200
    heading(p,'Festival Makolo E2E');assert nav(p,'/scanner/event/atelier-makolo-visuel/')==404
    return 'Assigned event accessible and unassigned denied'
def platform(p,c):
    login(p,'staff@e2e.makolo.test');assert nav(p,'/operations/')==200;heading(p,'Makolo Operations Center')
    assert nav(p,'/platform/')==200
    heading(p,'Vue d’ensemble')
    c.clear_cookies();login(p);assert nav(p,'/operations/')==403;assert nav(p,'/platform/')==403;assert nav(p,'/platform/system/')==403
    return 'Platform and Operations staff-only checked by direct URLs incl nested, no role inferred from menu'
def subscription(p,c):
    login(p);nav(p,'/subscription/')
    heading(p,'Mon abonnement');card=p.locator('article').filter(has_text='Makolo E2E Profil Plus').first
    card.get_by_role('link',name='Voir ce qui changerait').click()
    heading(p,'Ce qui changerait');accessible(p,'Cet aperçu ne modifie pas l’abonnement')
    click(p,'button','Confirmer le changement')
    p.wait_for_url('**/subscription/');accessible(p,'Makolo E2E Profil Plus')
    accessible(p,'Confirmer votre choix')
    return 'Preview explicitly non-mutating; requested change remains conditions-based, not falsely entitled'
def space_navigation(p,c):
    login(p,'owner@e2e.makolo.test');nav(p,'/spaces/')
    click(p,'link',re.compile('Makolo E2E Events'))
    accessible(p,'Agir au nom de')
    p.locator('#desktop-sidebar').get_by_role('link',name='Découvrir',exact=True).click()
    assert '/spaces/makolo-e2e-events/discover/' in p.url
    p.go_back();assert p.url.endswith('/spaces/makolo-e2e-events/')
    nav(p,'/spaces/makolo-e2e-events/us/');heading(p,re.compile('Qui sommes-nous'))
    return 'Context selected from list, navigation and browser back across collective destinations'
def w7(p,c):
    login(p,'owner@e2e.makolo.test');nav(p,'/spaces/makolo-e2e-events/overview/')
    r=[]
    for label in ['Partenaires','Fidélité','Reconnaissance','Confiance','Financements','Acquisition']:
        link=p.get_by_role('link',name=label,exact=True).first
        if link.count():
            href=link.get_attribute('href');status=nav(p,href)
            owner=p.get_by_role('link',name='Ouvrir les outils').first
            downstream=None
            if owner.count():
                ownerhref=owner.get_attribute('href');downstream=[ownerhref,nav(p,ownerhref)]
            r.append([label,href,status,downstream]);nav(p,'/spaces/makolo-e2e-events/overview/')
        else:r.append([label,None,None])
    assert all(x[2]==200 and (len(x)<4 or not x[3] or x[3][1]==200) for x in r),str(r)
    return {'scope':'owner', 'reachable_w7':r,'not_mutation_test':True}
def documents(p,c):
    login(p,'owner@e2e.makolo.test');nav(p,'/spaces/makolo-e2e-events/us/documents/')
    heading(p,'Documents');p.locator('summary').filter(has_text='Ajouter').first.click()
    p.locator('input[name=title]').fill('Qualification Document Confidentiel')
    content=b'Makolo synthetic qualification only'
    p.locator('input[name=file]').first.set_input_files({'name':'preuve.txt','mimeType':'text/plain','buffer':content})
    p.locator('select[name=visibility]').select_option('restricted')
    click(p,'button','Déposer');heading(p,'Qualification Document Confidentiel')
    docpath=urlparse(p.url).path
    download=p.get_by_role('link',name='Télécharger',exact=True).first.get_attribute('href')
    fetched=p.request.get(download);assert fetched.status==200 and fetched.body()==content
    p.locator('summary').filter(has_text='Nouvelle version').click()
    p.locator('input[name=file]').set_input_files({'name':'preuve-v2.txt','mimeType':'text/plain','buffer':b'Version two test'})
    p.locator('form[action$="/versions/"] button[type=submit]').click()
    accessible(p,'Version 2');accessible(p,'Version 1')
    c.clear_cookies();login(p,'participant@e2e.makolo.test');assert nav(p,docpath) in (403,404)
    assert p.request.get(download).status in (403,404)
    return 'Confidential document upload/download exact bytes, version retained, unrelated personal user denied detail/file'
def day(p,c):
    login(p,'m8c.participant@e2e.makolo.test');nav(p,'/me/accesses/?q=M8-C+action+r%C3%A9elle+E2E')
    click(p,'link',re.compile('M8-C action réelle E2E'));click(p,'link','Voir ma préparation')
    link=p.get_by_role('link',name='Jour J',exact=True)
    expect(link).to_be_visible();d=link.get_attribute('href');assert nav(p,d)==200
    heading(p,'M8-C action réelle E2E');heading(p,'Mon accomplissement')
    assert p.get_by_role('link',name='Consulter Makolo Live').count()==0
    assert p.request.get(d.replace('/day-of/','/live/')).status==404
    return 'Non-Event day-of accessible despite unpublished Live: refusal correct'
def responsive(p,c):
    login(p)
    out=[]
    for w in [320,390,767,768,1200,1440]:
        p.set_viewport_size({'width':w,'height':900})
        for path in ['/me/','/discover/?q=Festival+Makolo+E2E','/mark/','/me/ongoing/','/me/moi/']:
            st=nav(p,path)
            width=p.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            out.append({'w':w,'path':path.split('?')[0],'http':st,'overflow_px':width})
    # record all; distinguish CSS symptoms and functional pages
    assert all(x['http']==200 and x['overflow_px']<=1 for x in out),str([x for x in out if x['http']!=200 or x['overflow_px']>1])
    return out

S=[('W01','guest',public,'e2e/public; public experience'),('W02','guest→participant',private_login,'e2e/public/account'),('W03','participant',personal,'M8E; master UX'),
('W04','guest',discovery,'e2e/discovery; N1'),('W05','participant',bookmark,'e2e/discovery'),('R01a','participant',mark_draft,'mark-action-flow §B01–08'),('R01b','participant',mark_text,'M8E text Mark'),
('R01c','participant',mark_receipt,'Mark §phase3 receipt'),('R03a','participant synthetic form',recognition_error,'MakoloMarkView.post L469–481; confirmation schema'),('W06','participant',m2,'M2 preparation'),
('W07','operator and member',service_permission,'services-v1'),('W08','participant',dossier,'journey-n3 objectives'),('W09','guest→participant',payment,'participant-scanner sandbox stage'),('W10','owner→beneficiary',grants,'manual-access-grant'),
('W11','scanner',role_scanner,'permissions'),('R06a','staff then participant',platform,'platform and operations'),('R12a','participant',subscription,'subscriptions-v1'),
('W12','owner',space_navigation,'WS1'),('R07a','owner→outsider',documents,'NR0–NR5'),('R03-R05-R12b','owner',w7,'W7'),('R09a','participant',day,'jour-j-live-l7'),('W13','participant',responsive,'mature layout')]
if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('MAKOLO_HEADLESS_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-zygote'])
        for sid,actor,f,src in S:
            if len(sys.argv)>1 and sid not in sys.argv[1:]:continue
            scenario(browser,sid,actor,f,src)
            (OUTPUT/'web-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
        browser.close()
