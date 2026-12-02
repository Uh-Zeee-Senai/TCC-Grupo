const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const assert = require('node:assert/strict');
const script = readFileSync(join(__dirname, '../abertura.js'), 'utf8');

function start({ seen = false, reduced = false, reject = false } = {}) {
  const nodes = new Map();
  const timers = new Map();
  let tick = 0;
  function node(id) {
    if (!nodes.has(id)) {
      const events = new EventTarget();
      Object.assign(events, {
        muted:true, open:false, currentTime:0, focus(){ this.focused = true; },
        setAttribute(key,value){ this[key] = value; }, removeAttribute(key){ delete this[key]; },
        showModal(){ this.open = true; }, close(){ this.open = false; }, load(){}, pause(){ this.paused = true; },
        play(){ return reject ? Promise.reject(Error('decoder')) : Promise.resolve(); }
      });
      nodes.set(id, events);
    }
    return nodes.get(id);
  }
  const sessionStorage = {getItem:()=>seen, setItem:()=>{seen=true;}};
  vm.runInNewContext(script, {document:{getElementById:node}, window:{matchMedia:()=>({matches:reduced})},
    sessionStorage, setTimeout:fn=>{timers.set(++tick,fn);return tick;},clearTimeout:id=>timers.delete(id)});
  return {node,timers,seen:()=>seen,dialog:node('abertura'),video:node('abertura-video')};
}

test('reproduz o arquivo da abertura e libera a biblioteca ao terminar',()=>{
  const s=start();
  assert.equal(s.dialog.open,true);
  assert.equal(s.video.src,'media/abertura.mp4');
  s.node('abertura-som').dispatchEvent(new Event('click'));
  assert.equal(s.video.muted,false);
  s.video.dispatchEvent(new Event('ended'));
  assert.equal(s.dialog.open,false);
  assert.ok(s.seen() && s.video.paused && s.node('main').focused);
  assert.equal(s.timers.size,0);
});
test('permite pular por botão ou Escape e libera a tela se o arquivo falhar',()=>{
  for(const [id,type] of [['abertura-pular','click'],['abertura','cancel'],['abertura-video','error']]){
    const s=start();s.node(id).dispatchEvent(new Event(type));assert.equal(s.dialog.open,false);
  }
});
test('trata falha de autoplay e vídeo travado',async()=>{
  const blocked=start({reject:true});await new Promise(resolve=>setImmediate(resolve));
  assert.equal(blocked.dialog.open,false);
  const stalled=start();[...stalled.timers.values()][0]();assert.equal(stalled.dialog.open,false);
});
test('respeita a preferência de movimento e uma abertura já vista nesta janela',()=>{
  for(const options of [{seen:true},{reduced:true}]){
    const s=start(options);assert.equal(s.dialog.open,false);assert.equal(s.video.src,undefined);
  }
});
