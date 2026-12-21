/* Google Maps finto per i test di Dove siamo? (Street View): trova sempre un panorama vicino al punto
   e disegna un riquadro al posto della foto. window.__gmCalls conta le richieste. */
(function () {
  window.__gmCalls = { find: 0, panos: 0 };
  const LatLng = function (a, b) { this.lat = () => a; this.lng = () => b; };
  function Panorama(el, opts) {
    window.__gmCalls.panos++;
    this.el = el; this.opts = Object.assign({}, opts); this.pano = null; this.pov = { heading: 0, pitch: 0 }; this.ls = {};
    el.innerHTML = '<div class="fakesv" style="position:absolute;inset:0;display:grid;place-items:center;background:linear-gradient(#8ec5ff,#c9e7a8);font:700 14px sans-serif;color:#234">Street View finto</div>';
  }
  Panorama.prototype.setPano = function (id) { const ch = id !== this.pano; this.pano = id; const t = this.el.querySelector('.fakesv'); if (t) t.textContent = 'Panorama ' + id; if (ch) (this.ls.pano_changed || []).forEach(f => f()); };
  Panorama.prototype.getPano = function () { return this.pano; };
  Panorama.prototype.setPov = function (p) { this.pov = p; (this.ls.pov_changed || []).forEach(f => f()); };
  Panorama.prototype.getPov = function () { return this.pov; };
  Panorama.prototype.setZoom = function (z) { this.zoom = z; };
  Panorama.prototype.getZoom = function () { return this.zoom || 0; };
  /* posizione: dal nome del panorama finto (P45.1234_9.1234), altrimenti nessuna */
  Panorama.prototype.getPosition = function () { const m = /^P(-?[\d.]+)_(-?[\d.]+)$/.exec(this.pano || ''); return m ? new LatLng(+m[1], +m[2]) : null; };
  Panorama.prototype.setVisible = function () {};
  Panorama.prototype.setOptions = function (o) { Object.assign(this.opts, o); };
  Panorama.prototype.addListener = function (n, f) { (this.ls[n] = this.ls[n] || []).push(f); return { remove() {} }; };
  function Service() {}
  Service.prototype.getPanorama = function (req, cb) {
    window.__gmCalls.find++;
    const lat = req.location.lat + 0.001, lng = req.location.lng + 0.001;
    const data = { location: { pano: 'P' + lat.toFixed(4) + '_' + lng.toFixed(4), latLng: new LatLng(lat, lng) }, links: [{ pano: 'X' }] };
    setTimeout(() => cb(data, 'OK'), 5);
    return Promise.resolve({ data });
  };
  window.google = { maps: { StreetViewPanorama: Panorama, StreetViewService: Service, StreetViewPreference: { NEAREST: 'nearest' }, StreetViewSource: { GOOGLE: 'google', DEFAULT: 'default' }, event: { trigger() {} } } };
  const m = /callback=([\w$]+)/.exec(document.currentScript ? document.currentScript.src : '');
  setTimeout(() => window[m ? m[1] : '__gmok'] && window[m ? m[1] : '__gmok'](), 10);
})();
