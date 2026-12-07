// Approximate astronomical position from the National Oceanic and Atmospheric Administration equations.
// The input is an absolute instant; daylight saving time only affects the displayed clock.
const radians = Math.PI / 180;
export function solarPosition(date, latitude, longitude, northBearing = 0) {
    const year = date.getUTCFullYear();
    const beginning = Date.UTC(year, 0, 1);
    const days = (Date.UTC(year + 1, 0, 1) - beginning) / 86400000;
    const elapsed = (date.getTime() - beginning) / 86400000;
    const gamma = 2 * Math.PI / days * (elapsed - .5);
    const equation = 229.18 * (.000075 + .001868 * Math.cos(gamma)
        - .032077 * Math.sin(gamma) - .014615 * Math.cos(2 * gamma)
        - .040849 * Math.sin(2 * gamma));
    const declination = .006918 - .399912 * Math.cos(gamma) + .070257 * Math.sin(gamma)
        - .006758 * Math.cos(2 * gamma) + .000907 * Math.sin(2 * gamma)
        - .002697 * Math.cos(3 * gamma) + .00148 * Math.sin(3 * gamma);
    const minutes = elapsed % 1 * 1440;
    const hour = ((minutes + equation + 4 * longitude) / 4 - 180) * radians;
    const lat = latitude * radians;
    const east = -Math.cos(declination) * Math.sin(hour);
    const north = Math.cos(lat) * Math.sin(declination)
        - Math.sin(lat) * Math.cos(declination) * Math.cos(hour);
    const up = Math.sin(lat) * Math.sin(declination)
        + Math.cos(lat) * Math.cos(declination) * Math.cos(hour);
    const altitude = Math.asin(Math.max(-1, Math.min(1, up))) / radians;
    const azimuth = (Math.atan2(east, north) / radians + 360) % 360;
    const gridAngle = (azimuth + northBearing) * radians;
    const horizontal = Math.cos(altitude * radians);
    return { altitude, azimuth, direction: [horizontal * Math.sin(gridAngle), up,
        -horizontal * Math.cos(gridAngle)], phase: altitude >= 0 ? 'Daylight'
        : altitude >= -6 ? 'Civil twilight' : altitude >= -12 ? 'Nautical twilight'
        : altitude >= -18 ? 'Astronomical twilight' : 'Night' };
}
