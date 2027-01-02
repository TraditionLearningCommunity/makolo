import { test, expect } from '../fixtures/makolo.mjs';
import { login, logout } from '../helpers/auth.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';

// UI contract fixtures are test-only. Django's Exchange tests exercise the real
// owner/ACL/transaction services independently; nothing is mocked in runtime.
const ids = [1,2,3].map(i => `00000000-0000-4000-8000-00000000000${i}`);
const points = [1,2,3].map(i => `10000000-0000-4000-8000-00000000000${i}`);

async function messagingOwner(page, { loseFirstAck = false } = {}) {
  const rows = new Map(points.map(point => [point, []]));
  const references = [];
  const mentionRequests=[];const mentionPayloads=[];
  const receipts=[];let read=0;
  let revoked = false, lost = false, nextSyncGate = null, nextDetailGate = null;
  await page.route('**/api/v1/conversations/**', async route => {
    const request = route.request(), url = new URL(request.url());
    const path = url.pathname.replace('/api/v1/conversations/', '');
    const reply = (body, status=200) => route.fulfill({status, contentType:'application/json', body:JSON.stringify(body)});
    if (path === 'realtime-ticket/') return reply({available:false},503);
    if (!path) return reply({results:ids.map((id,i)=>({id,title:`Discussion ${i+1}`}))});
    const conversationIndex = ids.indexOf(path.slice(0,-1));
    if (conversationIndex >= 0) {
      const gate = nextDetailGate;
      if (gate) { nextDetailGate = null; gate.ready(); await gate.wait; }
      return reply({id:ids[conversationIndex],title:`Discussion ${conversationIndex+1}`,
        composer:{exchange_targets:[{id:points[conversationIndex],title:'Coordination'}],media_kinds:[]},points:[],essential:[],elsewhere:[],timeline:[]});
    }
    const point = path.split('/')[1];
    if(path.startsWith('entries/')&&request.method()==='GET'){const target=[...rows.values()].flat().find(row=>row.id===point);if(!target||revoked)return reply({detail:'inaccessible'},404);return reply({target_id:target.id,point_id:target.point_id,scope:'scope-a',results:rows.get(target.point_id),before_sequence:1,has_more:false});}
    if(path.endsWith('/entries/search/')){const cursor=Number(url.searchParams.get('cursor')||Infinity),found=rows.get(point).filter(row=>row.sequence<cursor&&row.body.includes(url.searchParams.get('q'))).sort((a,b)=>b.sequence-a.sequence);return reply({results:found.slice(0,50),next_cursor:found.length>50?found[49].sequence:null});}
    if (revoked && path.startsWith('points/')) return reply({detail:'inaccessible'},404);
    if(path.endsWith('/receipts/')){if(request.method()==='POST'){const value=request.postDataJSON();receipts.push(value);read=Math.max(read,value.read_sequence||0);return reply({...value,read_sequence:read});}return reply({delivered_sequence:rows.get(point).length,read_sequence:read,entries:[]});}
    if (path.endsWith('/entries/sync/')) {
      const after = Number(url.searchParams.get('after_version') || 0);
      const snapshot = {scope:'scope-a',point_id:point,stream_version:rows.get(point).length,
        results:rows.get(point).filter(row=>row.last_change_version>after),next_version:rows.get(point).length,has_more:false};
      const gate = nextSyncGate;
      if (gate) { nextSyncGate = null; gate.ready(); await gate.wait; }
      return reply(snapshot);
    }
    if (path.endsWith('/entries/') && request.method() === 'GET') return reply({scope:'scope-a',results:rows.get(point),has_more:false,before_sequence:null});
    if (path.endsWith('/mentions/')) {
      const query=url.searchParams.get('q');mentionRequests.push({point,query});
      return reply({results:[
        {id:'person-1',label:'Maya Ilunga',handle:'@maya-1'},
        {id:'person-2',label:'Maya Ilunga',handle:'@maya-2'},
      ]});
    }
    if (path.endsWith('/entries/') && request.method() === 'POST') {
      const data = request.postDataJSON(); references.push(data.client_reference);mentionPayloads.push(data.mention_profile_ids);
      let entry = rows.get(point).find(row=>row.client_reference===data.client_reference);
      if (!entry) {
        const sequence=rows.get(point).length+1;
        entry={id:`20000000-0000-4000-8000-${String(sequence).padStart(12,'0')}`,point_id:point,sequence,last_change_version:sequence,
          body:data.body,own:true,removed:false,edit_version:1,created_at:'2026-11-12T10:00:00Z',author:{id:'self',label:'Vous'},
          client_reference:data.client_reference,attachments:[],references:[],mentions:[],reactions:[],capabilities:{reply:true,edit:true,delete:true,react:true}};
        rows.get(point).push(entry);
      }
      if(loseFirstAck&&!lost){lost=true;return route.abort('failed');}
      return reply({status:'confirmed',entry_id:entry.id,point_id:point,sequence:entry.sequence,entry});
    }
    return reply({detail:'unexpected test route'},400);
  });
  return {
    rows,references,receipts,mentionRequests,mentionPayloads,revoke:()=>{revoked=true;},
    holdNextDetail() {
      let ready, release;
      const observed = new Promise(resolve => { ready = resolve; });
      const wait = new Promise(resolve => { release = resolve; });
      nextDetailGate = {ready,wait};
      return {observed,release};
    },
    holdNextSync() {
      let ready, release;
      const observed = new Promise(resolve => { ready = resolve; });
      const wait = new Promise(resolve => { release = resolve; });
      nextSyncGate = {ready,wait};
      return {observed,release};
    },
  };
}

async function openDiscussion(page, index=0) {
  await page.locator('.mk-messaging-launch').click();
  await page.locator('#mk-messaging-panel').getByRole('button',{name:`Discussion ${index+1}`,exact:true}).click();
  const window=page.locator('.mk-messaging-windows .mk-exchange-window').nth(index);
  await expect(window.getByRole('textbox',{name:'Message',exact:true})).toBeVisible();
  return window;
}

test('CONV-31/32: mention from typing uses owner candidates and preserves selected identity in the draft', async ({page}) => {
  const owner=await messagingOwner(page);
  await login(page,'owner@e2e.makolo.test');
  const window=await openDiscussion(page);
  const input=window.getByRole('textbox',{name:'Message',exact:true});
  await input.fill('contact@example.org');
  await page.waitForTimeout(350);
  expect(owner.mentionRequests).toEqual([]);
  await input.fill('Bonjour @Maya');
  await expect(window.getByRole('button',{name:'Maya Ilunga · @maya-2'})).toBeVisible();
  await window.getByRole('button',{name:'Maya Ilunga · @maya-2'}).click();
  await expect(input).toHaveValue('Bonjour @Maya Ilunga ');
  await expect(window.getByRole('button',{name:'Retirer la mention Maya Ilunga'})).toBeVisible();
  expect(owner.mentionRequests).toEqual([{point:points[0],query:'Maya'}]);
  const saved=await page.evaluate(point=>JSON.parse(sessionStorage.getItem('makolo:'+document.getElementById('mk-messaging-host').dataset.profile+':exchange:'+point)),points[0]);
  expect(saved.mentions).toEqual(['person-2']);
  await window.getByRole('button',{name:'Envoyer',exact:true}).click();
  await expect.poll(()=>owner.mentionPayloads).toEqual([['person-2']]);
});

test('disabled realtime keeps genuine HTTP discussions usable without ticket attempts', async ({page}) => {
  const ticketRequests = [];
  page.on('request', request => {
    if (new URL(request.url()).pathname === '/api/v1/conversations/realtime-ticket/') {
      ticketRequests.push(request.method());
    }
  });
  await login(page, 'owner@e2e.makolo.test');
  const host = page.locator('#mk-messaging-host');
  await expect(host).toHaveAttribute('data-realtime-enabled', 'false');
  const panel = page.locator('#mk-messaging-panel');
  await Promise.all([
    page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/conversations/' && response.status() === 200),
    page.locator('.mk-messaging-launch').click(),
  ]);
  await expect(panel).toBeVisible();
  // A foreground transition and an HTMX swap must not start a disabled socket.
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await page.evaluate(() => window.htmx.ajax('GET', '/conversations/', {
    target: '#main-content', select: '#main-content', swap: 'outerHTML',
  }));
  await expect(page.locator('#mk-messaging-host')).toHaveCount(1);
  await expect(page.locator('.mk-messaging-windows')).toHaveAttribute('role', 'group');
  await expectNoSeriousAxeViolations(page);
  expect(ticketRequests).toEqual([]);
});

test('closed discussion panel does not poll while unrelated work or logout proceeds', async ({page}) => {
  const lists = [];
  page.on('request', request => {
    if (request.method() === 'GET' &&
        new URL(request.url()).pathname === '/api/v1/conversations/') {
      lists.push(request.url());
    }
  });
  await login(page, 'owner@e2e.makolo.test');
  const panel = page.locator('#mk-messaging-panel');
  await expect(panel).toBeHidden();
  // Let the 150ms coalescing timer and a page lifecycle change finish.
  // A hidden panel has no user-visible list to refresh.
  await page.evaluate(() => document.dispatchEvent(new Event('htmx:afterSwap')));
  await page.waitForTimeout(500);
  expect(lists).toEqual([]);

  await Promise.all([
    page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/conversations/' && response.status() === 200),
    page.locator('.mk-messaging-launch').click(),
  ]);
  await expect(panel).toBeVisible();
  expect(lists).toHaveLength(1);
  await panel.getByRole('button', {name:'Fermer les discussions'}).click();
  await expect(panel).toBeHidden();
  await page.evaluate(() => document.dispatchEvent(new Event('htmx:afterSwap')));
  await page.waitForTimeout(500);
  expect(lists).toHaveLength(1);
  await logout(page);
  expect(lists).toHaveLength(1);
});

test('global panel opens three independent windows and restores a minimized discussion',async({page})=>{
  await login(page,'owner@e2e.makolo.test');await messagingOwner(page);
  for(let index=0;index<3;index++)await openDiscussion(page,index);
  await expect(page.locator('.mk-messaging-windows .mk-exchange-window')).toHaveCount(3);
  const first=page.locator('.mk-messaging-windows .mk-exchange-window').first();
  await first.getByRole('button',{name:'Réduire ou restaurer la discussion'}).click();
  await expect(first).toHaveAttribute('data-minimized','true');
  await first.getByRole('button',{name:'Réduire ou restaurer la discussion'}).click();
  await expect(first.getByRole('textbox',{name:'Message',exact:true})).toBeVisible();
});

test('floating window and draft survive a real HTMX page swap',async({page})=>{
  await login(page,'owner@e2e.makolo.test');
  const owner=await messagingOwner(page);
  const gate=owner.holdNextDetail();
  await page.locator('.mk-messaging-launch').click();
  await page.locator('#mk-messaging-panel').getByRole('button',{name:'Discussion 1',exact:true}).click();
  await gate.observed;
  const floating=page.locator('.mk-messaging-windows .mk-exchange-window').first();
  const input=floating.locator('textarea[aria-label="Message"]');
  try {
    // A conversation window may open immediately, but typing is only possible
    // once the owner identifies the authorized Point for this draft.
    await expect(input).toBeDisabled();
  } finally { gate.release(); }
  await expect(input).toBeVisible();
  await expect(input).toBeEnabled();
  await input.fill('Brouillon conservé');
  const profile=await page.locator('#mk-messaging-host').getAttribute('data-profile');
  const draftKey=`makolo:${profile}:exchange:${points[0]}`;
  await expect.poll(()=>page.evaluate(key=>JSON.parse(sessionStorage.getItem(key)||'{}').body,draftKey)).toBe('Brouillon conservé');
  const originalMain=await page.locator('#main-content').elementHandle();
  await page.evaluate(()=>window.htmx.ajax('GET','/conversations/',{target:'#main-content',select:'#main-content',swap:'outerHTML'}));
  await expect.poll(()=>originalMain.evaluate(node=>node.isConnected)).toBe(false);
  await expect(input).toHaveValue('Brouillon conservé');
  await expect(page.locator('#mk-messaging-host')).toHaveCount(1);
  await expect(page.locator('#mk-messaging-host')).toHaveAttribute('data-profile',profile);
  expect(owner.references).toHaveLength(0);
});

test('lost ACK keeps the draft and reuses the same intention without a duplicate bubble',async({page, networkFaults})=>{
  await login(page,'owner@e2e.makolo.test');
  networkFaults.expectOnce({ method: 'POST', path: `/api/v1/conversations/points/${points[0]}/entries/`, error: 'net::ERR_FAILED' });
  const owner=await messagingOwner(page,{loseFirstAck:true});
  const window=await openDiscussion(page),input=window.getByRole('textbox',{name:'Message',exact:true});
  await input.fill('Message fiable');await window.getByRole('button',{name:'Envoyer',exact:true}).click();
  await expect(input).toHaveValue('Message fiable');
  await expect(window.getByRole('button',{name:'Envoyer',exact:true})).toBeEnabled();
  await window.getByRole('button',{name:'Envoyer',exact:true}).click();
  await expect(input).toHaveValue('');
  await expect(window.locator('.mk-message')).toHaveCount(1);
  expect(owner.references).toHaveLength(2);expect(owner.references[0]).toBe(owner.references[1]);
  expect(owner.rows.get(points[0])).toHaveLength(1);
});

test('owner ACK during a stale delta schedules a new delta without waiting for periodic polling', async ({page}) => {
  await login(page,'owner@e2e.makolo.test');
  const owner = await messagingOwner(page);
  const window = await openDiscussion(page);
  const input = window.getByRole('textbox',{name:'Message',exact:true});
  await input.fill('Premier message');
  await window.getByRole('button',{name:'Envoyer',exact:true}).click();
  await expect(window.getByText('Premier message',{exact:true})).toBeVisible();
  await expect(window.getByRole('button',{name:'Envoyer',exact:true})).toBeEnabled();
  const gate = owner.holdNextSync();
  try {
    await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
    await gate.observed;
    await input.fill('Second message confirmé');
    await window.getByRole('button',{name:'Envoyer',exact:true}).click();
    await expect(input).toHaveValue('');
    expect(owner.rows.get(points[0])).toHaveLength(2);
  } finally { gate.release(); }
  await expect(window.getByText('Second message confirmé',{exact:true})).toBeVisible({timeout:5000});
  await expect(window.locator('.mk-message')).toHaveCount(2);
});

test('revocation removes visible private history and disables the composer',async({page})=>{
  await login(page,'owner@e2e.makolo.test');const owner=await messagingOwner(page);
  const window=await openDiscussion(page);
  await window.getByRole('textbox',{name:'Message',exact:true}).fill('Privé');
  await window.getByRole('button',{name:'Envoyer',exact:true}).click();await expect(window.locator('.mk-message')).toHaveCount(1);
  owner.revoke();await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
  await expect(window.locator('.mk-message')).toHaveCount(0);
  await expect(window.getByRole('textbox',{name:'Message',exact:true})).toBeHidden();
});

test('narrow screens show one active window and stay inside the viewport @mobile',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await login(page,'owner@e2e.makolo.test');await messagingOwner(page);
  await openDiscussion(page,0);await openDiscussion(page,1);
  const windows=page.locator('.mk-messaging-windows .mk-exchange-window');
  await expect(windows.first()).toBeHidden();await expect(windows.last()).toBeVisible();
  const box=await windows.last().boundingBox();expect(box.x).toBeGreaterThanOrEqual(0);expect(box.x+box.width).toBeLessThanOrEqual(390);
  const launch=await page.locator('.mk-messaging-launch').boundingBox();
  expect(box.y+box.height).toBeLessThanOrEqual(launch.y);
  await windows.last().getByRole('textbox',{name:'Message',exact:true}).fill('Brouillon mobile');
  await expect(windows.last().getByRole('textbox',{name:'Message',exact:true})).toHaveValue('Brouillon mobile');
});


test('Web delivery requires durable cache and reads require real message interaction',async({page})=>{
  await login(page,'owner@e2e.makolo.test');
  await page.evaluate(()=>{Object.defineProperty(navigator.storage,'persisted',{value:async()=>true,configurable:true});});
  const owner=await messagingOwner(page);
  owner.rows.get(points[0]).push({id:'30000000-0000-4000-8000-000000000001',point_id:points[0],sequence:1,last_change_version:1,
    body:'Message entrant',own:false,removed:false,created_at:'2026-11-12T10:00:00Z',author:{id:'peer',label:'Autre personne'},attachments:[],references:[],mentions:[],reactions:[],capabilities:{}});
  const window=await openDiscussion(page);
  await expect.poll(()=>owner.receipts.some(r=>r.delivered_sequence===1)).toBe(true);
  expect(owner.receipts.some(r=>r.read_sequence>0)).toBe(false);
  await window.locator('.mk-exchange-log').click();
  await expect.poll(()=>owner.receipts.some(r=>r.read_sequence===1)).toBe(true);
});

test('dedicated conversations has a separate person picker and no duplicate panel @mobile', async ({page}) => {
  // This scenario now includes receipt reload and a second Profile decision.
  test.setTimeout(60_000);
  await page.setViewportSize({width:390,height:844});
  await login(page,'owner@e2e.makolo.test');
  await expect(page.locator('.mk-messaging-launch')).toBeVisible();
  const listRequests=[];
  page.on('request', request => {
    if(request.method()==='GET' && new URL(request.url()).pathname==='/api/v1/conversations/')
      listRequests.push(request.url());
  });
  await page.goto('/conversations/');
  const launch=page.locator('.mk-messaging-launch');
  await expect(launch).toBeHidden();
  await expect(page.locator('#mk-messaging-panel')).toBeHidden();
  await expect.poll(()=>listRequests.length).toBe(1);
  await page.waitForTimeout(500);
  expect(listRequests).toHaveLength(1);
  await page.getByRole('link',{name:'Nouvelle conversation'}).click();
  await expect(page.getByRole('heading',{name:'Nouvelle conversation'})).toBeVisible();
  await expect(launch).toBeHidden();
  await page.getByLabel('Nom ou identifiant Makolo').fill('e2e-participant');
  await page.getByRole('button',{name:'Rechercher',exact:true}).click();
  await page.getByRole('link',{name:/@e2e-participant/}).click();
  await expect(page.getByRole('heading',{name:/@e2e-participant/})).toBeVisible();
  await expect(page.getByRole('button',{name:'Envoyer la demande'})).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  expect(await page.locator('body').evaluate(node=>node.scrollWidth)).toBeLessThanOrEqual(390);

  const message = 'Recette synthétique : demande de contact à relire';
  await page.locator('#contact-intent').selectOption('question');
  await page.getByLabel('Votre message').fill(message);
  await page.getByRole('button',{name:'Envoyer la demande'}).click();
  await expect(page).toHaveURL(/\/conversations\/$/);
  const sent = page.locator('#contacts-sent');
  const receipt = sent.locator('[data-contact-request]').filter({hasText:message});
  await expect(receipt).toContainText('En attente de réponse');
  await expect(receipt.getByRole('button',{name:'Accepter et ouvrir'})).toHaveCount(0);
  await page.reload();
  await expect(receipt).toBeVisible();
  await page.getByRole('link',{name:'Nouvelle conversation'}).click();
  await page.getByLabel('Nom ou identifiant Makolo').fill('e2e-participant');
  await page.getByRole('button',{name:'Rechercher',exact:true}).click();
  await page.getByRole('link',{name:/@e2e-participant/}).click();
  await expect(page.getByText('Demandes déjà en attente :')).toBeVisible();
  await expect(page.locator('#contact-intent option[value="question"]')).toHaveCount(0);
  await expect(page.locator('#contact-intent option[value="collaboration"]')).toHaveCount(1);

  // End the synthetic pending request via its actual recipient, not a fixture reset.
  await logout(page);
  await login(page,'participant@e2e.makolo.test');
  await page.goto('/conversations/');
  const received = page.locator('#contacts-received [data-contact-request]').filter({hasText:message});
  await expect(received).toBeVisible();
  await received.getByRole('button',{name:'Refuser',exact:true}).click();
  await expect(page.locator('#contacts-received [data-contact-request]').filter({hasText:message})).toHaveCount(0);
});
