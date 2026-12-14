/* ==================================================================
   JSBach · comportament de la interfície
   - Menú en mòbil i tema clar/fosc (es recorda al navegador)
   - Confirmació d'accions i estat "executant" als botons
   - Actualització en directe (api/estat.cgi): equip, mòduls, mapa i gràfiques
   ================================================================== */
(function () {
  'use strict';
  var base = document.body.getAttribute('data-url-base') || '/jsbach';

  /* ---------- Menú (mòbil) ---------- */
  var botoMenu = document.querySelector('[data-jsb-menu]');
  if (botoMenu) {
    botoMenu.addEventListener('click', function () {
      var m = document.getElementById(botoMenu.getAttribute('aria-controls'));
      var obert = m.classList.toggle('show');
      botoMenu.setAttribute('aria-expanded', obert ? 'true' : 'false');
    });
  }

  /* ---------- Tema ---------- */
  document.querySelectorAll('[data-jsb-tema]').forEach(function (b) {
    b.addEventListener('click', function () {
      var nou = document.documentElement.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-bs-theme', nou);
      try { localStorage.setItem('jsbach-tema', nou); } catch (e) {}
      document.dispatchEvent(new CustomEvent('jsbach:tema'));
    });
  });

  /* ---------- Formularis: confirmació i botó "executant" ---------- */
  document.querySelectorAll('form').forEach(function (f) {
    f.addEventListener('submit', function (ev) {
      var msg = f.getAttribute('data-confirm');
      if (msg && !window.confirm(msg)) { ev.preventDefault(); return; }
      var b = ev.submitter || f.querySelector('button[type=submit]');
      if (b) {
        b.setAttribute('data-html', b.innerHTML);
        b.classList.add('executant');
        b.textContent = 'Ejecutando';
        setTimeout(function () { b.disabled = true; }, 0);
      }
    });
  });
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('button.executant').forEach(function (b) {
      b.disabled = false; b.classList.remove('executant');
      b.innerHTML = b.getAttribute('data-html');
    });
  });

  /* ---------- Directe ---------- */
  var hiHaDirecte = document.querySelector('[data-viu-modul],[data-equip],[data-grafica],[data-mapa-node]');
  if (!hiHaDirecte) return;

  var INTERVAL = 3000, CADA_MODULS = 5; // mòduls: cada 15 s (és la consulta més lenta)
  var tic = 0, anterior = null, grafiques = {};
  var indicador = document.querySelector('[data-directe]');

  function mida(kb) {
    var u = ['KB', 'MB', 'GB', 'TB'], i = 0;
    while (kb >= 1024 && i < u.length - 1) { kb /= 1024; i++; }
    return (kb >= 10 ? kb.toFixed(0) : kb.toFixed(1)) + ' ' + u[i];
  }
  function velocitat(bps) {
    var u = ['b/s', 'kb/s', 'Mb/s', 'Gb/s'], i = 0;
    while (bps >= 1000 && i < u.length - 1) { bps /= 1000; i++; }
    return (bps >= 10 ? bps.toFixed(0) : bps.toFixed(1)) + ' ' + u[i];
  }
  function temps(s) {
    var d = Math.floor(s / 86400), h = Math.floor(s / 3600) % 24, m = Math.floor(s / 60) % 60;
    return (d ? d + ' d ' : '') + h + ' h ' + m + ' min';
  }
  function posa(sel, text) { document.querySelectorAll(sel).forEach(function (e) { e.textContent = text; }); }
  function barra(sel, pct) {
    document.querySelectorAll(sel).forEach(function (e) {
      e.style.width = Math.max(0, Math.min(100, pct)) + '%';
      e.classList.toggle('alt', pct >= 75 && pct < 90);
      e.classList.toggle('critic', pct >= 90);
    });
  }
  var BADGES = {
    ACTIVAT: '<span class="badge on"><i class="led"></i>Activo</span>',
    DESACTIVAT: '<span class="badge off"><i class="led"></i>Detenido</span>',
    SENSE_SERVEI: '<span class="badge na"><i class="led"></i>Sin servicio</span>'
  };
  function estatClasse(e) { return e === 'ACTIVAT' ? 'on' : (e === 'DESACTIVAT' ? 'off' : 'na'); }
  function onOff(el, c) { el.classList.remove('on', 'off', 'na'); el.classList.add(c); }

  /* Equip */
  function equip(s) {
    if (!document.querySelector('[data-equip]')) return;
    var nul = function (v) { return v === null || v === undefined; };
    posa('[data-equip=cpu]', nul(s.cpu) ? '—' : s.cpu + '%');
    barra('[data-equip-barra=cpu]', nul(s.cpu) ? 0 : s.cpu);
    posa('[data-equip=carrega]', nul(s.carrega[0]) ? 'carga —' :
      'carga ' + s.carrega.join(' · ') + (nul(s.nuclis) ? '' : ' (' + s.nuclis + ' núcleos)'));
    if (nul(s.mem_total) || nul(s.mem_disp)) {
      posa('[data-equip=mem]', '—'); barra('[data-equip-barra=mem]', 0); posa('[data-equip=mem-det]', '—');
    } else {
      var usada = s.mem_total - s.mem_disp, pm = s.mem_total ? Math.round(100 * usada / s.mem_total) : 0;
      posa('[data-equip=mem]', pm + '%');
      barra('[data-equip-barra=mem]', pm);
      posa('[data-equip=mem-det]', mida(usada) + ' de ' + mida(s.mem_total));
    }
    if (nul(s.disc_total) || nul(s.disc_usat)) {
      posa('[data-equip=disc]', '—'); barra('[data-equip-barra=disc]', 0); posa('[data-equip=disc-det]', '—');
    } else {
      var pd = s.disc_total ? Math.round(100 * s.disc_usat / s.disc_total) : 0;
      posa('[data-equip=disc]', pd + '%');
      barra('[data-equip-barra=disc]', pd);
      posa('[data-equip=disc-det]', mida(s.disc_usat) + ' de ' + mida(s.disc_total));
    }
    posa('[data-equip=temp]', nul(s.temp) ? '—' : s.temp + ' °C');
    barra('[data-equip-barra=temp]', nul(s.temp) ? 0 : s.temp);
    posa('[data-equip=uptime]', nul(s.uptime) ? '—' : temps(s.uptime));
  }

  /* Mòduls i mapa */
  function moduls(d) {
    if (d.moduls) {
      Object.keys(d.moduls).forEach(function (m) {
        var e = d.moduls[m];
        document.querySelectorAll('[data-viu-modul="' + m + '"]').forEach(function (el) { el.innerHTML = BADGES[e] || BADGES.SENSE_SERVEI; });
        if (m !== 'lan') {
          document.querySelectorAll('[data-mapa-node="' + m + '"],[data-mapa-cable="' + m + '"]').forEach(function (el) { onOff(el, estatClasse(e)); });
          document.querySelectorAll('[data-mapa-node="' + m + '"] .node-nom .led').forEach(function (el) { onOff(el, estatClasse(e)); });
        }
      });
    }
    // LAN: segons si existeix br0 i quines VLAN estan creades
    var lan = d.br0 ? 'on' : 'off';
    document.querySelectorAll('[data-mapa-node="lan"],[data-mapa-cable="lan"],[data-mapa-node="lan"] .node-nom .led').forEach(function (el) { onOff(el, lan); });
    document.querySelectorAll('[data-mapa=vlan][data-vid]').forEach(function (el) {
      var on = d.br0 && d.vlans.indexOf(parseInt(el.getAttribute('data-vid'), 10)) !== -1;
      el.classList.toggle('on', on); el.classList.toggle('off', !on);
    });
    document.querySelectorAll('[data-port]').forEach(function (el) {
      var i = d.ifaces[el.getAttribute('data-port')];
      if (!i) return;
      el.classList.toggle('up', !!i.up); el.classList.toggle('down', !i.up);
    });
    document.dispatchEvent(new CustomEvent('jsbach:mapa'));
  }

  /* Gràfiques de trànsit (uPlot) */
  var PUNTS = 60;
  // Tabler defineix els colors amb oklch() i light-dark(), que el canvas no entén:
  // els resolem en un element del document i els passem a rgb llegint un píxel.
  var llenç = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  function rgb(variable, perDefecte) {
    var e = document.createElement('span');
    e.style.color = 'var(' + variable + ')';
    e.style.display = 'none';
    document.body.appendChild(e);
    var c = getComputedStyle(e).color;
    e.remove();
    llenç.clearRect(0, 0, 1, 1);
    llenç.fillStyle = perDefecte;
    llenç.fillStyle = c;
    llenç.fillRect(0, 0, 1, 1);
    var p = llenç.getImageData(0, 0, 1, 1).data;
    return [p[0], p[1], p[2]];
  }
  function css(c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (a === undefined ? 1 : a) + ')'; }
  function colors() {
    var baix = rgb('--tblr-primary', '#0f7a84'), puja = rgb('--tblr-orange', '#f76707');
    return {
      baix: css(baix), baixFons: css(baix, .15),
      puja: css(puja), pujaFons: css(puja, .1),
      linia: css(rgb('--tblr-border-color', '#dddddd'), .7),
      text: css(rgb('--tblr-secondary', '#888888'))
    };
  }
  function creaGrafica(el) {
    if (!window.uPlot) return null;
    var c = colors(), dades = el._dades || [[], [], []];
    var opts = {
      width: el.clientWidth, height: 190, padding: [8, 8, 0, 0],
      cursor: { show: true, drag: { x: false, y: false } }, legend: { show: false },
      scales: { x: { time: true }, y: { range: function (u, min, max) { return [0, Math.max(max * 1.15, 1000)]; } } },
      axes: [
        { stroke: c.text, grid: { stroke: c.linia, width: 1 }, ticks: { show: false }, font: '11px system-ui', values: function (u, v) { return v.map(function (t) { var d = new Date(t * 1000); return ('0' + d.getMinutes()).slice(-2) + ':' + ('0' + d.getSeconds()).slice(-2); }); } },
        { stroke: c.text, grid: { stroke: c.linia, width: 1 }, ticks: { show: false }, font: '11px system-ui', size: 64, values: function (u, v) { return v.map(velocitat); } }
      ],
      series: [{},
        { label: 'Bajada', stroke: c.baix, width: 2, fill: c.baixFons, points: { show: false } },
        { label: 'Subida', stroke: c.puja, width: 2, fill: c.pujaFons, points: { show: false } }]
    };
    el.innerHTML = '';
    var g = new uPlot(opts, dades, el);
    g._el = el;
    return g;
  }
  function grafiquesInit() {
    document.querySelectorAll('[data-grafica]').forEach(function (el) {
      var nom = el.getAttribute('data-grafica');
      el._dades = [[], [], []];
      grafiques[nom] = creaGrafica(el);
    });
  }
  function grafiquesRefa() {
    Object.keys(grafiques).forEach(function (n) {
      var g = grafiques[n]; if (!g) return;
      var el = g._el; g.destroy(); grafiques[n] = creaGrafica(el);
    });
  }
  function trafic(d) {
    if (!anterior) return;
    var dt = (d.t - anterior.t) / 1000;
    if (dt <= 0) return;
    Object.keys(grafiques).forEach(function (nom) {
      var g = grafiques[nom], a = anterior.ifaces[nom], b = d.ifaces[nom];
      var el = document.querySelector('[data-grafica="' + nom + '"]');
      var baix = 0, puja = 0;
      if (a && b) {
        baix = Math.max(0, (b.rx - a.rx) * 8 / dt);
        puja = Math.max(0, (b.tx - a.tx) * 8 / dt);
      }
      var dd = el._dades;
      dd[0].push(d.t / 1000); dd[1].push(baix); dd[2].push(puja);
      if (dd[0].length > PUNTS) { dd[0].shift(); dd[1].shift(); dd[2].shift(); }
      if (g) g.setData(dd);
      posa('[data-trafic-baix="' + nom + '"]', velocitat(baix));
      posa('[data-trafic-puja="' + nom + '"]', velocitat(puja));
      posa('[data-trafic-total="' + nom + '"]', b ? mida(b.rx / 1024) + ' ↓ · ' + mida(b.tx / 1024) + ' ↑' : 'la interfaz no existe');
    });
  }

  function consulta() {
    if (document.hidden) return;
    var ambModuls = (tic % CADA_MODULS === 0);
    tic++;
    fetch(base + '/api/estat.cgi' + (ambModuls ? '?moduls=1' : ''), { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        equip(d.sistema);
        moduls(d);
        trafic(d);
        anterior = d;
        if (indicador) { indicador.classList.remove('aturat'); indicador.textContent = 'En directo'; }
      })
      .catch(function () {
        if (indicador) { indicador.classList.add('aturat'); indicador.textContent = 'Sin conexión'; }
      });
  }

  grafiquesInit();
  document.addEventListener('jsbach:tema', grafiquesRefa);
  var amplada = window.innerWidth;
  window.addEventListener('resize', function () {
    if (Math.abs(window.innerWidth - amplada) > 20) { amplada = window.innerWidth; grafiquesRefa(); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) consulta(); });
  consulta();
  setInterval(consulta, INTERVAL);
})();
