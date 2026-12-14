#!/bin/bash
# Prova de JSBach de cap a cap en un Ubuntu d'un sol ús (p. ex. GitHub Actions).
# NOMÉS PER A PROVES: instal·la JSBach, crea una xarxa virtual amb espais de noms
# i switchs simulats (tests/fakeswitch.py), i fa servir la web, el servei i la consola.
#
#   sudo tests/prova_completa.sh            (des de l'arrel del repositori)
#   PROVA_NM=1  -> instal·la també NetworkManager per comprovar que JSBach l'atura
#
# No toca la targeta per on l'equip té Internet: la WAN de prova és una veth (wan0)
# connectada a un "proveïdor" simulat sense ruta per defecte ni DNS.
# ATENCIÓ: no executar-ho en un equip de debò (instal·la paquets i canvia la xarxa).

set -u
[[ $EUID -eq 0 ]] || { echo "Cal executar-ho com a root"; exit 1; }

REPO="$(cd "$(dirname "$0")/.." && pwd)"
J=/usr/local/JSBach
PW="Prova-$(head -c 6 /dev/urandom | od -An -tx1 | tr -d ' \n')"
W="http://127.0.0.1:8080"
TMP="$(mktemp -d /tmp/prova-jsbach.XXXX)"
SWDIR="$TMP/switchs"
OK=0; KO=0; FALLADES=()

######################################################################
###  Utilitats
######################################################################
passa() { OK=$((OK + 1)); echo "  ✅ $1"; }
falla() { KO=$((KO + 1)); FALLADES+=("$1"); echo "  ❌ $1"; [[ -n "${2:-}" ]] && echo "$2" | sed 's/^/       | /' | head -n 40; }
comprova() { # <descripció> <ordre...>: passa si l'ordre acaba bé
	local d=$1; shift
	if "$@" >/dev/null 2>&1; then passa "$d"; else falla "$d"; fi
}
conte() { # <descripció> <text> <patró grep -E>
	if grep -qE -- "$3" <<< "$2"; then passa "$1"; else falla "$1 (no hi ha /$3/)" "$2"; fi
}
no_conte() {
	if grep -qE -- "$3" <<< "$2"; then falla "$1 (hi ha /$3/)" "$(grep -E -- "$3" <<< "$2")"; else passa "$1"; fi
}
seccio() { echo; echo "=== $1"; }
espera() { # <segons> <ordre...>: repeteix fins que acabi bé
	local t=$1 i; shift
	for ((i = 0; i < t * 2; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.5; done
	return 1
}

# Servei pel socket (com ho fa la web)
srv() { printf '@proves %s\n' "$*" | timeout 180 socat -t 180 - UNIX-CONNECT:/run/jsbach.sock; }
# Web
web_get() { curl -s -m 120 -u "admin:$PW" "$W$1"; }
web_post() { # <ruta> <camp=valor | camp@fitxer>...
	local ruta=$1 a=(); shift
	for c in "$@"; do a+=(--data-urlencode "$c"); done
	curl -s -m 180 -u "admin:$PW" -H "Origin: $W" "${a[@]}" "$W$ruta"
}
codi_http() { curl -s -m 10 -o /dev/null -w '%{http_code}' "$@"; }
ns() { local n=$1; shift; ip netns exec "$n" "$@"; }
ip_wan0() { ip -4 -o addr show dev wan0 | awk '{print $4}' | cut -d/ -f1 | head -n1; }

######################################################################
seccio "Preparació"
######################################################################
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null
apt-get install -y -qq dnsmasq-base openssh-server curl python3 iproute2 >/dev/null 2>&1
if [[ "${PROVA_NM:-}" == "1" ]]; then
	# NetworkManager no ha de tocar la targeta per on parla el runner
	mkdir -p /etc/NetworkManager/conf.d
	printf '[keyfile]\nunmanaged-devices=interface-name:eth*;interface-name:en*;interface-name:docker*\n' \
		> /etc/NetworkManager/conf.d/99-prova.conf
	apt-get install -y -qq network-manager >/dev/null 2>&1
	systemctl enable --now NetworkManager >/dev/null 2>&1
	comprova "NetworkManager instal·lat i en marxa abans d'instal·lar JSBach" systemctl is-active NetworkManager
fi
cp -a /etc/resolv.conf "$TMP/resolv.conf" 2>/dev/null
echo "Sistema: $(. /etc/os-release; echo "$PRETTY_NAME"), bash $BASH_VERSION, $(apache2 -v 2>/dev/null | head -n1)"

######################################################################
seccio "Instal·lació"
######################################################################
printf '%s\n' "$PW" > "$TMP/pw"; chmod 600 "$TMP/pw"
SORT="$(cd "$REPO/install" && JSBACH_WEB_PASSWORD_FILE="$TMP/pw" ./install_jsb 2>&1)"; RC=$?
echo "$SORT" > "$TMP/instal.log"
[[ $RC -eq 0 ]] && passa "install_jsb acaba bé" || falla "install_jsb acaba bé (codi $RC)" "$(tail -n 30 <<< "$SORT")"
conte "l'instal·lador mostra el resum WAN/LAN" "$SORT" "Revisa-ho a la web"
for s in jsbach_srv apache2 tftpd-hpa; do comprova "servei $s actiu" systemctl is-active "$s"; done
comprova "jsbach_arrencada habilitat" systemctl is-enabled jsbach_arrencada
comprova "socket /run/jsbach.sock root:www-data 660" test "$(stat -c '%U:%G %a' /run/jsbach.sock)" == "root:www-data 660"
comprova "fitxers de JSBach de root i no escrivibles per altres" test -z "$(find "$J" \( ! -user root -o -perm -o+w \) -print -quit)"
comprova "llista de switchs 600" test "$(stat -c %a "$J/scripts/switchs/llista")" == "600"
comprova "sysctl ip_nonlocal_bind" test "$(sysctl -n net.ipv4.ip_nonlocal_bind)" == "1"
comprova "web 000-default desactivada" test ! -e /etc/apache2/sites-enabled/000-default.conf
if [[ "${PROVA_NM:-}" == "1" ]]; then
	comprova "NetworkManager desactivat en arrencar" bash -c '! systemctl is-enabled --quiet NetworkManager'
	comprova "NetworkManager encara en marxa (s'atura en iniciar WAN/LAN)" systemctl is-active NetworkManager
fi
SORT="$("$REPO/install/install_jsb" -z 2>&1)"; RC=$?
[[ $RC -ne 0 ]] && passa "opció desconeguda -> codi d'error" || falla "opció desconeguda -> codi d'error"
comprova "install_jsb -h" "$REPO/install/install_jsb" -h

######################################################################
seccio "Xarxa de prova (espais de noms)"
######################################################################
# Proveïdor: isp0 192.0.2.1 amb DHCP (sense ruta per defecte ni DNS) i un servidor web
ip netns add isp
ip link add wan0 type veth peer name isp0 netns isp
ns isp ip addr add 192.0.2.1/24 dev isp0
ns isp ip link set isp0 up; ns isp ip link set lo up; ip link set wan0 up
ns isp dnsmasq --interface=isp0 --bind-interfaces --port=0 --dhcp-range=192.0.2.50,192.0.2.99,255.255.255.0,1h \
	--dhcp-option=3 --dhcp-option=6 --dhcp-leasefile="$TMP/leases" --pid-file="$TMP/dnsmasq.pid"
cat > "$TMP/qui.py" <<'EOF'
import http.server
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(self.client_address[0].encode())
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("192.0.2.1", 8000), H).serve_forever()
EOF
ns isp python3 "$TMP/qui.py" & PID_WEB_ISP=$!

# LAN: lan1 (VLAN 1 sense etiqueta) -> PC i switchs; lan2 (VLAN 2 etiquetada) -> PC de la DMZ
ip netns add lanpc
ip link add lan1 type veth peer name pc0 netns lanpc
for a in 10.0.1.10 10.0.1.2 10.0.1.3 10.0.1.4; do ns lanpc ip addr add $a/24 dev pc0; done
ns lanpc ip link set pc0 up; ns lanpc ip link set lo up
ns lanpc ip route add default via 10.0.1.1 2>/dev/null || true
ip netns add pc2
ip link add lan2 type veth peer name pc2e netns pc2
ns pc2 ip link set pc2e up; ns pc2 ip link set lo up
ns pc2 ip link add link pc2e name pc2e.2 type vlan id 2
ns pc2 ip addr add 10.0.2.10/24 dev pc2e.2; ns pc2 ip link set pc2e.2 up
ns pc2 ip route add default via 10.0.2.1 2>/dev/null || true
ip link set lan1 up; ip link set lan2 up
ns lanpc ip route add default via 10.0.1.1 2>/dev/null; ns pc2 ip route add default via 10.0.2.1 2>/dev/null

# Switchs simulats: TP-Link, TP-Link que afegeix .cfg al nom TFTP, Cisco
mkdir -p "$SWDIR"
ns lanpc python3 "$REPO/tests/fakeswitch.py" serve 10.0.1.2 tplink "$SWDIR" & PIDS_SW=($!)
ns lanpc python3 "$REPO/tests/fakeswitch.py" serve 10.0.1.3 tplink-cfg "$SWDIR" & PIDS_SW+=($!)
ns lanpc python3 "$REPO/tests/fakeswitch.py" serve 10.0.1.4 cisco "$SWDIR" & PIDS_SW+=($!)
sleep 1
comprova "xarxa de prova creada" ip link show wan0

# SSH per a les proves de la protecció (clau d'un sol ús per a l'usuari de prova)
USR_SSH="${SUDO_USER:-runner}"; id "$USR_SSH" >/dev/null 2>&1 || USR_SSH=root
ssh-keygen -q -t ed25519 -N '' -f "$TMP/clau"
HOME_SSH="$(getent passwd "$USR_SSH" | cut -d: -f6)"
install -d -m 700 -o "$USR_SSH" "$HOME_SSH/.ssh"
cat "$TMP/clau.pub" >> "$HOME_SSH/.ssh/authorized_keys"
chown "$USR_SSH" "$HOME_SSH/.ssh/authorized_keys"; chmod 600 "$HOME_SSH/.ssh/authorized_keys"
systemctl start ssh 2>/dev/null || systemctl start ssh.socket 2>/dev/null
ssh_obre() { # <ns> <ip>: deixa una sessió SSH oberta
	ns "$1" ssh -q -i "$TMP/clau" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes \
		"$USR_SSH@$2" sleep 600 & PID_SSH=$!
	espera 15 bash -c "ss -tnH state established '( sport = :22 )' | grep -q '$2:22'"
}
ssh_tanca() {
	kill "$PID_SSH" 2>/dev/null; wait "$PID_SSH" 2>/dev/null
	espera 15 bash -c "! ss -tnH state established '( sport = :22 )' | grep -q ."
}

######################################################################
seccio "Web: pàgines, servei i CSRF"
######################################################################
comprova "sense contrasenya -> 401" test "$(codi_http "$W/jsbach/main/main.cgi")" == "401"
for p in main/main.cgi wan/wan.cgi lan/lan.cgi enrutar/enrutar.cgi switchs/switchs.cgi sistema/copies.cgi sistema/registre.cgi model/model.cgi; do
	PAG="$(web_get "/jsbach/$p")"
	if [[ -n "$PAG" ]] && ! grep -q "No hay conexión con el servicio" <<< "$PAG"; then
		passa "pàgina $p (parla amb el servei)"
	else
		falla "pàgina $p (parla amb el servei)" "$(head -c 600 <<< "$PAG")"
	fi
done
JSON="$(web_get /jsbach/api/estat.cgi)"
if python3 -c 'import json,sys; d=json.loads(sys.argv[1]); s=d["sistema"]; assert s["cpu"] is not None and s["mem_total"] and s["uptime"], s' "$JSON" 2>"$TMP/json.err"; then
	passa "API del panel: JSON vàlid amb CPU, memòria i temps encès"
else
	falla "API del panel: JSON vàlid amb CPU, memòria i temps encès" "$JSON $(cat "$TMP/json.err")"
fi
comprova "fitxers .sh/.conf no es serveixen" test "$(codi_http -u "admin:$PW" "$W/jsbach/utils/comu.sh")" == "403"

######################################################################
seccio "Configuració per la web"
######################################################################
SORT="$(web_post /jsbach/wan/wan.cgi comand=configurar mode=dhcp int=wan0)"
conte "WAN configurada per DHCP a wan0" "$(srv wan configurar mostrar parametres)" "dhcp wan0"
# L'instal·lador pot haver posat al bridge targetes físiques: es treuen
for p in $(srv lan configurar bridge mostrar | awk 'NR>0 {print $1}' | grep -E '^[a-z]' | grep -vE '^(lan1|lan2)$'); do
	srv lan configurar bridge esborrar "$p" >/dev/null
done
web_post /jsbach/lan/lan.cgi comand=configurar tipus=bridge opcio=guardar iface=lan1 untag=1 tags=0 >/dev/null
web_post /jsbach/lan/lan.cgi comand=configurar tipus=bridge opcio=guardar iface=lan2 untag=0 tags=2 >/dev/null
PORTS="$(sqlite3 "$J/scripts/bd/jsbach.db" "SELECT interface||':'||vlan_untag||':'||vlans_tag FROM bridge_ports ORDER BY 1;")"
conte "ports del bridge desats (lan1 VLAN1, lan2 etiquetada 2)" "$PORTS" "lan1:1:0"
conte "  ... i lan2" "$PORTS" "lan2:0:2"
SORT="$(srv lan configurar vlan mostrar '*')"
conte "un * no s'expandeix com a noms de fitxers" "$SORT" "VID '\*' no és vàlid"
SORT="$(web_post /jsbach/lan/lan.cgi comand=configurar tipus=bridge opcio=guardar iface=wan0 untag=1 tags=0)"
no_conte "la WAN no es pot posar al bridge" "$(srv lan configurar bridge mostrar)" "^wan0"

######################################################################
seccio "Protecció SSH (N6)"
######################################################################
ip addr add 192.0.2.2/24 dev wan0
ssh_obre isp 192.0.2.2 && passa "sessió SSH oberta per wan0" || falla "sessió SSH oberta per wan0"
SORT="$(srv wan iniciar)"
conte "wan iniciar es nega amb SSH per la WAN" "$SORT" "sessió SSH per wan0"
comprova "  ... i no ha tocat res" test ! -f /run/jsbach/wan.aplicada -a -z "$(pgrep -f 'dhcpcd.*wan0')"
ssh_tanca; ip addr del 192.0.2.2/24 dev wan0

ip addr add 10.9.9.1/24 dev lan1; ns lanpc ip addr add 10.9.9.2/24 dev pc0
ssh_obre lanpc 10.9.9.1 && passa "sessió SSH oberta per lan1"  || falla "sessió SSH oberta per lan1"
SORT="$(srv lan iniciar)"
conte "lan iniciar es nega amb SSH per un port del bridge" "$SORT" "sessió SSH per lan1"
comprova "  ... i no ha creat br0" test ! -e /sys/class/net/br0
SORT="$(srv lan iniciar forcar)"
conte "lan iniciar forcar ho fa igualment" "$SORT" "LAN iniciada"
ssh_tanca; ip addr del 10.9.9.1/24 dev lan1 2>/dev/null; ns lanpc ip addr del 10.9.9.2/24 dev pc0
SORT="$(web_post /jsbach/lan/lan.cgi comand=aturar)"
comprova "LAN aturada per la web" test ! -e /sys/class/net/br0

######################################################################
seccio "Iniciar WAN, LAN i Enrutar per la web"
######################################################################
SORT="$(web_post /jsbach/wan/wan.cgi comand=iniciar)"
no_conte "WAN iniciada sense error" "$SORT" "No se ha iniciado la WAN"
espera 30 bash -c '[ -n "$(ip -4 -o addr show dev wan0)" ]' && passa "wan0 té IP per DHCP: $(ip_wan0)" || falla "wan0 té IP per DHCP" "$(ip a show wan0; journalctl -u jsbach_srv -n 30 --no-pager)"
conte "només IPv4 a dhcpcd (-4)" "$(pgrep -af dhcpcd)" "wan0 \[ip4\]"
comprova "tallafocs WAN (JSBACH_WAN_IN) actiu" iptables -C INPUT -j JSBACH_WAN_IN
# El proveïdor simulat no dona DNS (no es pot tocar el DNS del runner): l'únic motiu acceptat és el DNS
conte "estat WAN actiu (o només falta el DNS, que la prova no dona)" "$(srv wan estat)" "^ACTIVAT|servidor DNS"
comprova "la web no és accessible des de la WAN" test "$(ns isp curl -s -m 5 -o /dev/null -w '%{http_code}' "http://$(ip_wan0):8080/")" == "000"
comprova "el runner continua tenint la seva ruta per defecte" ip route show default

SORT="$(web_post /jsbach/lan/lan.cgi comand=iniciar)"
no_conte "LAN iniciada sense error" "$SORT" "No se ha iniciado la LAN"
comprova "br0.1 amb 10.0.1.1" bash -c 'ip -4 a show br0.1 | grep -q 10.0.1.1/24'
comprova "br0.2 amb 10.0.2.1" bash -c 'ip -4 a show br0.2 | grep -q 10.0.2.1/24'
conte "lan1: VLAN 1 sense etiqueta" "$(bridge vlan show dev lan1)" "1 PVID.*Egress Untagged"
conte "lan2: VLAN 2 etiquetada" "$(bridge vlan show dev lan2)" "\b2\b"
comprova "PC de la VLAN 1 arriba al router" ns lanpc ping -c 1 -W 2 10.0.1.1
comprova "PC de la VLAN 2 (etiquetada) arriba al router" ns pc2 ping -c 1 -W 2 10.0.2.1
comprova "web des de la LAN (10.0.1.1:8080)" test "$(ns lanpc curl -s -m 5 -o /dev/null -w '%{http_code}' -u "admin:$PW" http://10.0.1.1:8080/jsbach/main/main.cgi)" == "200"
CODI80="$(ns lanpc curl -s -m 5 -o /dev/null -w '%{http_code}' http://10.0.1.1/)"
[[ "$CODI80" == "000" ]] && passa "port 80 de la LAN tancat (sense pàgina per defecte)" || falla "port 80 de la LAN tancat (sense pàgina per defecte)" "codi $CODI80; $(grep -n Listen /etc/apache2/ports.conf)"
comprova "tftpd escolta a 10.0.1.1:69" bash -c 'ss -ulnH | grep -q "10.0.1.1:69"'

comprova "sense Enrutar, la LAN no surt" bash -c "! ip netns exec lanpc curl -s -m 3 http://192.0.2.1:8000/"
SORT="$(web_post /jsbach/enrutar/enrutar.cgi comand=iniciar)"
VIST="$(ns lanpc curl -s -m 5 http://192.0.2.1:8000/)"
[[ -n "$VIST" && "$VIST" == "$(ip_wan0)" ]] && passa "VLAN 1 surt per la WAN amb NAT (es veu $VIST)" || falla "VLAN 1 surt per la WAN amb NAT" "vist: '$VIST' wan0: $(ip_wan0); $(iptables -S FORWARD | head; iptables -t nat -S POSTROUTING)"
VIST="$(ns pc2 curl -s -m 5 http://192.0.2.1:8000/)"
[[ "$VIST" == "$(ip_wan0)" ]] && passa "VLAN 2 surt per la WAN amb NAT" || falla "VLAN 2 surt per la WAN amb NAT" "vist: '$VIST'"
conte "sistema estat: ip_forward=1" "$(srv sistema estat)" "^ip_forward=1"
PAG="$(web_get /jsbach/enrutar/enrutar.cgi)"
no_conte "pàgina Enrutar sense error de servei" "$PAG" "No hay conexión"

if [[ "${PROVA_NM:-}" == "1" ]]; then
	comprova "NetworkManager aturat després d'iniciar la WAN/LAN" bash -c '! systemctl is-active --quiet NetworkManager'
	sleep 15
	comprova "  ... 15 s després els ports continuen al bridge" bash -c '[ "$(cat /sys/class/net/lan1/master/uevent 2>/dev/null | grep -c br0)" = 1 ] || ip -o link show lan1 | grep -q "master br0"'
fi

######################################################################
seccio "CSRF"
######################################################################
PAG="$(curl -s -u "admin:$PW" -d comand=aturar "$W/jsbach/wan/wan.cgi")"
conte "POST sense Origin bloquejat" "$PAG" "Acción bloqueada"
PAG="$(curl -s -u "admin:$PW" -H "Origin: http://atacant.example" -d comand=aturar "$W/jsbach/wan/wan.cgi")"
conte "POST d'una altra web bloquejat" "$PAG" "Acción bloqueada"
PAG="$(curl -s -u "admin:$PW" "$W/jsbach/wan/wan.cgi?comand=aturar")"
conte "GET amb comand bloquejat" "$PAG" "Acción bloqueada"
comprova "  ... i la WAN continua activa" test -f /run/jsbach/wan.aplicada -o -n "$(ip_wan0)"

######################################################################
seccio "Switchs (simulats)"
######################################################################
C="$J/scripts/switchs/confs"
conte "afegir TP-Link sw1" "$(srv switchs configurar guardar sw1 10.0.1.2 tplink)" "afegit"
conte "afegir TP-Link que afegeix .cfg sw2" "$(srv switchs configurar guardar sw2 10.0.1.3 tplink)" "afegit"
conte "afegir Cisco sw3" "$(srv switchs configurar guardar sw3 10.0.1.4 cisco)" "afegit"
conte "IP no vàlida rebutjada" "$(srv switchs configurar guardar swx 10.0.1.300 tplink)" "Error"
conte "tipus desconegut rebutjat" "$(srv switchs configurar guardar swy 10.0.1.9 hp)" "no es pot gestionar"

SORT="$(srv switchs configurar salvar_conf sw1)"
conte "TP-Link: salvar conf per TFTP" "$SORT" "rebuda per TFTP"
comprova "  ... desada sense \\0 i amb el contingut" bash -c "grep -q 'hostname SG2210MP' '$C/sw1.conf' && ! grep -qaP '\x00' '$C/sw1.conf'"
comprova "  ... amb permisos 600" test "$(stat -c %a "$C/sw1.conf")" == "600"
comprova "  ... i no queda res a /srv/tftp" test -z "$(ls -A /srv/tftp)"

SORT="$(web_post /jsbach/switchs/switchs.cgi comand=salvar_conf nom=sw2)"
conte "TP-Link amb .cfg: salvar conf (per la web)" "$SORT" "guardada en JSBach"
comprova "  ... fitxer desat" grep -q 'hostname SG2210MP' "$C/sw2.conf"
comprova "  ... i no queda res a /srv/tftp" test -z "$(ls -A /srv/tftp)"

sed 's/hostname SG2210MP/hostname PROVA-SW1/' "$C/sw1.conf" > "$TMP/sw1.nou"
conte "carregar un fitxer de configuració" "$(srv switchs configurar carregar sw1 "$(base64 -w0 "$TMP/sw1.nou")")" "Configuració carregada"
SORT="$(srv switchs configurar enviar_conf sw1)"
conte "TP-Link: enviar conf per TFTP" "$SORT" "Configuració enviada per TFTP"
comprova "  ... el switch l'ha rebut" grep -q 'hostname PROVA-SW1' "$SWDIR/10.0.1.2.startup"
SORT="$(srv switchs configurar enviar_conf sw2)"
conte "TP-Link amb .cfg: enviar conf" "$SORT" "Configuració enviada per TFTP"
comprova "  ... el switch l'ha rebut" grep -q 'hostname SG2210MP' "$SWDIR/10.0.1.3.startup"
comprova "  ... i no queda res a /srv/tftp" test -z "$(ls -A /srv/tftp)"

comprova "el TFTP no dona fitxers a un equip que no és un switch" bash -c "! ip netns exec lanpc python3 '$REPO/tests/fakeswitch.py' tftp-get 10.0.1.10 10.0.1.1 sw1.conf '$TMP/robat'"

SORT="$(srv switchs configurar salvar_conf sw3)"
conte "Cisco: salvar conf (show running-config)" "$SORT" "desada"
comprova "  ... contingut correcte" grep -q 'hostname CiscoSW' "$C/sw3.conf"
SORT="$(srv switchs configurar enviar_conf sw3)"
no_conte "Cisco: enviar conf sense errors" "$SORT" "^Error"
comprova "  ... write memory fet" test -s "$SWDIR/10.0.1.4.startup"
printf 'hostname CiscoSW\nbad ordre inventada\n' > "$TMP/sw3.dolent"
srv switchs configurar carregar sw3 "$(base64 -w0 "$TMP/sw3.dolent")" >/dev/null
conte "Cisco: una ordre no vàlida es detecta com a error" "$(srv switchs configurar enviar_conf sw3)" "Error|Invalid"

head -c 280000 /dev/urandom | base64 -w 76 > "$TMP/gran.conf"
base64 -w0 "$TMP/gran.conf" > "$TMP/gran.b64"
SORT="$(web_post /jsbach/switchs/switchs.cgi comand=carregar nom=sw2 "dades@$TMP/gran.b64")"
comprova "pujar un fitxer de ~370 KB per la web" cmp -s "$TMP/gran.conf" "$C/sw2.conf"
conte "credencials amb espais rebutjades (web)" "$(web_post /jsbach/switchs/switchs.cgi comand=editar nom=sw2 ip=10.0.1.3 tipus=tplink cred=propies 'usuari=a b' pass=x enable=y)" "Credenciales no válidas"

conte "esborrar sw1" "$(srv switchs configurar esborrar sw1)" "eliminat"
comprova "  ... i la seva configuració desada" test ! -e "$C/sw1.conf"

######################################################################
seccio "Còpies de seguretat"
######################################################################
SORT="$(web_post /jsbach/sistema/copies.cgi comand=crear)"
conte "crear còpia per la web" "$SORT" "Copia creada"
NOM_COPIA="$(srv copies llistar | grep -oE '[A-Za-z0-9_.-]+\.tar\.gz' | sort | tail -n1)"
[[ -n "$NOM_COPIA" ]] && passa "còpia a la llista: $NOM_COPIA" || falla "còpia a la llista" "$(srv copies llistar)"
curl -s -m 30 -u "admin:$PW" -o "$TMP/copia.tgz" "$W/jsbach/sistema/descarregar.cgi?nom=$NOM_COPIA"
LLISTA_TAR="$(tar tzf "$TMP/copia.tgz" 2>&1)"
conte "descarregar la còpia (tar.gz vàlid)" "$LLISTA_TAR" "jsbach.db"
conte "  ... inclou els switchs" "$LLISTA_TAR" "switchs/llista"
SORT="$(web_post /jsbach/sistema/copies.cgi comand=restaurar nom="$NOM_COPIA")"
conte "restaurar la còpia" "$SORT" "Copia restaurada"
comprova "descarregar amb un nom maliciós no funciona" test "$(curl -s -m 10 -u "admin:$PW" "$W/jsbach/sistema/descarregar.cgi?nom=../../../etc/shadow" | grep -c root)" == "0"
N1="$(srv copies llistar | grep -c 'tar.gz')"; srv copies crear auto >/dev/null; N2="$(srv copies llistar | grep -c 'tar.gz')"
comprova "copia automàtica no es repeteix si no ha canviat res" test "$N1" == "$N2"

######################################################################
seccio "Registre, consola i reinstal·lació"
######################################################################
REG="$(web_get /jsbach/sistema/registre.cgi)"
conte "el registre mostra les ordres de la web" "$REG" "admin"
CONS="$(printf 'wan estat\nexit\n' | SUDO_USER=prova "$J/system/client_jsbach" 2>&1)"
conte "consola client_jsbach (nc -U)" "$CONS" "ACTIVAT|actiu|WAN"
# Reinstal·lar conservant dades: una variable nova que faltava s'ha d'afegir
sed -i '/^SW_ESPERA_FINAL=/d' "$J/scripts/switchs/switchs.conf"
SORT="$(cd "$REPO/install" && JSBACH_WEB_PASSWORD_FILE="$TMP/pw" ./install_jsb 2>&1)"; RC=$?
[[ $RC -eq 0 ]] && passa "reinstal·lar acaba bé" || falla "reinstal·lar acaba bé" "$(tail -n 20 <<< "$SORT")"
conte "  ... afegeix les variables noves als .conf conservats" "$SORT" "variables noves: SW_ESPERA_FINAL"
comprova "  ... conserva els switchs" grep -q '^sw3|' "$J/scripts/switchs/llista"
comprova "  ... la web continua funcionant" test "$(codi_http -u "admin:$PW" "$W/jsbach/main/main.cgi")" == "200"
comprova "  ... i la WAN continua activa" test -n "$(ip_wan0)"
comprova "  ... amb el dhcpcd en marxa (reiniciar el servei no el mata)" pgrep -f 'dhcpcd.*wan0'
comprova "web: una ordre llarga (salvar conf) no es talla" grep -q 'hostname' "$C/sw3.conf"
# Arrencada: tornar a aplicar els mòduls que estaven actius no ha de trencar res
systemctl restart jsbach_arrencada; sleep 2
VIST="$(ns lanpc curl -s -m 5 http://192.0.2.1:8000/)"
[[ "$VIST" == "$(ip_wan0)" ]] && passa "després de jsbach_arrencada la LAN continua sortint" || falla "després de jsbach_arrencada la LAN continua sortint" "$(journalctl -u jsbach_arrencada -n 30 --no-pager)"

######################################################################
seccio "Aturar i desinstal·lar"
######################################################################
web_post /jsbach/enrutar/enrutar.cgi comand=aturar >/dev/null
comprova "Enrutar aturat: la LAN ja no surt" bash -c "! ip netns exec lanpc curl -s -m 3 http://192.0.2.1:8000/"
comprova "  ... sense regles JSBACH_FWD" bash -c '! iptables -S | grep -q JSBACH_FWD'
web_post /jsbach/lan/lan.cgi comand=aturar >/dev/null
comprova "LAN aturada (sense br0)" test ! -e /sys/class/net/br0
SORT="$(web_post /jsbach/wan/wan.cgi comand=aturar)"
espera 10 bash -c '[ -z "$(ip -4 -o addr show dev wan0)" ]' && passa "WAN aturada (wan0 sense IP)" || falla "WAN aturada (wan0 sense IP)" "$(ip a show wan0)"
comprova "  ... sense dhcpcd" test -z "$(pgrep -f 'dhcpcd.*wan0')"
comprova "  ... sense tallafocs WAN" bash -c '! iptables -S | grep -q JSBACH_WAN'
[[ "${PROVA_NM:-}" == "1" ]] && comprova "  ... i NetworkManager continua aturat" bash -c '! systemctl is-active --quiet NetworkManager'

SORT="$(echo SI | "$REPO/install/install_jsb" -x 2>&1)"; RC=$?
[[ $RC -eq 0 ]] && passa "desinstal·lar (-x)" || falla "desinstal·lar (-x)" "$(tail -n 20 <<< "$SORT")"
comprova "  ... servei jsbach_srv tret" bash -c '! systemctl is-active --quiet jsbach_srv'
comprova "  ... socket tret" test ! -e /run/jsbach.sock
comprova "  ... web treta" test ! -e /etc/apache2/sites-enabled/jsbach.conf
comprova "  ... Apache torna a escoltar al port 80" grep -qx 'Listen 80' /etc/apache2/ports.conf
comprova "  ... sysctl tret" test ! -e /etc/sysctl.d/90-jsbach.conf
comprova "  ... conserva les dades" test -f "$J/scripts/bd/jsbach.db"
comprova "el runner continua tenint xarxa" ip route show default

######################################################################
###  Neteja i resum
######################################################################
kill "${PIDS_SW[@]}" "$PID_WEB_ISP" "$(cat "$TMP/dnsmasq.pid" 2>/dev/null)" 2>/dev/null
cp -a "$TMP/resolv.conf" /etc/resolv.conf 2>/dev/null
mkdir -p "${PROVA_LOGS:-$TMP/logs}"
cp "$TMP/instal.log" "${PROVA_LOGS:-$TMP/logs}/" 2>/dev/null
journalctl -u jsbach_srv -u jsbach_arrencada -u apache2 -u tftpd-hpa --no-pager > "${PROVA_LOGS:-$TMP/logs}/journal.log" 2>&1
cp /var/log/apache2/error_jsbach.log "${PROVA_LOGS:-$TMP/logs}/" 2>/dev/null
cp /var/log/jsbach/ordres.log "${PROVA_LOGS:-$TMP/logs}/" 2>/dev/null

echo
echo "=================================================="
echo " Resultat: $OK correctes, $KO fallades"
for f in "${FALLADES[@]}"; do echo "   ❌ $f"; done
echo "=================================================="
[[ $KO -eq 0 ]]
