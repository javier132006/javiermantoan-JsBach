#!/bin/bash
######################################################################
###  Plantilla de pàgina per a un mòdul nou (model)
###  Fa servir comu.sh: les accions només s'executen per POST des
###  d'aquesta web, el text es mostra escapat i les ordres van al
###  servei jsbach_srv pel socket.
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/model/model.cgi"
comand="$(param comand)"
RESULTAT=""

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	iniciar | aturar)
		SORTIDA="$(ordre "model $comand")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Orden $comand ejecutada" "" "No se ha ejecutado la orden $comand")"
		;;
	esac
	ESTAT="$(estat_de model)"
fi

pagina_inici "Model" model
echo "$RESULTAT"
cat <<EOF2
  <div class="bloc">
    <h2>Model $(badge "${ESTAT:-}")</h2>
    $(boto_accio "$URL" iniciar "Iniciar" iniciar)
    $(boto_accio "$URL" aturar "Detener" aturar)
  </div>
EOF2
pagina_fi
