#!/bin/bash
######################################################################
###  LAN: iniciar / aturar, VLANs i ports del bridge br0
###  Les dades es llegeixen de la BD (només lectura); els canvis
###  s'envien sempre al servei jsbach_srv amb les ordres "lan ...".
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/lan/lan.cgi"
comand="$(param comand)"
tipus="$(param tipus)"
opcio="$(param opcio)"
RESULTAT=""

# Comprova una condició sobre la BD després d'una acció
resultat_accio() { # <ok:0|1> <text ok> <text error> <sortida>
	if [[ "$1" == "1" ]]; then
		RESULTAT="$(avis ok "$2")"
	else
		local motiu
		motiu="$(error_script "$4")"
		if [[ -n "$motiu" ]]; then
			RESULTAT="$(avis error "$3" "Motivo indicado por el script: $(esc "$motiu")")"
		else
			RESULTAT="$(avis error "$3" "Revisa la salida del script.")"
		fi
	fi
	RESULTAT+="$(sortida_script "$4")"
}

######################################################################
###  Accions
######################################################################

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	iniciar)
		FALTEN="$(ports_inexistents)"
		if [[ -n "$FALTEN" ]]; then
			RESULTAT="$(avis error "No se ha iniciado la LAN" "La base de datos tiene puertos que no existen en este equipo: <code>$(esc "$FALTEN")</code>. Quítalos del bridge o cámbialos antes de iniciar.")"
		else
			SORTIDA="$(ordre "lan iniciar")"
			RESULTAT="$(avis_ordre "$SORTIDA" "LAN iniciada" "Se ha creado el bridge br0 con sus VLAN y se han asignado los puertos." "No se ha iniciado la LAN")"
		fi
		;;
	aturar)
		SORTIDA="$(ordre "lan aturar")"
		RESULTAT="$(avis_ordre "$SORTIDA" "LAN detenida" "Se ha eliminado el bridge br0." "No se ha detenido la LAN")"
		;;
	estat)
		SORTIDA="$(ordre "lan estat")"
		if [[ "$(echo "$SORTIDA" | head -n1)" == "$ACTIVAT" ]]; then RESULTAT="$(avis ok "La LAN está activa" "El bridge br0 existe.")"; else RESULTAT="$(avis info "La LAN está detenida" "El bridge br0 no existe.")"; fi
		;;
	configurar)
		ERRORS=""
		case "$tipus/$opcio" in
		vlan/guardar | vlan/modificar)
			vid="$(param vid)"; nom="$(param nom)"; xarxa="$(param xarxa)"; gw="$(param gw)"
			es_vid "$vid" || ERRORS+="<li>El identificador de VLAN debe ser un número entre 1 y 4094.</li>"
			es_nom "$nom" || ERRORS+="<li>El nombre solo admite letras, números, guiones y guion bajo (máx. 32), sin espacios.</li>"
			es_cidr "$xarxa" || ERRORS+="<li>La red «$(esc "$xarxa")» no es válida. Usa el formato 10.0.10.0/24.</li>"
			es_cidr "$gw" || ERRORS+="<li>La puerta de enlace «$(esc "$gw")» no es válida. Usa el formato 10.0.10.1/24.</li>"
			if [[ -z "$ERRORS" ]]; then
				vid=$((10#$vid))
				if [[ "$opcio" == "guardar" ]]; then
					[[ -n "$(bd "SELECT 1 FROM vlan WHERE vid=$vid;")" ]] && ERRORS+="<li>Ya existe la VLAN $vid. Edítala desde la tabla.</li>"
					[[ -n "$(bd "SELECT 1 FROM lan WHERE ip_xarxa='$xarxa';")" ]] && ERRORS+="<li>La red $(esc "$xarxa") ya está asignada a otra VLAN.</li>"
				else
					[[ -z "$(bd "SELECT 1 FROM vlan WHERE vid=$vid;")" ]] && ERRORS+="<li>La VLAN $vid no existe.</li>"
					if es_vlan_fixa "$vid" && [[ "$nom" != "$(bd "SELECT nom FROM vlan WHERE vid=$vid;")" ]]; then
						ERRORS+="<li>La VLAN $vid viene por defecto: su nombre no se puede cambiar.</li>"
					fi
					[[ -n "$(bd "SELECT 1 FROM lan JOIN vlan ON vlan.lan_id=lan.id WHERE ip_xarxa='$xarxa' AND vid<>$vid;")" ]] && ERRORS+="<li>La red $(esc "$xarxa") ya está asignada a otra VLAN.</li>"
				fi
			fi
			if [[ -n "$ERRORS" ]]; then
				RESULTAT="$(avis error "No se ha guardado la VLAN" "<ul>$ERRORS</ul>")"
			else
				SORTIDA="$(ordre "lan configurar vlan $opcio $vid $nom $xarxa $gw")"
				fet="$(bd "SELECT 1 FROM vlan JOIN lan ON vlan.lan_id=lan.id WHERE vid=$vid AND nom='$nom' AND ip_xarxa='$xarxa' AND ip_gateway='$gw';")"
				if [[ "$opcio" == "guardar" ]]; then
					resultat_accio "${fet:-0}" "VLAN $vid creada" "No se ha podido crear la VLAN $vid" "$SORTIDA"
				else
					resultat_accio "${fet:-0}" "VLAN $vid actualizada" "No se ha podido actualizar la VLAN $vid" "$SORTIDA"
				fi
			fi
			;;
		vlan/esborrar)
			vid="$(param vid)"
			if es_vid "$vid" && es_vlan_fixa "$((10#$vid))"; then
				RESULTAT="$(avis error "La VLAN $((10#$vid)) no se puede eliminar" "Las VLAN $VLANS_FIXES vienen por defecto con el router. Puedes editarlas, pero no borrarlas.")"
			elif es_vid "$vid"; then
				vid=$((10#$vid))
				SORTIDA="$(ordre "lan configurar vlan esborrar $vid")"
				[[ -z "$(bd "SELECT 1 FROM vlan WHERE vid=$vid;")" ]] && fet=1 || fet=0
				resultat_accio "$fet" "VLAN $vid eliminada" "No se ha podido eliminar la VLAN $vid" "$SORTIDA"
			else
				RESULTAT="$(avis error "Identificador de VLAN no válido")"
			fi
			;;
		bridge/guardar | bridge/modificar)
			iface="$(param iface)"; untag="$(param untag)"; tags="$(param tags)"
			tags="${tags// /}"; [[ -z "$tags" ]] && tags=0
			[[ -z "$untag" ]] && untag=0
			if ! es_iface "$iface"; then
				ERRORS+="<li>Selecciona una interfaz.</li>"
			elif ! existeix_iface "$iface"; then
				ERRORS+="<li>La interfaz $(esc "$iface") no existe en este equipo.</li>"
			fi
			[[ "$untag" == "0" ]] || es_vid "$untag" || ERRORS+="<li>La VLAN sin etiqueta no es válida.</li>"
			es_tags "$tags" || ERRORS+="<li>Las VLAN etiquetadas deben ser números o rangos separados por comas, por ejemplo 2,5,6-8.</li>"
			if [[ -z "$ERRORS" ]]; then
				existeix="$(bd "SELECT 1 FROM bridge_ports WHERE interface='$iface';")"
				[[ "$opcio" == "guardar" && -n "$existeix" ]] && ERRORS+="<li>El puerto $(esc "$iface") ya está en el bridge. Edítalo desde la tabla.</li>"
				[[ "$opcio" == "modificar" && -z "$existeix" ]] && ERRORS+="<li>El puerto $(esc "$iface") no está en el bridge.</li>"
			fi
			if [[ -n "$ERRORS" ]]; then
				RESULTAT="$(avis error "No se ha guardado el puerto" "<ul>$ERRORS</ul>")"
			else
				SORTIDA="$(ordre "lan configurar bridge $opcio $iface $untag $tags")"
				fet="$(bd "SELECT 1 FROM bridge_ports WHERE interface='$iface' AND vlan_untag='$untag' AND vlans_tag='$tags';")"
				if [[ "$opcio" == "guardar" ]]; then
					resultat_accio "${fet:-0}" "Puerto $iface añadido al bridge" "No se ha podido añadir el puerto $iface" "$SORTIDA"
				else
					resultat_accio "${fet:-0}" "Puerto $iface actualizado" "No se ha podido actualizar el puerto $iface" "$SORTIDA"
				fi
			fi
			;;
		bridge/esborrar)
			iface="$(param iface)"
			if es_iface "$iface"; then
				SORTIDA="$(ordre "lan configurar bridge esborrar $iface")"
				[[ -z "$(bd "SELECT 1 FROM bridge_ports WHERE interface='$iface';")" ]] && fet=1 || fet=0
				resultat_accio "$fet" "Puerto $iface quitado del bridge" "No se ha podido quitar el puerto $iface" "$SORTIDA"
			else
				RESULTAT="$(avis error "Interfaz no válida")"
			fi
			;;
		esac
		;;
	esac
fi

######################################################################
###  Dades actuals
######################################################################

VLANS="$(bd "SELECT vlan.vid, vlan.nom, lan.ip_xarxa, lan.ip_gateway, lan.if_lan FROM vlan JOIN lan ON vlan.lan_id = lan.id ORDER BY vlan.vid;")"
PORTS="$(bd "SELECT interface, vlan_untag, vlans_tag FROM bridge_ports ORDER BY interface;")"
BR0="$(ip -br link show br0 2>/dev/null | awk '{print $2}')"
FALTEN="$(ports_inexistents)"
if [[ $SRV_OK -eq 1 ]]; then
	read -r _ WAN_INT _ <<< "$(ordre "wan configurar mostrar parametres")"
	INTERFICIES="$(ordre "wan configurar mostrar interfaces")"
fi

# Interfícies lliures per afegir al bridge (ni WAN, ni br0*, ni subinterfícies, ni ja assignades)
LLIURES=""
for i in $INTERFICIES; do
	es_iface "$i" || continue
	[[ "$i" == "$WAN_INT" || "$i" == br* || "$i" == *.* ]] && continue
	grep -q "^$i|" <<< "$PORTS" && continue
	LLIURES+="$i "
done

# Opcions <select> de VLAN sense etiqueta
opcions_untag() { # <seleccionada>
	local sel="$1" v n
	echo "<option value=\"0\">Ninguna</option>"
	while IFS='|' read -r v n _; do
		[[ -z "$v" ]] && continue
		echo "<option value=\"$v\" $([[ "$v" == "$sel" ]] && echo selected)>$v ($(esc "$n"))</option>"
	done <<< "$VLANS"
}
# Chips de VLAN etiquetades
xips_tags() { # <prefix id>
	local v n
	while IFS='|' read -r v n _; do
		[[ -z "$v" ]] && continue
		echo "<span class=\"xip\"><input type=\"checkbox\" id=\"$1-$v\" value=\"$v\" data-xip><label for=\"$1-$v\">$v $(esc "$n")</label></span>"
	done <<< "$VLANS"
}

pagina_inici "LAN" lan

cat <<EOF
<header class="capcalera">
  <div>
    <h1>LAN</h1>
    <p>La red interna se construye sobre el bridge <code>br0</code>: cada VLAN es una red con su puerta de enlace y cada puerto físico se asigna a una o varias VLAN.</p>
  </div>
  <div class="accions">
    $(badge_viu lan "$([[ -n "$BR0" ]] && echo "$ACTIVAT" || echo "$DESACTIVAT")")
EOF
boto_accio "$URL" iniciar "Iniciar LAN" iniciar
boto_accio "$URL" aturar "Detener LAN" aturar "Se eliminará el bridge br0 y la red interna quedará sin servicio. ¿Continuar?"
boto_accio "$URL" estat "Consultar estado" ""
cat <<EOF
  </div>
</header>
$RESULTAT
EOF
if [[ -n "$FALTEN" ]]; then
	avis error "Hay puertos que no existen en este equipo" "La base de datos asigna al bridge <code>$(esc "$FALTEN")</code>, pero esas interfaces no están en esta máquina. Quítalos en la tabla de puertos; mientras sigan ahí, la LAN no se podrá iniciar."
fi
if [[ -n "$BR0" ]]; then
	avis info "La LAN está en marcha" "Los cambios en VLAN y puertos se guardan en la base de datos y se aplican al detener e iniciar de nuevo la LAN."
fi

# ---------------- Trànsit del bridge (només si està creat) ----------------
if [[ -n "$BR0" ]]; then
	echo "<div class=\"trafic\">$(grafica_trafic br0 activity "Tráfico de la LAN")</div>"
fi

# ---------------- VLANs ----------------
cat <<EOF
<section class="bloc" id="vlans">
  <h2>VLAN</h2>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>VID</th><th>Nombre</th><th>Red</th><th>Puerta de enlace</th><th>Interfaz</th><th><span class="saltar">Acciones</span></th></tr></thead>
    <tbody>
EOF
if [[ -z "$VLANS" ]]; then
	echo "<tr><td colspan=\"6\" class=\"buit\">No hay VLAN definidas. Crea la primera con el formulario de abajo.</td></tr>"
fi
while IFS='|' read -r vid nom xarxa gw iflan; do
	[[ -z "$vid" ]] && continue
	if es_vlan_fixa "$vid"; then
		boto_esborrar='<span class="etiqueta" title="Viene con el router y no se puede eliminar">Por defecto</span>'
	else
		boto_esborrar="<form method=\"post\" action=\"$URL#vlans\" class=\"inline\" data-confirm=\"¿Eliminar la VLAN $(esc "$vid") ($(esc "$nom"))? Los puertos que la usen seguirán apuntando a ella.\">
            <input type=\"hidden\" name=\"comand\" value=\"configurar\"><input type=\"hidden\" name=\"tipus\" value=\"vlan\"><input type=\"hidden\" name=\"opcio\" value=\"esborrar\">
            <input type=\"hidden\" name=\"vid\" value=\"$(esc "$vid")\">
            <button type=\"submit\" class=\"btn petit perill\">Eliminar</button>
          </form>"
	fi
	cat <<EOF
      <tr>
        <td><span class="vid">$(esc "$vid")</span></td>
        <td>$(esc "$nom")</td>
        <td class="mono">$(esc "$xarxa")</td>
        <td class="mono">$(esc "$gw")</td>
        <td class="mono">$(esc "$iflan")</td>
        <td class="accions-fila">
          <button type="button" class="btn petit" data-editar-vlan data-fixa="$(es_vlan_fixa "$vid" && echo 1 || echo 0)" data-vid="$(esc "$vid")" data-nom="$(esc "$nom")" data-xarxa="$(esc "$xarxa")" data-gw="$(esc "$gw")">Editar</button>
          $boto_esborrar
        </td>
      </tr>
EOF
done <<< "$VLANS"
cat <<EOF
    </tbody>
  </table>
  </div>

  <h3 style="margin-top:22px">Nueva VLAN</h3>
  <form method="post" action="$URL#vlans" data-form-vlan>
    <input type="hidden" name="comand" value="configurar"><input type="hidden" name="tipus" value="vlan"><input type="hidden" name="opcio" value="guardar">
    <div class="camps">
      <div class="camp"><label for="n-vid">VID</label><input type="number" id="n-vid" name="vid" min="1" max="4094" required placeholder="10"></div>
      <div class="camp"><label for="n-nom">Nombre</label><input type="text" id="n-nom" name="nom" required pattern="^[A-Za-z0-9_\-]{1,32}$" placeholder="Invitados"><small>Sin espacios</small></div>
      <div class="camp"><label for="n-xarxa">Red</label><input type="text" id="n-xarxa" name="xarxa" required pattern="^(\d{1,3}\.){3}\d{1,3}/\d{1,2}$" placeholder="10.0.10.0/24" data-xarxa></div>
      <div class="camp"><label for="n-gw">Puerta de enlace</label><input type="text" id="n-gw" name="gw" required pattern="^(\d{1,3}\.){3}\d{1,3}/\d{1,2}$" placeholder="10.0.10.1/24" data-gw><small>IP del router en esta VLAN, con prefijo</small></div>
    </div>
    <button type="submit" class="btn primari">Crear VLAN</button>
  </form>
</section>
EOF

# ---------------- Ports del bridge ----------------
cat <<EOF
<section class="bloc" id="ports">
  <h2>Puertos del bridge</h2>
  <p class="ajuda">Sin etiqueta: la VLAN por la que entra el tráfico normal del equipo conectado. Etiquetadas: las VLAN que viajan marcadas (por ejemplo hacia otro switch).</p>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Puerto</th><th>Enlace</th><th>VLAN sin etiqueta</th><th>VLAN etiquetadas</th><th><span class="saltar">Acciones</span></th></tr></thead>
    <tbody>
EOF
if [[ -z "$PORTS" ]]; then
	echo "<tr><td colspan=\"5\" class=\"buit\">Ningún puerto asignado al bridge todavía.</td></tr>"
fi
while IFS='|' read -r iface untag tags; do
	[[ -z "$iface" ]] && continue
	enllac="$(info_iface "$iface" | awk '{print $1}')"
	nom_untag="$(grep "^$untag|" <<< "$VLANS" | cut -d'|' -f2)"
	if existeix_iface "$iface"; then
		classe_fila=""
		cel_enllac="<span class=\"led $([[ "$enllac" == "UP" ]] && echo on || echo off)\"></span> $(esc "${enllac:-—}")"
		boto_editar="<button type=\"button\" class=\"btn petit\" data-editar-port data-iface=\"$(esc "$iface")\" data-untag=\"$(esc "$untag")\" data-tags=\"$(esc "$tags")\">Editar</button>"
	else
		classe_fila=' class="falta"'
		cel_enllac='<span class="led off"></span> No existe en este equipo'
		boto_editar=""
	fi
	cat <<EOF
      <tr$classe_fila>
        <td class="mono"><strong>$(esc "$iface")</strong></td>
        <td>$cel_enllac</td>
        <td>$([[ "$untag" == "0" ]] && echo "Ninguna" || echo "<span class=\"vid\">$(esc "$untag")</span> $(esc "$nom_untag")")</td>
        <td class="mono">$([[ "$tags" == "0" ]] && echo "Ninguna" || esc "$tags")</td>
        <td class="accions-fila">
          $boto_editar
          <form method="post" action="$URL#ports" class="inline" data-confirm="¿Quitar el puerto $(esc "$iface") del bridge?">
            <input type="hidden" name="comand" value="configurar"><input type="hidden" name="tipus" value="bridge"><input type="hidden" name="opcio" value="esborrar">
            <input type="hidden" name="iface" value="$(esc "$iface")">
            <button type="submit" class="btn petit perill">Quitar</button>
          </form>
        </td>
      </tr>
EOF
done <<< "$PORTS"
cat <<EOF
    </tbody>
  </table>
  </div>

  <h3 style="margin-top:22px">Añadir puerto</h3>
EOF
if [[ -z "$LLIURES" ]]; then
	echo "<p class=\"buit\">No quedan interfaces Ethernet libres. La interfaz WAN ($(esc "${WAN_INT:-—}")) no se puede añadir al bridge.</p>"
else
	cat <<EOF
  <form method="post" action="$URL#ports" data-form-port>
    <input type="hidden" name="comand" value="configurar"><input type="hidden" name="tipus" value="bridge"><input type="hidden" name="opcio" value="guardar">
    <fieldset>
      <legend>Interfaz</legend>
      <div class="ports">
EOF
	for i in $LLIURES; do
		info="$(info_iface "$i")"; enllac="$(awk '{print $1}' <<< "$info")"
		classe="down"; [[ "$enllac" == "UP" ]] && classe="up"
		cat <<EOF
        <div class="port $classe">
          <input type="radio" name="iface" id="p-$i" value="$i" required>
          <label for="p-$i"><span class="presa" aria-hidden="true"><i></i><i></i></span><span class="port-nom">$i</span><span class="port-det">$(esc "${enllac:-—}")</span></label>
        </div>
EOF
	done
	cat <<EOF
      </div>
    </fieldset>
    <div class="camps">
      <div class="camp"><label for="p-untag">VLAN sin etiqueta</label><select id="p-untag" name="untag">$(opcions_untag 0)</select></div>
      <div class="camp">
        <label for="p-tags">VLAN etiquetadas</label>
        <input type="text" id="p-tags" name="tags" placeholder="2,5,6-8" pattern="^(0|\d{1,4}(-\d{1,4})?(,\d{1,4}(-\d{1,4})?)*)$" data-tags>
        <div class="xips">$(xips_tags nou)</div>
      </div>
    </div>
    <button type="submit" class="btn primari">Añadir al bridge</button>
  </form>
EOF
fi
cat <<EOF
</section>
EOF

# ---------------- Estat real (lectura) ----------------
if [[ -n "$BR0" ]]; then
	cat <<EOF
<details class="bloc">
  <summary><strong>Estado actual de br0 en el sistema</strong></summary>
  <pre>$(esc "$(ip -br addr show master br0 2>/dev/null; ip -br addr 2>/dev/null | grep '^br0')")

$(esc "$(bridge vlan show 2>/dev/null)")</pre>
</details>
EOF
fi

# ---------------- Diàlegs d'edició ----------------
cat <<EOF
<dialog id="dlg-vlan" aria-labelledby="dlg-vlan-t">
  <form method="post" action="$URL#vlans" data-form-vlan>
    <h2 id="dlg-vlan-t">Editar VLAN</h2>
    <p class="ajuda" id="dlg-vlan-fixa" hidden>Esta VLAN viene por defecto con el router: el VID y el nombre no se pueden cambiar.</p>
    <input type="hidden" name="comand" value="configurar"><input type="hidden" name="tipus" value="vlan"><input type="hidden" name="opcio" value="modificar">
    <div class="camps">
      <div class="camp"><label for="e-vid">VID</label><input type="number" id="e-vid" name="vid" readonly></div>
      <div class="camp"><label for="e-nom">Nombre</label><input type="text" id="e-nom" name="nom" required pattern="^[A-Za-z0-9_\-]{1,32}$"></div>
      <div class="camp"><label for="e-xarxa">Red</label><input type="text" id="e-xarxa" name="xarxa" required pattern="^(\d{1,3}\.){3}\d{1,3}/\d{1,2}$" data-xarxa></div>
      <div class="camp"><label for="e-gw">Puerta de enlace</label><input type="text" id="e-gw" name="gw" required pattern="^(\d{1,3}\.){3}\d{1,3}/\d{1,2}$" data-gw></div>
    </div>
    <div class="accions">
      <button type="button" class="btn" data-tancar>Cancelar</button>
      <button type="submit" class="btn primari">Guardar cambios</button>
    </div>
  </form>
</dialog>

<dialog id="dlg-port" aria-labelledby="dlg-port-t">
  <form method="post" action="$URL#ports" data-form-port>
    <h2 id="dlg-port-t">Editar puerto</h2>
    <input type="hidden" name="comand" value="configurar"><input type="hidden" name="tipus" value="bridge"><input type="hidden" name="opcio" value="modificar">
    <div class="camps">
      <div class="camp"><label for="e-iface">Puerto</label><input type="text" id="e-iface" name="iface" readonly></div>
      <div class="camp"><label for="e-untag">VLAN sin etiqueta</label><select id="e-untag" name="untag">$(opcions_untag 0)</select></div>
    </div>
    <div class="camp">
      <label for="e-tags">VLAN etiquetadas</label>
      <input type="text" id="e-tags" name="tags" placeholder="2,5,6-8" pattern="^(0|\d{1,4}(-\d{1,4})?(,\d{1,4}(-\d{1,4})?)*)$" data-tags>
      <div class="xips">$(xips_tags edit)</div>
    </div>
    <div class="accions">
      <button type="button" class="btn" data-tancar>Cancelar</button>
      <button type="submit" class="btn primari">Guardar cambios</button>
    </div>
  </form>
</dialog>

<script>
(function () {
  // Propone la puerta de enlace (.1) a partir de la red
  document.querySelectorAll('form[data-form-vlan]').forEach(function (f) {
    var x = f.querySelector('[data-xarxa]'), g = f.querySelector('[data-gw]');
    x.addEventListener('change', function () {
      var m = x.value.match(/^(\d+)\.(\d+)\.(\d+)\.\d+\/(\d+)$/);
      if (m && !g.value) g.value = m[1] + '.' + m[2] + '.' + m[3] + '.1/' + m[4];
    });
  });

  // Sincroniza chips de VLAN etiquetadas con el campo de texto
  document.querySelectorAll('form[data-form-port]').forEach(function (f) {
    var t = f.querySelector('[data-tags]');
    var xips = f.querySelectorAll('[data-xip]');
    function llista() { return t.value.split(',').map(function (s) { return s.trim(); }).filter(function (s) { return s && s !== '0'; }); }
    function marca() { var l = llista(); xips.forEach(function (c) { c.checked = l.indexOf(c.value) !== -1; }); }
    xips.forEach(function (c) {
      c.addEventListener('change', function () {
        var l = llista().filter(function (v) { return v !== c.value; });
        if (c.checked) l.push(c.value);
        l.sort(function (a, b) { return parseInt(a, 10) - parseInt(b, 10); });
        t.value = l.join(',');
      });
    });
    t.addEventListener('input', marca);
    f._marca = marca;
  });

  var dv = document.getElementById('dlg-vlan'), dp = document.getElementById('dlg-port');
  document.querySelectorAll('[data-editar-vlan]').forEach(function (b) {
    b.addEventListener('click', function () {
      dv.querySelector('#e-vid').value = b.dataset.vid;
      dv.querySelector('#e-nom').value = b.dataset.nom;
      var fixa = b.dataset.fixa === '1';
      dv.querySelector('#e-nom').readOnly = fixa;
      dv.querySelector('#dlg-vlan-fixa').hidden = !fixa;
      dv.querySelector('#e-xarxa').value = b.dataset.xarxa;
      dv.querySelector('#e-gw').value = b.dataset.gw;
      dv.showModal();
    });
  });
  document.querySelectorAll('[data-editar-port]').forEach(function (b) {
    b.addEventListener('click', function () {
      dp.querySelector('#e-iface').value = b.dataset.iface;
      dp.querySelector('#e-untag').value = b.dataset.untag;
      dp.querySelector('#e-tags').value = b.dataset.tags === '0' ? '' : b.dataset.tags;
      dp.querySelector('form')._marca();
      dp.showModal();
    });
  });
  document.querySelectorAll('[data-tancar]').forEach(function (b) {
    b.addEventListener('click', function () { b.closest('dialog').close(); });
  });
})();
</script>
EOF

pagina_fi grafiques
