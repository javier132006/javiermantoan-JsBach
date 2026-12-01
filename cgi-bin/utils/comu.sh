#!/bin/bash
######################################################################
###  Llibreria comuna de la interfície web de JSBach
###  S'inclou des de cada CGI:  source "$(dirname "$0")/../utils/comu.sh"
###  Només és interfície: parla amb el servei jsbach_srv (socket 1234)
###  i, en mode lectura, amb la base de dades per a mostrar llistats.
######################################################################

DIR_CGI="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# A partir de bash 5.2, un "&" al text de substitució de ${var//patró/text}
# vol dir "el que ha coincidit": esc() convertiria "<" en "<lt;" i no escaparia res
shopt -u patsub_replacement 2>/dev/null

if [[ -f /usr/local/JSBach/scripts/utils/variables.conf ]]; then
	source /usr/local/JSBach/scripts/utils/variables.conf
else
	source "$DIR_CGI/../scripts/utils/variables.conf"
fi

SRV_IP="127.0.0.1"
SRV_PORT="1234"
URL_BASE="/jsbach"

######################################################################
###  Petició: llegim GET i POST en una sola cadena
######################################################################

DADES="$QUERY_STRING"
if [[ "$REQUEST_METHOD" == "POST" && -n "$CONTENT_LENGTH" ]]; then
	read -r -n "$CONTENT_LENGTH" COS_POST
	DADES="$DADES&$COS_POST"
fi

# Només s'accepten accions enviades des d'aquesta mateixa web.
# Si una altra pàgina intenta enviar un formulari aquí, s'ignora l'acció.
ORIGEN_REBUTJAT=0
if [[ "$REQUEST_METHOD" == "POST" ]]; then
	origen="${HTTP_ORIGIN:-$HTTP_REFERER}"
	if [[ -n "$origen" ]]; then
		host_origen="${origen#*://}"
		host_origen="${host_origen%%/*}"
		if [[ "$host_origen" != "$HTTP_HOST" ]]; then
			ORIGEN_REBUTJAT=1
			DADES="$QUERY_STRING"
			DADES="${DADES//comand=/ignorat=}"
		fi
	fi
fi

# param <nom>  -> valor descodificat (url-encoded) o buit
param() {
	local parts kv k v
	IFS='&' read -ra parts <<< "$DADES"
	for kv in "${parts[@]}"; do
		k="${kv%%=*}"
		[[ "$k" == "$1" ]] || continue
		[[ "$kv" == *=* ]] && v="${kv#*=}" || v=""
		v="${v//+/ }"
		printf '%b' "${v//%/\\x}"
		return 0
	done
}

# Escapa text per a HTML
esc() {
	local s="$*"
	s="${s//&/&amp;}"
	s="${s//</&lt;}"
	s="${s//>/&gt;}"
	s="${s//\"/&quot;}"
	s="${s//\'/&#39;}"
	printf '%s' "$s"
}

######################################################################
###  Comunicació amb el servei jsbach_srv
######################################################################

# ordre "<text>"  -> sortida de l'ordre
ordre() {
	# "@usuari" al davant perquè el registre sàpiga qui ha fet cada canvi
	echo "@${REMOTE_USER:-web} $*" | timeout 60 nc "$SRV_IP" "$SRV_PORT" 2>/dev/null
}

SRV_PROMPT="$(echo "prompt" | timeout 3 nc "$SRV_IP" "$SRV_PORT" 2>/dev/null)"
if [[ -n "$SRV_PROMPT" ]]; then SRV_OK=1; else SRV_OK=0; fi

# estat_de <modul> -> "ACTIVAT" | "DESACTIVAT" | "DESCONEGUT" | "SENSE_SERVEI"
estat_de() {
	local sortida primera
	[[ $SRV_OK -eq 1 ]] || { echo "SENSE_SERVEI"; return; }
	sortida="$(ordre "$1 estat")"
	primera="$(echo "$sortida" | head -n1 | tr -d '[:space:]')"
	case "$primera" in
	"$ACTIVAT" | "$DESACTIVAT") echo "$primera" ;;
	*) echo "DESCONEGUT" ;;
	esac
}

# motiu_de "<sortida estat>" -> segona línia (motiu)
motiu_de() {
	echo "$1" | sed -n '2,$p'
}

######################################################################
###  Validacions (abans d'enviar res al servei)
###  Són les mateixes que fan servir els scripts: scripts/utils/utils
###  (es_ip, es_cidr, es_vid, es_nom, es_iface, existeix_iface, es_tags,
###   es_xarxa, es_host_de, xarxes_solapen, es_vlan_fixa...)
######################################################################

source "$DIR_SCRIPTS/utils/utils"

# error_script "<sortida>" -> línies "Error: ..." que ha retornat un script
error_script() {
	echo "$1" | sed -n 's/^Error: *//p'
}

# avis_ordre <sortida> <titol ok> <detall ok> <titol error>
# Avís segons si el script ha retornat "Error: ..." o no, més la sortida plegada
avis_ordre() {
	local motiu
	motiu="$(error_script "$1")"
	if [[ -n "$motiu" ]]; then
		avis error "$4" "$(esc "$motiu")"
	else
		avis info "$2" "$3"
	fi
	sortida_script "$1"
}

# ports_inexistents -> interfícies de bridge_ports que no existeixen en aquest equip
ports_inexistents() {
	local i
	for i in $(bd "SELECT interface FROM bridge_ports ORDER BY interface;"); do
		existeix_iface "$i" || printf '%s ' "$i"
	done
}

######################################################################
###  Lectura de la base de dades (només lectura)
######################################################################

bd() {
	sqlite3 -readonly -separator '|' "$DIR_BD/$BD" "$1" 2>/dev/null
}

######################################################################
###  Informació d'interfícies (només lectura)
######################################################################

# info_iface <nom> -> "ESTAT adreces..."
info_iface() {
	ip -br addr show dev "$1" 2>/dev/null | awk '{ $1=""; sub(/^ /,""); print }'
}

######################################################################
###  Components HTML
######################################################################

# badge <estat>
badge() {
	case "$1" in
	ACTIVAT) echo '<span class="badge on"><i class="led"></i>Activo</span>' ;;
	DESACTIVAT) echo '<span class="badge off"><i class="led"></i>Detenido</span>' ;;
	SENSE_SERVEI) echo '<span class="badge na"><i class="led"></i>Sin servicio</span>' ;;
	*) echo '<span class="badge na"><i class="led"></i>Sin estado</span>' ;;
	esac
}

# led_class <estat> -> on | off | na
led_class() {
	case "$1" in
	ACTIVAT) echo on ;;
	DESACTIVAT) echo off ;;
	*) echo na ;;
	esac
}

# avis <tipus ok|error|info> <titol> [detall]
avis() {
	echo "<div class=\"avis $1\" role=\"status\"><strong>$(esc "$2")</strong>"
	[[ -n "$3" ]] && echo "<p>$3</p>"
	echo "</div>"
}

# sortida_script <text> : mostra la sortida bruta d'un script, plegada
sortida_script() {
	[[ -z "$1" ]] && return
	echo "<details class=\"sortida\"><summary>Salida del script</summary><pre>$(esc "$1")</pre></details>"
}

# boto_accio <url> <comand> <text> <classe> [confirmacio]
boto_accio() {
	local conf=""
	[[ -n "$5" ]] && conf=" data-confirm=\"$(esc "$5")\""
	cat <<EOF
<form method="post" action="$1" class="inline"$conf>
  <input type="hidden" name="comand" value="$2">
  <button type="submit" class="btn $4">$3</button>
</form>
EOF
}

######################################################################
###  Estructura de pàgina
######################################################################

# pagina_inici <titol> <seccio activa: panel|wan|lan|enrutar>
pagina_inici() {
	local titol="$1" actiu="$2"
	local e_wan e_enr

	echo "Content-Type: text/html; charset=utf-8"
	echo ""
	cat <<EOF
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$(esc "$titol") - $(esc "$HOSTNAME")</title>
EOF
	cat "$DIR_CGI/utils/styles.css"
	cat <<EOF
</head>
<body class="app">
<a class="saltar" href="#contingut">Ir al contenido</a>
<aside class="rail">
  <a class="marca" href="$URL_BASE/main/main.cgi">
    <span class="marca-nom">$(esc "$HOSTNAME")</span>
    <span class="marca-sub">$(esc "${SRV_PROMPT:-servicio detenido}")</span>
  </a>
  <nav aria-label="Secciones">
EOF
	nav_item() {
		local cur=""
		[[ "$actiu" == "$1" ]] && cur=' aria-current="page"'
		echo "    <a href=\"$URL_BASE/$2\"$cur>$3</a>"
	}
	nav_item panel main/main.cgi "Panel"
	nav_item wan wan/wan.cgi "WAN"
	nav_item lan lan/lan.cgi "LAN"
	nav_item enrutar enrutar/enrutar.cgi "Enrutar"
	nav_item switch switch/switchs.cgi "Switchs"
	echo '    <span class="nav-sep" aria-hidden="true"></span>'
	nav_item copies sistema/copies.cgi "Copias"
	nav_item registre sistema/registre.cgi "Registro"
	cat <<EOF
  </nav>
  <div class="rail-peu">
    <span class="led $([[ $SRV_OK -eq 1 ]] && echo on || echo off)"></span>
    $([[ $SRV_OK -eq 1 ]] && echo "jsbach_srv en marcha" || echo "jsbach_srv no responde")
  </div>
  $([[ -n "$REMOTE_USER" ]] && echo "<div class=\"rail-peu rail-usuari\">Sesión: $(esc "$REMOTE_USER")</div>")
</aside>
<main id="contingut" class="contingut">
EOF
	if [[ $ORIGEN_REBUTJAT -eq 1 ]]; then
		avis error "Acción bloqueada" "La petición venía de otra página web y no se ha ejecutado. Si la has enviado tú, vuelve a hacerlo desde esta interfaz."
	fi
	if [[ $SRV_OK -ne 1 ]]; then
		avis error "No hay conexión con el servicio jsbach_srv" \
			"La interfaz envía las órdenes a <code>$SRV_IP:$SRV_PORT</code> y no obtiene respuesta. Arranca el servicio con <code>sudo systemctl start jsbach_srv</code> y recarga la página."
	fi
}

pagina_fi() {
	cat <<'EOF'
</main>
<script>
// Confirmació d'accions delicades i estat "executant" als botons
document.querySelectorAll('form').forEach(function (f) {
  f.addEventListener('submit', function (ev) {
    var msg = f.getAttribute('data-confirm');
    if (msg && !window.confirm(msg)) { ev.preventDefault(); return; }
    var b = ev.submitter || f.querySelector('button[type=submit]');
    if (b) {
      b.disabled = true;
      b.classList.add('executant');
      b.setAttribute('data-text', b.textContent);
      b.textContent = 'Ejecutando…';
    }
  });
});
// Si es torna enrere amb la memòria cau, restaurar botons
window.addEventListener('pageshow', function () {
  document.querySelectorAll('button.executant').forEach(function (b) {
    b.disabled = false; b.classList.remove('executant');
    b.textContent = b.getAttribute('data-text');
  });
});
</script>
</body>
</html>
EOF
}
