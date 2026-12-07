import * as THREE from 'three';
import { ambientPoint, moveParticle, wakePoint, wakeOpacity, trailOpacity, wrap, clamp } from './wind-motion.js?v=13';
// Camera-facing, feathered ribbons in one draw call per group. No screen-space white stripes.
function ribbonBatch(count, segments, color) {
    const nodes=segments+1, size=count*nodes*2;
    const geometry=new THREE.BufferGeometry();
    const positions=new Float32Array(size*3), tangents=new Float32Array(size*3);
    const sides=new Float32Array(size), widths=new Float32Array(size), alphas=new Float32Array(size);
    const indices=[];
    for(let j=0;j<count;j++) for(let k=0;k<nodes;k++) {
        const i=(j*nodes+k)*2; sides[i]=-1; sides[i+1]=1;
        if(k<segments) indices.push(i,i+1,i+2,i+1,i+3,i+2);
    }
    for(const [name,array,n] of [['position',positions,3],['tangent',tangents,3],['side',sides,1],['width',widths,1],['alpha',alphas,1]]) {
        geometry.setAttribute(name,new THREE.BufferAttribute(array,n).setUsage(THREE.DynamicDrawUsage));
    }
    geometry.setIndex(indices);
    const material=new THREE.ShaderMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide,
        uniforms:{tint:{value:new THREE.Color(color)},visibility:{value:1}},
        vertexShader:`attribute vec3 tangent; attribute float side,width,alpha; varying float vSide,vAlpha,vDepth;
        void main(){vec4 p=modelViewMatrix*vec4(position,1.); vec3 t=mat3(modelViewMatrix)*tangent;
        vec2 n=vec2(-t.y,t.x); n/=max(length(n),0.0001); p.xy+=n*side*width;
        vSide=side;vAlpha=alpha;vDepth=-p.z;gl_Position=projectionMatrix*p;}`,
        fragmentShader:`uniform vec3 tint;uniform float visibility;varying float vSide,vAlpha,vDepth;
        void main(){float edge=pow(max(0.,1.-vSide*vSide),2.2);float distanceFade=exp(-pow(max(0.,vDepth)*.00036,2.));
        gl_FragColor=vec4(tint,vAlpha*edge*visibility*distanceFade);
        #include <colorspace_fragment>
        }`});
    const mesh=new THREE.Mesh(geometry,material); mesh.frustumCulled=false; mesh.visible=false;
    function write(j, points, opacity, width) {
        for(let k=0;k<nodes;k++) {
            const p=points[k], prev=points[Math.max(0,k-1)], next=points[Math.min(segments,k+1)];
            for(let side=0;side<2;side++) {
                const i=(j*nodes+k)*2+side, offset=i*3;
                positions.set(p,offset); tangents.set([next[0]-prev[0],next[1]-prev[1],next[2]-prev[2]],offset);
                const u=k/segments; alphas[i]=opacity(k)*trailOpacity(u); widths[i]=width*(.35+.65*Math.sin(Math.PI*u));
            }
        }
    }
    function commit(night) {
        for(const name of ['position','tangent','width','alpha']) geometry.attributes[name].needsUpdate=true;
        material.uniforms.visibility.value=1-.55*night;
    }
    return {mesh,write,commit};
}
export function createAmbientWind(extent,ground,random) {
    const count=96, segments=14, radius=extent*1.65;
    const batch=ribbonBatch(count,segments,0xc4dbe5);
    const particles=Array.from({length:count},()=>({x:(random()*2-1)*radius,z:(random()*2-1)*radius,
        height:18+random()*110,phase:random()*10,seed:random()*40,factor:.8+random()*.4,length:45+random()*120,curve:4+random()*11,width:1.4+random()*2.5,opacity:.10+random()*.10}));
    function update(wind,dt,night) {
        particles.forEach((p,j)=>{
            moveParticle(p,wind,dt,radius);
            const points=Array.from({length:segments+1},(_,k)=>ambientPoint(p,wind,k/segments,ground));
            const edge=clamp((radius-Math.max(Math.abs(p.x),Math.abs(p.z)))/180,0,1);
            batch.write(j,points,()=>p.opacity*edge*.7,p.width);
        }); batch.commit(night);
    }
    return {mesh:batch.mesh,update};
}
export function createWakeWind(radius,random) {
    const count=20, segments=14, limit=radius*13;
    const batch=ribbonBatch(count,segments,0xc0e1ed);
    const particles=Array.from({length:count},(_,i)=>({distance:(i+random())/count*limit,
        angle:random()*Math.PI*2,radial:.35+random()*.65,seed:random()*40,length:radius*(1.2+random()*1.5),width:1.6+random()*2.8}));
    let time=0;
    function update(speed,dt,night,ct=.8,k=.075) {
        time+=dt;
        particles.forEach((p,j)=>{
            // Display-only parcel speed; not a measured wake deficit or a flow simulation.
            const deficit=(1-Math.sqrt(1-ct))/Math.pow(1+k*p.distance/radius,2);
            p.distance=wrap(p.distance+speed*(1-deficit)*dt-limit/2,limit/2)+limit/2;
            const distances=Array.from({length:segments+1},(_,k)=>p.distance-(1-k/segments)*p.length);
            const points=distances.map(d=>wakePoint(p,Math.max(0,d),radius,time,k));
            batch.write(j,points,i=>.21*wakeOpacity(distances[i],radius),p.width);
        });batch.commit(night);
    }
    return {mesh:batch.mesh,update};
}
