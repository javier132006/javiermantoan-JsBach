#!/bin/bash
######################################################################
###  Panel principal: topologia i estat de WAN, Enrutar i LAN
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

# --- Recollim dades ---
if [[ $SRV_OK -eq 1 ]]; then
	WAN_SORTIDA="$(ordre "wan estat")"
	WAN_ESTAT="$(echo "$WAN_SORTIDA" | head -n1 | tr -d '[:space:]')"
	[[ "$WAN_ESTAT" == "$ACTIVAT" || "$WAN_ESTAT" == "$DESACTIVAT" ]] || WAN_ESTAT="DESCONEGUT"
	read -r P_MODE P_INT P_IP P_PE P_DNS <<< "$(ordre "wan configurar mostrar parametres")"
	ENR_ESTAT="$(estat_de enrutar)"
	LAN_SORTIDA="$(ordre "lan estat")"
	ARRENCADA="$(ordre "arrencada" | tr '\n' ' ')"
else
	WAN_ESTAT="SENSE_SERVEI"; ENR_ESTAT="SENSE_SERVEI"
fi
WAN_MOTIU="$(motiu_de "$WAN_SORTIDA")"

# LAN: el script d'estat encara no informa; mirem si existeix br0 (només lectura)
BR0="$(ip -br link show br0 2>/dev/null | awk '{print $2}')"
if [[ -n "$BR0" ]]; then LAN_LED=on; else LAN_LED=off; fi
N_VLAN="$(bd "SELECT count(*) FROM vlan;")"
N_PORTS="$(bd "SELECT count(*) FROM bridge_ports;")"

WAN_IP_ACTUAL="$(info_iface "$P_INT" | awk '{ $1=""; sub(/^ /,""); print }')"

FALTEN="$(ports_inexistents)"

# --- Xarxa interna per al mapa: VLANs i els ports que hi pengen ---
VLANS_MAPA="$(bd "SELECT vlan.vid, vlan.nom, lan.ip_xarxa, lan.ip_gateway FROM vlan JOIN lan ON vlan.lan_id = lan.id ORDER BY vlan.vid;")"
PORTS_MAPA="$(bd "SELECT interface, vlan_untag, vlans_tag FROM bridge_ports ORDER BY interface;")"

# presa_mapa <interfície> <untag|tag> -> presa de xarxa amb el seu LED d'enllaç
presa_mapa() {
	local iface="$1" rol="$2" enllac estat titol
	if ! existeix_iface "$iface"; then
		estat="falta"; titol="no existe en este equipo"
	else
		enllac="$(info_iface "$iface" | awk '{print $1}')"
		if [[ "$enllac" == "UP" ]]; then estat="up"; titol="enlace activo"; else estat="down"; titol="sin enlace"; fi
	fi
	local text_rol="sin etiqueta"
	[[ "$rol" == "tag" ]] && text_rol="etiquetada"
	cat <<EOF
        <a class="port-mapa $rol $estat" data-port="$(esc "$iface")" href="$URL_BASE/lan/lan.cgi#ports" title="$(esc "$iface"): $titol, VLAN $text_rol">
          <span class="presa" aria-hidden="true"><i></i><i></i></span>
          <span class="port-nom">$(esc "$iface")</span>
          <span class="port-rol">$text_rol</span>
        </a>
EOF
}

# xarxa_interna -> columnes de VLAN amb els seus ports
xarxa_interna() {
	local vid nom xarxa gw iface untag tags fills estat orfes=""
	while IFS='|' read -r vid nom xarxa gw; do
		[[ -z "$vid" ]] && continue
		estat="off"; [[ -e "/sys/class/net/br0.$vid" ]] && estat="on"
		fills=""
		while IFS='|' read -r iface untag tags; do
			[[ -z "$iface" ]] && continue
			[[ "$untag" == "$vid" ]] && fills+="$(presa_mapa "$iface" untag)"
			[[ " $(expandeix_tags "$tags") " == *" $vid "* ]] && fills+="$(presa_mapa "$iface" tag)"
		done <<< "$PORTS_MAPA"
		cat <<EOF
    <div class="vlan-branca">
      <a class="vlan-node $estat" data-mapa="vlan" data-vid="$(esc "$vid")" href="$URL_BASE/lan/lan.cgi#vlans">
        <span class="node-nom"><span class="vid">$(esc "$vid")</span>$(esc "$nom")</span>
        <span class="node-det">$(esc "$xarxa")</span>
        <span class="node-det">puerta ${gw%/*}</span>
      </a>
      <div class="vlan-ports">
${fills:-        <span class="sense-ports">Ningún puerto</span>}
      </div>
    </div>
EOF
	done <<< "$VLANS_MAPA"

	# Ports del bridge que no porten cap VLAN
	while IFS='|' read -r iface untag tags; do
		[[ -z "$iface" ]] && continue
		[[ "$untag" == "0" && "$tags" == "0" ]] && orfes+="$(presa_mapa "$iface" untag)"
	done <<< "$PORTS_MAPA"
	if [[ -n "$orfes" ]]; then
		cat <<EOF
    <div class="vlan-branca">
      <a class="vlan-node buit" data-mapa="vlan" href="$URL_BASE/lan/lan.cgi#ports">
        <span class="node-nom">Sin VLAN</span>
        <span class="node-det">en el bridge pero sin red asignada</span>
      </a>
      <div class="vlan-ports">
$orfes
      </div>
    </div>
EOF
	fi
}

pagina_inici "Panel" panel

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Panel del router</h1>
    <p>Estado de la salida a Internet, del enrutamiento y de la red interna. Pulsa cualquier tramo para gestionarlo.</p>
  </div>
  <div class="accions"><span class="directe aturat" data-directe>Conectando</span></div>
</header>
EOF
PROBLEMES=""
if [[ -n "$P_INT" ]] && ! existeix_iface "$P_INT"; then
	PROBLEMES+="<li>La interfaz WAN guardada <code>$(esc "$P_INT")</code> no existe. <a href=\"$URL_BASE/wan/wan.cgi#configuracio\">Elegir otra</a></li>"
fi
if [[ -n "$FALTEN" ]]; then
	PROBLEMES+="<li>Puertos del bridge que no existen: <code>$(esc "$FALTEN")</code>. <a href=\"$URL_BASE/lan/lan.cgi#ports\">Revisar puertos</a></li>"
fi
[[ -n "$PROBLEMES" ]] && avis error "La configuración guardada no coincide con este equipo" "<ul>$PROBLEMES</ul>"

targeta_equip() { # <clau> <icona> <titol> [sense barra]
	cat <<EOT
  <div class="bloc">
    <div class="equip-cap">$(icona "$2")$3</div>
    <div class="equip-valor" data-equip="$1">—</div>
    $([[ -z "$4" ]] && echo "<div class=\"progress\"><div class=\"progress-bar\" data-equip-barra=\"$1\" style=\"width:0\"></div></div>")
    <div class="equip-det" data-equip="$5">&nbsp;</div>
  </div>
EOT
}

cat <<EOF
<section class="equip" aria-label="Estado del equipo">
$(targeta_equip cpu cpu "Procesador" "" carrega)
$(targeta_equip mem device-sd-card "Memoria" "" mem-det)
$(targeta_equip disc database "Disco" "" disc-det)
$(targeta_equip temp temperature "Temperatura" "" temp-det)
$(targeta_equip uptime clock "Encendido desde hace" no uptime-det)
</section>

<section class="mapa" id="mapa" aria-label="Mapa de la red">
<div class="mapa-cap"><h2>Mapa de la red</h2></div>
<div class="topologia">
  <div class="node nuvol">
    <span class="node-nom">$(icona cloud)Internet</span>
    <span class="node-det">${P_PE:+puerta $(esc "$P_PE")}</span>
  </div>
  <div class="cable $(led_class "$WAN_ESTAT")" data-mapa-cable="wan" aria-hidden="true"></div>
  <a class="node $(led_class "$WAN_ESTAT")" data-mapa-node="wan" href="$URL_BASE/wan/wan.cgi">
    <span class="node-nom"><span class="led $(led_class "$WAN_ESTAT")"></span>WAN</span>
    <span class="node-det">$(esc "${P_INT:-sin interfaz}") ($(esc "${P_MODE:-—}"))</span>
    <span class="node-det">$(esc "${WAN_IP_ACTUAL:-sin dirección}")</span>
  </a>
  <div class="cable $(led_class "$ENR_ESTAT")" data-mapa-cable="enrutar" aria-hidden="true"></div>
  <a class="node $(led_class "$ENR_ESTAT")" data-mapa-node="enrutar" href="$URL_BASE/enrutar/enrutar.cgi">
    <span class="node-nom"><span class="led $(led_class "$ENR_ESTAT")"></span>$(esc "$HOSTNAME")</span>
    <span class="node-det">reenvío IPv4 + NAT</span>
    <span class="node-det">$([[ "$ENR_ESTAT" == "$ACTIVAT" ]] && echo "enrutando" || echo "sin enrutar")</span>
  </a>
  <div class="cable $LAN_LED" data-mapa-cable="lan" aria-hidden="true"></div>
  <a class="node $LAN_LED" data-mapa="lan" data-mapa-node="lan" href="$URL_BASE/lan/lan.cgi">
    <span class="node-nom"><span class="led $LAN_LED"></span>LAN</span>
    <span class="node-det">br0 $([[ -n "$BR0" ]] && esc "$BR0" || echo "no creado")</span>
    <span class="node-det">${N_VLAN:-0} VLAN, ${N_PORTS:-0} puertos</span>
  </a>
</div>
<div class="xarxa-interna" aria-label="VLAN y puertos del bridge">
$(xarxa_interna)
</div>
<p class="llegenda">
  <span><span class="mostra untag"></span>Puerto sin etiqueta</span>
  <span><span class="mostra tag"></span>Puerto con la VLAN etiquetada</span>
  <span><span class="led on"></span>Con enlace</span>
  <span><span class="led off"></span>Sin enlace</span>
</p>
<svg class="cables-mapa" aria-hidden="true"></svg>
</section>
<script>
// Cables del node LAN a cada VLAN: es dibuixen sobre el mapa i es recalculen en canviar de mida
(function () {
  var mapa = document.getElementById('mapa');
  var svg = mapa.querySelector('.cables-mapa');
  var lan = mapa.querySelector('[data-mapa=lan]');
  var vlans = mapa.querySelectorAll('[data-mapa=vlan]');
  function dibuixa() {
    var lanOn = lan.classList.contains('on');
    var m = mapa.getBoundingClientRect();
    svg.setAttribute('viewBox', '0 0 ' + m.width + ' ' + m.height);
    var l = lan.getBoundingClientRect();
    var x1 = l.left + l.width / 2 - m.left, y1 = l.bottom - m.top;
    // Com un esquema de xarxa: baixa del LAN a una línia comuna i d'allà a cada VLAN
    var apagats = '', encesos = '';
    vlans.forEach(function (v) {
      var r = v.getBoundingClientRect();
      var x2 = r.left + r.width / 2 - m.left, y2 = r.top - m.top;
      var ym = y1 + (y2 - y1) / 2, dx = x2 - x1, s = dx < 0 ? -1 : 1;
      var rad = Math.min(10, Math.abs(dx) / 2, (y2 - y1) / 4);
      var d = Math.abs(dx) < 1
        ? 'M' + x1 + ' ' + y1 + ' V' + y2
        : 'M' + x1 + ' ' + y1 + ' V' + (ym - rad) + ' Q' + x1 + ' ' + ym + ' ' + (x1 + s * rad) + ' ' + ym +
          ' H' + (x2 - s * rad) + ' Q' + x2 + ' ' + ym + ' ' + x2 + ' ' + (ym + rad) + ' V' + y2;
      var on = lanOn && v.classList.contains('on');
      // Els encesos es dibuixen després perquè no queden tapats pels apagats
      if (on) encesos += '<path class="on" d="' + d + '"/>';
      else apagats += '<path class="off" d="' + d + '"/>';
    });
    svg.innerHTML = apagats + encesos;
  }
  dibuixa();
  if (window.ResizeObserver) new ResizeObserver(dibuixa).observe(mapa);
  else window.addEventListener('resize', dibuixa);
  document.addEventListener('jsbach:mapa', dibuixa);
})();
</script>
<p class="ajuda arrencada">$(icona clock)$(
	noms=""
	for m in wan lan enrutar; do
		[[ " $ARRENCADA " == *" $m "* ]] && noms+="${noms:+, }$(case $m in wan) echo WAN;; lan) echo LAN;; enrutar) echo Enrutar;; esac)"
	done
	if [[ -n "$noms" ]]; then echo "Al encender el equipo se iniciarán automáticamente: <strong>$noms</strong>."
	else echo "Al encender el equipo no se iniciará ningún módulo: se inician automáticamente los que estén en marcha."; fi
)</p>

<section class="trafic" aria-label="Tráfico de red">
$(grafica_trafic "$P_INT" world "Tráfico WAN")
$(grafica_trafic br0 network "Tráfico LAN")
</section>

<div class="graella">
  <section class="bloc modul">
    <h2><span>$(icona world) WAN</span> $(badge_viu wan "$WAN_ESTAT")</h2>
    <p class="motiu">$(if [[ -n "$WAN_MOTIU" ]]; then esc "$WAN_MOTIU"; else echo "Salida a Internet por $(esc "${P_INT:-—}") en modo $(esc "${P_MODE:-—}")."; fi)</p>
    <div class="peu">
EOF
boto_accio "$URL_BASE/wan/wan.cgi" iniciar "Iniciar" iniciar
boto_accio "$URL_BASE/wan/wan.cgi" aturar "Detener" aturar "Detener la WAN corta la salida a Internet. ¿Continuar?"
cat <<EOF
      <a class="btn" href="$URL_BASE/wan/wan.cgi#configuracio">Configurar</a>
    </div>
  </section>

  <section class="bloc modul">
    <h2><span>$(icona route) Enrutar</span> $(badge_viu enrutar "$ENR_ESTAT")</h2>
    <p class="motiu">Reenvía el tráfico de la LAN hacia Internet con NAT sobre $(esc "${P_INT:-la interfaz WAN}").</p>
    <div class="peu">
EOF
boto_accio "$URL_BASE/enrutar/enrutar.cgi" iniciar "Iniciar" iniciar
boto_accio "$URL_BASE/enrutar/enrutar.cgi" aturar "Detener" aturar "Los equipos de la LAN perderán la salida a Internet. ¿Continuar?"
cat <<EOF
    </div>
  </section>

  <section class="bloc modul">
    <h2><span>$(icona network) LAN</span> $(badge_viu lan "$([[ -n "$BR0" ]] && echo "$ACTIVAT" || echo "$DESACTIVAT")")</h2>
    <p class="motiu">${N_VLAN:-0} VLAN definidas y ${N_PORTS:-0} puertos asignados al bridge.</p>
    <div class="peu">
EOF
boto_accio "$URL_BASE/lan/lan.cgi" iniciar "Iniciar" iniciar
boto_accio "$URL_BASE/lan/lan.cgi" aturar "Detener" aturar "Se eliminará el bridge br0 y la red interna quedará sin servicio. ¿Continuar?"
cat <<EOF
      <a class="btn" href="$URL_BASE/lan/lan.cgi">Gestionar VLAN</a>
    </div>
  </section>
</div>
EOF

pagina_fi grafiques
