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

pagina_inici "Panel" panel

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Panel del router</h1>
    <p>Estado de la salida a Internet, del enrutamiento y de la red interna. Pulsa cualquier tramo para gestionarlo.</p>
  </div>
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

cat <<EOF

<section class="topologia" aria-label="Topología">
  <div class="node nuvol">
    <span class="node-nom">Internet</span>
    <span class="node-det">${P_PE:+puerta $(esc "$P_PE")}</span>
  </div>
  <div class="cable $(led_class "$WAN_ESTAT")" aria-hidden="true"></div>
  <a class="node $(led_class "$WAN_ESTAT")" href="$URL_BASE/wan/wan.cgi">
    <span class="node-nom"><span class="led $(led_class "$WAN_ESTAT")"></span>WAN</span>
    <span class="node-det">$(esc "${P_INT:-sin interfaz}") ($(esc "${P_MODE:-—}"))</span>
    <span class="node-det">$(esc "${WAN_IP_ACTUAL:-sin dirección}")</span>
  </a>
  <div class="cable $(led_class "$ENR_ESTAT")" aria-hidden="true"></div>
  <a class="node $(led_class "$ENR_ESTAT")" href="$URL_BASE/enrutar/enrutar.cgi">
    <span class="node-nom"><span class="led $(led_class "$ENR_ESTAT")"></span>$(esc "$HOSTNAME")</span>
    <span class="node-det">reenvío IPv4 + NAT</span>
    <span class="node-det">$([[ "$ENR_ESTAT" == "$ACTIVAT" ]] && echo "enrutando" || echo "sin enrutar")</span>
  </a>
  <div class="cable $LAN_LED" aria-hidden="true"></div>
  <a class="node $LAN_LED" href="$URL_BASE/lan/lan.cgi">
    <span class="node-nom"><span class="led $LAN_LED"></span>LAN</span>
    <span class="node-det">br0 $([[ -n "$BR0" ]] && esc "$BR0" || echo "no creado")</span>
    <span class="node-det">${N_VLAN:-0} VLAN, ${N_PORTS:-0} puertos</span>
  </a>
</section>
<p class="ajuda arrencada">$(
	noms=""
	for m in wan lan enrutar; do
		[[ " $ARRENCADA " == *" $m "* ]] && noms+="${noms:+, }$(case $m in wan) echo WAN;; lan) echo LAN;; enrutar) echo Enrutar;; esac)"
	done
	if [[ -n "$noms" ]]; then echo "Al encender el equipo se iniciarán automáticamente: <strong>$noms</strong>."
	else echo "Al encender el equipo no se iniciará ningún módulo: se inician automáticamente los que estén en marcha."; fi
)</p>

<div class="graella">
  <section class="bloc modul">
    <h2>WAN $(badge "$WAN_ESTAT")</h2>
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
    <h2>Enrutar $(badge "$ENR_ESTAT")</h2>
    <p class="motiu">Reenvía el tráfico de la LAN hacia Internet con NAT sobre $(esc "${P_INT:-la interfaz WAN}").</p>
    <div class="peu">
EOF
boto_accio "$URL_BASE/enrutar/enrutar.cgi" iniciar "Iniciar" iniciar
boto_accio "$URL_BASE/enrutar/enrutar.cgi" aturar "Detener" aturar "Los equipos de la LAN perderán la salida a Internet. ¿Continuar?"
cat <<EOF
    </div>
  </section>

  <section class="bloc modul">
    <h2>LAN <span class="badge $LAN_LED"><i class="led"></i>$([[ -n "$BR0" ]] && echo "br0 creado" || echo "br0 no creado")</span></h2>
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

pagina_fi
