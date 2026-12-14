#!/bin/bash
######################################################################
###  Enrutar: estat, iniciar / aturar (ip_forward + NAT)
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/enrutar/enrutar.cgi"
comand="$(param comand)"
RESULTAT=""

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	iniciar | aturar)
		ABANS="$(estat_de enrutar)"
		SORTIDA="$(ordre "enrutar $comand")"
		DESPRES="$(estat_de enrutar)"
		if [[ "$comand" == "iniciar" ]]; then
			if [[ "$ABANS" == "$ACTIVAT" ]]; then
				RESULTAT="$(avis info "El enrutamiento ya estaba activo")"
			elif [[ "$DESPRES" == "$ACTIVAT" ]]; then
				RESULTAT="$(avis ok "Enrutamiento iniciado" "La LAN ya puede salir a Internet a través de la WAN.")"
			else
				motiu="$(error_script "$SORTIDA")"; RESULTAT="$(avis error "El enrutamiento no se ha activado" "${motiu:+$(esc "$motiu")}")"
			fi
		else
			if [[ "$ABANS" == "$DESACTIVAT" ]]; then
				RESULTAT="$(avis info "El enrutamiento ya estaba detenido")"
			elif [[ "$DESPRES" == "$DESACTIVAT" ]]; then
				RESULTAT="$(avis ok "Enrutamiento detenido" "Los equipos de la LAN ya no salen a Internet.")"
			else
				RESULTAT="$(avis error "El enrutamiento sigue activo" "Revisa la salida del script.")"
			fi
		fi
		RESULTAT+="$(sortida_script "$SORTIDA")"
		;;
	esac
	ESTAT="$(estat_de enrutar)"
	WAN_ESTAT="$(estat_de wan)"
	read -r WAN_MODE WAN_INT _ <<< "$(ordre "wan configurar mostrar parametres")"
else
	ESTAT="SENSE_SERVEI"; WAN_ESTAT="SENSE_SERVEI"
fi

# Apache no veu /proc a Ubuntu 26.04: ho diu el servei
FORWARD=""
[[ $SRV_OK -eq 1 ]] && FORWARD="$(ordre "sistema estat" | sed -n 's/^ip_forward=//p')"

pagina_inici "Enrutar" enrutar

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Enrutar</h1>
    <p>Activa el reenvío de paquetes IPv4 y el NAT (MASQUERADE) sobre la interfaz WAN para que los equipos de la LAN salgan a Internet con la IP del router.</p>
  </div>
  <div class="accions">
EOF
boto_accio "$URL" iniciar "Iniciar enrutamiento" iniciar
boto_accio "$URL" aturar "Detener enrutamiento" aturar "Los equipos de la LAN perderán la salida a Internet. ¿Continuar?"
cat <<EOF
  </div>
</header>
$RESULTAT
<div class="graella">
  <section class="bloc">
    <h2>Estado $(badge_viu enrutar "$ESTAT")</h2>
    <dl class="dades">
      <dt>Reenvío IPv4</dt><dd>$([[ "$FORWARD" == "1" ]] && echo "activado (ip_forward = 1)" || echo "desactivado (ip_forward = ${FORWARD:-?})")</dd>
      <dt>NAT de salida</dt><dd>MASQUERADE por $(esc "${WAN_INT:-—}")</dd>
    </dl>
  </section>
  <section class="bloc">
    <h2>Depende de la WAN $(badge_viu wan "$WAN_ESTAT")</h2>
    <p class="ajuda">El NAT se aplica sobre la interfaz configurada en la WAN. Si cambias la interfaz WAN con el enrutamiento activo, detenlo antes para que se elimine la regla correcta.</p>
    <a class="btn" href="$URL_BASE/wan/wan.cgi">Ir a WAN</a>
  </section>
</div>
EOF

pagina_fi
