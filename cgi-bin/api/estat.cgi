#!/bin/bash
######################################################################
###  API JSON per a l'actualització en directe de la interfície
###  GET /jsbach/api/estat.cgi           -> equip, interfícies i LAN
###  GET /jsbach/api/estat.cgi?moduls=1  -> a més, estat de WAN/LAN/Enrutar
###  Només llegeix: /sys i el servei jsbach_srv (ordres "estat" i "sistema estat").
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

echo "Content-Type: application/json; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

# --- Equip: CPU, memòria, càrrega, temps encès i temperatura ---
# Els dona el servei jsbach_srv: a Ubuntu 26.04 Apache no veu /proc
# (ProtectProc=invisible, ProcSubset=pid). El que falti surt com a null.
declare -A EQ=()
if [[ $SRV_OK -eq 1 ]]; then
	while IFS='=' read -r k v; do
		[[ "$k" =~ ^[a-z_]+$ ]] && EQ[$k]="$v"
	done <<< "$(ordre "sistema estat")"
fi
# num <valor> -> el número o null (així el JSON sempre és vàlid)
num() { [[ "$1" =~ ^[0-9]+(\.[0-9]+)?$ ]] && echo "$1" || echo null; }
read -r c1 c5 c15 _ <<< "${EQ[carrega]}"
read -r disc_total disc_usat < <(df -kP / 2>/dev/null | awk 'NR == 2 { print $2, $3 }')

# --- Interfícies: comptadors de trànsit i enllaç ---
ifaces=""
for d in /sys/class/net/*; do
	n="${d##*/}"
	[[ "$n" == "lo" || ! "$n" =~ ^[A-Za-z0-9._-]+$ ]] && continue
	rx=$(<"$d/statistics/rx_bytes"); tx=$(<"$d/statistics/tx_bytes")
	up=0; [[ "$(cat "$d/carrier" 2>/dev/null)" == "1" ]] && up=1
	ifaces+="${ifaces:+,}\"$n\":{\"rx\":$rx,\"tx\":$tx,\"up\":$up}"
done

# --- LAN: bridge i VLANs creades ---
br0=0; [[ -e /sys/class/net/br0 ]] && br0=1
vlans=""
for d in /sys/class/net/br0.*; do
	[[ -e "$d" ]] || continue
	v="${d##*.}"
	[[ "$v" =~ ^[0-9]+$ ]] && vlans+="${vlans:+,}$v"
done

# --- Interfície WAN configurada ---
wan_int="$(sed -n 's/^WAN_INT=//p' "$DIR_WAN/wan.conf" 2>/dev/null)"
[[ "$wan_int" =~ ^[A-Za-z0-9._-]*$ ]] || wan_int=""

# --- Estat dels mòduls (només si es demana: és el més lent) ---
moduls=""
if [[ "$(param moduls)" == "1" ]]; then
	moduls=",\"moduls\":{\"wan\":\"$(estat_de wan)\",\"lan\":\"$(estat_de lan)\",\"enrutar\":\"$(estat_de enrutar)\"}"
fi

printf '{"ok":true,"t":%s,"servei":%s,"sistema":{"cpu":%s,"nuclis":%s,"carrega":[%s,%s,%s],"mem_total":%s,"mem_disp":%s,"disc_total":%s,"disc_usat":%s,"temp":%s,"uptime":%s},"wan_int":"%s","br0":%s,"vlans":[%s],"ifaces":{%s}%s}\n' \
	"$(date +%s%3N)" "$([[ $SRV_OK -eq 1 ]] && echo true || echo false)" \
	"$(num "${EQ[cpu]}")" "$(num "${EQ[nuclis]}")" "$(num "$c1")" "$(num "$c5")" "$(num "$c15")" \
	"$(num "${EQ[mem_total]}")" "$(num "${EQ[mem_disp]}")" "$(num "$disc_total")" "$(num "$disc_usat")" "$(num "${EQ[temp]}")" "$(num "${EQ[uptime]}")" \
	"$wan_int" "$br0" "$vlans" "$ifaces" "$moduls"
