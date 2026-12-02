// Testes de comportamento com DOM em memória; não substituem revisão no WebView2.
const {readFileSync}=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');
class Target{
  constructor(){this.listeners={};}
  addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
  dispatchEvent(event){for(const fn of this.listeners[event.type]||[])fn(event);}
}
class MockNode extends Target{
  constructor(tag=''){super();this.tagName=tag.toUpperCase();this.children=[];this.attrs={};this.dataset={};this.style={};this.hidden=false;this.paused=true;this._value=undefined;this._text='';this.parentElement=null;this.className='';}
  get classList(){const self=this;return {toggle(name,force){const classes=new Set(self.className.split(' ').filter(Boolean));const set=force===undefined?!classes.has(name):force;if(set)classes.add(name);else classes.delete(name);self.className=[...classes].join(' ');},contains(name){return self.className.split(' ').includes(name);}};}
  append(...nodes){for(let node of nodes){if(!(node instanceof MockNode))node=new TextNode(String(node));node.parentElement=this;this.children.push(node);}}
  before(...nodes){const parent=this.parentElement;if(!parent)throw Error('Node without parent');const index=parent.children.indexOf(this);nodes.forEach(node=>node.parentElement=parent);parent.children.splice(index,0,...nodes);}
  replaceChildren(...nodes){this.children=[];this._text='';this.append(...nodes);}
  set textContent(value){this.children=[];this._text=String(value);}
  get textContent(){return this._text+this.children.map(n=>n.textContent).join('');}
  get firstChild(){return this.children[0]??null;}
  set id(value){this.attrs.id=String(value);}
  get id(){return this.attrs.id;}
  set value(value){this._value=String(value);}
  get value(){if(this._value!==undefined)return this._value;if(this.tagName==='SELECT')return this.children.find(n=>n.tagName==='OPTION')?.value||'';if(this.tagName==='OPTION')return this.attrs.value??this.textContent;return this.attrs.value||'';}
  setAttribute(name,value){this.attrs[name]=String(value);if(name==='class')this.className=String(value);if(name==='hidden')this.hidden=true;if(name.startsWith('data-'))this.dataset[name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=String(value);}
  getAttribute(name){return this.attrs[name]??null;}
  removeAttribute(name){delete this.attrs[name];}
  set src(value){this.attrs.src=value;}
  get src(){return this.attrs.src;}
  querySelectorAll(selector){const selectors=selector.split(',').map(s=>s.trim());const matches=node=>selectors.some(s=>s.startsWith('.')?node.classList.contains(s.slice(1)):s.startsWith('#')?node.attrs.id===s.slice(1):s==='[data-page]'?node.dataset.page!==undefined:s==='[data-prompt]'?node.dataset.prompt!==undefined:s==='dialog[open]'?node.tagName==='DIALOG'&&node.open:node.tagName===s.toUpperCase());const result=[];function walk(node){for(const child of node.children){if(matches(child))result.push(child);walk(child);}}walk(this);return result;}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  showModal(){this.open=true;}
  close(){this.open=false;this.dispatchEvent({type:'close'});}
  focus(){}
  reset(){this.querySelectorAll('input').forEach(n=>n.value='');}
  scrollIntoView(){}
  pause(){this.paused=true;}
  async play(){this.paused=false;}
}
class TextNode extends MockNode{constructor(text){super();this._text=text;}}
const root=new MockNode('document');
const html=readFileSync(path.join(__dirname,'../index.html'),'utf8');
const stack=[root];
const voidTags=new Set(['meta','link','input','img','br','hr','source']);
for(const token of html.match(/<!--[\s\S]*?-->|<[^>]+>|[^<]+/g)||[]){
  if(token.startsWith('<!--')||token.startsWith('<!'))continue;
  if(token.startsWith('</')){if(stack.length>1)stack.pop();continue;}
  if(token.startsWith('<')){
    const tag=token.match(/^<([\w-]+)/)?.[1];if(!tag)continue;
    const node=new MockNode(tag);
    for(const match of token.matchAll(/([\w-]+)="([^"]*)"/g))node.setAttribute(match[1],match[2]);
    if(/\shidden(?:[\s>])/.test(token))node.hidden=true;
    stack.at(-1).append(node);if(!voidTags.has(tag))stack.push(node);
  }else stack.at(-1).append(new TextNode(token));
}
const getById=id=>{const find=node=>node.attrs.id===id?node:node.children.map(find).find(Boolean);return find(root);};
root.getElementById=getById;root.createElement=tag=>new MockNode(tag);root.createTextNode=text=>new TextNode(text);root.activeElement=new MockNode('body');root.hidden=false;
const window=new Target();window.scrollTo=()=>{};
const storage=new Map();
const context=vm.createContext({document:root,window,Node:MockNode,Event:class{constructor(type){this.type=type;}},URL,console,localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},setTimeout:()=>0,clearTimeout:()=>{},setInterval:()=>0,clearInterval:()=>{}});
for(const file of ['app.js','dashboard.js'])vm.runInContext(readFileSync(path.join(__dirname,'..',file),'utf8'),context,{filename:file});
const run=code=>vm.runInContext(code,context);
const games=JSON.parse(readFileSync(path.join(__dirname,'../jogos.json'),'utf8')).map(g=>({...g,categoria:g.id==='1'?'Corrida':'Arcade',play_count:0,integration:'pending'}));
context.testGames=games;
run('state.games=testGames;renderAll()');
assert.equal(getById('game-grid').children.length,5,'Biblioteca inicial');
getById('feature-picks').children.find(b=>b.dataset.game==='4').dispatchEvent({type:'click'});
assert.equal(getById('feature-name').textContent,'Space Invaders Coop');
getById('hero-play').dispatchEvent({type:'click'});
assert.equal(run('selectedGame'),'4');
getById('auth-dialog').close();
getById('menu-toggle').dispatchEvent({type:'click'});
assert.equal(getById('menu-toggle').getAttribute('aria-expanded'),'true');
run("navigate('home')");
assert.equal(getById('nav-shade').hidden,true);
getById('search').value='nitro';run('renderCatalog()');assert.equal(getById('game-grid').children.length,1,'Pesquisa');
getById('search').value='';run("category='Corrida';renderFilters();renderCatalog()");assert.equal(getById('game-grid').children.length,1,'Filtro de categoria');
run("category='all';navigate('settings')");assert.equal(getById('settings-panel').hidden,false);assert.equal(getById('catalog-panel').hidden,true);
run("navigate('analytics')");assert.equal(getById('admin-data').hidden,true,'Painel privado bloqueado');
run("openAuth('play','1')");assert.equal(getById('profile-button').hidden,false,'Progresso na tela de login');
run("openAuth('admin')");assert.equal(getById('profile-button').hidden,true,'Progresso não aparece no login administrativo');
run("state.active=[{game_id:'1',nickname:'A'}];renderCatalog();syncAudio()");assert.ok(getById('game-grid').querySelectorAll('button').filter(n=>n.className==='play-button').every(n=>n.disabled),'Não iniciar segunda partida');assert.equal(getById('launcher-audio').paused,true);
window.pywebview={api:{global_ranking:async()=>({ok:true,data:[{position:1,nickname:'<script>unsafe</script>',score:120,games:2}]})}};
(async()=>{
  run("connected=true;$('ranking-game').value='__global__'");await run('renderGlobalRanking()');assert.ok(getById('ranking-results').textContent.includes('<script>unsafe</script>'),'Nickname renderizado como texto');assert.equal(getById('ranking-results').querySelectorAll('script').length,0,'Sem HTML injetado');
  run("preferences.music=true;audioGranted=true;state.active=[]");await run('syncAudio()');assert.equal(getById('launcher-audio').paused,false,'Música iniciada por interação');
  run("state.active=[{game_id:'1'}]");await run('syncAudio()');assert.equal(getById('launcher-audio').paused,true,'Música pausa durante jogo');
  run("state.active=[]");await run('syncAudio()');assert.equal(getById('launcher-audio').paused,false,'Música retorna ao encerrar partida');
  assert.equal(run('getLaunchOptions().game_volume'),.35);
  console.log('Frontend: biblioteca, pesquisa, filtros, navegação, acesso privado, progresso, partida única, ranking como texto e ciclo de áudio: OK.');
})().catch(error=>{console.error(error);process.exitCode=1;});
