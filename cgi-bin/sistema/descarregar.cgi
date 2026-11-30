#!/bin/bash
######################################################################
###  Descarrega una còpia de seguretat (només lectura)
######################################################################

source /usr/local/JSBach/scripts/utils/variables.conf

nom="$(echo "$QUERY_STRING" | sed -n 's/^.*nom=\([^&]*\).*$/\1/p')"

if [[ "$nom" =~ ^[0-9]{8}-[0-9]{6}(-[0-9]{1,3})?\.tar\.gz$ && -r "$DIR_COPIES_DADES/$nom" ]]; then
	echo "Content-Type: application/gzip"
	echo "Content-Disposition: attachment; filename=\"jsbach-$nom\""
	echo "Content-Length: $(stat -c %s "$DIR_COPIES_DADES/$nom")"
	echo ""
	cat "$DIR_COPIES_DADES/$nom"
else
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "La copia no existe."
fi
