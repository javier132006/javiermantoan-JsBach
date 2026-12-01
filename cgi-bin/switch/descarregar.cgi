#!/bin/bash
######################################################################
###  Descarrega una còpia de la configuració d'un switch (només lectura)
######################################################################

source /usr/local/JSBach/scripts/utils/variables.conf

nom="$(echo "$QUERY_STRING" | sed -n 's/^.*nom=\([^&]*\).*$/\1/p')"
fitxer="$(echo "$QUERY_STRING" | sed -n 's/^.*fitxer=\([^&]*\).*$/\1/p')"
ruta="$DIR_COPIES_SWITCH/$nom/$fitxer"

if [[ "$nom" =~ ^[A-Za-z0-9_-]{1,32}$ && "$fitxer" =~ ^[0-9]{8}-[0-9]{6}\.txt$ && -r "$ruta" ]]; then
	echo "Content-Type: text/plain; charset=utf-8"
	echo "Content-Disposition: attachment; filename=\"switch-$nom-$fitxer\""
	echo "Content-Length: $(stat -c %s "$ruta")"
	echo ""
	cat "$ruta"
else
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "La copia no existe."
fi
