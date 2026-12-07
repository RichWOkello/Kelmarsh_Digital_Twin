import assert from 'node:assert/strict';
import {downstream,wrap,moveParticle,ambientPoint,wakePoint,wakeOpacity,trailOpacity} from '../digital_twin/wind-motion.js';
let count=0;
function check(name, fn){fn();count++;console.log('PASS '+name);}
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,`${a} != ${b}`);
check('meteorological north flows south',()=>{const d=downstream(0);close(d.x,0);close(d.z,1)});
check('meteorological east flows west',()=>{const d=downstream(90);close(d.x,-1);close(d.z,0)});
check('meteorological south flows north',()=>close(downstream(180).z,-1));
check('orientation correction retained',()=>close(downstream(0,90).x,-1));
check('wind displacement uses elapsed seconds',()=>{let p={x:0,z:0,phase:0,factor:1};moveParticle(p,{dx:1,dz:0,speed:8},.5,100);close(p.x,4);close(p.phase,.5)});
check('zero elapsed seconds freezes motion',()=>{let p={x:1,z:3,phase:2,factor:1};moveParticle(p,{dx:1,dz:0,speed:8},0,100);close(p.x,1);close(p.z,3);close(p.phase,2)});
check('wrap preserves excess travel',()=>{close(wrap(104,100),-96);close(wrap(-104,100),96)});
check('ambient streak is curved and terrain-aware',()=>{let p={x:0,z:0,length:100,seed:1,phase:2,curve:10,height:30};const a=ambientPoint(p,{dx:1,dz:0},.5,()=>15);close(a[0],-50);assert.ok(Math.abs(a[2])>0.1);assert.ok(a[1]>40)});
check('wake evolves with elapsed time',()=>{const p={angle:1,radial:.8,seed:2};assert.notDeepEqual(wakePoint(p,100,46,0),wakePoint(p,100,46,2))});
check('wake extends downstream and fades',()=>{const p={angle:0,radial:1,seed:2};close(wakePoint(p,200,46,0)[2],200);close(wakeOpacity(0,46),0);assert.ok(wakeOpacity(92,46)>wakeOpacity(500,46));close(wakeOpacity(598,46),0)});
check('trails taper at both ends',()=>{close(trailOpacity(0),0);close(trailOpacity(1),0);close(trailOpacity(.5),1)});
console.log(`${count} checks passed`);
