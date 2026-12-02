import assert from 'node:assert/strict';
import test from 'node:test';
import { finishResult, RaceCareer } from '../jogos/Nitro-race/js/career.js';

globalThis.location = { search:'' };
const widget = {addEventListener() {}};
globalThis.document = {querySelector:()=>widget,getElementById:()=>widget,querySelectorAll:()=>[]};
globalThis.window = {performance,addEventListener() {}};
const {default:Player} = await import('../jogos/Nitro-race/js/player.js');
const {tracks,handleInput} = await import('../jogos/Nitro-race/js/util.js');
test('o carro atravessa a linha de largada e completa três voltas antes do resultado',()=>{
  const player=new Player(), length=tracks.brasil.trackSize*200;
  const segment={index:0,curve:0,sprites:[]};
  const road={trackName:'brasil',segmentLength:200,length,getSegment:()=>segment,getSegmentFromIndex:()=>segment};
  const camera={cursor:length-100,update(){}}, director={running:true,totalTime:0};
  player.trackPosition=camera.cursor;
  handleInput.map.arrowup=true;
  const opponents=[{raceTime:[0,10,20,30,40],trackPosition:10*length},{raceTime:[0],trackPosition:0}];
  let result;
  for(let frame=0;frame<18000&&!result;frame++){
    director.totalTime=frame*1000/60;
    player.update(camera,road,director,opponents);
    result=finishResult(player,opponents,'brasil',tracks.brasil.laps);
    if(player.lap<=3)assert.equal(result,null);
  }
  assert.equal(player.lap,4);
  assert.equal(result.place,2);
  assert.equal(result.score,1100);
  assert.ok(result.elapsed>0);
});
test('uma repetição de gravação mantém a contagem e os melhores tempos',async()=>{
  const writes=[];
  const bridge={load_progress:async()=>({ok:true,data:{progress:{version:1,records:{brasil:{races:2,bestTime:120,bestPlace:1}}}}}),
    save_result:async(data)=>{writes.push(structuredClone(data));return {ok:writes.length>1};}};
  const career=new RaceCareer(bridge);
  const result={track:'brasil',place:2,elapsed:110,score:1400};
  await assert.rejects(career.finish(result));
  await career.finish(result);
  assert.deepEqual(writes[0],writes[1]);
  assert.deepEqual(writes[1].records.brasil,{races:3,bestTime:110,bestPlace:1});
});
