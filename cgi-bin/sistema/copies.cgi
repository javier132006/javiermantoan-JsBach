#!/bin/bash
######################################################################
###  Còpies de seguretat: crear, descarregar i restaurar
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/sistema/copies.cgi"
comand="$(param comand)"
RESULTAT=""

es_nom_copia() { [[ "$1" =~ ^[0-9]{8}-[0-9]{6}(-[0-9]{1,3})?\.tar\.gz$ ]]; }

if [[ $SRV_OK -eq 1 ]]; then
	case "$comand" in
	crear)
		SORTIDA="$(ordre "copies crear")"
		RESULTAT="$(avis_ordre "$SORTIDA" "Copia creada" "Se ha guardado como $(esc "$(echo "$SORTIDA" | tail -n1)")." "No se ha creado la copia")"
		;;
	restaurar)
		nom="$(param nom)"
		if es_nom_copia "$nom"; then
			SORTIDA="$(ordre "copies restaurar $nom")"
			RESULTAT="$(avis_ordre "$SORTIDA" "Copia restaurada" "Detén e inicia de nuevo los módulos para aplicar la configuración restaurada. El estado anterior se ha guardado como una copia más." "No se ha restaurado la copia")"
		else
			RESULTAT="$(avis error "Nombre de copia no válido")"
		fi
		;;
	esac
	COPIES="$(ordre "copies llistar")"
fi

mida_llegible() {
	local b=$1
	if ((b >= 1048576)); then echo "$((b / 1048576)) MB"
	elif ((b >= 1024)); then echo "$((b / 1024)) KB"
	else echo "$b B"; fi
}

pagina_inici "Copias" copies

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Copias de seguridad</h1>
    <p>Antes de cada cambio en la WAN o la LAN se guarda una copia automática de la base de datos y de la configuración WAN. Se conservan las $MAX_COPIES más recientes.</p>
  </div>
  <div class="accions">
EOF
boto_accio "$URL" crear "Crear copia ahora" primari
cat <<EOF
  </div>
</header>
$RESULTAT
<section class="bloc">
  <h2>Copias guardadas</h2>
  <p class="ajuda">Cada copia incluye las VLAN, los puertos del bridge y la configuración WAN. No incluye los usuarios de la web. Restaurar no aplica nada en marcha: los cambios se aplican al detener e iniciar los módulos.</p>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Fecha</th><th>Archivo</th><th>Tamaño</th><th><span class="saltar">Acciones</span></th></tr></thead>
    <tbody>
EOF
if [[ -z "$COPIES" ]]; then
	echo "<tr><td colspan=\"4\" class=\"buit\">Todavía no hay copias. Se creará una automáticamente con el próximo cambio, o puedes crearla ahora.</td></tr>"
fi
while IFS='|' read -r nom mida data; do
	es_nom_copia "$nom" || continue
	cat <<EOF
      <tr>
        <td class="nowrap">$(esc "$data")</td>
        <td class="mono">$nom</td>
        <td>$(mida_llegible "${mida:-0}")</td>
        <td class="accions-fila">
          <a class="btn petit" href="$URL_BASE/sistema/descarregar.cgi?nom=$nom">Descargar</a>
          <form method="post" action="$URL" class="inline" data-confirm="¿Restaurar la copia del $(esc "$data")? La configuración actual se guardará antes como otra copia.">
            <input type="hidden" name="comand" value="restaurar"><input type="hidden" name="nom" value="$nom">
            <button type="submit" class="btn petit">Restaurar</button>
          </form>
        </td>
      </tr>
EOF
done <<< "$COPIES"
cat <<EOF
    </tbody>
  </table>
  </div>
</section>
EOF

pagina_fi
