import * as THREE from 'three';
import { createAmbientWind, createWakeWind } from './wind-renderer.js?v=13';
import { downstream } from './wind-motion.js?v=8';
import { solarPosition } from './solar.js?v=7';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
const rad = Math.PI / 180;
const finite = x => typeof x === 'number' && Number.isFinite(x);
export function createScene(container, geometry, onSelect) {
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xabc8e0);
    scene.fog = new THREE.FogExp2(0xc0d3e3, 0.00014);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.7));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.setClearAlpha(1);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.02;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    // Only the renderer occupies the full viewport. The map has its own dimensions.
    renderer.domElement.classList.add('scene-renderer');
    container.appendChild(renderer.domElement);
    const camera = new THREE.PerspectiveCamera(43, 1, 1, 15000);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.maxPolarAngle = Math.PI * .78;
    controls.enablePan = true;
    controls.dampingFactor = .09;
    controls.minDistance = 50;
    controls.maxDistance = 6500;
    const extent = Math.max(400, ...geometry.turbines.flatMap(p => [Math.abs(p.x), Math.abs(p.z)]));
    let cameraMotion = null;
    let touring = false;
    let selectedId = 1;
    let showAirflow = true;
    let showWakes = true;
    let airflowAvailable = false;
    const center = new THREE.Vector3(0, 35, 0);
    // Frame the full farm while preserving its actual scale.
    function overviewPosition() {
        const aspectAdjustment = Math.max(1, 1.35 / camera.aspect);
        return new THREE.Vector3(extent * 1.38, extent * 1.20, extent * 1.75)
            .multiplyScalar(aspectAdjustment);
    }
    camera.position.copy(overviewPosition());
    controls.target.copy(center);
    controls.update();
    // Move between viewpoints without changing the underlying turbine positions.
    function flyTo(position, target) {
        touring = false;
        cameraMotion = {
            from: camera.position.clone(), to: position.clone(),
            targetFrom: controls.target.clone(), targetTo: target.clone(),
            start: performance.now()
        };
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            camera.position.copy(position);
            controls.target.copy(target);
            cameraMotion = null;
            controls.update();
        }
    }
    function reset() {
        flyTo(overviewPosition(), center);
    }
    controls.addEventListener('start', () => {
        cameraMotion = null;
        touring = false;
        onTourChange(false);
    });
    const ambient = new THREE.HemisphereLight(0xcbdfff, 0x687848, 1.05);
    scene.add(ambient);
    // Artistic night fill, not a computed moon position. Keeps equipment visible without changing solar phase.
    const nightFill=new THREE.DirectionalLight(0xa9c7ff,0); nightFill.position.set(-extent,extent*.9,extent*.7); scene.add(nightFill);
    const sun = new THREE.DirectionalLight(0xffefd2, 3.0);
    sun.position.set(-extent * 1.4, extent * 1.15, extent * .9);
    sun.castShadow = true;
    Object.assign(sun.shadow.camera, {
        left: -extent * 1.6,
        right: extent * 1.6,
        top: extent * 1.6,
        bottom: -extent * 1.6,
        near: 1,
        far: extent * 7
    });
    sun.shadow.mapSize.set(3072, 3072);
    sun.shadow.normalBias = 0.15;
    sun.shadow.bias = -0.00015;
    scene.add(sun);
    // Repeating agricultural field boundaries are illustrative, not mapped land parcels.
    const fieldScale = 1300;
    const fieldCount = 6;
    function seededRandom(initial) {
        let seed = initial >>> 0;
        return () => {
            seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
            return seed / 4294967296;
        };
    }
    const fieldRandom = seededRandom(1789);
    const fieldCorners = Array.from({length: fieldCount + 1}, (_, row) =>
        Array.from({length: fieldCount + 1}, (_, column) => [
            column / fieldCount + (column === 0 || column === fieldCount ? 0 : (fieldRandom() - .5) * .10),
            row / fieldCount + (row === 0 || row === fieldCount ? 0 : (fieldRandom() - .5) * .10)
        ]));
    // Both neighbouring parcels share exactly the same gently curved boundary.
    function boundaryPosition(a, b, fraction) {
        const reverse = a[0] > b[0] || (a[0] === b[0] && a[1] > b[1]);
        const first = reverse ? b : a;
        const last = reverse ? a : b;
        const u = reverse ? 1 - fraction : fraction;
        const dx = last[0] - first[0];
        const dz = last[1] - first[1];
        const distance = Math.hypot(dx, dz);
        const edge = (first[0] === last[0] && [0, 1].includes(first[0])) ||
            (first[1] === last[1] && [0, 1].includes(first[1]));
        const bend = edge ? 0 : Math.sin(first[0] * 89 + first[1] * 41 + last[0] * 17) * distance * .14;
        const displacement = Math.sin(u * Math.PI) * bend;
        return [first[0] + dx * u - dz / distance * displacement,
            first[1] + dz * u + dx / distance * displacement];
    }
    function fieldTexture() {
        const canvas = document.createElement('canvas');
        const size = 4096;
        canvas.width = canvas.height = size;
        const context = canvas.getContext('2d');
        const random = seededRandom(8292);
        const palette = ['#456c28', '#608637', '#819447', '#456735', '#a49a65', '#527631', '#91a34c', '#746344'];
        context.fillStyle = '#647d3d';
        context.fillRect(0, 0, size, size);
        for (let row = 0; row < fieldCount; row++) {
            for (let column = 0; column < fieldCount; column++) {
                const points = [fieldCorners[row][column], fieldCorners[row][column + 1],
                    fieldCorners[row + 1][column + 1], fieldCorners[row + 1][column]];
                context.beginPath();
                context.moveTo(points[0][0] * size, points[0][1] * size);
                for (let edge = 0; edge < points.length; edge++) {
                    for (let sample = 1; sample <= 12; sample++) {
                        const [x, z] = boundaryPosition(points[edge], points[(edge + 1) % points.length], sample / 12);
                        context.lineTo(x * size, z * size);
                    }
                }
                context.closePath();
                context.fillStyle = palette[Math.floor(random() * palette.length)];
                context.fill();
                context.save();
                context.clip();
                // Broad colour variations and fine cultivation rows avoid a checkerboard appearance.
                for (let patch = 0; patch < 90; patch++) {
                    const x = (column + random()) / fieldCount * size;
                    const y = (row + random()) / fieldCount * size;
                    const radius = 30 + random() * 190;
                    const shade = context.createRadialGradient(x, y, 0, x, y, radius);
                    shade.addColorStop(0, patch % 2 ? '#dbe29936' : '#243f2135');
                    shade.addColorStop(1, '#84904b00');
                    context.fillStyle = shade;
                    context.fillRect(x - radius, y - radius, radius * 2, radius * 2);
                }
                context.translate((column + .5) / fieldCount * size, (row + .5) / fieldCount * size);
                context.rotate((random() - .5) * 2.5);
                context.strokeStyle = 'rgba(28,54,20,.045)';
                context.lineWidth = 1.2;
                for (let line = -800; line < 800; line += 7.5) {
                    context.beginPath();
                    context.moveTo(line, -800);
                    context.lineTo(line, 800);
                    context.stroke();
                }
                context.restore();
                context.strokeStyle = '#304728';
                context.lineWidth = 8;
                context.stroke();
                context.strokeStyle = '#6f8750';
                context.lineWidth = 1.5;
                context.stroke();
            }
        }
        for (let index = 0; index < 340000; index++) {
            context.fillStyle = index % 2 ? '#182e1716' : '#e9eda51c';
            context.fillRect(random() * size, random() * size, 1 + random() * 2, 1 + random() * 2);
        }
        const texture = new THREE.CanvasTexture(canvas);
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
        texture.anisotropy = Math.min(12, renderer.capabilities.getMaxAnisotropy());
        return texture;
    }
    const texture = fieldTexture();
    let terrainMesh = null;
    let vegetationGroup = null;
    // Fine repeated microtexture affects lighting only, never elevation or foundation positions.
    function grassDetailTexture() {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 256;
        const context = canvas.getContext('2d');
        const random = seededRandom(9208);
        const pixels = context.createImageData(256, 256);
        for (let y = 0; y < 256; y++) {
            for (let x = 0; x < 256; x++) {
                const index = (y * 256 + x) * 4;
                const shade = 105 + random() * 105 + 14 * Math.sin(x * .41 + y * .22);
                pixels.data[index] = pixels.data[index + 1] = pixels.data[index + 2] = shade;
                pixels.data[index + 3] = 255;
            }
        }
        context.putImageData(pixels, 0, 0);
        const detail = new THREE.CanvasTexture(canvas);
        detail.wrapS = detail.wrapT = THREE.RepeatWrapping;
        detail.repeat.set(160, 160);
        return detail;
    }
    const ground = new THREE.MeshStandardMaterial({map: texture, bumpMap: grassDetailTexture(), bumpScale: .17, roughness: .94, side: THREE.DoubleSide});
    const flatElevation = Math.min(...geometry.turbines.map(p => p.elevation)) - .2;
    // Use actual elevations only when the reviewed terrain grid is present.
    function addGround() {
        if (geometry.terrain) {
            const t = geometry.terrain;
            const vertices = [], indices = [], uv = [];
            for (let j = 0; j < t.z.length; j++) {
                for (let i = 0; i < t.x.length; i++) {
                    vertices.push(t.x[i], t.heights[j][i], t.z[j]);
                    uv.push(t.x[i] / fieldScale, 1 - t.z[j] / fieldScale);
                    if (i < t.x.length - 1 && j < t.z.length - 1) {
                        const k = j * t.x.length + i, n = t.x.length;
                        indices.push(k, k + n, k + 1, k + 1, k + n, k + n + 1);
                    }
                }
            }
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
            g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
            g.setIndex(indices);
            g.computeVertexNormals();
            const mesh = new THREE.Mesh(g, ground);
            mesh.receiveShadow = true;
            terrainMesh = mesh;
            scene.add(mesh);
        } else {
            const mesh = new THREE.Mesh(new THREE.PlaneGeometry(extent * 7, extent * 7), ground);
            mesh.rotation.x = -Math.PI / 2;
            mesh.position.y = flatElevation;
            mesh.receiveShadow = true;
            scene.add(mesh);
        }
    }
    // The photograph covers the exact measured rectangle, never the invented horizon.
    function installAerialImage() {
        if (!geometry.aerial || !terrainMesh) return;
        const record = geometry.aerial;
        new THREE.TextureLoader().load('/api/aerial-texture?v=' + record.image_sha256, photograph => {
            const bounds = record.bounds;
            const positions = terrainMesh.geometry.attributes.position;
            const coordinates = terrainMesh.geometry.attributes.uv;
            for (let index = 0; index < positions.count; index++) {
                coordinates.setXY(index, (positions.getX(index) - bounds[0]) / (bounds[2] - bounds[0]),
                    1 - (positions.getZ(index) - bounds[1]) / (bounds[3] - bounds[1]));
            }
            coordinates.needsUpdate = true;
            photograph.colorSpace = THREE.SRGBColorSpace;
            photograph.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy());
            terrainMesh.material = new THREE.MeshStandardMaterial({map: photograph, roughness: .98});
            // Procedural hedges do not claim to match the photograph's mapped vegetation.
            if (vegetationGroup) vegetationGroup.visible = false;
            container.dispatchEvent(new CustomEvent('aerial-state', {detail: {loaded: true, source: record.source, licence: record.licence}}));
        }, undefined, () => {
            container.dispatchEvent(new CustomEvent('aerial-state', {detail: {loaded: false}}));
        });
    }
    // Interpolate the measured display surface without altering the stored heights.
    function measuredHeight(x, z) {
        if (!geometry.terrain) return flatElevation;
        const t = geometry.terrain;
        function locate(axis, value) {
            let low = 0;
            let high = axis.length - 1;
            while (high - low > 1) {
                const mid = Math.floor((low + high) / 2);
                if (axis[mid] <= value) low = mid;
                else high = mid;
            }
            const fraction = THREE.MathUtils.clamp(
                (value - axis[low]) / (axis[high] - axis[low]), 0, 1);
            return [low, fraction];
        }
        const [i, u] = locate(t.x, x);
        const [j, v] = locate(t.z, z);
        // Follow the same triangles as the rendered ground mesh.
        if (u + v <= 1) {
            return t.heights[j][i] + u * (t.heights[j][i + 1] - t.heights[j][i])
                + v * (t.heights[j + 1][i] - t.heights[j][i]);
        }
        const corner = t.heights[j + 1][i + 1];
        return corner + (1 - u) * (t.heights[j + 1][i] - corner)
            + (1 - v) * (t.heights[j][i + 1] - corner);
    }
    // Join the measured perimeter to an explicitly illustrative distant landscape.
    function addHorizon() {
        const t = geometry.terrain;
        const xs = t ? t.x : [-extent * 3.5, extent * 3.5];
        const zs = t ? t.z : [-extent * 3.5, extent * 3.5];
        const perimeter = [];
        for (const x of xs) perimeter.push([x, zs[0]]);
        for (const z of zs.slice(1)) perimeter.push([xs.at(-1), z]);
        for (const x of xs.slice(0, -1).reverse()) perimeter.push([x, zs.at(-1)]);
        for (const z of zs.slice(1, -1).reverse()) perimeter.push([xs[0], z]);
        const vertices = [];
        const uv = [];
        const indices = [];
        const rings = 24;
        const count = perimeter.length;
        const cx = (xs[0] + xs.at(-1)) / 2;
        const cz = (zs[0] + zs.at(-1)) / 2;
        for (let ring = 0; ring <= rings; ring++) {
            const u = ring / rings;
            const blend = u * u * (3 - 2 * u);
            for (const [x, z] of perimeter) {
                const dx = x - cx;
                const dz = z - cz;
                const scale = THREE.MathUtils.lerp(1, 10500 / Math.hypot(dx, dz), u);
                const px = cx + dx * scale;
                const pz = cz + dz * scale;
                const edge = measuredHeight(x, z);
                const distant = t ? flatElevation + 12 * Math.sin(px / 900) * Math.cos(pz / 1200) : flatElevation;
                vertices.push(px, THREE.MathUtils.lerp(edge, distant, blend), pz);
                uv.push(px / fieldScale, 1 - pz / fieldScale);
            }
            if (ring === rings) continue;
            for (let k = 0; k < count; k++) {
                const a = ring * count + k;
                const b = ring * count + (k + 1) % count;
                indices.push(a, b, a + count, b, b + count, a + count);
            }
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
        g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
        g.setIndex(indices);
        g.computeVertexNormals();
        const distantTexture = texture.clone();
        distantTexture.wrapS = distantTexture.wrapT = THREE.RepeatWrapping;
        distantTexture.needsUpdate = true;
        const material = new THREE.MeshStandardMaterial({
            map: distantTexture, color: 0xc3ccaa, roughness: 1, side: THREE.DoubleSide
        });
        scene.add(new THREE.Mesh(g, material));
    }
    // The sky uses calculated sunlight and illustrative continuous clouds and stars.
    const skyUniforms = { sunDirection: { value: new THREE.Vector3(0, 1, 0) },
        daylight: { value: 1 }, twilight: { value: 0 }, cloudCover: {value: .35}, cloudTime: {value: 0} };
    function addSky() {
        const material = new THREE.ShaderMaterial({
            uniforms: skyUniforms, side: THREE.BackSide, depthWrite: false,
            vertexShader: `varying vec3 direction;
                void main(){ direction=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
            fragmentShader: `precision highp float;
                varying vec3 direction;
                uniform vec3 sunDirection;
                uniform float daylight, twilight, cloudCover, cloudTime;
                float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
                float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
                    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
                float density(vec2 p){float v=0.0,w=.52;mat2 turn=mat2(.80,.60,-.60,.80);
                    for(int i=0;i<6;i++){v+=noise(p)*w;p=turn*p*2.03+vec2(13.4,7.6);w*=.49;}return v;}
                void main(){
                    vec3 d=normalize(direction); float h=max(d.y,0.0);
                    float facing=max(dot(d,sunDirection),0.0);
                    float scatter=pow(facing,9.0);
                    vec3 day=mix(vec3(.82,.89,.96),vec3(.075,.30,.63),pow(h,.40));
                    vec3 night=mix(vec3(.026,.038,.068),vec3(.002,.004,.017),pow(h,.5));
                    vec3 dusk=mix(vec3(.55,.23,.11),vec3(.028,.075,.18),pow(h,.32));
                    vec3 sky=mix(night,dusk,twilight*(.32+.68*pow(facing,2.0)));
                    sky=mix(sky,day,daylight);
                    sky+=vec3(.42,.17,.047)*scatter*max(daylight*.28,twilight);
                    float disc=smoothstep(.999984,.999990,facing)*step(0.0,sunDirection.y);
                    sky=mix(sky,vec3(1.0,.95,.78),disc);
                    // Intersect a continuous virtual cloud layer, rather than square cloud sprites.
                    vec2 p=d.xz/(h+.17)*3.0+vec2(cloudTime*.009,cloudTime*.004);
                    float n=density(p);
                    float cutoff=mix(.78,.26,cloudCover); float cloud=smoothstep(cutoff,cutoff+.13,n)*smoothstep(.025,.19,h);
                    float toward=density(p+sunDirection.xz*.10);
                    float edge=clamp((n-toward)*4.0+.48,0.0,1.0);
                    vec3 cloudDay=mix(vec3(.46,.56,.68),vec3(.99,.98,.94),edge);
                    cloudDay=mix(cloudDay,vec3(.98,.66,.41),twilight*.72);
                    vec3 cloudNight=vec3(.012,.018,.032)+vec3(.13,.047,.013)*twilight*pow(facing,3.0);
                    vec2 stars=vec2(atan(d.z,d.x),asin(clamp(d.y,-1.0,1.0)))*220.0;
                    float star=step(.994,hash(floor(stars)))*(1.0-smoothstep(.035,.16,length(fract(stars)-.5)));
                    sky+=star*(1.0-cloudCover)*(1.0-daylight)*(1.0-twilight)*smoothstep(.05,.25,h)*.65;
                    sky=mix(sky,mix(cloudNight,cloudDay,daylight+twilight*.35),cloud*.94);
                    gl_FragColor=vec4(clamp(sky,0.0,1.0),1.0);
                }`
        });
        const sky = new THREE.Mesh(new THREE.SphereGeometry(12000, 96, 64), material);
        sky.renderOrder = -10;
        sky.frustumCulled = false;
        scene.add(sky);
        return sky;
    }
    const latitude = geometry.turbines.reduce((n,p)=>n+p.latitude,0)/geometry.turbines.length;
    const longitude = geometry.turbines.reduce((n,p)=>n+p.longitude,0)/geometry.turbines.length;
    let nightAmount = 0;
    let weather = null, solarDate = new Date(), wakeCt=.8, wakeK=.075;
    const rainGeometry=new THREE.BufferGeometry(), rainPositions=new Float32Array(1400*6);
    rainGeometry.setAttribute('position',new THREE.BufferAttribute(rainPositions,3).setUsage(THREE.DynamicDrawUsage));
    const rain=new THREE.LineSegments(rainGeometry,new THREE.LineBasicMaterial({color:0xb8d2e8,transparent:true,opacity:.22,depthWrite:false}));
    rain.frustumCulled=false;rain.visible=false;scene.add(rain);
    const rainDrops=Array.from({length:1400},()=>[Math.random()*240-120,Math.random()*160,Math.random()*240-120]);
    function setWeather(value){weather=value;setSolarTime(solarDate);}
    function setWakeParameters(ct,k){wakeCt=ct;wakeK=k;}
    function updateRain(dt){
        rain.visible=Boolean(weather&&finite(weather.precipitation)&&weather.precipitation>0&&weather.weather_code!==71&&weather.weather_code!==73&&weather.weather_code!==75&&weather.weather_code!==77&&weather.weather_code!==85&&weather.weather_code!==86);
        if(!rain.visible)return;
        const v=finite(weather.wind_speed_10m)?weather.wind_speed_10m:0;
        const d=downstream(finite(weather.wind_direction_10m)?weather.wind_direction_10m:0,northBearing);
        const count=Math.min(1400,Math.max(50,Math.round(weather.precipitation*1600)));
        rainGeometry.setDrawRange(0,count*2);
        for(let i=0;i<count;i++){
          const p=rainDrops[i];p[0]+=d.x*v*dt;p[2]+=d.z*v*dt;p[1]-=8*dt;
          if(p[1]<0)p[1]+=160;if(p[0]>120)p[0]-=240;if(p[0]<-120)p[0]+=240;if(p[2]>120)p[2]-=240;if(p[2]<-120)p[2]+=240;
          const x=camera.position.x+p[0],y=camera.position.y+p[1]-80,z=camera.position.z+p[2];
          rainPositions.set([x,y,z,x-d.x*v*.08,y+.64,z-d.z*v*.08],i*6);
        }
        rainGeometry.attributes.position.needsUpdate=true;
    }
    const northBearing = geometry.turbines.reduce((n,p)=>n+(p.true_north_bearing||0),0)/geometry.turbines.length;
    function setSolarTime(date) {
        solarDate = date;
        const result = solarPosition(date, latitude, longitude, northBearing);
        const altitude = result.altitude;
        nightAmount = 1 - THREE.MathUtils.smoothstep(altitude, -8, 2);
        const day = THREE.MathUtils.smoothstep(altitude, -5, 9);
        const twilight = THREE.MathUtils.smoothstep(altitude, -18, -3)
            * (1 - THREE.MathUtils.smoothstep(altitude, -1, 12));
        skyUniforms.sunDirection.value.set(...result.direction);
        skyUniforms.daylight.value = day;
        skyUniforms.twilight.value = twilight;
        sun.position.copy(skyUniforms.sunDirection.value).multiplyScalar(extent * 2.7);
        sun.intensity = altitude > 0 ? 3.1 * THREE.MathUtils.smoothstep(altitude, 0, 20) : 0;
        sun.color.set(0xffad71).lerp(new THREE.Color(0xfff5e6), THREE.MathUtils.smoothstep(altitude, 1, 30));
        sun.castShadow = altitude > 0;
        ambient.intensity = .32 + day * .55 + twilight * .16;
        nightFill.intensity=.55*nightAmount;
        ambient.color.set(0x7995d6).lerp(new THREE.Color(0xcbdfff), day);
        ambient.groundColor.set(0x253344).lerp(new THREE.Color(0x687848), day);
        scene.fog.color.set(0x15283d).lerp(new THREE.Color(0xc0d3e3), day);
        scene.fog.density = .00013 + twilight * .000045;
        const cloud=weather&&finite(weather.cloud_cover)?THREE.MathUtils.clamp(weather.cloud_cover/100,0,1):.35;
        skyUniforms.cloudCover.value=cloud;
        sun.intensity*=1-.82*cloud;
        if(weather&&finite(weather.visibility)&&weather.visibility>0)scene.fog.density=Math.max(scene.fog.density,1.5/Math.max(150,weather.visibility));
        renderer.toneMappingExposure = 1.0 + .15*nightAmount;
        return result;
    }
    // Put illustrative hedgerows along the same field boundaries painted on the ground.
    // The measured mesh remains untouched; trees are never placed inside foundation clearances.
    function addVegetation() {
        if (!geometry.terrain) return;
        vegetationGroup = new THREE.Group();
        scene.add(vegetationGroup);
        const t = geometry.terrain;
        const minX = Math.max(t.x[0] + 8, -extent * 2.8);
        const maxX = Math.min(t.x.at(-1) - 8, extent * 2.8);
        const minZ = Math.max(t.z[0] + 8, -extent * 2.8);
        const maxZ = Math.min(t.z.at(-1) - 8, extent * 2.8);
        const random = seededRandom(92712);
        const trees = [];
        const hedges = [];
        function addBoundary(a, b, tileX, tileZ) {
            if (random() < .31) return;
            const distance = Math.hypot(b[0] - a[0], b[1] - a[1]) * fieldScale;
            const count = Math.max(1, Math.floor(distance / 3.2));
            for (let index = 0; index < count; index++) {
                const u = (index + .5) / count;
                const [localX, localZ] = boundaryPosition(a, b, u);
                const x = (tileX + localX) * fieldScale;
                const z = (tileZ + localZ) * fieldScale;
                if (x < minX || x > maxX || z < minZ || z > maxZ) continue;
                if (geometry.turbines.some(p => Math.hypot(p.x - x, p.z - z) < 48)) continue;
                const ground = measuredHeight(x, z);
                const [nextX, nextZ] = boundaryPosition(a, b, Math.min(1, u + .02));
                const heading = Math.atan2(nextZ - localZ, nextX - localX);
                hedges.push([x, ground, z, 1.2 + random() * 2.5, heading]);
                if (random() < .065) trees.push([x, ground, z, 6.5 + random() * 9.5]);
            }
        }
        for (let tz = Math.floor(minZ / fieldScale); tz <= Math.floor(maxZ / fieldScale); tz++) {
            for (let tx = Math.floor(minX / fieldScale); tx <= Math.floor(maxX / fieldScale); tx++) {
                for (let row = 0; row <= fieldCount; row++) {
                    for (let col = 0; col <= fieldCount; col++) {
                        if (row < fieldCount && col < fieldCount) addBoundary(fieldCorners[row][col], fieldCorners[row + 1][col], tx, tz);
                        if (row < fieldCount && col < fieldCount) addBoundary(fieldCorners[row][col], fieldCorners[row][col + 1], tx, tz);
                    }
                }
            }
        }
        const dummy = new THREE.Object3D();
        // Irregular crown silhouettes and small-scale colour variation break the sphere appearance.
        function foliageGeometry(detail) {
            const shape = new THREE.IcosahedronGeometry(1, detail);
            const positions = shape.attributes.position;
            const colours = [];
            for (let index = 0; index < positions.count; index++) {
                const x = positions.getX(index), y = positions.getY(index), z = positions.getZ(index);
                const variation = Math.sin(x * 12.7 + z * 9.3) * Math.cos(y * 8.1 - z * 5.8);
                const radius = 1 + .21 * variation + .08 * Math.sin(x * 21 + y * 18);
                positions.setXYZ(index, x * radius, y * radius, z * radius);
                const tint = THREE.MathUtils.clamp(.76 + y * .18 + variation * .13, .42, 1);
                colours.push(tint, tint, tint * .92);
            }
            shape.setAttribute('color', new THREE.Float32BufferAttribute(colours, 3));
            shape.computeVertexNormals();
            return shape;
        }
        const leaves = new THREE.MeshStandardMaterial({color: 0xffffff, roughness: 1, vertexColors: true});
        const shrubs = new THREE.InstancedMesh(foliageGeometry(1), leaves, hedges.length);
        hedges.forEach(([x, y, z, height, heading], index) => {
            dummy.position.set(x, y + height * .40, z);
            dummy.scale.set(2.2 + random() * 1.5, height, 1.3 + random() * 1.2);
            dummy.rotation.set(0, -heading + (random()-.5)*.20, 0);
            dummy.updateMatrix();
            shrubs.setMatrixAt(index, dummy.matrix);
            shrubs.setColorAt(index, new THREE.Color().setHSL(.24 + random() * .065, .56, .075 + random() * .085));
        });
        shrubs.receiveShadow = true;
        shrubs.castShadow = true;
        vegetationGroup.add(shrubs);
        const trunks = new THREE.InstancedMesh(new THREE.CylinderGeometry(.16, .32, 1, 8),
            new THREE.MeshStandardMaterial({color: 0x665846, roughness: 1}), trees.length);
        const crowns = new THREE.InstancedMesh(foliageGeometry(2), leaves, trees.length * 7);
        trees.forEach(([x, y, z, height], index) => {
            dummy.position.set(x, y + height * .36, z);
            dummy.scale.set(height * .13, height * .72, height * .13);
            dummy.rotation.set(0, 0, 0);
            dummy.updateMatrix();
            trunks.setMatrixAt(index, dummy.matrix);
            for (let part = 0; part < 7; part++) {
                const angle = part * 2.39996;
                dummy.position.set(x + Math.cos(angle) * height * .18, y + height * (.58 + random() * .34), z + Math.sin(angle) * height * .18);
                dummy.scale.set(height * (.18 + random() * .17), height * (.22 + random() * .13), height * (.20 + random() * .14));
                dummy.rotation.set(0, random() * Math.PI, 0);
                dummy.updateMatrix();
                const number = index * 7 + part;
                crowns.setMatrixAt(number, dummy.matrix);
                crowns.setColorAt(number, new THREE.Color().setHSL(.23 + random() * .07, .58, .09 + random() * .11));
            }
        });
        trunks.receiveShadow = true;
        crowns.castShadow = crowns.receiveShadow = true;
        vegetationGroup.add(trunks, crowns);
    }
    addGround();
    addHorizon();
    const skyDome = addSky();
    setSolarTime(new Date());
    addVegetation();
    installAerialImage();
    const white = new THREE.MeshStandardMaterial({ color: 0xf4f5f3, metalness: .08, roughness: .29 });
    const metal = new THREE.MeshStandardMaterial({ color: 0x78898b, metalness: .6, roughness: .38 });
    const bladesMaterial = new THREE.MeshStandardMaterial({ color: 0xf4f5f4, metalness: .03, roughness: .31, side: THREE.DoubleSide });
    const concrete = new THREE.MeshStandardMaterial({ color: 0x9a9e91, roughness: .92 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x34494c, roughness: .65 });
    const mesh = (g, m, parent, x = 0, y = 0, z = 0) => {
        const o = new THREE.Mesh(g, m);
        o.position.set(x, y, z);
        o.castShadow = true;
        o.receiveShadow = true;
        parent.add(o);
        return o;
    };
    // Sculpted airfoil sections taper to the published 46 metre rotor radius.
    // The section shape, paint and service hardware are illustrative, not manufacturer drawings.
    const tipMaterial = new THREE.MeshStandardMaterial({color:0xaa463b,roughness:.38,side:THREE.DoubleSide});
    function bladeGeometry() {
        const vertices = [];
        const indices = [];
        const sections = 44;
        const sides = 24;
        const g = new THREE.BufferGeometry();
        const chordAt = u => u < .16 ? THREE.MathUtils.lerp(1.85, 3.7, u / .16)
            : 3.7 * (1 - (u - .16) / .84) ** .78 + .09;
        for (let section = 0; section <= sections; section++) {
            const u = section / sections;
            const chord = chordAt(u);
            const twist = (23 * (1 - u) ** 1.6 - 2) * rad;
            for (let side = 0; side < sides; side++) {
                const theta = side / sides * Math.PI * 2;
                const fraction = (1 - Math.cos(theta)) / 2;
                const airfoil = 5 * .17 * (.2969 * Math.sqrt(fraction) - .1260 * fraction - .3516 * fraction ** 2 + .2843 * fraction ** 3 - .1036 * fraction ** 4);
                const rootBlend = Math.min(1, u / .12);
                const x = (fraction - .36) * chord;
                const z = THREE.MathUtils.lerp(Math.sin(theta) * chord * .39, Math.sign(Math.sin(theta)) * airfoil * chord + .045 * chord * Math.sin(Math.PI * fraction), rootBlend);
                vertices.push(x * Math.cos(twist) - z * Math.sin(twist) + .65 * u * u,
                    44 * u, x * Math.sin(twist) + z * Math.cos(twist));
            }
            if (section < sections) {
                for (let side = 0; side < sides; side++) {
                    const a = section * sides + side;
                    const b = section * sides + (side + 1) % sides;
                    indices.push(a, b, a + sides, b, b + sides, a + sides);
                }

            }
        }
        const whiteIndexCount = 40 * sides * 6;
        g.addGroup(0, whiteIndexCount, 0);
        g.addGroup(whiteIndexCount, indices.length - whiteIndexCount, 1);
        // Close both ends of the blade so near-camera inspections remain solid.
        for (const start of [0, sections * sides]) {
            const beginning = indices.length;
            for (let side = 1; side < sides - 1; side++) indices.push(start, start + side, start + side + 1);
            g.addGroup(beginning, indices.length - beginning, start ? 1 : 0);
        }
        g.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
        g.setIndex(indices);
        g.computeVertexNormals();
        return g;
    }
    const bg = bladeGeometry();
    const turbines = new Map();
    const pick = [];
    const labels = document.createElement('div');
    labels.className = 'scene-labels';
    container.appendChild(labels);
    // Screen-space labels remain readable at any camera distance.
    function label(n) {
        const button = document.createElement('button');
        button.className = 'asset-label';
        button.type = 'button';
        button.setAttribute('aria-label', 'Select turbine ' + n);
        button.append(document.createElement('i'), document.createTextNode('Turbine ' + String(n).padStart(2, '0')));
        button.addEventListener('click', () => onSelect(n));
        labels.append(button);
        return button;
    }
    // Assemble one turbine using its reviewed foundation and hub height.
    function buildTurbine(p) {
        const root = new THREE.Group();
        root.position.set(p.x, p.elevation, p.z);
        root.userData.turbine = p.turbine;
        scene.add(root);
        const h = p.hub_height;
        mesh(new THREE.CylinderGeometry(1.6, 2.6, h, 48), white, root, 0, h / 2, 0);
        // Reference columns close the visual gap to flat ground without moving real foundations.
        if (!geometry.terrain && p.elevation > flatElevation) {
            const lift = p.elevation - flatElevation;
            mesh(new THREE.CylinderGeometry(5.2, 7.0, lift, 32), concrete, root, 0, -lift / 2, 0);
        }
        // Bridge the documented provisional difference without moving the published foundation.
        if (geometry.terrain) {
            const gap = p.elevation - measuredHeight(p.x, p.z);
            if (gap > 0) mesh(new THREE.CylinderGeometry(4.1, 4.5, gap + .15, 40), concrete, root, 0, -gap / 2, 0);
        }
        mesh(new THREE.CylinderGeometry(7.5, 7.5, .25, 40), concrete, root, 0, .08, 0);
        mesh(new THREE.BoxGeometry(1.1, 2.3, .35), dark, root, 0, 1.8, 2.57);
        for (const height of [h * .32, h * .65]) {
            const collarRadius = 2.6 - height / h;
            const collar = mesh(new THREE.TorusGeometry(collarRadius, .025, 6, 48), metal, root, 0, height, 0);
            collar.rotation.x = Math.PI / 2;
        }
        mesh(new THREE.CylinderGeometry(3.3, 3.9, .6, 48), concrete, root, 0, .35, 0);
        // External service landing and stairs echo the reference turbine photograph.
        mesh(new THREE.BoxGeometry(1.7, .16, 1.6), metal, root, 0, 1.12, 3.2);
        for (let step = 0; step < 7; step++) {
            mesh(new THREE.BoxGeometry(1.25, .10, .38), metal, root, 0, .16 + step * .15, 5.5 - step * .34);
        }
        for (const x of [-.79, .79]) {
            for (const z of [2.55, 3.85]) mesh(new THREE.CylinderGeometry(.035,.035,1.0,8), metal, root, x,1.64,z);
            mesh(new THREE.CylinderGeometry(.035,.035,1.3,8), metal, root,x,2.12,3.2).rotation.x = Math.PI / 2;
        }
        const yaw = new THREE.Group();
        yaw.position.y = h;
        root.add(yaw);
        const housing = new THREE.SphereGeometry(1, 48, 24);
        const shell = housing.attributes.position;
        for (let i = 0; i < shell.count; i++) {
            const x = shell.getX(i), y = shell.getY(i), z = shell.getZ(i);
            // Superellipsoid cross section gives a rounded industrial housing instead of a capsule.
            const soften = v => Math.sign(v) * Math.pow(Math.abs(v), .55);
            const taper = .93 - .12 * Math.max(z, 0);
            shell.setXYZ(i, soften(x) * 2.2 * taper, soften(y) * 1.96, soften(z) * 5.4);
        }
        housing.computeVertexNormals();
        mesh(housing, white, yaw, 0, .15, 2);
        // Small visual service details; not manufacturer engineering drawings.
        mesh(new THREE.BoxGeometry(1.6, .55, 3.0), dark, yaw, 0, 1.98, 4.2);
        for (let k = 0; k < 5; k++) {
            mesh(new THREE.BoxGeometry(.06, .65, .22), dark, yaw, 2.09, .2, 1.5 + k * .52);
            mesh(new THREE.BoxGeometry(.06, .65, .22), dark, yaw, -2.09, .2, 1.5 + k * .52);
        }
        mesh(new THREE.CylinderGeometry(.08, .08, 1.3, 8), metal, yaw, 0, 2.7, 6.2);
        mesh(new THREE.CylinderGeometry(2.0, 2.1, 2.3, 20), metal, yaw, 0, 0, -3).rotation.x = Math.PI / 2;
        const rotor = new THREE.Group();
        rotor.position.z = -5;
        yaw.add(rotor);
        const hub = mesh(new THREE.SphereGeometry(2.4, 32, 24), white, rotor);
        hub.scale.z = 1.25;
        const pitches = [];
        for (let k = 0; k < 3; k++) {
            const arm = new THREE.Group();
            arm.rotation.z = k * 2 * Math.PI / 3;
            rotor.add(arm);
            const pitch = new THREE.Group();
            pitch.position.y = 2;
            arm.add(pitch);
            mesh(bg, [bladesMaterial, tipMaterial], pitch);
            pitches.push(pitch);
        }
        const ringMat = new THREE.MeshBasicMaterial({ color: 0x95a3a5, transparent: true, opacity: .9 });
        const ring = mesh(new THREE.TorusGeometry(10, .48, 8, 64), ringMat, root, 0, 1, 0);
        ring.rotation.x = Math.PI / 2;
        ring.castShadow = false;
        const beacon = mesh(new THREE.SphereGeometry(1.7, 16, 10), ringMat, root, 0, h + 5, 0);
        const halo = mesh(new THREE.TorusGeometry(12, .28, 6, 56), new THREE.MeshBasicMaterial({ color: 0xeeeeee, transparent: true, opacity: .75 }), root, 0, 1.3, 0);
        halo.rotation.x = Math.PI / 2;
        halo.castShadow = false;
        halo.visible = false;
        beacon.castShadow = false;
        // The red marker is a visual aviation light, not a fault or an observed aviation system.
        const aviationMaterial = new THREE.MeshBasicMaterial({color: 0xff3a29, transparent: true, opacity: 0});
        const aviation = mesh(new THREE.SphereGeometry(.36, 16, 12), aviationMaterial, yaw, 0, 3.15, 4.6);
        aviation.castShadow = false;
        aviation.visible = false;
        const tag = label(p.turbine);
        root.traverse(o => {
            if (o.isMesh || o.isSprite) {
                o.userData.turbine = p.turbine;
                pick.push(o);
            }
        });
        // Moving, soft wake trails use measured bearing and speed; wake shape is illustrative.
        const wakeGroup = new THREE.Group();
        const wakeFlow = createWakeWind((p.rotor_diameter || 92)/2, seededRandom(8100+p.turbine));
        wakeGroup.add(wakeFlow.mesh);
        wakeFlow.mesh.visible = true;
        wakeGroup.position.set(p.x, p.elevation + h, p.z);
        scene.add(wakeGroup);
        wakeGroup.visible = false;
        turbines.set(p.turbine, { root, yaw, rotor, pitches, ringMat, ring, halo, wakeGroup, wakeFlow, wakeSpeed: 0, tag, p, aviation, aviationMaterial, rpm: 0, wakeAvailable: false, health: "grey" });
    }
    for (const p of geometry.turbines) {
        buildTurbine(p);
    }
    const ambientWind = createAmbientWind(extent, measuredHeight, seededRandom(8172));
    const ribbons = ambientWind.mesh;
    scene.add(ribbons);
    let wind = { dx: 0, dz: 0, speed: 0 };
    let windTarget = { ...wind };
    // Set pose, condition colour and the illustrative downstream wake.
    function applyTurbineMeasurements(t, r, c) {
        t.rpm = finite(r.rotor_speed) ? r.rotor_speed : 0;
        t.rotor.visible = finite(r.rotor_speed);
        t.yaw.visible = finite(r.nacelle_direction);
        if (finite(r.nacelle_direction))
            t.yaw.rotation.y = -(r.nacelle_direction + c) * rad;
        for (let k = 0; k < 3; k++) {
            const key = ['pitch_a', 'pitch_b', 'pitch_c'][k], value = r[key];
            t.pitches[k].visible = true;
            t.pitches[k].rotation.y = (finite(value) ? value : 0) * rad;
        }
        const colors = { green: 0x26b47a, amber: 0xf0ad36, red: 0xf35b62, grey: 0x95a3a5 };
        t.health = Object.hasOwn(colors, r.health) ? r.health : "grey";
        t.ringMat.color.set(colors[t.health]);
        t.tag.style.setProperty('--health-color', '#' + colors[t.health].toString(16).padStart(6,'0'));
        t.ringMat.opacity = .95;
        t.wakeAvailable = finite(r.wind_direction) && finite(r.wind_speed) && r.wind_speed > 0 && finite(r.rotor_speed) && r.rotor_speed > 0;
        t.wakeGroup.visible = showWakes && t.wakeAvailable;
        t.wakeSpeed = t.wakeAvailable ? r.wind_speed : 0;
        if (t.wakeAvailable) {
            const direction = downstream(r.wind_direction,c);
            t.wakeGroup.rotation.y = Math.atan2(direction.x,direction.z);
            t.wakeFlow.update(t.wakeSpeed,0,nightAmount);
        }
    }
    // Apply the selected measurements; missing readings do not imply healthy operation.
    function setRows(rows) {
        const by = new Map(rows.map(r => [r.turbine, r]));
        let vx = 0, vz = 0, speed = 0, n = 0;
        for (const [id, t] of turbines) {
            const r = by.get(id) || {};
            const c = t.p.true_north_bearing || 0;
            applyTurbineMeasurements(t, r, c);
            if (finite(r.wind_direction) && finite(r.wind_speed) && r.wind_speed > 0) {
                const direction = downstream(r.wind_direction,c);
                vx += direction.x*r.wind_speed;
                vz += direction.z*r.wind_speed;
                speed += r.wind_speed;
                n++;
            }
        }
        const mag = Math.hypot(vx, vz);
        windTarget = { dx: mag ? vx / mag : 0, dz: mag ? vz / mag : 0, speed: n ? speed / n : 0 };
        airflowAvailable = n > 0 && mag > 1e-8 && windTarget.speed > 0;
        if (!wind.speed || !airflowAvailable || reducedMotion) wind = {...windTarget};
        ribbons.visible = showAirflow && airflowAvailable;
    }
    const ray = new THREE.Raycaster(), point = new THREE.Vector2();
    let down;
    renderer.domElement.addEventListener('pointerdown', e => down = [e.clientX, e.clientY]);
    renderer.domElement.addEventListener('pointerup', e => {
        if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6)
            return;
        const rect = renderer.domElement.getBoundingClientRect();
        point.set((e.clientX - rect.left) / rect.width * 2 - 1, -(e.clientY - rect.top) / rect.height * 2 + 1);
        ray.setFromCamera(point, camera);
        const hit = ray.intersectObjects(pick.filter(isVisible), false)[0];
        if (hit)
            onSelect(hit.object.userData.turbine);
    });
    function isVisible(object) {
        for (let current = object; current; current = current.parent) {
            if (!current.visible) return false;
        }
        return true;
    }
    function select(id) {
        selectedId = id;
        for (const [n, t] of turbines) {
            t.tag.setAttribute('aria-current', String(n === id));
            t.halo.visible = n === id;
        }
    }
    let tourCallback = () => {};
    function onTourChange(value) {
        tourCallback(value);
    }
    function view(mode) {
        if (mode === 'overview') {
            reset();
        } else if (mode === 'ground') {
            const t = turbines.get(selectedId);
            if (!t) return;
            const px = t.p.x + 62;
            const pz = t.p.z + 105;
            const eye = measuredHeight(px, pz) + 2.2;
            const target = new THREE.Vector3(t.p.x, t.p.elevation + t.p.hub_height * .63, t.p.z);
            flyTo(new THREE.Vector3(px, eye, pz), target);
        } else if (mode === 'focus') {
            const t = turbines.get(selectedId);
            if (!t) return;
            const target = new THREE.Vector3(t.p.x, t.p.elevation + t.p.hub_height * .68, t.p.z);
            flyTo(target.clone().add(new THREE.Vector3(145, 48, 170)), target);
        }
        onTourChange(false);
    }
    function tour(enabled) {
        cameraMotion = null;
        touring = enabled;
        onTourChange(touring);
    }
    function setAirflow(enabled) {
        showAirflow = enabled;
        ribbons.visible = enabled && airflowAvailable;
    }
    function setWakes(enabled) {
        showWakes = enabled;
        for (const t of turbines.values()) t.wakeGroup.visible = enabled && t.wakeAvailable;
    }
    function setQuality(enabled) {
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, enabled ? 1.7 : 1));
        renderer.shadowMap.enabled = enabled;
        renderer.shadowMap.needsUpdate = true;
        resize();
    }
    function resize() {
        const w = Math.max(1, container.clientWidth), h = Math.max(1, container.clientHeight);
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        const inspector = document.querySelector('.workspace .detail');
        const floating = inspector && !inspector.hidden && getComputedStyle(inspector).position === 'absolute' && !document.fullscreenElement;
        const offset = floating ? inspector.clientWidth * .5 : 0;
        if (offset) camera.setViewOffset(w, h, offset, 0, w, h);
        else camera.clearViewOffset();
        camera.updateProjectionMatrix();
    }
    new ResizeObserver(resize).observe(container);
    document.addEventListener('fullscreenchange', resize);
    resize();
    camera.position.copy(overviewPosition());
    controls.update();
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const projected = new THREE.Vector3();
    function updateLabels() {
        const bounds = container.getBoundingClientRect();
        const obstructors = [...container.querySelectorAll('.view-meta,.map-panel,.view-buttons,.representation')];
        const inspector = document.querySelector('.workspace .detail');
        if (inspector && !inspector.hidden && getComputedStyle(inspector).position === 'absolute' && !document.fullscreenElement) obstructors.push(inspector);
        const rectangles = obstructors.map(element => element.getBoundingClientRect());
        const occupied = [];
        const ordered = [...turbines].sort(([a],[b]) => Number(b === selectedId) - Number(a === selectedId));
        for (const [id, turbine] of ordered) {
            projected.set(turbine.p.x, turbine.p.elevation + turbine.p.hub_height + 49, turbine.p.z).project(camera);
            const x = (projected.x + 1) * bounds.width / 2;
            const y = (1 - projected.y) * bounds.height / 2;
            const blocked = rectangles.some(r => bounds.left + x + 48 > r.left && bounds.left + x - 48 < r.right && bounds.top + y > r.top && bounds.top + y - 24 < r.bottom);
            const hidden = projected.z < -1 || projected.z > 1 || x < 45 || x > bounds.width - 45 || y < 24 || y > bounds.height || blocked || occupied.some(p => Math.abs(p.x-x)<96 && Math.abs(p.y-y)<27);
            turbine.tag.hidden = hidden;
            if (!hidden) {
                occupied.push({x,y});
                turbine.tag.style.left = `${x}px`;
                turbine.tag.style.top = `${y}px`;
            }
        }
    }
    let previous = performance.now();
    function animate(now) {
        requestAnimationFrame(animate);
        const dt = Math.min((now - previous) / 1000, .1);
        previous = now;
        for (const t of turbines.values()) {
            t.rotor.rotation.z -= t.rpm * 2 * Math.PI / 60 * dt;
            t.aviation.visible = nightAmount > .1;
            t.aviationMaterial.opacity = nightAmount * (reducedMotion ? .75 : .45 + .55 * Math.pow(Math.max(0, Math.sin(now / 500)), 8));
            t.ringMat.opacity = t.health === 'red' && !reducedMotion ? .72 + .23 * Math.sin(now / 230) : .95;
        }
        if (cameraMotion) {
            const u = Math.min(1, (now - cameraMotion.start) / 950);
            const ease = u * u * (3 - 2 * u);
            camera.position.lerpVectors(cameraMotion.from, cameraMotion.to, ease);
            controls.target.lerpVectors(cameraMotion.targetFrom, cameraMotion.targetTo, ease);
            if (u === 1) cameraMotion = null;
        } else if (touring) {
            const radius = extent * 2.1;
            const angle = Math.atan2(camera.position.x, camera.position.z) + dt * .085;
            const target = new THREE.Vector3(radius * Math.sin(angle), extent * .85, radius * Math.cos(angle));
            camera.position.lerp(target, Math.min(1, dt * 2));
            controls.target.lerp(center, Math.min(1, dt * 2));
        }
        // Advance in real elapsed seconds independently of the ten-minute replay clock.
        const flowDt = reducedMotion ? 0 : dt;
        if (ribbons.visible) {
            const a = 1-Math.exp(-dt*3);
            const from=Math.atan2(wind.dx,wind.dz), to=Math.atan2(windTarget.dx,windTarget.dz);
            const difference=Math.atan2(Math.sin(to-from),Math.cos(to-from));
            wind.dx=Math.sin(from+difference*a);
            wind.dz=Math.cos(from+difference*a);
            wind.speed+=(windTarget.speed-wind.speed)*a;
            ambientWind.update(wind,flowDt,nightAmount);
        }
        for(const t of turbines.values()) if(t.wakeGroup.visible) t.wakeFlow.update(t.wakeSpeed,flowDt,nightAmount,wakeCt,wakeK);
        controls.update();
        // Prevent the camera from entering the measured display surface.
        if (geometry.terrain && camera.position.x >= geometry.terrain.x[0]
                && camera.position.x <= geometry.terrain.x.at(-1)
                && camera.position.z >= geometry.terrain.z[0]
                && camera.position.z <= geometry.terrain.z.at(-1)) {
            const floor = measuredHeight(camera.position.x, camera.position.z) + 1.8;
            if (camera.position.y < floor) {
                camera.position.y = floor;
                camera.lookAt(controls.target);
            }
        }
        skyUniforms.cloudTime.value += flowDt;
        updateRain(flowDt);
        skyDome.position.copy(camera.position);
        renderer.render(scene, camera);
        updateLabels();
    }
    requestAnimationFrame(animate);
    return { setRows, select, reset, view, tour, setAirflow, setWakes, setQuality, setSolarTime, setWeather, setWakeParameters, resize,
        onTourChange: callback => { tourCallback = callback; } };
}
