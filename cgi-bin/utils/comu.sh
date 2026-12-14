#!/bin/bash
######################################################################
###  Llibreria comuna de la interfície web de JSBach
###  S'inclou des de cada CGI:  source "$(dirname "$0")/../utils/comu.sh"
###  Només és interfície: parla amb el servei jsbach_srv (socket /run/jsbach.sock)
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

# Socket Unix del servei jsbach_srv (root:www-data, 660)
SRV_SOCK="/run/jsbach.sock"

# srv <segons> : envia l'entrada al servei i escriu la resposta.
# Amb socat i no amb «nc -U»: a Ubuntu 26.04 Apache executa els CGI en un espai
# de noms propi (PrivateTmp...) i el perfil d'AppArmor de nc.openbsd hi bloqueja
# la connexió al socket. -t: després d'enviar l'ordre, espera la resposta sencera.
srv() {
	timeout "$1" socat -t "$1" - "UNIX-CONNECT:$SRV_SOCK" 2>/dev/null
}
URL_BASE="/jsbach"

######################################################################
###  Petició: llegim GET i POST en una sola cadena
######################################################################

DADES="$QUERY_STRING"
if [[ "$REQUEST_METHOD" == "POST" && "$CONTENT_LENGTH" =~ ^[0-9]+$ ]]; then
	read -r -n "$CONTENT_LENGTH" COS_POST
	DADES="$DADES&$COS_POST"
fi

# Les accions (comand=...) només s'accepten per POST i des d'aquesta mateixa web:
#  - un GET (un enllaç, una <img>, una redirecció) mai executa res;
#  - un POST ha de portar Origin o Referer d'aquest mateix servidor.
# Si no, s'ignora l'acció i es mostra un avís.
ORIGEN_REBUTJAT=0
if [[ "$REQUEST_METHOD" == "POST" ]]; then
	origen="${HTTP_ORIGIN:-$HTTP_REFERER}"
	host_origen="${origen#*://}"
	host_origen="${host_origen%%/*}"
	if [[ -z "$origen" || "$host_origen" != "$HTTP_HOST" ]]; then
		ORIGEN_REBUTJAT=1
	fi
elif [[ "&$DADES" == *"&comand="* ]]; then
	ORIGEN_REBUTJAT=1
fi
if [[ $ORIGEN_REBUTJAT -eq 1 ]]; then
	DADES="${QUERY_STRING//comand=/ignorat=}"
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
	echo "@${REMOTE_USER:-web} $*" | srv 60
}

SRV_PROMPT="$(echo "prompt" | srv 3)"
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

# Nom vàlid d'una còpia de seguretat: AAAAMMDD-HHMMSS[-N].tar.gz
es_nom_copia_web() { [[ "$1" =~ ^[0-9]{8}-[0-9]{6}(-[0-9]{1,3})?\.tar\.gz$ ]]; }

# error_script "<sortida>" -> línies "Error: ..." que ha retornat un script
error_script() {
	# Sense cap resposta del servei l'ordre no s'ha fet (o s'ha tallat): no és un èxit
	if [[ -z "${1//[[:space:]]/}" ]]; then
		echo "el servicio no ha devuelto ninguna respuesta (la orden no se ha completado)"
		return
	fi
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
###  Recursos estàtics i icones
######################################################################

# recurs <fitxer> -> URL del fitxer estàtic (amb la versió perquè la memòria cau s'actualitzi)
recurs() {
	echo "$URL_BASE/static/recurs.cgi?f=$1&amp;v=$(stat -c %Y "$DIR_CGI/static/$1" 2>/dev/null)"
}

# icona <nom> [classes] -> SVG en línia de Tabler Icons (static/icones/<nom>.svg)
icona() {
	local f="$DIR_CGI/static/icones/$1.svg"
	[[ -f "$f" ]] || return 0
	local svg
	svg="$(<"$f")"
	printf '%s' "${svg/<svg /<svg class=\"icon ${2:-}\" aria-hidden=\"true\" }"
}

######################################################################
###  Components HTML (Tabler)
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

# badge_viu <modul> <estat> -> insígnia que s'actualitza sola (jsbach.js)
badge_viu() {
	echo "<span data-viu-modul=\"$1\">$(badge "$2")</span>"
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
	local classe icon
	case "$1" in
	ok) classe="alert-success"; icon="circle-check" ;;
	error) classe="alert-danger"; icon="alert-circle" ;;
	*) classe="alert-info"; icon="info-circle" ;;
	esac
	echo "<div class=\"alert $classe avis $1\" role=\"status\"><div class=\"alert-icon\">$(icona "$icon" "alert-icon")</div><div>"
	echo "<h4 class=\"alert-heading\">$(esc "$2")</h4>"
	[[ -n "$3" ]] && echo "<div class=\"alert-description\">$3</div>"
	echo "</div></div>"
}

# sortida_script <text> : mostra la sortida bruta d'un script, plegada
sortida_script() {
	[[ -z "$1" ]] && return
	echo "<details class=\"sortida\"><summary>Salida del script</summary><pre>$(esc "$1")</pre></details>"
}

# grafica_trafic <interfície> <icona> <títol>
grafica_trafic() {
	[[ -z "$1" ]] && return
	cat <<EOT
  <div class="bloc">
    <h2><span>$(icona "$2") $3 <span class="mono port-rol">$(esc "$1")</span></span>
      <span class="grafica-xifres"><span class="baix">Bajada <b data-trafic-baix="$(esc "$1")">—</b></span><span class="puja">Subida <b data-trafic-puja="$(esc "$1")">—</b></span></span></h2>
    <div class="grafica" data-grafica="$(esc "$1")" role="img" aria-label="$3 en los últimos minutos"></div>
    <div class="equip-det" data-trafic-total="$(esc "$1")">&nbsp;</div>
  </div>
EOT
}

# boto_accio <url> <comand> <text> <classe> [confirmacio]
#  classe: primari | iniciar | aturar | perill | (buida)
boto_accio() {
	local conf="" classe icon=""
	[[ -n "$5" ]] && conf=" data-confirm=\"$(esc "$5")\""
	case "$4" in
	primari) classe="btn-primary" ;;
	iniciar) classe="btn-success"; icon="player-play" ;;
	aturar) classe="btn-outline-danger"; icon="player-stop" ;;
	perill) classe="btn-outline-danger"; icon="trash" ;;
	*) classe="" ;;
	esac
	cat <<EOF
<form method="post" action="$1" class="inline"$conf>
  <input type="hidden" name="comand" value="$2">
  <button type="submit" class="btn $classe">$([[ -n "$icon" ]] && icona "$icon")$3</button>
</form>
EOF
}

######################################################################
###  Estructura de pàgina
######################################################################

# pagina_inici <titol> <seccio activa: panel|wan|lan|enrutar|switchs|copies|registre>
pagina_inici() {
	local titol="$1" actiu="$2"

	echo "Content-Type: text/html; charset=utf-8"
	echo ""
	cat <<EOF
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$(esc "$titol") - $(esc "$HOSTNAME")</title>
<script>
// Tema abans de pintar res: el que es va triar o el del sistema
(function () {
  var t = null;
  try { t = localStorage.getItem('jsbach-tema'); } catch (e) {}
  if (t !== 'light' && t !== 'dark') t = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  document.documentElement.setAttribute('data-bs-theme', t);
})();
</script>
<link rel="stylesheet" href="$(recurs vendor/tabler.min.css)">
<link rel="stylesheet" href="$(recurs vendor/uPlot.min.css)">
<link rel="stylesheet" href="$(recurs jsbach.css)">
</head>
<body data-url-base="$URL_BASE">
<a class="saltar" href="#contingut">Ir al contenido</a>
<div class="page">
<aside class="navbar navbar-vertical navbar-expand-lg rail" data-bs-theme="dark">
  <div class="container-fluid">
    <button class="navbar-toggler" type="button" data-jsb-menu aria-controls="menu-jsbach" aria-expanded="false" aria-label="Abrir el menú">
      <span class="navbar-toggler-icon"></span>
    </button>
    <a class="navbar-brand marca" href="$URL_BASE/main/main.cgi">
      $(icona router "marca-icona")
      <span><span class="marca-nom">$(esc "$HOSTNAME")</span><span class="marca-sub">$(esc "${SRV_PROMPT:-servicio detenido}")</span></span>
    </a>
    <div class="collapse navbar-collapse" id="menu-jsbach">
      <ul class="navbar-nav pt-lg-3">
EOF
	nav_item() { # <clau> <url> <icona> <text>
		local cur="" act=""
		[[ "$actiu" == "$1" ]] && { cur=' aria-current="page"'; act=" active"; }
		echo "        <li class=\"nav-item$act\"><a class=\"nav-link\" href=\"$URL_BASE/$2\"$cur><span class=\"nav-link-icon\">$(icona "$3")</span><span class=\"nav-link-title\">$4</span></a></li>"
	}
	nav_item panel main/main.cgi layout-dashboard "Panel"
	nav_item wan wan/wan.cgi world "WAN"
	nav_item lan lan/lan.cgi network "LAN"
	nav_item enrutar enrutar/enrutar.cgi route "Enrutar"
	nav_item switchs switchs/switchs.cgi server-2 "Switchs"
	echo '        <li class="nav-item nav-sep"><span>Sistema</span></li>'
	nav_item copies sistema/copies.cgi archive "Copias"
	nav_item registre sistema/registre.cgi list-details "Registro"
	cat <<EOF
      </ul>
      <div class="rail-peu">
        <div class="rail-servei"><span class="led $([[ $SRV_OK -eq 1 ]] && echo on || echo off)"></span>$([[ $SRV_OK -eq 1 ]] && echo "jsbach_srv en marcha" || echo "jsbach_srv no responde")</div>
        $([[ -n "$REMOTE_USER" ]] && echo "<div class=\"rail-usuari\">$(icona user)Sesión: $(esc "$REMOTE_USER")</div>")
        <button type="button" class="btn btn-sm tema-boto" data-jsb-tema>
          <span class="tema-fosc">$(icona moon)Tema oscuro</span><span class="tema-clar">$(icona sun)Tema claro</span>
        </button>
      </div>
    </div>
  </div>
</aside>
<div class="page-wrapper">
<div class="page-body">
<main class="container-xl contingut" id="contingut">
EOF
	if [[ $ORIGEN_REBUTJAT -eq 1 ]]; then
		avis error "Acción bloqueada" "La petición no venía de un formulario de esta interfaz (otra página web, un enlace o una dirección escrita a mano) y no se ha ejecutado. Si la has enviado tú, vuelve a hacerlo desde los botones de esta interfaz."
	fi
	if [[ $SRV_OK -ne 1 ]]; then
		avis error "No hay conexión con el servicio jsbach_srv" \
			"La interfaz envía las órdenes a <code>$SRV_SOCK</code> y no obtiene respuesta. Arranca el servicio con <code>sudo systemctl start jsbach_srv</code> y recarga la página."
	fi
}

# pagina_fi [grafiques] -> tanca la pàgina i carrega el JavaScript
pagina_fi() {
	cat <<EOF
</main>
</div>
</div>
</div>
$([[ "$1" == "grafiques" ]] && echo "<script src=\"$(recurs vendor/uPlot.iife.min.js)\"></script>")
<script src="$(recurs jsbach.js)"></script>
</body>
</html>
EOF
}
