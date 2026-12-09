#!/bin/bash
######################################################################
###  Prova SNMPv3 d'un switch TP-Link abans de donar-lo d'alta a JSBach
###  Demana les dades per teclat (les contrasenyes no es veuen) i desa el
###  resultat SENSE contrasenyes a /tmp/prova_switch.txt
###  Ús:  bash provar_switch.sh
######################################################################

SORTIDA="/tmp/prova_switch.txt"

read -r -p "IP del switch [192.168.0.1]: " IP; IP=${IP:-192.168.0.1}
read -r -p "Usuari SNMPv3: " USR
read -r -p "Autenticació (SHA/MD5) [SHA]: " AUTH; AUTH=${AUTH:-SHA}
read -r -p "Xifrat (AES/DES) [AES]: " PRIV; PRIV=${PRIV:-AES}
read -r -s -p "Contrasenya d'autenticació: " AUTH_PASS; echo
read -r -s -p "Contrasenya de xifrat: " PRIV_PASS; echo

# Les contrasenyes van en un fitxer temporal, no a la línia d'ordres
TMP="$(mktemp -d)"; chmod 700 "$TMP"
printf 'defVersion 3\ndefSecurityName %s\ndefSecurityLevel authPriv\ndefAuthType %s\ndefAuthPassphrase %s\ndefPrivType %s\ndefPrivPassphrase %s\n' \
	"$USR" "$AUTH" "$AUTH_PASS" "$PRIV" "$PRIV_PASS" > "$TMP/snmp.conf"
export SNMPCONFPATH="$TMP" MIBS=""
trap 'rm -rf "$TMP"' EXIT

{
	echo "### Prova del switch $IP (usuari $USR, $AUTH/$PRIV) - $(date '+%Y-%m-%d %H:%M')"
	echo "### Ping"; ping -c 2 -W 2 "$IP" >/dev/null && echo "respon" || echo "NO respon"
	echo "### Sistema (descr, objectID, uptime, nom)"
	snmpget -t 3 -r 1 -On "$IP" .1.3.6.1.2.1.1.1.0 .1.3.6.1.2.1.1.2.0 .1.3.6.1.2.1.1.3.0 .1.3.6.1.2.1.1.5.0 2>&1
	echo "### Taula de VLANs (TPLINK-DOT1Q-VLAN-MIB)"
	snmpwalk -t 3 -r 1 -On "$IP" .1.3.6.1.4.1.11863.6.14.1.2.1.1 2>&1 | head -60
	echo "### Taula de ports (TPLINK-DOT1Q-VLAN-MIB)"
	snmpwalk -t 3 -r 1 -On "$IP" .1.3.6.1.4.1.11863.6.14.1.1.1.1 2>&1 | head -80
	echo "### Q-BRIDGE (per comparar)"
	snmpgetnext -t 3 -r 1 -On "$IP" .1.3.6.1.2.1.17.7.1.4.3.1.1 2>&1
} > "$SORTIDA"

echo
echo "Fet. Resultat (sense contrasenyes) a $SORTIDA"
head -12 "$SORTIDA"
