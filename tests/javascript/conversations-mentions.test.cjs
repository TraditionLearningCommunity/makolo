/* Test only the real ExchangeView methods with a small synthetic DOM adapter.
 * Browser/owner HTTP integration belongs to e2e/specs/conversations-messaging. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../../static/js/conversations-messaging.js'), 'utf8');
const classSource = source.slice(source.indexOf('  class ExchangeView {'),source.indexOf('  function open(conversation, title, point, container)'));

function harness(request) {
  const storage = new Map(), calls=[];
  const node = () => ({hidden:true,children:[],replaceChildren(...children){this.children=children;},append(...children){this.children.push(...children);},setAttribute(name,value){this[name]=value;}});
  const scope={
    setTimeout,clearTimeout,sessionEnds:false,profile:'profile-a',
    sessionStorage:{setItem:(key,value)=>storage.set(key,value),getItem:key=>storage.get(key)},
    request: async (...args)=>{calls.push(args);return request(...args);},
    button:(text,click)=>({text,click,setAttribute(name,value){this[name]=value;}}),
    el:(tag,text)=>({tag,text}),
  };
  vm.runInNewContext(classSource+'\nglobalThis.View = ExchangeView;',scope);
  const view = Object.create(scope.View.prototype);
  const input={value:'',selectionStart:0,selectionEnd:0,maxLength:5000,disabled:false,
    focus(){},
    setRangeText(value,start,end){this.value=this.value.slice(0,start)+value+this.value.slice(end);this.selectionStart=this.selectionEnd=start+value.length;}
  };
  Object.assign(view,{point:'point-a',input,mentions:[],mentionLabels:new Map(),mentionGeneration:0,
    mentionChoices:node(),mentionChips:node(),links:[],status:node(),context:node(),reference:null});
  const type=(value)=>{input.value=value;input.selectionStart=input.selectionEnd=value.length;};
  return {view,input,type,calls,storage,scope};
}
const options={results:[
  {id:'a1',label:'Maya Ilunga',handle:'@maya-1'},
  {id:'a2',label:'Maya Ilunga',handle:'@maya-2'},
]};

test('real @ methods use only Point candidates and preserve selected identity in draft',async()=>{
  const {view,input,type,calls,storage}=harness(async()=>options);
  type('contact@example.org');view.scheduleMention();
  assert.equal(view.mentionToken(),null);
  assert.equal(calls.length,0);
  type('Bonjour @Maya');await view.mention(false);
  assert.deepEqual(calls,[['points/point-a/mentions/?q=Maya']]);
  assert.equal(view.mentionChoices.children[1].text,'Maya Ilunga · @maya-2');
  view.mentionChoices.children[1].click();
  assert.equal(input.value,'Bonjour @Maya Ilunga ');
  assert.equal(view.mentionChips.children.length,1);
  assert.deepEqual(JSON.parse(storage.get('makolo:profile-a:exchange:point-a')).mentions,['a2']);
  // The selected identity and label survive reopening the same draft.
  type('');view.mentions=[];view.mentionLabels.clear();view.restoreDraft();
  assert.equal(input.value,'Bonjour @Maya Ilunga ');
  assert.equal(view.mentionChips.children[0]['aria-label'],'Retirer la mention Maya Ilunga');
  view.mentionChips.children[0].click();
  assert.deepEqual(JSON.parse(storage.get('makolo:profile-a:exchange:point-a')).mentions,[]);
  assert.equal(calls.length,1); // selecting/removing mentions never publishes.
});

test('late query, point change and revocation cannot reuse a prior option',async()=>{
  let resolveOld,resolvePoint,resolveRevoked;
  const {view,type,calls,storage}=harness(async path=>{
    if(path.endsWith('q=An'))return new Promise(resolve=>resolveOld=resolve);
    if(path.endsWith('q=Poi'))return new Promise(resolve=>resolvePoint=resolve);
    if(path.endsWith('q=Rev'))return new Promise(resolve=>resolveRevoked=resolve);
    return options;
  });
  type('@An');const old=view.mention(false);
  type('@Maya');await view.mention(false);
  const formerChoice=view.mentionChoices.children[1];
  resolveOld({results:[{id:'old',label:'Ancienne réponse'}]});await old;
  assert.equal(view.mentionChoices.children[1].text,'Maya Ilunga · @maya-2');
  type('@Poi');const pending=view.mention(false);
  view.point='point-b';view.clearMentionChoices();
  resolvePoint(options);await pending;
  formerChoice.click();
  assert.equal(view.mentionChoices.hidden,true);
  assert.equal(storage.size,0);
  type('@Rev');const revoked=view.mention(false);view.revoked=true;view.clearMentionChoices();
  resolveRevoked(options);await revoked;
  assert.equal(view.mentionChoices.hidden,true);
  assert.equal(calls.length,4);
});
