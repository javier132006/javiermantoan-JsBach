#!/bin/bash
######################################################################
###  Descarrega una còpia de seguretat (només lectura)
###  Les còpies només les pot llegir root (porten les contrasenyes dels
###  switchs): es demanen al servei jsbach_srv, que les envia en base64.
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

nom="$(param nom)"
dades=""
if es_nom_copia_web "$nom"; then
	dades="$(ordre "copies descarregar $nom")"
fi

if [[ -n "$dades" && "$dades" =~ ^[A-Za-z0-9+/=]+$ ]]; then
	echo "Content-Type: application/gzip"
	echo "Content-Disposition: attachment; filename=\"jsbach-$nom\""
	echo ""
	base64 -d <<< "$dades"
else
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "La copia no existe."
fi
