// Independent sanity checks for the solar calculation, not a precision ephemeris validation.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const source = await readFile(new URL('../digital_twin/solar.js', import.meta.url), 'utf8');
const { solarPosition } = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
const at = time => solarPosition(new Date(time), 52.4015, -.9431, -.835);
const summerNoon = at('2024-06-21T12:00:00Z');
const winterNoon = at('2024-12-21T12:00:00Z');
const winterNight = at('2024-12-21T00:00:00Z');
assert.ok(summerNoon.altitude > 59 && summerNoon.altitude < 63);
assert.ok(winterNoon.altitude > 13 && winterNoon.altitude < 16);
assert.ok(winterNight.altitude < -50 && winterNight.phase === 'Night');
assert.ok(summerNoon.phase === 'Daylight' && winterNoon.phase === 'Daylight');
assert.ok(at('2024-03-20T08:00:00Z').azimuth < 180);
assert.ok(at('2024-03-20T16:00:00Z').azimuth > 180);
assert.ok(Math.abs(Math.hypot(...summerNoon.direction)-1)<1e-10);
assert.ok(summerNoon.direction[2]>0);
const instant = at('2024-06-21T13:00:00+01:00');
assert.deepEqual(instant,summerNoon);
console.log('Nine solar assertions passed (season, day/night, bearing, unit vector and absolute time).');
for (const [name,value] of [['Summer noon',summerNoon],['Winter noon',winterNoon],['Winter midnight',winterNight]]) {
    console.log(name, value.altitude.toFixed(2), value.azimuth.toFixed(2), value.phase);
}
