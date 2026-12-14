#!/bin/bash
######################################################################
###  Switchs: llista amb l'estat de cada switch i alta de switchs nous
######################################################################

source "$(dirname "$0")/../utils/comu.sh"
source "$(dirname "$0")/switch_comu.sh"

comand="$(param comand)"
RESULTAT=""

######################################################################
###  Accions
######################################################################

# Servidor TFTP (dnsmasq)
if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	tftp_iniciar)
		SORTIDA="$(ordre "tftp iniciar")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Servidor TFTP en marcha" "Los switchs de la VLAN 1 ya pueden descargar configuraciones de JSBach." "No se ha iniciado el servidor TFTP")"
		;;
	tftp_aturar)
		SORTIDA="$(ordre "tftp aturar")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Servidor TFTP detenido" "" "No se ha detenido el servidor TFTP")"
		;;
	esac
fi

if [[ $SRV_OK -eq 1 && "$comand" == "guardar" ]]; then
	llegeix_form_switch 1
	if [[ -n "$ERRORS" ]]; then
		RESULTAT="$(avis error "No se ha añadido el switch" "<ul>$ERRORS</ul>")"
		OBRIR_FORM=1
	else
		SORTIDA="$(ordre "switch configurar guardar $SW_NOM $SW_IP $SW_USUARI $SW_NIVELL $SW_AUTH $SW_AUTH_PASS $SW_PRIV $SW_PRIV_PASS $SW_SSH_USUARI $SW_SSH_PASS")"
		motiu="$(error_script "$SORTIDA")"
		if [[ -n "$motiu" ]]; then
			RESULTAT="$(avis error "No se ha añadido el switch" "$(esc "$motiu")")"
			OBRIR_FORM=1
		else
			avis_xarxa="$(echo "$SORTIDA" | grep -m1 '^Avís:')"
			RESULTAT="$(avis ok "Switch $SW_NOM añadido" "Pulsa su IP para elegir qué VLAN lleva cada puerto y enviarle la configuración.${avis_xarxa:+ <br>Ojo: la IP no pertenece a ninguna VLAN de la LAN, así que el router tendrá que llegar a él por otro camino.}")"
		fi
	fi
fi
# Missatge després d'esborrar un switch (ve redirigit de switch.cgi)
esborrat="$(param esborrat)"
if es_nom "$esborrat" 2>/dev/null; then
	RESULTAT="$(avis ok "Switch $esborrat eliminado" "Sus copias de configuración se conservan en el servidor.")"
fi

######################################################################
###  Dades: llista i estat de cada switch (en paral·lel)
######################################################################

declare -A ESTAT DETALL
if [[ $SRV_OK -eq 1 ]]; then
	LLISTA="$(ordre "switch llistar")"
	E_TFTP="$(ordre "tftp estat")"
	TFTP_ESTAT="$(echo "$E_TFTP" | head -n1 | tr -d '[:space:]')"
	TFTP_DETALL="$(echo "$E_TFTP" | sed -n 2p | sed 's/^Escolta a /Escucha en /; s/, port 69/, puerto 69/; s/^Cal la LAN en marxa (interfície /Necesita la LAN en marcha (interfaz /; s/^Aturat; escoltaria a /Detenido; escucharía en /')"
	tmp="$(mktemp -d)"
	while IFS='|' read -r nom _; do
		es_nom "$nom" || continue
		ordre "switch estat $nom" > "$tmp/$nom" &
	done <<< "$LLISTA"
	wait
	while IFS='|' read -r nom _; do
		es_nom "$nom" || continue
		ESTAT[$nom]="$(head -n1 "$tmp/$nom" | tr -d '[:space:]')"
		DETALL[$nom]="$(sed -n 2p "$tmp/$nom")"
	done <<< "$LLISTA"
	rm -rf "$tmp"
fi

pagina_inici "Switchs" switch

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Switchs</h1>
    <p>Switchs TP-Link (Omada / JetStream) gestionados por SNMPv3. Pulsa la IP de un switch para configurar sus puertos, enviarle las VLAN del router y guardar su configuración.</p>
  </div>
  <div class="accions">
    <a class="btn primari" href="#nou">Añadir switch</a>
  </div>
</header>
$RESULTAT
<section class="bloc">
  <h2>Estado de los switchs</h2>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Nombre</th><th>IP</th><th>Estado</th><th>Detalle</th><th>Puertos gestionados</th></tr></thead>
    <tbody>
EOF
if [[ -z "$LLISTA" ]]; then
	echo "<tr><td colspan=\"5\" class=\"buit\">Todavía no hay switchs. Añade el primero con el formulario de abajo.</td></tr>"
fi
while IFS='|' read -r nom ip usuari nivell nports; do
	es_nom "$nom" || continue
	estat="${ESTAT[$nom]}"
	if [[ "$estat" == "$ACTIVAT" ]]; then
		IFS='|' read -r d_nom d_model d_temps _ d_tipus <<< "${DETALL[$nom]}"
		detall="$(esc "$(model_curt "${d_model:-—}")")<br><span class=\"port-rol\">$(esc "$(nom_tipus "$d_tipus")"), encendido desde hace $(esc "$d_temps")</span>"
	else
		detall="<span class=\"port-rol\">$(esc "$(motiu_switch "$estat" "$ip")")</span>"
	fi
	cat <<EOF
      <tr>
        <td class="nowrap"><a href="$URL_SWITCH?nom=$nom"><strong>$(esc "$nom")</strong></a></td>
        <td class="mono"><a href="$URL_SWITCH?nom=$nom" title="Configurar $(esc "$nom")">$(esc "$ip")</a></td>
        <td>$(badge_switch "$estat")</td>
        <td>$detall</td>
        <td>$(esc "${nports:-0}")</td>
      </tr>
EOF
done <<< "$LLISTA"
cat <<EOF
    </tbody>
  </table>
  </div>
</section>

<section class="bloc" id="tftp">
  <h2><span>$(icona server-2) Servidor TFTP (dnsmasq)</span> $(badge "$TFTP_ESTAT")</h2>
  <p class="ajuda">Sirve las copias de configuración para que un switch (por ejemplo uno nuevo o reseteado) se las descargue con <code>copy tftp startup-config</code>. Solo escucha en la VLAN 1 (Admin) y solo hace de TFTP: sin DNS ni DHCP. Las copias solo están disponibles mientras dura una restauración, y si está parado JSBach lo enciende solo para restaurar.</p>
  <p class="mono port-rol">$(esc "$TFTP_DETALL")</p>
  <div class="accions">
EOF
boto_accio "$URL_SWITCHS#tftp" tftp_iniciar "Iniciar TFTP" iniciar
boto_accio "$URL_SWITCHS#tftp" tftp_aturar "Detener TFTP" aturar
cat <<EOF
  </div>
</section>

<section class="bloc" id="nou">
  <h2>Añadir switch</h2>
  <p class="ajuda">El switch tiene que estar en modo independiente (Standalone, no adoptado por un controlador Omada) y tener un usuario SNMPv3 con permiso de escritura. Para guardar su configuración desde aquí, además, SSH activado. Las contraseñas se guardan en el router en un fichero que solo puede leer root; no se muestran en la web ni aparecen en el registro.</p>
  <form method="post" action="$URL_SWITCHS#nou">
    <input type="hidden" name="comand" value="guardar">
    <div class="camps">
      <div class="camp"><label for="f-nom">Nombre</label><input type="text" id="f-nom" name="nom" value="$( [[ -n "$OBRIR_FORM" ]] && esc "$SW_NOM")" required pattern="^[A-Za-z0-9_\-]{1,32}$" placeholder="sw-aula1"><small>Sin espacios</small></div>
      <div class="camp"><label for="f-ip">IP de gestión</label><input type="text" id="f-ip" name="ip" value="$( [[ -n "$OBRIR_FORM" ]] && esc "$SW_IP")" required pattern="^(\d{1,3}\.){3}\d{1,3}$" placeholder="10.0.1.2" inputmode="decimal"><small>Normalmente en la VLAN 1 (Admin)</small></div>
$(camps_credencials "$( [[ -n "$OBRIR_FORM" ]] && echo "$SW_USUARI")" "${SW_NIVELL:-authPriv}" "${SW_AUTH:-SHA}" "${SW_PRIV:-AES}" 1)
$(camps_ssh "$( [[ -n "$OBRIR_FORM" && "$SW_SSH_USUARI" != "-" ]] && echo "$SW_SSH_USUARI")" 1)
    </div>
    <button type="submit" class="btn primari">Añadir switch</button>
  </form>
</section>
$(script_credencials)
EOF

pagina_fi
