#!/bin/bash
######################################################################
###  Descarrega una còpia de la configuració d'un switch (només lectura)
###  - Resums (.txt): es llegeixen directament
###  - Configuracions completes (.cfg): només les pot llegir root, així que
###    es demanen al servei jsbach_srv ("switch veure-copia")
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

nom="$(param nom)"
fitxer="$(param fitxer)"

no_existeix() {
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "La copia no existe."
	exit 0
}

es_nom "$nom" || no_existeix

if [[ "$fitxer" =~ ^[0-9]{8}-[0-9]{6}\.txt$ ]]; then
	ruta="$DIR_COPIES_SWITCH/$nom/$fitxer"
	[[ -r "$ruta" ]] || no_existeix
	contingut="$(cat "$ruta")"
elif [[ "$fitxer" =~ ^[A-Za-z0-9_-]{1,32}_[0-9]{8}-[0-9]{6}\.cfg$ ]]; then
	contingut="$(ordre "switch veure-copia $nom $fitxer")"
	[[ -n "$contingut" && "$contingut" != Error:* ]] || no_existeix
else
	no_existeix
fi

echo "Content-Type: text/plain; charset=utf-8"
echo "Content-Disposition: attachment; filename=\"$( [[ "$fitxer" == *.txt ]] && echo "switch-$nom-")$fitxer\""
echo ""
printf '%s\n' "$contingut"
