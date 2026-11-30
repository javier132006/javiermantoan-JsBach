#!/bin/bash
######################################################################
###  Registre d'ordres: qui ha canviat què i quan
######################################################################

source "$(dirname "$0")/../utils/comu.sh"

URL="$URL_BASE/sistema/registre.cgi"
nomes_errors="$(param errors)"

[[ $SRV_OK -eq 1 ]] && REGISTRE="$(ordre "registre 500")"

pagina_inici "Registro" registre

cat <<EOF
<header class="capcalera">
  <div>
    <h1>Registro de órdenes</h1>
    <p>Cada orden que cambia algo en el router: iniciar, detener, guardar, modificar, eliminar y restaurar copias. Las consultas de estado no se apuntan.</p>
  </div>
  <div class="accions">
    $(if [[ "$nomes_errors" == "1" ]]; then echo "<a class=\"btn\" href=\"$URL\">Ver todas</a>"; else echo "<a class=\"btn\" href=\"$URL?errors=1\">Ver solo errores</a>"; fi)
  </div>
</header>
<section class="bloc">
  <h2>Últimas órdenes</h2>
  <p class="ajuda">Usuario <code>cli</code>: consola. <code>arrencada</code>: inicio automático al encender el equipo. El resto son usuarios de la web.</p>
  <div class="taula-scroll">
  <table>
    <thead><tr><th>Fecha</th><th>Usuario</th><th>Orden</th><th>Resultado</th></tr></thead>
    <tbody>
EOF
files=0
while IFS='|' read -r data usuari ordre_r resultat; do
	[[ -z "$data" ]] && continue
	[[ "$nomes_errors" == "1" && "$resultat" == "OK" ]] && continue
	((files++))
	if [[ "$resultat" == "OK" ]]; then
		cel='<span class="badge on"><i class="led"></i>Correcto</span>'
	else
		cel="<span class=\"badge off\"><i class=\"led\"></i>Error</span> <span class=\"motiu-registre\">$(esc "${resultat#Error: }")</span>"
	fi
	cat <<EOF
      <tr>
        <td class="mono nowrap">$(esc "$data")</td>
        <td>$(esc "$usuari")</td>
        <td class="mono">$(esc "$ordre_r")</td>
        <td>$cel</td>
      </tr>
EOF
done < <(echo "$REGISTRE" | tac)
if ((files == 0)); then
	if [[ "$nomes_errors" == "1" ]]; then
		echo "<tr><td colspan=\"4\" class=\"buit\">No hay errores en el registro.</td></tr>"
	else
		echo "<tr><td colspan=\"4\" class=\"buit\">Todavía no se ha registrado ninguna orden. Aparecerán aquí en cuanto inicies, detengas o cambies algo.</td></tr>"
	fi
fi
cat <<EOF
    </tbody>
  </table>
  </div>
</section>
EOF

pagina_fi
