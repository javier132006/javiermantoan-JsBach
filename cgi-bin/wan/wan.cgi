#!/bin/bash
######################################################################
###  WAN: estat, iniciar / aturar i configuració (dhcp | manual)
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/wan/wan.cgi"
comand="$(param comand)"
RESULTAT=""

######################################################################
###  Accions
######################################################################

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	iniciar)
		read -r _ G_INT _ <<< "$(ordre "wan configurar mostrar parametres")"
		if ! existeix_iface "$G_INT"; then
			RESULTAT="$(avis error "No se ha iniciado la WAN" "La interfaz guardada <code>$(esc "${G_INT:-ninguna}")</code> no existe en este equipo. Elige otra en «Cambiar configuración» y guárdala.")"
		else
			SORTIDA="$(ordre "wan iniciar")"
			RESULTAT="$(avis_ordre "$SORTIDA" "WAN iniciada" "Comprueba el estado más abajo. En modo DHCP la dirección puede tardar unos segundos en asignarse." "No se ha iniciado la WAN")"
		fi
		;;
	aturar)
		SORTIDA="$(ordre "wan aturar")"
		RESULTAT="$(avis_ordre "$SORTIDA" "WAN detenida" "Se ha quitado la configuración de la WAN y su cortafuegos (si el equipo tiene NetworkManager, vuelve a controlar la red)." "No se ha detenido la WAN")"
		;;
	configurar)
		mode="$(param mode)"
		int="$(param int)"
		ip="$(param ip)"
		pref="$(param pref)"
		pe="$(param pe)"
		dns="$(param dns)"
		ERRORS=""
		[[ "$mode" == "dhcp" || "$mode" == "manual" ]] || ERRORS+="<li>Elige un modo: DHCP o manual.</li>"
		if ! es_iface "$int"; then
			ERRORS+="<li>Selecciona la interfaz que da salida a Internet.</li>"
		elif ! existeix_iface "$int"; then
			ERRORS+="<li>La interfaz $(esc "$int") no existe en este equipo.</li>"
		fi
		if [[ "$mode" == "manual" ]]; then
			es_ip "$ip" || ERRORS+="<li>La dirección IP «$(esc "$ip")» no es válida. Usa el formato 192.168.1.10.</li>"
			[[ "$pref" =~ ^[0-9]{1,2}$ ]] && ((10#$pref >= 1 && 10#$pref <= 32)) || ERRORS+="<li>El prefijo de red debe estar entre 1 y 32.</li>"
			es_ip "$pe" || ERRORS+="<li>La puerta de enlace «$(esc "$pe")» no es válida.</li>"
			es_ip "$dns" || ERRORS+="<li>El servidor DNS «$(esc "$dns")» no es válido.</li>"
		fi
		if [[ -n "$ERRORS" ]]; then
			RESULTAT="$(avis error "No se ha guardado la configuración" "<ul>$ERRORS</ul>")"
		else
			if [[ "$mode" == "dhcp" ]]; then
				SORTIDA="$(ordre "wan configurar guardar dhcp $int")"
			else
				SORTIDA="$(ordre "wan configurar guardar manual $int $ip/$((10#$pref)) $pe $dns")"
			fi
			read -r C_MODE C_INT _ <<< "$(ordre "wan configurar mostrar parametres")"
			motiu="$(error_script "$SORTIDA")"
			if [[ -z "$motiu" && "$C_MODE" == "$mode" && "$C_INT" == "$int" ]]; then
				RESULTAT="$(avis ok "Configuración guardada" "Se aplicará la próxima vez que inicies la WAN.")"
			else
				RESULTAT="$(avis error "El script no ha guardado la configuración" "${motiu:+Motivo indicado por el script: $(esc "$motiu")}")"
			fi
			RESULTAT+="$(sortida_script "$SORTIDA")"
		fi
		;;
	esac
fi

######################################################################
###  Dades actuals
######################################################################

if [[ $SRV_OK -eq 1 ]]; then
	ESTAT_SORTIDA="$(ordre "wan estat")"
	ESTAT="$(echo "$ESTAT_SORTIDA" | head -n1 | tr -d '[:space:]')"
	[[ "$ESTAT" == "$ACTIVAT" || "$ESTAT" == "$DESACTIVAT" ]] || ESTAT="DESCONEGUT"
	MOTIU="$(motiu_de "$ESTAT_SORTIDA")"
	read -r conf_mode conf_int conf_ipmasc conf_pe conf_dns <<< "$(ordre "wan configurar mostrar parametres")"
	INTERFICIES="$(ordre "wan configurar mostrar interfaces")"
else
	ESTAT="SENSE_SERVEI"
fi
conf_ip="${conf_ipmasc%/*}"
conf_pref="${conf_ipmasc#*/}"
[[ "$conf_ipmasc" == */* ]] || conf_pref="24"

pagina_inici "WAN" wan

cat <<EOF
<header class="capcalera">
  <div>
    <h1>WAN</h1>
    <p>La interfaz que conecta el router con Internet. Puede obtener la dirección por DHCP o usar una configuración fija.</p>
  </div>
  <div class="accions">
EOF
boto_accio "$URL" iniciar "Iniciar WAN" iniciar
boto_accio "$URL" aturar "Detener WAN" aturar "Detener la WAN corta la salida a Internet (y reactiva NetworkManager si está instalado). ¿Continuar?"
boto_accio "$URL" estat "Actualizar estado" ""
cat <<EOF
  </div>
</header>
$RESULTAT
$(if [[ -n "$conf_int" ]] && ! existeix_iface "$conf_int"; then avis error "La interfaz WAN guardada no existe en este equipo" "La configuración usa <code>$(esc "$conf_int")</code>, que no está en esta máquina. Elige una de las interfaces de abajo y guarda; mientras tanto la WAN no se podrá iniciar."; fi)
<div class="graella">
  <section class="bloc">
    <h2>Estado $(badge_viu wan "$ESTAT")</h2>
EOF
if [[ -n "$MOTIU" ]]; then
	echo "    <p>$(esc "$MOTIU")</p>"
elif [[ "$ESTAT" == "$ACTIVAT" ]]; then
	echo "    <p>El servidor DNS responde: hay salida a Internet.</p>"
fi
cat <<EOF
    <dl class="dades">
      <dt>Interfaz</dt><dd>$(esc "${conf_int:-—}")</dd>
      <dt>Dirección actual</dt><dd>$(esc "$(info_iface "$conf_int" | awk '{ $1=""; sub(/^ /,""); print }')")</dd>
      <dt>Enlace</dt><dd>$(esc "$(info_iface "$conf_int" | awk '{print $1}')")</dd>
    </dl>
  </section>
  <section class="bloc">
    <h2>Configuración guardada</h2>
    <dl class="dades">
      <dt>Modo</dt><dd>$(esc "${conf_mode:-—}")</dd>
      <dt>Interfaz</dt><dd>$(esc "${conf_int:-—}")</dd>
EOF
if [[ "$conf_mode" == "manual" ]]; then
	cat <<EOF
      <dt>IP / prefijo</dt><dd>$(esc "$conf_ipmasc")</dd>
      <dt>Puerta de enlace</dt><dd>$(esc "$conf_pe")</dd>
      <dt>DNS</dt><dd>$(esc "$conf_dns")</dd>
EOF
fi
cat <<EOF
    </dl>
  </section>
</div>

<div class="trafic">
$(grafica_trafic "$conf_int" activity "Tráfico de la WAN")
</div>

<section class="bloc" id="configuracio">
  <h2>Cambiar configuración</h2>
EOF
if [[ "$ESTAT" == "$ACTIVAT" ]]; then
	avis info "La WAN está activa" "Puedes guardar cambios: al detenerla se deshará la configuración con la que se inició, y la nueva se aplicará al iniciarla otra vez."
fi

dhcp_chk=""; manual_chk=""
if [[ "$conf_mode" == "manual" ]]; then manual_chk="checked"; else dhcp_chk="checked"; fi

cat <<EOF
  <form method="post" action="$URL#configuracio" id="form-wan">
    <input type="hidden" name="comand" value="configurar">
    <fieldset>
      <legend>Modo de configuración</legend>
      <div class="segment">
        <input type="radio" id="m-dhcp" name="mode" value="dhcp" $dhcp_chk>
        <label for="m-dhcp">DHCP</label>
        <input type="radio" id="m-manual" name="mode" value="manual" $manual_chk>
        <label for="m-manual">Manual</label>
      </div>
    </fieldset>

    <fieldset>
      <legend>Interfaz de salida</legend>
      <div class="ports">
EOF
if [[ -z "$INTERFICIES" ]]; then
	echo "        <p class=\"buit\">No se han encontrado interfaces Ethernet.</p>"
fi
for iface in $INTERFICIES; do
	es_iface "$iface" || continue
	info="$(info_iface "$iface")"
	enllac="$(awk '{print $1}' <<< "$info")"
	adreces="$(awk '{ $1=""; sub(/^ /,""); print }' <<< "$info")"
	classe="down"; [[ "$enllac" == "UP" ]] && classe="up"
	chk=""; [[ "$iface" == "$conf_int" ]] && chk="checked"
	cat <<EOF
        <div class="port $classe">
          <input type="radio" name="int" id="if-$iface" value="$iface" $chk required>
          <label for="if-$iface">
            <span class="presa" aria-hidden="true"><i></i><i></i></span>
            <span class="port-nom">$iface</span>
            <span class="port-det">$(esc "${enllac:-—}") $(esc "$adreces")</span>
          </label>
        </div>
EOF
done
cat <<EOF
      </div>
    </fieldset>

    <fieldset id="manual-section">
      <legend>Dirección fija</legend>
      <div class="camps">
        <div class="camp">
          <label for="ip">Dirección IP y prefijo</label>
          <div class="ip-pref">
            <input type="text" id="ip" name="ip" value="$(esc "$conf_ip")" placeholder="192.168.1.10" pattern="^(\d{1,3}\.){3}\d{1,3}$" inputmode="decimal">
            <span>/</span>
            <input type="number" name="pref" value="$(esc "$conf_pref")" min="1" max="32" aria-label="Prefijo de red">
          </div>
        </div>
        <div class="camp">
          <label for="pe">Puerta de enlace</label>
          <input type="text" id="pe" name="pe" value="$(esc "$conf_pe")" placeholder="192.168.1.1" pattern="^(\d{1,3}\.){3}\d{1,3}$" inputmode="decimal">
        </div>
        <div class="camp">
          <label for="dns">Servidor DNS</label>
          <input type="text" id="dns" name="dns" value="$(esc "$conf_dns")" placeholder="8.8.8.8" pattern="^(\d{1,3}\.){3}\d{1,3}$" inputmode="decimal">
        </div>
      </div>
    </fieldset>

    <button type="submit" class="btn primari">Guardar configuración</button>
  </form>
</section>

<script>
(function () {
  var manual = document.getElementById('m-manual');
  var seccio = document.getElementById('manual-section');
  function actualitza() {
    var on = manual.checked;
    seccio.hidden = !on;
    seccio.querySelectorAll('input').forEach(function (i) { i.required = on; });
  }
  document.querySelectorAll('input[name=mode]').forEach(function (r) { r.addEventListener('change', actualitza); });
  actualitza();
})();
</script>
EOF

pagina_fi grafiques
