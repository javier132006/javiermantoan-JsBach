#!/bin/bash
######################################################################
###  Configuració d'un switch: estat, VLANs, ports, còpies i credencials
######################################################################

source "$(dirname "$0")/../utils/comu.sh"
source "$(dirname "$0")/switch_comu.sh"

NOM="$(param nom)"
comand="$(param comand)"
RESULTAT=""

# El switch ha d'existir
if ! es_nom "$NOM" || [[ -z "$(bd "SELECT 1 FROM switchs WHERE nom='$NOM';")" ]]; then
	echo "Status: 303 See Other"
	echo "Location: $URL_SWITCHS"
	echo ""
	exit 0
fi
URL="$URL_SWITCH?nom=$NOM"

######################################################################
###  Accions
######################################################################

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	enviar)
		SORTIDA="$(ordre "switch enviar $NOM")"
		if [[ -n "$(bd "SELECT ssh_usuari FROM switchs WHERE nom='$NOM';")" ]]; then
			desa="pulsa «Guardar en el switch» para que no se pierdan si se reinicia."
		else
			desa="pulsa «Save Config» en la web del switch, o añade su usuario SSH en «Datos de acceso» para poder guardar desde aquí."
		fi
		RESULTAT="$(avis_ordre "$SORTIDA" "Configuración enviada a $NOM" "Las VLAN y los puertos ya están aplicados en el switch, pero todavía no se han guardado en su memoria: $desa" "No se ha podido enviar toda la configuración")"
		;;
	salvar)
		SORTIDA="$(ordre "switch salvar $NOM")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Configuración guardada en el switch" "El switch conservará la configuración actual aunque se reinicie (startup-config)." "No se ha guardado la configuración en el switch")"
		;;
	copia)
		SORTIDA="$(ordre "switch copia $NOM")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Copia guardada en JSBach" "Tienes la copia en la lista de copias de este switch." "No se ha podido hacer la copia")"
		;;
	ports)
		# Només s'envien els ports que han canviat
		SORTIDES=""; canvis=0; errors=""
		declare -A ARA_U ARA_T
		while IFS='|' read -r ifx u t; do ARA_U[$ifx]=$u; ARA_T[$ifx]=$t; done < <(bd "SELECT p.ifindex, p.vlan_untag, p.vlans_tag FROM switch_ports p JOIN switchs s ON s.id = p.switch_id WHERE s.nom='$NOM';")
		IFS='&' read -ra camps <<< "$DADES"
		for kv in "${camps[@]}"; do
			[[ "$kv" =~ ^p([0-9]{1,9})_nom= ]] || continue
			ifx="${BASH_REMATCH[1]}"
			port="$(param "p${ifx}_nom")"
			u="$(param "p${ifx}_untag")"; [[ -z "$u" ]] && u=0
			t="$(param "p${ifx}_tags")"; t="${t// /}"; [[ -z "$t" ]] && t=0
			[[ "$u" == "${ARA_U[$ifx]:-0}" && "$t" == "${ARA_T[$ifx]:-0}" ]] && continue
			if ! [[ "$port" =~ ^[A-Za-z0-9/._-]{1,32}$ ]] || ! { [[ "$u" == "0" ]] || es_vid "$u"; } || ! es_tags "$t"; then
				errors+="<li>$(esc "$port"): datos no válidos (las etiquetadas son números o rangos separados por comas, por ejemplo 2,5,6-8)</li>"
				continue
			fi
			s="$(ordre "switch configurar port $NOM $ifx $port $u $t")"
			SORTIDES+="$s"$'\n'
			m="$(error_script "$s")"
			if [[ -n "$m" ]]; then errors+="<li>$(esc "$port"): $(esc "$m")</li>"; else ((canvis++)); fi
		done
		if [[ -n "$errors" ]]; then
			RESULTAT="$(avis error "Algunos puertos no se han guardado" "<ul>$errors</ul>")"
		elif ((canvis > 0)); then
			RESULTAT="$(avis ok "Asignación de puertos guardada ($canvis cambios)" "Se aplicará en el switch cuando pulses «Enviar configuración».")"
		else
			RESULTAT="$(avis info "No había cambios en los puertos")"
		fi
		RESULTAT+="$(sortida_script "$SORTIDES")"
		;;
	modificar)
		llegeix_form_switch 0
		SW_NOM="$NOM"
		if [[ -n "$ERRORS" ]]; then
			RESULTAT="$(avis error "No se han guardado los cambios" "<ul>$ERRORS</ul>")"
		else
			SORTIDA="$(ordre "switch configurar modificar $NOM $SW_IP $SW_USUARI $SW_NIVELL $SW_AUTH $SW_AUTH_PASS $SW_PRIV $SW_PRIV_PASS $SW_SSH_USUARI $SW_SSH_PASS")"
			RESULTAT="$(avis_ordre "$SORTIDA" "Datos de acceso guardados" "Comprueba arriba que el switch vuelve a responder." "No se han guardado los cambios")"
		fi
		;;
	esborrar)
		SORTIDA="$(ordre "switch configurar esborrar $NOM")"
		if [[ -z "$(error_script "$SORTIDA")" ]]; then
			echo "Status: 303 See Other"
			echo "Location: $URL_SWITCHS?esborrat=$NOM"
			echo ""
			exit 0
		fi
		RESULTAT="$(avis_ordre "$SORTIDA" "" "" "No se ha eliminado el switch")"
		;;
	esac
fi

######################################################################
###  Dades
######################################################################

IFS='|' read -r IP USUARI NIVELL AUTH PRIV SSH_USUARI < <(bd "SELECT ip, snmp_usuari, snmp_nivell, auth_proto, priv_proto, ssh_usuari FROM switchs WHERE nom='$NOM';")
VLANS_ROUTER="$(bd "SELECT vid, nom FROM vlan ORDER BY vid;")"
GESTIONATS="$(bd "SELECT p.ifindex, p.port_nom, p.vlan_untag, p.vlans_tag FROM switch_ports p JOIN switchs s ON s.id = p.switch_id WHERE s.nom='$NOM' ORDER BY p.ifindex;")"

ESTAT="SENSE_SERVEI"
if [[ $SRV_OK -eq 1 ]]; then
	E="$(ordre "switch estat $NOM")"
	ESTAT="$(echo "$E" | head -n1 | tr -d '[:space:]')"
	DETALL="$(echo "$E" | sed -n 2p)"
	if [[ "$ESTAT" == "$ACTIVAT" ]]; then
		VLANS_SWITCH="$(ordre "switch vlans $NOM")"
		PORTS_SWITCH="$(ordre "switch ports $NOM" | grep -v '^Error:')"
	fi
	COPIES="$(ordre "switch copies $NOM")"
fi

TIPUS="$(bd "SELECT tipus FROM switchs WHERE nom='$NOM';")"
# Si el switch no gestiona VLANs per SNMP, l'assignació de ports no es pot editar
DESACT=""; [[ "$TIPUS" == "no_compatible" ]] && DESACT="disabled"
declare -A G_U G_T SW_V
while IFS='|' read -r ifx _ u t; do [[ -n "$ifx" ]] && { G_U[$ifx]=$u; G_T[$ifx]=$t; }; done <<< "$GESTIONATS"
while IFS='|' read -r v n; do [[ -n "$v" ]] && SW_V[$v]="$n"; done <<< "$VLANS_SWITCH"

pagina_inici "Switch $NOM" switch

cat <<EOF
<p class="engruna"><a href="$URL_SWITCHS">Switchs</a> / $(esc "$NOM")</p>
<header class="capcalera">
  <div>
    <h1>$(esc "$NOM") <span class="mono titol-ip">$(esc "$IP")</span></h1>
    <p>Elige qué VLAN lleva cada puerto, envía la configuración al switch y guárdala para que no se pierda al reiniciarlo.$(
	[[ "$TIPUS" == "no_compatible" ]] && echo " <strong>Este switch no es compatible:</strong> JSBach necesita un TP-Link con su MIB de VLAN; solo se puede consultar su estado."
	[[ "$TIPUS" != "no_compatible" && -z "$SSH_USUARI" ]] && echo " Para guardar desde aquí, añade su usuario SSH en «Datos de acceso»."
	)</p>
    <p class="ajuda">El switch debe estar en modo independiente (Standalone). Si lo gestiona un controlador Omada, el controlador puede deshacer lo que envíe JSBach.</p>
  </div>
  <div class="accions">
EOF
n_gest=$(grep -c . <<< "$GESTIONATS")
if [[ "$TIPUS" == "no_compatible" ]]; then
	echo '    <button type="button" class="btn" disabled title="Este switch no es un TP-Link compatible">Enviar configuración</button>'
else
	boto_accio "$URL" enviar "Enviar configuración" primari "Se crearán en el switch las VLAN del router que le falten y se configurarán $n_gest puertos. ¿Continuar?"
fi
if [[ -n "$SSH_USUARI" ]]; then
	boto_accio "$URL" salvar "Guardar en el switch" "" "JSBach entrará por SSH al switch y guardará su configuración actual como configuración de arranque. ¿Continuar?"
else
	echo '    <button type="button" class="btn" disabled title="Añade el usuario SSH del switch en «Datos de acceso»">Guardar en el switch</button>'
fi
if [[ "$TIPUS" == "no_compatible" ]]; then
	echo '    <button type="button" class="btn" disabled title="Este switch no es un TP-Link compatible">Copia en JSBach</button>'
else
	boto_accio "$URL" copia "Copia en JSBach" ""
fi
cat <<EOF
  </div>
</header>
$RESULTAT
<div class="graella">
  <section class="bloc">
    <h2>Estado $(badge_switch "$ESTAT")</h2>
EOF
if [[ "$ESTAT" == "$ACTIVAT" ]]; then
	IFS='|' read -r d_nom d_model d_temps d_ubic _ <<< "$DETALL"
	cat <<EOF
    <dl class="dades">
      <dt>Nombre en el switch</dt><dd>$(esc "${d_nom:-—}")</dd>
      <dt>Modelo</dt><dd>$(esc "$(model_curt "${d_model:-—}")")</dd>
      <dt>Encendido desde hace</dt><dd>$(esc "${d_temps:-—}")</dd>
      <dt>Ubicación</dt><dd>$(esc "${d_ubic:-—}")</dd>
      <dt>Gestión</dt><dd>$(esc "$(nom_tipus "$TIPUS")")</dd>
    </dl>
EOF
else
	echo "    <p>$(esc "$(motiu_switch "$ESTAT" "$IP")")</p>"
	echo "    <p class=\"ajuda\">Mientras no responda puedes preparar la asignación de puertos que ya tengas guardada, pero no enviarla.</p>"
fi
cat <<EOF
  </section>
  <section class="bloc">
    <h2>VLAN</h2>
    <p class="ajuda">$(if [[ "$TIPUS" == "no_compatible" ]]; then echo "Este switch no tiene la MIB de VLAN de TP-Link, así que sus VLAN solo se pueden cambiar desde su propia gestión."; else echo "Al enviar la configuración se crean en el switch las VLAN del router que le falten y se les pone el mismo nombre (en TP-Link, 16 caracteres como máximo). Las que solo existen en el switch no se tocan."; fi)</p>
    <div class="taula-scroll">
    <table>
      <thead><tr><th>VID</th><th>En el router</th><th>En el switch</th></tr></thead>
      <tbody>
EOF
while IFS='|' read -r v n; do
	[[ -z "$v" ]] && continue
	if [[ "$ESTAT" != "$ACTIVAT" ]]; then
		cel='<span class="port-rol">sin datos</span>'
	elif [[ -z "${SW_V[$v]+x}" ]]; then
		cel='<span class="badge na"><i class="led"></i>No existe: se creará</span>'
	elif [[ "${SW_V[$v]}" != "${n:0:16}" && "$v" != "1" ]]; then
		cel="<span class=\"badge na\"><i class=\"led\"></i>Se renombrará</span> <span class=\"port-rol\">ahora: $(esc "${SW_V[$v]}")</span>"
	else
		cel="<span class=\"badge on\"><i class=\"led\"></i>Igual</span>$([[ "$v" == "1" && "${SW_V[$v]}" != "$n" ]] && echo " <span class=\"port-rol\">($(esc "${SW_V[$v]}"); la VLAN 1 no se renombra)</span>")"
	fi
	echo "        <tr><td><span class=\"vid\">$(esc "$v")</span></td><td>$(esc "$n")</td><td>$cel</td></tr>"
done <<< "$VLANS_ROUTER"
for v in $(printf '%s\n' "${!SW_V[@]}" | sort -n); do
	grep -q "^$v|" <<< "$VLANS_ROUTER" && continue
	echo "        <tr><td><span class=\"vid\">$(esc "$v")</span></td><td><span class=\"port-rol\">—</span></td><td>$(esc "${SW_V[$v]}") <span class=\"port-rol\">(solo en el switch)</span></td></tr>"
done
cat <<EOF
      </tbody>
    </table>
    </div>
  </section>
</div>

<section class="bloc" id="ports" style="margin-top:20px">
  <h2>Puertos</h2>
  <p class="ajuda">Para cada puerto elige su VLAN sin etiqueta (la de los equipos que se conectan) y, si es un enlace con otro switch o con el router, las VLAN etiquetadas. Si pones VLAN etiquetadas el puerto será troncal. «No gestionar» deja el puerto como esté en el switch.</p>
EOF
# Opcions de VLAN sense etiqueta
opcions_vlan() { # <seleccionada>
	echo "<option value=\"0\">No gestionar</option>"
	while IFS='|' read -r v n; do
		[[ -z "$v" ]] && continue
		echo "<option value=\"$v\" $([[ "$v" == "$1" ]] && echo selected)>$v ($(esc "$n"))</option>"
	done <<< "$VLANS_ROUTER"
}
fila_port() { # <ifindex> <nom> <enllaç|""> <ara_text> [mode vlan nativa del switch]
	local ifx=$1 port=$2 enllac=$3 ara=$4 mode=$5 vlan=$6 nativa=$7 u=${G_U[$1]:-0} t=${G_T[$1]:-0} led
	# Configuració guardada a JSBach que el switch encara no té
	if [[ -n "$mode" && ( "$u" != "0" || "$t" != "0" ) ]]; then
		if { [[ "$t" == "0" ]] && [[ "$mode" != "access" || "$vlan" != "$u" ]]; } ||
			{ [[ "$t" != "0" ]] && [[ "$mode" != "trunk" || "$nativa" != "$([[ "$u" == "0" ]] && echo 1 || echo "$u")" ]]; }; then
			ara+='<br><span class="pendent">Pendiente de enviar</span>'
		fi
	fi
	case "$enllac" in up) led='<span class="led on"></span> Conectado' ;; down) led='<span class="led off"></span> Sin enlace' ;; *) led='<span class="port-rol">sin datos</span>' ;; esac
	[[ "$t" == "0" ]] && t=""
	cat <<EOF
        <tr$([[ "$u" != "0" || -n "$t" ]] && echo ' class="gestionat"')>
          <td class="mono"><strong>$(esc "$port")</strong><input type="hidden" name="p${ifx}_nom" value="$(esc "$port")"></td>
          <td class="nowrap">$led</td>
          <td>$ara</td>
          <td><select name="p${ifx}_untag" aria-label="VLAN sin etiqueta de $(esc "$port")" $DESACT>$(opcions_vlan "$u")</select></td>
          <td><input type="text" name="p${ifx}_tags" value="$(esc "$t")" placeholder="ninguna" pattern="^(0|\d{1,4}(-\d{1,4})?(,\d{1,4}(-\d{1,4})?)*)?$" aria-label="VLAN etiquetadas de $(esc "$port")" $DESACT></td>
        </tr>
EOF
}
cat <<EOF
  <form method="post" action="$URL#ports">
    <input type="hidden" name="comand" value="ports">
    <div class="taula-scroll">
    <table class="taula-ports">
      <thead><tr><th>Puerto</th><th>Enlace</th><th>Ahora en el switch</th><th>VLAN sin etiqueta</th><th>VLAN etiquetadas</th></tr></thead>
      <tbody>
EOF
if [[ -n "$PORTS_SWITCH" ]]; then
	while IFS='|' read -r ifx port enllac mode vlan nativa; do
		[[ "$ifx" =~ ^[0-9]+$ ]] || continue
		if [[ "$TIPUS" == "no_compatible" ]]; then ara='<span class="port-rol">sin datos de VLAN</span>'
		elif [[ "$mode" == "trunk" ]]; then ara="Troncal, sin etiqueta $(esc "$nativa")"
		else ara="Acceso, VLAN $(esc "$vlan")"; fi
		fila_port "$ifx" "$port" "$enllac" "$ara" "$mode" "$vlan" "$nativa"
	done <<< "$PORTS_SWITCH"
elif [[ -n "$GESTIONATS" ]]; then
	while IFS='|' read -r ifx port _ _; do
		[[ -n "$ifx" ]] && fila_port "$ifx" "$port" "" '<span class="port-rol">sin datos</span>'
	done <<< "$GESTIONATS"
else
	echo "        <tr><td colspan=\"5\" class=\"buit\">El switch no responde, así que no se pueden leer sus puertos. Cuando responda aparecerán aquí.</td></tr>"
fi
cat <<EOF
      </tbody>
    </table>
    </div>
    $([[ ( -n "$PORTS_SWITCH" || -n "$GESTIONATS" ) && "$TIPUS" != "no_compatible" ]] && echo '<button type="submit" class="btn primari">Guardar asignación de puertos</button>')
  </form>
</section>

<section class="bloc" id="copies">
  <h2>Copias de la configuración</h2>
  <p class="ajuda">Cada copia guarda las VLAN y los puertos del switch leídos por SNMP. Se conservan las $MAX_COPIES más recientes.</p>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Fecha</th><th>Archivo</th><th><span class="saltar">Acciones</span></th></tr></thead>
    <tbody>
EOF
if [[ -z "$COPIES" ]]; then
	echo "<tr><td colspan=\"3\" class=\"buit\">Todavía no hay copias de este switch. Pulsa «Copia en JSBach» para hacer la primera.</td></tr>"
fi
while IFS='|' read -r fitxer mida data; do
	[[ "$fitxer" =~ ^[0-9]{8}-[0-9]{6}\.txt$ ]] || continue
	echo "      <tr><td class=\"nowrap\">$(esc "$data")</td><td class=\"mono\">$fitxer</td><td class=\"accions-fila\"><a class=\"btn petit\" href=\"$URL_BASE/switch/descarregar.cgi?nom=$NOM&amp;fitxer=$fitxer\">Descargar</a></td></tr>"
done <<< "$COPIES"
cat <<EOF
    </tbody>
  </table>
  </div>
</section>

<section class="bloc" id="acces">
  <h2>Datos de acceso</h2>
  <form method="post" action="$URL#acces">
    <input type="hidden" name="comand" value="modificar">
    <input type="hidden" name="nom" value="$(esc "$NOM")">
    <div class="camps">
      <div class="camp"><label for="f-ip">IP de gestión</label><input type="text" id="f-ip" name="ip" value="$(esc "$IP")" required pattern="^(\d{1,3}\.){3}\d{1,3}$" inputmode="decimal"></div>
$(camps_credencials "$USUARI" "$NIVELL" "$AUTH" "$PRIV" 0)
$(camps_ssh "$SSH_USUARI" 0)
    </div>
    <div class="accions">
      <button type="submit" class="btn primari">Guardar datos de acceso</button>
    </div>
  </form>
  <hr class="separador">
  <h3>Eliminar switch</h3>
  <p class="ajuda">Se borran sus datos de acceso y la asignación de puertos guardada en JSBach. El switch no se toca y sus copias se conservan.</p>
EOF
boto_accio "$URL" esborrar "Eliminar $(esc "$NOM")" perill "¿Eliminar el switch $(esc "$NOM") de JSBach? No se cambia nada en el propio switch."
cat <<EOF
</section>
$(script_credencials)
EOF

pagina_fi
