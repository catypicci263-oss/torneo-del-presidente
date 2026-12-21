// Genera i dati della mappa (blocco id="worldmap" in index.html). Uso: npm i world-atlas@2 topojson-client topojson-simplify d3-geo i18n-iso-countries polylabel@1;
// scaricare ne_50m_lakes.geojson e ne_110m_populated_places.geojson (rinominato pp.json) da github.com/nvkelso/natural-earth-vector; poi: node worldmap-build.mjs 20 0.5 1
import fs from 'fs';
import * as topo from 'topojson-client';
import * as simp from 'topojson-simplify';
import { geoEquirectangular, geoPath } from 'd3-geo';
import countries from 'i18n-iso-countries';
import polylabel from 'polylabel';
const it = JSON.parse(fs.readFileSync('node_modules/i18n-iso-countries/langs/it.json'));
countries.registerLocale(it);
const S = +process.argv[2] || 10, W = +process.argv[3] || 0.02;   // unità per grado, soglia semplificazione (steradianti)
let t = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-50m.json'));
t = simp.presimplify(t);
const minW = simp.quantile(t, W);
t = simp.simplify(t, minW);
const fc = topo.feature(t, t.objects.countries);
const proj = geoEquirectangular().scale(S * 180 / Math.PI).translate([180 * S, 90 * S]).precision(0.1);
const FIX = { 'Kosovo': 'Kosovo', 'N. Cyprus': 'Cipro del Nord', 'Somaliland': 'Somaliland', 'Indian Ocean Ter.': '', 'Ashmore and Cartier Is.': '', 'Siachen Glacier': '', 'Baikonur': '' };
const out = [];
let pts = 0;
for (const f of fc.features) {
  if (f.id === '010') continue; // Antartide
  const rings = []; let cur = null;
  const ctx = { moveTo(x, y) { cur = [[Math.round(x), Math.round(y)]]; rings.push(cur); }, lineTo(x, y) { const p = [Math.round(x), Math.round(y)], l = cur[cur.length - 1]; if (p[0] !== l[0] || p[1] !== l[1]) cur.push(p); }, closePath() {}, arc() {}, rect() {} };
  geoPath(proj, ctx)(f);
  const rs = rings.filter(r => r.length >= 3);
  if (!rs.length) continue;
  let d = '';
  const num = n => (n < 0 ? '' + n : ' ' + n);
  for (const r of rs) { d += 'M' + r[0][0] + ' ' + r[0][1] + 'l'; let s = ''; for (let i = 1; i < r.length; i++) s += num(r[i][0] - r[i - 1][0]) + num(r[i][1] - r[i - 1][1]); d += s.replace(/^ /, '') + 'z'; pts += r.length; }
  // etichetta sul poligono più grande
  const area = r => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += (r[j][0] + r[i][0]) * (r[j][1] - r[i][1]); return Math.abs(a / 2); };
  const big = rs.reduce((a, b) => area(b) > area(a) ? b : a);
  const lp = polylabel([big], 0.5);
  const xs = big.map(p => p[0]), ys = big.map(p => p[1]);
  let name = f.id && countries.getName(countries.numericToAlpha2(f.id) || '', 'it', { select: 'alias' });
  if (!name) name = FIX[f.properties.name] ?? f.properties.name;
  const SHORT = { "Stati Uniti d'America": 'Stati Uniti', 'Georgia del Sud e isole Sandwich meridionali': 'Georgia del Sud', 'Repubblica Democratica del Congo': 'RD del Congo', 'Repubblica del Congo': 'Congo', 'Repubblica Centrafricana': 'Rep. Centrafricana', 'Repubblica Dominicana': 'Rep. Dominicana', 'Territori Francesi del Sud': 'Terre australi francesi', 'Isole Heard e McDonald': '', 'Stato di Palestina': 'Palestina', 'Stati Federati di Micronesia': 'Micronesia', 'Regno Unito di Gran Bretagna e Irlanda del Nord': 'Regno Unito' };
  if (name && /Myanmar/.test(name)) name = 'Myanmar';
  if (name && /^Sant'Elena/.test(name)) name = "Sant'Elena";
  if (name in SHORT) name = SHORT[name];
  out.push([d, name || '', Math.round(lp[0]), Math.round(lp[1]), Math.round(Math.max(...xs) - Math.min(...xs)), Math.round(Math.max(...ys) - Math.min(...ys))]);
}
// laghi principali (Natural Earth 50m), nello stesso sistema di coordinate
const enc = feat => { const rings = []; let cur = null;
  const ctx = { moveTo(x, y) { cur = [[Math.round(x), Math.round(y)]]; rings.push(cur); }, lineTo(x, y) { const p = [Math.round(x), Math.round(y)], l = cur[cur.length - 1]; if (p[0] !== l[0] || p[1] !== l[1]) cur.push(p); }, closePath() {}, arc() {}, rect() {} };
  geoPath(proj, ctx)(feat); let d = ''; const num = n => (n < 0 ? '' + n : ' ' + n);
  for (const r of rings.filter(r => r.length >= 4)) { d += 'M' + r[0][0] + ' ' + r[0][1] + 'l'; let s = ''; for (let i = 1; i < r.length; i++) s += num(r[i][0] - r[i - 1][0]) + num(r[i][1] - r[i - 1][1]); d += s.replace(/^ /, '') + 'z'; }
  return d; };
const LR = +process.argv[4] || 3;
const lakes = JSON.parse(fs.readFileSync('ne_50m_lakes.json')).features.filter(f => f.properties.scalerank <= LR).map(enc).join('');
// città (Natural Earth 110m, nomi italiani): [nome, x, y, importanza]
const P = JSON.parse(fs.readFileSync('pp.json')).features.map(f => { const p = f.properties, xy = proj([p.LONGITUDE, p.LATITUDE]);
  return [p.NAME_IT || p.NAME, Math.round(xy[0]), Math.round(xy[1]), Math.round(Math.log10(Math.max(1, p.POP_MAX)) * 10) + (/capital/.test(p.FEATURECLA) ? 8 : 0)]; })
  .sort((a, b) => b[3] - a[3]);
const json = JSON.stringify({ s: S, c: out, l: lakes, p: P });
console.log('laghi KB', (lakes.length / 1024) | 0, 'città', P.length);
fs.writeFileSync(`world_${S}_${W}.json`, json);
console.log('S', S, 'W', W, 'paesi', out.length, 'punti', pts, 'KB', (json.length / 1024) | 0);
