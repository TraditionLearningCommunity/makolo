"""Functional Django Web Client qualification: actual templates, CSRF, forms and
owner effects against isolated E2E SQLite. No browser/JS/rendering proof.
Use prepare.sh client after native fixtures. No network, no provider calls.
"""
import os,sys,re,json,base64
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,urljoin
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.conf import settings
from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import setup_test_environment
setup_test_environment()
OUT=Path(__file__).resolve().parent
assert settings.IS_E2E and Path(settings.DATABASES['default']['NAME']).resolve()==(OUT/'db.sqlite3').resolve()
assert settings.DATABASES['default']['ENGINE']=='django.db.backends.sqlite3'
PWD='Makolo-E2E-2026!'
class Node:
    def __init__(self,tag='',attributes=None):self.tag=tag;self.a=attributes or {};self.child=[]
    @property
    def text(self):
        return ' '.join(''.join(c.text if isinstance(c,Node) else c for c in self.child).split())
    def find(self,tag=None,**attributes):
        return [n for n in self.walk() if (tag is None or n.tag==tag) and all(n.a.get(k)==v for k,v in attributes.items())]
    def walk(self):
        for x in self.child:
            if isinstance(x,Node):
                yield x;yield from x.walk()
class DOM(HTMLParser):
    def __init__(self,body):
        super().__init__(convert_charrefs=True);self.root=Node();self.stack=[self.root];self.feed(body)
    def handle_starttag(self,tag,attrs):
        n=Node(tag,dict(attrs));self.stack[-1].child.append(n)
        if tag not in ('input','meta','link','img','br','hr','source','area','base','col','embed','param','track','wbr'):self.stack.append(n)
    def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for j in range(len(self.stack)-1,0,-1):
            if self.stack[j].tag==tag:self.stack=self.stack[:j];break
    def handle_data(self,s):self.stack[-1].child.append(s)
class Web:
    def __init__(self):self.c=Client(enforce_csrf_checks=True,raise_request_exception=False,HTTP_HOST='127.0.0.1');self.trace=[]
    def request(self,method,path,data=None,follow=True):
        u=urlsplit(path);assert not u.netloc or u.hostname in ('127.0.0.1','localhost'),u.netloc
        path=(u.path or '/')+('?' + u.query if u.query else '')
        response=getattr(self.c,method)(path,data or {},follow=follow)
        self.path=response.request.get('PATH_INFO',u.path)
        self.trace.append({'method':method,'path':u.path,'status':response.status_code,
                           'redirects':len(getattr(response,'redirect_chain',[]))})
        self.r=response;self.dom=DOM(response.content.decode('utf-8','replace')).root if not response.streaming else Node()
        return response
    def get(self,path,follow=True):return self.request('get',path,follow=follow)
    def post(self,path,data,follow=True):return self.request('post',path,data,follow)
    def expect_status(self,code=200):assert self.r.status_code==code,('status',self.r.status_code,self.path)
    def expect_text(self,text):assert text.lower() in self.dom.text.lower(),('text missing',text,self.path)
    def expect_no_text(self,text):assert text.lower() not in self.dom.text.lower(),('unexpected text',text,self.path)
    def link(self,text,regex=False):
        return next(x.a['href'] for x in self.dom.find('a') if 'href' in x.a and (re.search(text,x.text,re.I) if regex else text.lower() in x.text.lower()))
    def select_form(self,contains=None,action=None,field=None):
        forms=self.dom.find('form')
        return next(x for x in forms if (not contains or contains.lower() in x.text.lower()) and (not action or action in x.a.get('action','')) and x.find('input',name='csrfmiddlewaretoken') and (not field or any(n.a.get('name')==field for n in x.walk())))
    def submit(self,jsondata,contains=None,action=None,target=None,follow=True,field=None):
        f=self.select_form(contains,action,field);d={}
        for n in f.find('input'):
            name=n.a.get('name')
            if not name or n.a.get('type') in ('file','submit','button') or ('disabled' in n.a):continue
            if n.a.get('type') in ('checkbox','radio') and 'checked' not in n.a:continue
            d[name]=n.a.get('value','')
        for n in f.find('select'):
            opts=n.find('option')
            if opts and n.a.get('name'):
                pick=next((x for x in opts if 'selected' in x.a),opts[0]);d[n.a['name']]=pick.a.get('value',pick.text)
        for n in f.find('textarea'):
            if n.a.get('name'):d[n.a['name']]=n.text
        d.update(jsondata)
        path=target or f.a.get('action') or self.r.request['PATH_INFO']+('?' + self.r.request['QUERY_STRING'] if self.r.request.get('QUERY_STRING') else '')
        return self.post(urljoin(self.path,path),d,follow)
    def login(self,email='participant@e2e.makolo.test',start='/login/'):
        self.get(start)
        self.submit({'username':email,'password':PWD},contains='Se connecter')
        assert self.r.status_code==200 and self.path!='/login/',(self.r.status_code,self.path)
    def logout(self):self.c=Client(enforce_csrf_checks=True,raise_request_exception=False,HTTP_HOST='127.0.0.1')
def run_case(i,actor,fun,source):
    w=Web();res=dict(id=i,actor=actor,source=source,proof='observation fonctionnelle indirecte: Django Client, templates HTML réels, formulaires CSRF; pas navigateur/JS')
    try:res.update(status='PASS',observed=fun(w))
    except Exception as e:
        res.update(status='FAIL_REVIEW',reason=(str(e) or type(e).__name__)[:800],path=getattr(w,'path',''))
        # Only visible textual labels from synthetic data, no tokens/links/PII exported.
        res['headings']=[n.text for n in w.dom.walk() if n.tag in ('h1','h2','h3')][:12] if hasattr(w,'dom') else []
    res['trace']=w.trace;res['request_count']=len(w.trace)
    print(i,res['status'],res.get('reason',''),flush=True);return res

def public(w):
    w.get('/');w.expect_status();w.expect_text('Ça vous intéresserait')
    w.get('/discover/?q=Festival+Makolo+E2E');w.expect_status();w.expect_text('Festival Makolo E2E')
    u=w.link('Festival Makolo E2E');w.get(u);w.expect_status();w.expect_text('Festival Makolo E2E')
    u=w.link('Voir l’événement');w.get(u);w.expect_status();u=w.link('Makolo E2E Events');w.get(u);w.expect_status();w.expect_text('Makolo E2E Events')
    return 'Actual public search and owner link rendered'
def next_login(w):
    w.get('/tickets/',follow=False);w.expect_status(302);assert 'next=' in w.r['Location']
    w.login(start='/tickets/');assert w.path=='/tickets/'
    w.expect_text('Mes accès');return 'Login resumes original private route'
def personal(w):
    w.login();w.get('/me/');w.expect_status()
    for label in ['Maintenant','Découvrir','En cours','Moi','Makolo']:w.link(label)
    w.get(w.link('En cours'));w.expect_status();w.expect_text('Inscription communautaire E2E')
    w.get('/me/moi/');w.expect_status();w.expect_text('Passeport Makolo');w.expect_text('Mes ressources')
    return '5 destinations present, actual ongoing Journey and resource/passport HTML'
def discovery(w):
    w.get('/discover/?place=Lubumbashi&when=tomorrow');w.expect_status()
    w.expect_text('Discovery Event E2E');w.expect_text('Lubumbashi → Kolwezi E2E')
    w.expect_no_text('Discovery Private E2E');w.expect_no_text('Discovery Unlisted E2E')
    w.get('/discover/?place=Lubumbashi&when=tomorrow&vertical=transport');w.expect_text('Lubumbashi → Kolwezi E2E');w.expect_no_text('Discovery Event E2E')
    target=next(n.a['href'] for n in w.dom.find('a') if '/transport/departures/' in n.a.get('href',''))
    w.get(target);w.expect_status()
    return 'public filter, private exclusion, owner route'
def mark_text(w):
    w.login();w.get('/mark/')
    w.submit({'intent':'Je cherche quelque chose à faire ce soir'},field='intent')
    assert '/discover/' in w.path,(w.path,w.r.status_code)
    return 'text form handled by real orchestrator, target Discovery'
def mark_receipt(w):
    from sharing.inbound_models import InboundCaptureBundle
    w.login();w.get('/mark/');csrf=w.c.cookies[settings.CSRF_COOKIE_NAME].value
    png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l0cAAAAASUVORK5CYII=')
    before=InboundCaptureBundle.objects.count()
    def data():return dict(request_key='5f787b23-0ac7-4a36-a1a9-000000000001',text='Préparer image synthétique',links='[]',context='{}',files=SimpleUploadedFile('test.png',png,'image/png'))
    response=w.c.post('/api/v1/me/mark/intake/',data(),HTTP_X_CSRFTOKEN=csrf);w.trace.append({'method':'POST','path':'/api/v1/me/mark/intake/','status':response.status_code})
    assert response.status_code==201,(response.status_code,response.content[:300])
    d=response.json()['data'];assert d['processing_state']=='staged' and not d['action_confirmed'] and not d['interpretation_confirmed']
    assert InboundCaptureBundle.objects.count()==before+1
    replay=w.c.post('/api/v1/me/mark/intake/',data(),HTTP_X_CSRFTOKEN=csrf)
    assert replay.status_code==200 and replay.json()['data']['receipt_id']==d['receipt_id'] and InboundCaptureBundle.objects.count()==before+1
    w.logout();w.login('empty.participant@e2e.makolo.test');denied=w.c.get('/api/v1/me/mark/intake/'+d['receipt_id']+'/')
    assert denied.status_code==404
    return {'real_received':True,'stage':d['processing_state'],'action_confirmed':False,'replay_no_duplicate':True,'other_actor_denied':404,'client_JS_not_tested':True}
def recognition_error(w):
    w.login();w.get('/mark/')
    w.submit(dict(intent='Utiliser cet avantage',selected_kind='recognition_reward',selected_id='00000000-0000-4000-8000-000000000001',confirm_code='redeem_recognition',confirm_target_id='00000000-0000-4000-8000-000000000001',idempotency_key='0'*32),field='intent')
    assert w.r.status_code!=500,'Exact Mark confirmation-shaped form returns 500; target synthetic unknown; owner should reject rather than exception'
    return w.r.status_code
def service_scope(w):
    target='/services/operator/journeys/2ba34e06-cf8d-4e66-8a55-f7271bac6cf0/'
    w.login('service.manager@e2e.makolo.test');w.get(target);w.expect_status();w.expect_text('Document complémentaire requis');w.expect_no_text('Document restreint Services E2E')
    w.logout();w.login('service.same-space@e2e.makolo.test');w.get(target);w.expect_status(404)
    return 'Member-only denied and manager limited to authorized supervision'
def dossier(w):
    w.login();w.get('/objectives/');w.expect_text('Mes démarches')
    w.get(w.link('Créer un dossier',True));w.submit({'title':'Qualification Dossier Client','description':'Synthetic fixture'},contains='Créer le dossier')
    w.expect_status();w.expect_text('Qualification Dossier Client');docpath=w.path
    f=w.select_form(action='link');select=f.find('select',name='journey')[0];opt=next(x for x in select.find('option') if 'Accompagnement Services V1 E2E' in x.text)
    w.submit({'journey':opt.a['value']},action='link');w.expect_status();w.expect_text('Accompagnement Services V1 E2E')
    w.get(docpath);w.expect_text('Accompagnement Services V1 E2E')
    return 'Created real Dossier, attached existing Journey, reload persisted'
def m2(w):
    w.login();w.get('/me/');route=w.link('Compléter.*Informations de préparation E2E',True);w.get(route)
    w.expect_text('Informations de préparation E2E');f=w.select_form(contains='Soumettre')
    text_inputs=[i for i in f.find('input') if i.a.get('type') in ('text','') and i.a.get('name')]
    textareas=f.find('textarea')
    field=(text_inputs+textareas)[0].a['name']
    w.submit({field:'Accueil principal','action':'submit'},contains='Soumettre');w.expect_text('Formulaire soumis.')
    w.get(w.link('Retour à la démarche',True));w.expect_text('Guide de préparation E2E')
    w.get('/me/');assert not any('Informations de préparation E2E' in x.text and 'Compléter' in x.text for x in w.dom.find('a'))
    return 'Form submission real, linked authorized instruction, Now no longer requests form'
def payment(w):
    w.get('/events/festival-makolo-e2e/')
    t=w.link('Acheter le billet|Obtenir des billets',True);w.get(t);assert w.path=='/login/'
    w.submit({'username':'participant@e2e.makolo.test','password':PWD},contains='Se connecter')
    assert '/tickets/buy/' in w.path
    f=w.select_form(contains='Créer la commande')
    inputs=[n for n in f.find('input') if 'quantity' in n.a.get('name','') or n.a.get('type')=='number']
    assert inputs
    w.submit({inputs[0].a['name']:'1'},contains='Créer la commande');w.expect_status()
    w.get(w.link('Payer maintenant',True))
    f=w.select_form(contains='Payer');provider=next(n for n in f.find('input')+f.find('select') if n.a.get('name')=='provider')
    assert provider.a.get('value')=='sandbox' or any(x.a.get('value')=='sandbox' for x in provider.find('option'))
    w.submit({'provider':'sandbox'},contains='Payer');w.expect_status()
    w.submit({},contains='Simuler un paiement réussi');w.expect_text('Paiement sandbox confirmé')
    w.get('/discover/?q=Festival+Makolo+E2E');w.expect_text('Vous avez accès')
    w.get('/notifications/');w.expect_text('Paiement confirmé')
    return 'Real purchase, sandbox payment, Access and notification; no real money'
def grants(w):
    w.login('owner@e2e.makolo.test');w.get('/spaces/makolo-e2e-events/access/');w.get(w.link('Accorder un accès'))
    f=w.select_form(contains='Accorder l’accès');selects={n.a.get('name'):n for n in f.find('select')}
    vals={}
    for name,node in selects.items():
        opt=next((op for op in node.find('option') if 'Festival Makolo E2E' in op.text),None)
        if opt:vals[name]=opt.a['value']
    emails=[n for n in f.find('input') if n.a.get('type')=='email' or 'email' in n.a.get('name','')]
    assert emails
    vals[emails[0].a['name']]='empty.participant@e2e.makolo.test'
    for n in f.find('textarea'):vals[n.a['name']]='Invitation synthétique'
    w.submit(vals,contains='Accorder l’accès');w.expect_text('Accès accordé')
    w.logout();w.login('empty.participant@e2e.makolo.test');w.get('/me/accesses/');w.get(w.link('Festival Makolo E2E'));w.expect_text('Valide')
    w.logout();w.login('owner@e2e.makolo.test');w.get('/spaces/makolo-e2e-events/access/?q=empty.participant%40e2e.makolo.test');w.submit({},contains='Révoquer')
    w.expect_text('Accès révoqué')
    w.logout();w.login('empty.participant@e2e.makolo.test');w.get('/discover/?q=Festival+Makolo+E2E');w.expect_text('Accès révoqué')
    return 'Grant→beneficiary→revoke→beneficiary reflected'
def scanner(w):
    w.login('scanner@e2e.makolo.test');w.get('/scanner/event/festival-makolo-e2e/');w.expect_status();w.expect_text('Festival Makolo E2E')
    w.get('/scanner/event/atelier-makolo-visuel/');w.expect_status(404)
    return 'Assigned scanner scope verified'
def platform(w):
    w.login('staff@e2e.makolo.test');w.get('/platform/');w.expect_status();assert 'no-store' in w.r.headers.get('Cache-Control','');w.expect_text('Vue d’ensemble')
    w.get('/operations/');w.expect_status();w.expect_text('Makolo Operations Center')
    w.logout();w.login();w.get('/platform/');w.expect_status(403);w.get('/platform/system/');w.expect_status(403);w.get('/operations/');w.expect_status(403)
    return 'Platform/Operations authorized and direct paths forbidden for participant'
def subscription(w):
    w.login();w.get('/subscription/');w.expect_text('Mon abonnement')
    link=next(n.a['href'] for n in w.dom.find('a') if 'Voir les détails' in n.text)
    w.get(link);w.expect_text('Aperçu sans engagement')
    w.submit({},contains='Confirmer le changement');w.expect_status();w.expect_text('Makolo E2E Profil Plus')
    return 'Subscription preview and actual request; activation not assumed'
def space_nav(w):
    w.login('owner@e2e.makolo.test');w.get('/spaces/');w.get(w.link('Makolo E2E Events'));w.expect_text('Agir au nom de')
    w.get('/spaces/makolo-e2e-events/discover/');w.expect_status();w.get('/spaces/makolo-e2e-events/us/');w.expect_status();w.expect_text('Qui sommes-nous')
    return 'Collective context selected, actual pages with separate scope'
def documents(w):
    w.login('owner@e2e.makolo.test');w.get('/spaces/makolo-e2e-events/us/documents/');w.expect_status()
    content=b'Synthetic private document test'
    w.submit({'title':'Document Qualif Client','visibility':'restricted','kind':'other','file':SimpleUploadedFile('preuve.txt',content,'text/plain')},action='/add/')
    w.expect_status();w.expect_text('Document Qualif Client');docpath=w.path;download=w.link('Télécharger')
    res=w.c.get(download);assert res.status_code==200
    raw=b''.join(res.streaming_content) if res.streaming else res.content
    assert raw==content
    w.submit({'file':SimpleUploadedFile('v2.txt',b'Synthetic version 2','text/plain')},action='/versions/')
    w.expect_text('Version 1');w.expect_text('Version 2')
    w.logout();w.login();w.get(docpath);assert w.r.status_code in (403,404)
    assert w.c.get(download).status_code in (403,404)
    return 'Restricted file exact bytes, version 1 and 2 retained, unrelated Profile cannot access'
def w7(w):
    w.login('owner@e2e.makolo.test');w.get('/spaces/makolo-e2e-events/overview/')
    targets={}
    found={}
    for label,path in [('Partenaires','partners'),('Fidélité','loyalty'),('Reconnaissance','recognition'),('Confiance','trust'),('Financements','funding'),('Acquisition','growth')]:
        url='/spaces/makolo-e2e-events/'+path+'/'
        opts=[n.a['href'] for n in w.dom.find('a') if url in n.a.get('href','')]
        found[label]=bool(opts)
        targets[label]=opts[0] if opts else url
    hops=[]
    for label,target in targets.items():
        w.get(target);
        if w.r.status_code!=200:
            hops.append([label,target,'HTTP '+str(w.r.status_code)]);continue
        if label!='Financements':
            opts=[x.a.get('href') for x in w.dom.find('a') if 'Ouvrir les outils' in x.text]
            if not opts: hops.append([label,target,'owner link not found']);continue
            owner=opts[0];w.get(owner);hops.append([label,target,owner,'HTTP '+str(w.r.status_code)])
        else:
            opts=[x.a.get('href') for x in w.dom.find('a') if 'Créer un financement' in x.text]
            if not opts: hops.append([label,target,'create link not found']);continue
            w.get(opts[0]);hops.append([label,target,'create','HTTP '+str(w.r.status_code)])
    return {'hub_and_owner_access':hops,'console_navigation_links_found':found}
def day(w):
    w.login('m8c.participant@e2e.makolo.test');w.get('/me/accesses/?q=M8-C+action+r%C3%A9elle+E2E');w.get(w.link('M8-C action réelle E2E'))
    w.get(w.link('Voir ma préparation'));link=w.link('Jour J')
    w.get(link);w.expect_status();w.expect_text('Mon accomplissement');w.expect_no_text('Consulter Makolo Live')
    w.get(link.replace('/day-of/','/live/'));w.expect_status(404)
    return 'Actual non-Event Jour J with Live correctly unavailable'
def capacities(w):
    w.login('owner@e2e.makolo.test');out=[]
    for u in ['work/','us/documents/','pilot/','relationships/','history/','search/','groups/','team/','places/','offers/','orders/','payments/','crm/','audiences/','promotions/','automation/','analytics/','control/','us/connections/','mark/']:
        w.get('/spaces/makolo-e2e-events/'+u);out.append([u,w.r.status_code,[n.text for n in w.dom.walk() if n.tag in ('h1','h2')][:3]])
    return {'read_only_surfaces':out,'status':'Reachability only, not a full action; failures to review'}
CASES=[('W01','guest',public,'public'),('W02','guest→participant',next_login,'auth next'),('W03','participant',personal,'M8E'),('W04','guest',discovery,'Discovery N1'),
       ('R01b','participant',mark_text,'Mark text'),('R01c','participant',mark_receipt,'actual multimodal receipt, API indirect'),('R03a','participant',recognition_error,'Mark confirmation exact input shape'),
       ('W06','participant',m2,'M2'),('W07','operator',service_scope,'Services V1'),('W08','participant',dossier,'Dossier'),('W09','guest→participant',payment,'Sandbox payment'),
       ('W10','owner→beneficiary',grants,'Access'),('W11','scanner',scanner,'Permission'),('R06a','staff→participant',platform,'Platform'),('R12a','participant',subscription,'Subscription'),
       ('W12','owner',space_nav,'WS1'),('R07a','owner→outsider',documents,'Space document NR'),('R03-R05-R12b','owner',w7,'W7 hubs'),('R09a','participant',day,'L7'),('SPC-READ','owner',capacities,'route reachability/partial only')]
if __name__=='__main__':
    out=[]
    for id,actor,fun,source in CASES:
        if len(sys.argv)>1 and id not in sys.argv[1:]:continue
        out.append(run_case(id,actor,fun,source))
        (OUT/('client-retest.json' if len(sys.argv)>1 else 'client-results.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2))
