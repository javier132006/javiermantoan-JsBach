#!/bin/bash
######################################################################
###  Serveix els fitxers estàtics de la interfície (CSS, JS, SVG)
###  Ús: /jsbach/static/recurs.cgi?f=vendor/tabler.min.css
###  Només fitxers d'aquesta carpeta amb noms i extensions permesos.
###  El navegador els guarda en memòria cau (ETag + max-age).
######################################################################

DIR="$(cd "$(dirname "$0")" && pwd)"
f="$(echo "$QUERY_STRING" | sed -n 's/^\(.*&\)\{0,1\}f=\([^&]*\).*$/\2/p')"

if [[ "$f" =~ ^((vendor|icones)/)?[A-Za-z0-9._-]+\.(css|js|svg)$ && "$f" != *..* && -f "$DIR/$f" ]]; then
	case "${f##*.}" in
	css) tipus="text/css; charset=utf-8" ;;
	js) tipus="application/javascript; charset=utf-8" ;;
	svg) tipus="image/svg+xml" ;;
	esac
	etag="\"$(stat -c '%Y-%s' "$DIR/$f")\""
	if [[ "$HTTP_IF_NONE_MATCH" == "$etag" ]]; then
		echo "Status: 304 Not Modified"
		echo "ETag: $etag"
		echo ""
		exit 0
	fi
	echo "Content-Type: $tipus"
	echo "Cache-Control: private, max-age=604800"
	echo "ETag: $etag"
	echo ""
	cat "$DIR/$f"
else
	echo "Status: 404 Not Found"
	echo "Content-Type: text/plain; charset=utf-8"
	echo ""
	echo "No existeix"
fi
