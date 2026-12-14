#!/bin/bash
######################################################################
###  Switchs: llista, alta, edició, esborrat i còpia de la configuració
###  Tot passa per les ordres "switchs ..." del servei jsbach_srv.
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/switchs/switchs.cgi"
comand="$(param comand)"
nom="$(param nom)"
RESULTAT=""

# Treu les línies de depuració «fnc_...» de la sortida d'un script
neta() { echo "$1" | grep -v '^fnc_'; }

# Mateixos caràcters que accepta el script (SW_CRED_OK a scripts/switchs/switchs_config)
SW_CRED_OK='^[A-Za-z0-9._@#%+!:,-]+$'
# cred_valida <usuari> <pass> <enable>  (buit o "-" = sense valor; pass buida = es manté)
cred_valida() {
	local v
	for v in "$@"; do
		[[ -z "$v" || "$v" == "-" ]] && continue
		[[ "$v" =~ $SW_CRED_OK ]] || return 1
	done
}

# resultat_ordre <sortida> <titol ok> <titol error>
resultat_ordre() {
	local motiu net
	net="$(neta "$1")"
	motiu="$(error_script "$net")"
	if [[ -n "$motiu" ]]; then
		RESULTAT="$(avis error "$3" "$(esc "$motiu")")"
	else
		RESULTAT="$(avis ok "$2" "$(esc "$(echo "$net" | head -n3)")")"
	fi
	RESULTAT+="$(sortida_script "$net")"
}

if [[ $SRV_OK -eq 1 && -n "$comand" ]]; then
	case "$comand" in
	guardar | editar)
		ip="$(param ip)"; tipus="$(param tipus)"; cred="$(param cred)"
		usuari="$(param usuari)"; pass="$(param pass)"; enable="$(param enable)"
		[[ -z "$usuari" ]] && usuari="-"
		[[ -z "$enable" ]] && enable="-"
		[[ "$tipus" =~ ^(tplink|cisco)$ ]] || tipus="tplink"
		if ! es_nom "$nom"; then
			RESULTAT="$(avis error "Nombre no válido" "Solo letras, números, _ y -")"
		elif ! es_ip "$ip"; then
			RESULTAT="$(avis error "IP no válida" "Ejemplo: 10.0.1.2")"
		elif [[ "$cred" == "propies" ]] && ! cred_valida "$usuari" "$pass" "$enable"; then
			# La orden viaja como una línea separada por espacios: un espacio partiría el valor en dos
			RESULTAT="$(avis error "Credenciales no válidas" "Usuario y contraseñas: solo letras, números y . _ @ # % + ! : , - (sin espacios)")"
		else
			if [[ "$cred" == "propies" ]]; then
				[[ "$comand" == "editar" && -z "$pass" ]] && pass="="
				args="propies $usuari ${pass:--} $enable"
			else
				args="$([[ "$comand" == "editar" ]] && echo mantenir || echo defecte)"
			fi
			SORTIDA="$(ordre "switchs configurar $comand $nom $ip $tipus $args")"
			resultat_ordre "$SORTIDA" "Switch $nom guardado" "No se ha guardado el switch"
		fi
		;;
	esborrar)
		SORTIDA="$(ordre "switchs configurar esborrar $nom")"
		resultat_ordre "$SORTIDA" "Switch $nom eliminado" "No se ha eliminado el switch"
		;;
	salvar_conf)
		SORTIDA="$(ordre "switchs configurar salvar_conf $nom")"
		resultat_ordre "$SORTIDA" "Configuración de $nom guardada en JSBach" "No se ha podido guardar la configuración"
		;;
	enviar_conf)
		SORTIDA="$(ordre "switchs configurar enviar_conf $nom")"
		resultat_ordre "$SORTIDA" "Configuración enviada a $nom" "No se ha podido enviar la configuración"
		;;
	carregar)
		dades="$(param dades)"
		if [[ -z "$dades" ]]; then
			RESULTAT="$(avis error "No se ha elegido ningún fichero" "")"
		else
			SORTIDA="$(ordre "switchs configurar carregar $nom $dades")"
			resultat_ordre "$SORTIDA" "Fichero cargado para $nom" "No se ha cargado el fichero"
		fi
		;;
	esac
fi

declare -A ESTAT
LLISTA=""
if [[ $SRV_OK -eq 1 ]]; then
	while IFS='|' read -r n _ e; do
		[[ -n "$n" && -n "$e" ]] && ESTAT[$n]="$e"
	done <<< "$(ordre "switchs estat" | grep '|')"
	LLISTA="$(ordre "switchs configurar mostrar" | grep '|')"
fi

pagina_inici "Switchs" switchs

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Switchs</h1>
    <p>Switchs TP-Link (y Cisco) por telnet. La configuración se guarda en JSBach y se envía al switch por TFTP (<code>/srv/tftp</code>, IP 10.0.1.1).</p>
  </div>
</header>
$RESULTAT
<section class="bloc">
  <h2>Switchs</h2>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Nombre</th><th>IP</th><th>Estado</th><th>Tipo</th><th>Credenciales</th><th>Configuración guardada</th><th>Acciones</th></tr></thead>
    <tbody>
EOF
[[ -z "$LLISTA" ]] && echo '<tr><td colspan="7" class="buit">Todavía no hay switchs. Añade el primero con el formulario de abajo.</td></tr>'
while IFS='|' read -r n ip data cred usuari tipus; do
	es_nom "$n" || continue
	if [[ "${ESTAT[$n]}" == "actiu" ]]; then est="$(badge ACTIVAT)"; else est="$(badge DESACTIVAT)"; fi
	[[ "$cred" == "propies" ]] && cr="propias ($(esc "$usuari"))" || cr="por defecto"
	dl=""
	[[ "$data" != "cap" ]] && dl="<a class=\"btn btn-sm\" href=\"$URL_BASE/switchs/descarregar.cgi?nom=$n\">Descargar</a>"
	cat <<EOT
      <tr>
        <td class="nowrap"><strong>$(esc "$n")</strong></td>
        <td class="mono">$(esc "$ip")</td>
        <td>$est</td>
        <td>$(esc "$tipus")</td>
        <td>$cr</td>
        <td>$([[ "$data" == "cap" ]] && echo "ninguna" || esc "$data")</td>
        <td class="nowrap">
          <form method="post" action="$URL" class="inline" data-confirm="¿Guardar la configuración actual de $(esc "$n") en JSBach?"><input type="hidden" name="comand" value="salvar_conf"><input type="hidden" name="nom" value="$(esc "$n")"><button class="btn btn-sm" type="submit">Salvar conf</button></form>
          <form method="post" action="$URL" class="inline" data-confirm="¿Enviar a $(esc "$n") la configuración guardada? El switch tendrá que reiniciarse para aplicarla."><input type="hidden" name="comand" value="enviar_conf"><input type="hidden" name="nom" value="$(esc "$n")"><button class="btn btn-sm" type="submit">Enviar conf</button></form>
          $dl
          <form method="post" action="$URL" class="inline" data-confirm="¿Eliminar el switch $(esc "$n") de la lista?"><input type="hidden" name="comand" value="esborrar"><input type="hidden" name="nom" value="$(esc "$n")"><button class="btn btn-sm btn-outline-danger" type="submit">Eliminar</button></form>
        </td>
      </tr>
EOT
done <<< "$LLISTA"
cat <<EOF
    </tbody>
  </table>
  </div>
</section>

<section class="bloc" id="nou">
  <h2>Añadir o editar un switch</h2>
  <p class="ajuda">Para editar uno que ya existe, escribe su mismo nombre. Con credenciales «por defecto» se usan las de <code>scripts/switchs/switchs.conf</code>. Al editar con credenciales propias, deja la contraseña vacía para mantener la actual. La IP tiene que ser de una red de la LAN.</p>
  <form method="post" action="$URL#nou">
    <div class="camps">
      <div class="camp"><label for="f-nom">Nombre</label><input type="text" id="f-nom" name="nom" required pattern="^[A-Za-z0-9_\-]{1,32}$" placeholder="sw-aula1"></div>
      <div class="camp"><label for="f-ip">IP</label><input type="text" id="f-ip" name="ip" required pattern="^(\d{1,3}\.){3}\d{1,3}$" placeholder="10.0.1.2" inputmode="decimal"></div>
      <div class="camp"><label for="f-tipus">Tipo</label><select id="f-tipus" name="tipus"><option value="tplink">TP-Link</option><option value="cisco">Cisco</option></select></div>
      <div class="camp"><label for="f-cred">Credenciales</label><select id="f-cred" name="cred"><option value="defecte">Por defecto</option><option value="propies">Propias</option></select></div>
      <div class="camp"><label for="f-usuari">Usuario</label><input type="text" id="f-usuari" name="usuari" placeholder="admin"></div>
      <div class="camp"><label for="f-pass">Contraseña</label><input type="password" id="f-pass" name="pass" autocomplete="new-password"></div>
      <div class="camp"><label for="f-enable">Contraseña enable</label><input type="password" id="f-enable" name="enable" autocomplete="new-password"></div>
    </div>
    <button type="submit" name="comand" value="guardar" class="btn primari">Añadir</button>
    <button type="submit" name="comand" value="editar" class="btn">Editar</button>
  </form>
</section>

<section class="bloc" id="carregar">
  <h2>Cargar un fichero de configuración</h2>
  <p class="ajuda">Sube un fichero de configuración como la configuración guardada de un switch (máximo 384 KB). Después se aplica con «Enviar conf».</p>
  <form method="post" action="$URL#carregar" id="form-carregar">
    <input type="hidden" name="comand" value="carregar">
    <input type="hidden" name="dades" id="c-dades">
    <div class="camps">
      <div class="camp"><label for="c-nom">Switch</label><input type="text" id="c-nom" name="nom" required pattern="^[A-Za-z0-9_\-]{1,32}$"></div>
      <div class="camp"><label for="c-fitxer">Fichero</label><input type="file" id="c-fitxer" required></div>
    </div>
    <button type="submit" class="btn primari">Cargar</button>
  </form>
  <script>
  document.getElementById('form-carregar').addEventListener('submit', function (e) {
    var f = document.getElementById('c-fitxer').files[0], form = this;
    if (document.getElementById('c-dades').value) return;
    e.preventDefault();
    if (!f || f.size > 393216) { alert('Elige un fichero de 384 KB como máximo'); return; }
    var r = new FileReader();
    r.onload = function () {
      document.getElementById('c-dades').value = r.result.split(',')[1] || '';
      form.submit();
    };
    r.readAsDataURL(f);
  });
  </script>
</section>
EOF

pagina_fi
