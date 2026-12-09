#!/bin/bash
######################################################################
###  API JSON per a l'actualització en directe de la interfície
###  GET /jsbach/api/estat.cgi           -> equip, interfícies i LAN
###  GET /jsbach/api/estat.cgi?moduls=1  -> a més, estat de WAN/LAN/Enrutar
###  Només llegeix: /proc, /sys i el servei jsbach_srv (ordres "estat").
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

echo "Content-Type: application/json; charset=utf-8"
echo "Cache-Control: no-store"
echo ""

# --- CPU: dues lectures de /proc/stat separades 0,3 s ---
cpu_mostra() { awk '/^cpu / { t = 0; for (i = 2; i <= NF; i++) t += $i; print t, $5 + $6 }' /proc/stat; }
read -r t1 i1 <<< "$(cpu_mostra)"
sleep 0.3
read -r t2 i2 <<< "$(cpu_mostra)"
cpu=0
(( t2 > t1 )) && cpu=$(( (100 * ((t2 - t1) - (i2 - i1))) / (t2 - t1) ))

# --- Memòria, disc, càrrega, temps encès ---
mem_total=$(awk '/^MemTotal:/ { print $2 }' /proc/meminfo)
mem_disp=$(awk '/^MemAvailable:/ { print $2 }' /proc/meminfo)
read -r disc_total disc_usat < <(df -kP / | awk 'NR == 2 { print $2, $3 }')
read -r c1 c5 c15 _ < /proc/loadavg
uptime_s=$(awk '{ printf "%d", $1 }' /proc/uptime)
nuclis=$(nproc 2>/dev/null || echo 1)

# --- Temperatura: la més alta dels sensors de CPU que hi haja ---
temp=""
for f in /sys/class/hwmon/hwmon*/temp*_input /sys/class/thermal/thermal_zone*/temp; do
	[[ -r "$f" ]] || continue
	v=$(<"$f")
	[[ "$v" =~ ^[0-9]+$ ]] || continue
	(( v > 0 && v < 150000 )) || continue
	[[ -z "$temp" || v -gt temp ]] && temp=$v
done
[[ -n "$temp" ]] && temp=$(( temp / 1000 )) || temp=null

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
	"$cpu" "$nuclis" "$c1" "$c5" "$c15" "${mem_total:-0}" "${mem_disp:-0}" "${disc_total:-0}" "${disc_usat:-0}" "$temp" "$uptime_s" \
	"$wan_int" "$br0" "$vlans" "$ifaces" "$moduls"
