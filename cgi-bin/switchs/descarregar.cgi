#!/bin/bash
######################################################################
###  Descarrega la configuració desada d'un switch (només lectura)
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

nom="$(param nom)"

if ! es_nom "$nom"; then
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "El switch no existe."
	exit 0
fi

contingut="$(ordre "switchs configurar descarregar $nom" | grep -v '^fnc_')"
if [[ -z "$contingut" || "$contingut" == Error:* ]]; then
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "${contingut:-No hay configuración guardada.}"
	exit 0
fi

echo "Content-Type: text/plain; charset=utf-8"
echo "Content-Disposition: attachment; filename=\"$nom.conf\""
echo ""
printf '%s\n' "$contingut"
