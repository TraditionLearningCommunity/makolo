// Transport and DOM-state harness; not a browser or owner admission test.
import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../../static/js/now-continuation.js", import.meta.url), "utf8");

const row = id => ({dataset:{nowIdentity:id}, outerHTML:id, contains:()=>false});
const page = (query, category, ids, state="end", token="") => ({
  dataset:{continuationState:state, nextToken:token, coverage:"partial",
    traversalStart:"2027-01-02T12:00:00Z", targeted:query || category ? "1" : "0",
    searchQuery:query, category, available:"1", calm:"0"},
  ids,
});
const response = (batch, status=200) => ({
  status, ok:status===200, redirected:false, text:async()=>JSON.stringify(batch),
});

function harness() {
  const button = {hidden:false, addEventListener:(name, fn) => {button[name] = fn;}};
  const stream = {
    children:[row("old")],
    replaceChildren(...rows) { this.children = rows; },
    appendChild(item) { this.children.push(item); },
    querySelectorAll:() => stream.children,
  };
  const footer = {
    dataset:{state:"end", coverage:"partial", nextToken:"", traversalStart:"2027-01-02T11:00:00Z"},
    querySelector:()=>button, getBoundingClientRect:()=>({top:10000}),
  };
  const status = {};
  const form = {
    action:"https://test.invalid/spaces/work/",
    params:{q:"", category:"", responsibility:"mandate:1"},
    querySelector:()=>({dataset:{}}),
    addEventListener:(name, fn)=>{form[name]=fn;},
  };
  const root = {
    querySelector:selector => selector.startsWith("form") || selector === "[data-now-tools]" ? form : null,
    querySelectorAll:()=>[], dispatchEvent:()=>{},
  };
  const requests = [], pending = [];
  let currentUrl = "https://test.invalid/spaces/work/?responsibility=mandate%3A1";
  vm.runInNewContext(source, {
    document:{activeElement:null, getElementById:id => ({
      "now-infinite":footer, "now-stream":stream, "now-infinite-status":status, "now-n2-layout":root,
    })[id]},
    window:{location:{href:currentUrl}, innerHeight:900, addEventListener:()=>{}},
    location:{origin:"https://test.invalid"},
    history:{state:null, replaceState:(_,__,url)=>{currentUrl=url;}},
    DOMParser:class {parseFromString(text) {
      const obj = JSON.parse(text);
      return {querySelector:()=>({...obj, children:obj.ids.map(row)})};
    }},
    URL, URLSearchParams, Event, AbortController,
    FormData:class extends URLSearchParams {constructor(f) {super(f.params);}},
    fetch:(url, options)=>{requests.push({url:new URL(url),options});return new Promise((resolve,reject)=>pending.push({resolve,reject}));},
    requestAnimationFrame:()=>{},
  });
  return {
    stream, footer, button, status, form, requests, pending,
    submit(q, category) {
      form.params = {...form.params,q,category};
      return form.submit({preventDefault(){}});
    },
    ids:()=>stream.children.map(item=>item.dataset.nowIdentity),
    url:()=>new URL(currentUrl),
  };
}

test("owner-targeted traversal keeps old field until confirmed, retains scope and uses new cursor", async () => {
  const h = harness();
  const action = h.submit("Concert", "live");
  assert.deepEqual(h.ids(), ["old"]);
  assert.equal(h.requests[0].url.searchParams.get("responsibility"), "mandate:1");
  assert.equal(h.requests[0].url.searchParams.get("continuation"), null);
  h.pending[0].resolve(response(page("Concert","live",["a"],"more","new-token")));
  await action;
  assert.deepEqual(h.ids(), ["a"]);
  assert.equal(h.footer.dataset.targeted,"1");
  assert.equal(h.url().searchParams.get("category"), "live");
  h.button.click();
  assert.equal(h.requests[1].url.searchParams.get("continuation"), "new-token");
  assert.equal(h.requests[1].url.searchParams.get("q"), "Concert");
  h.pending[1].resolve(response(page("Concert","live",["b"])));
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(h.ids(), ["a","b"]);
  assert.match(h.status.textContent,/sources raccordées/);
  assert.doesNotMatch(h.status.textContent,/tout vu/);
});

test("network failure leaves authorized field visible, late result cannot replace newer owner scope", async () => {
  const h = harness();
  const failed = h.submit("Concert","live");
  h.pending[0].reject(new Error("offline"));
  await failed;
  assert.deepEqual(h.ids(),["old"]);
  assert.match(h.status.textContent,/précédentes restent affichées/);
  const late = h.submit("Premier","");
  const current = h.submit("Second","");
  assert.equal(h.requests[1].options.signal.aborted,true);
  h.pending[2].resolve(response(page("Second","",["latest"])));
  await current;
  h.pending[1].resolve(response(page("Premier","",["obsolete"])));
  await late;
  assert.deepEqual(h.ids(),["latest"]);
});

test("partial empty search stays uncertain and scope loss removes prior content", async () => {
  const h = harness();
  const empty = h.submit("Absent","");
  h.pending[0].resolve(response(page("Absent","",[])));
  await empty;
  assert.deepEqual(h.ids(),[]);
  assert.match(h.status.textContent,/Aucun résultat dans les sources consultées/);
  assert.doesNotMatch(h.status.textContent,/Tout est en ordre/);
  const first = h.submit("Visible","");
  h.pending[1].resolve(response(page("Visible","",["new"])));
  await first;
  const refused = h.submit("Autre","");
  h.pending[2].resolve(response(null,403));
  await refused;
  assert.deepEqual(h.ids(),[]);
  assert.equal(h.form.hidden,true);
  assert.match(h.status.textContent,/plus accessible/);
});

test("an old ordinary continuation cannot append after new owner search", async () => {
  const h = harness();
  h.footer.dataset.state = "more";
  h.footer.dataset.nextToken = "ordinary-token";
  h.button.click();
  assert.equal(h.requests[0].url.searchParams.get("continuation"),"ordinary-token");
  const current = h.submit("Concert","live");
  h.pending[1].resolve(response(page("Concert","live",["target"])));
  await current;
  h.pending[0].resolve(response(page("","",["obsolete-ordinary"])));
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(h.ids(),["target"]);
  assert.equal(h.footer.dataset.state,"end");
});
