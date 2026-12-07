// Visual airflow only: measured mean speed and bearing drive an illustrative flow field.
// Coordinates are east (+x), up (+y), south (+z); bearing is meteorological FROM.
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const smooth = (a,b,v) => { const t = clamp((v-a)/(b-a),0,1); return t*t*(3-2*t); };
export function downstream(bearing, correction=0) {
    const a = (bearing+correction)*Math.PI/180;
    return {x:-Math.sin(a), z:Math.cos(a)};
}
export function wrap(v, radius) { return ((v+radius)%(2*radius)+2*radius)%(2*radius)-radius; }
export function moveParticle(p, wind, dt, radius) {
    const distance = wind.speed * dt * p.factor;
    p.x = wrap(p.x + wind.dx*distance, radius);
    p.z = wrap(p.z + wind.dz*distance, radius);
    p.phase += dt;
}
export function ambientPoint(p, wind, u, ground) {
    const d = (1-u)*p.length;
    const curl = (Math.sin(d*.027+p.seed+p.phase*.55)-Math.sin(p.seed+p.phase*.55))*p.curve;
    const x = p.x-wind.dx*d-wind.dz*curl;
    const z = p.z-wind.dz*d+wind.dx*curl;
    return [x,ground(x,z)+p.height+Math.sin(d*.022+p.seed+p.phase*.6)*p.curve*.35,z];
}
export function wakePoint(p, distance, radius, time, k=.075) {
    const u=clamp(distance/(radius*13),0,1);
    const spread=(radius+k*distance)*.90;
    const a=p.angle + distance/radius*.32 + time*.19;
    const meander=Math.sin(distance/radius*.75-time*.35+p.seed)*radius*.22*u;
    return [Math.cos(a)*spread*p.radial+meander, Math.sin(a)*spread*p.radial*.72+Math.sin(distance/radius*.63+p.seed)*radius*.13*u, distance];
}
export function wakeOpacity(distance, radius) {
    return smooth(0,radius*.35,distance)*(1-smooth(radius*3,radius*13,distance));
}
export function trailOpacity(u) { return Math.pow(Math.max(0,Math.sin(Math.PI*u)),1.4); }
