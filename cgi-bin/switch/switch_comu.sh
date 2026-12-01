#!/bin/bash
######################################################################
###  Peces comunes de les pàgines de switchs
######################################################################

URL_SWITCHS="$URL_BASE/switch/switchs.cgi"
URL_SWITCH="$URL_BASE/switch/switch.cgi"

# badge_switch <estat> -> etiqueta d'estat d'un switch
badge_switch() {
	case "$1" in
	ACTIVAT) echo '<span class="badge on"><i class="led"></i>Activo</span>' ;;
	DESACTIVAT) echo '<span class="badge off"><i class="led"></i>Sin respuesta</span>' ;;
	ERROR_SNMP) echo '<span class="badge na"><i class="led"></i>Error SNMP</span>' ;;
	SENSE_CREDENCIALS) echo '<span class="badge na"><i class="led"></i>Sin credenciales</span>' ;;
	SENSE_SNMP) echo '<span class="badge na"><i class="led"></i>Falta SNMP</span>' ;;
	SENSE_SERVEI) echo '<span class="badge na"><i class="led"></i>Sin servicio</span>' ;;
	*) echo '<span class="badge na"><i class="led"></i>Desconocido</span>' ;;
	esac
}

# nom_tipus <tplink|no_compatible> -> si JSBach pot gestionar el switch
nom_tipus() {
	case "$1" in
	tplink) echo "TP-Link (MIB de VLAN de TP-Link)" ;;
	no_compatible) echo "No compatible: no es un TP-Link con la MIB de VLAN de TP-Link" ;;
	*) echo "Sin detectar" ;;
	esac
}

# motiu_switch <estat> <ip> -> explicació en castellà quan el switch no està actiu
motiu_switch() {
	case "$1" in
	DESACTIVAT) echo "No responde en $2. Comprueba que está encendido y conectado a la red de gestión." ;;
	ERROR_SNMP) echo "Responde al ping pero no a SNMP: revisa el usuario, las contraseñas y que SNMPv3 esté configurado en el switch." ;;
	SENSE_CREDENCIALS) echo "Faltan sus datos de acceso SNMP: vuelve a guardarlos." ;;
	SENSE_SNMP) echo "El router no tiene instalado el paquete snmp. Instálalo con: sudo /usr/local/JSBach/install/install_jsb -a" ;;
	SENSE_SERVEI) echo "No se puede consultar: el servicio jsbach_srv no responde." ;;
	*) echo "No se ha podido consultar el switch." ;;
	esac
}

# model_curt <sysDescr> -> primera línia, sense espais sobrants
model_curt() {
	local m="${1%%$'\n'*}"
	echo "${m:0:80}"
}

# Llegeix els camps del formulari de credencials i comprova el format.
# Deixa SW_* preparats i ERRORS amb els problemes (<li>...).
# <nou:1|0>: en modificar, les contrasenyes buides volen dir "no les canviïs"
llegeix_form_switch() {
	local nou=$1
	SW_NOM="$(param nom)"
	SW_IP="$(param ip)"
	SW_USUARI="$(param usuari)"
	SW_NIVELL="$(param nivell)"
	SW_AUTH="$(param auth_proto)"
	SW_AUTH_PASS="$(param auth_pass)"
	SW_PRIV="$(param priv_proto)"
	SW_PRIV_PASS="$(param priv_pass)"
	SW_SSH_USUARI="$(param ssh_usuari)"
	SW_SSH_PASS="$(param ssh_pass)"
	ERRORS=""

	es_nom "$SW_NOM" || ERRORS+="<li>El nombre solo admite letras, números, guiones y guion bajo (máx. 32), sin espacios.</li>"
	es_ip "$SW_IP" || ERRORS+="<li>La IP «$(esc "$SW_IP")» no es válida. Usa el formato 10.0.1.2.</li>"
	es_usuari_snmp "$SW_USUARI" || ERRORS+="<li>El usuario SNMP solo admite letras, números, punto, guion y guion bajo.</li>"
	[[ "$SW_NIVELL" == "authPriv" || "$SW_NIVELL" == "authNoPriv" ]] || ERRORS+="<li>Elige un nivel de seguridad.</li>"
	[[ "$SW_AUTH" == "SHA" || "$SW_AUTH" == "MD5" ]] || ERRORS+="<li>Elige SHA o MD5 para la autenticación.</li>"

	if [[ -z "$SW_AUTH_PASS" && "$nou" == "0" ]]; then
		SW_AUTH_PASS="-"
	elif ! es_pass_snmp "$SW_AUTH_PASS"; then
		ERRORS+="<li>La contraseña de autenticación necesita 8-64 caracteres: letras, números y <code>. _ @ # % + = : , ! -</code></li>"
	fi
	if [[ "$SW_NIVELL" == "authPriv" ]]; then
		[[ "$SW_PRIV" == "AES" || "$SW_PRIV" == "DES" ]] || ERRORS+="<li>Elige AES o DES para el cifrado.</li>"
		if [[ -z "$SW_PRIV_PASS" && "$nou" == "0" ]]; then
			SW_PRIV_PASS="-"
		elif ! es_pass_snmp "$SW_PRIV_PASS"; then
			ERRORS+="<li>La contraseña de cifrado necesita 8-64 caracteres: letras, números y <code>. _ @ # % + = : , ! -</code></li>"
		fi
	else
		SW_PRIV="AES"; SW_PRIV_PASS="-"
	fi

	# SSH (per desar la configuració al switch): opcional
	if [[ -z "$SW_SSH_USUARI" ]]; then
		SW_SSH_USUARI="-"; SW_SSH_PASS="-"
	else
		es_usuari_snmp "$SW_SSH_USUARI" || ERRORS+="<li>El usuario SSH solo admite letras, números, punto, guion y guion bajo.</li>"
		if [[ -z "$SW_SSH_PASS" && "$nou" == "0" ]]; then
			SW_SSH_PASS="-"
		elif ! es_pass_ssh "$SW_SSH_PASS"; then
			ERRORS+="<li>La contraseña SSH admite hasta 64 caracteres: letras, números y <code>. _ @ # % + = : , ! -</code></li>"
		fi
	fi
}

# camps_ssh <usuari> <nou:1|0> -> camps per a l'accés SSH (opcional)
camps_ssh() {
	local ajuda="<small>Para el botón «Guardar en el switch». Déjalo vacío si no lo vas a usar.</small>"
	local ajuda_pass=""
	[[ "$2" == "0" && -n "$1" ]] && ajuda_pass="<small>Déjala vacía para no cambiarla</small>"
	cat <<EOF
      <div class="camp"><label for="f-ssh-usuari">Usuario SSH del switch</label><input type="text" id="f-ssh-usuari" name="ssh_usuari" value="$(esc "$1")" pattern="^[A-Za-z0-9._\-]{1,32}$" placeholder="admin" autocomplete="off">$ajuda</div>
      <div class="camp"><label for="f-ssh-pass">Contraseña SSH</label><input type="password" id="f-ssh-pass" name="ssh_pass" maxlength="64" autocomplete="new-password">$ajuda_pass</div>
EOF
}

# camps_credencials <usuari> <nivell> <auth_proto> <priv_proto> <nou:1|0>
camps_credencials() {
	local usuari=$1 nivell=${2:-authPriv} auth=${3:-SHA} priv=${4:-AES} nou=$5 req="" ajuda_pass=""
	[[ "$nou" == "1" ]] && req="required"
	[[ "$nou" == "0" ]] && ajuda_pass="<small>Déjala vacía para no cambiarla</small>"
	sel() { [[ "$1" == "$2" ]] && echo selected; }
	cat <<EOF
      <div class="camp"><label for="f-usuari">Usuario SNMPv3</label><input type="text" id="f-usuari" name="usuari" value="$(esc "$usuari")" required pattern="^[A-Za-z0-9._\-]{1,32}$" placeholder="jsbach" autocomplete="off"></div>
      <div class="camp"><label for="f-nivell">Seguridad</label>
        <select id="f-nivell" name="nivell" data-nivell>
          <option value="authPriv" $(sel "$nivell" authPriv)>Autenticación y cifrado</option>
          <option value="authNoPriv" $(sel "$nivell" authNoPriv)>Solo autenticación</option>
        </select></div>
      <div class="camp"><label for="f-auth">Autenticación</label>
        <select id="f-auth" name="auth_proto"><option $(sel "$auth" SHA)>SHA</option><option $(sel "$auth" MD5)>MD5</option></select></div>
      <div class="camp"><label for="f-auth-pass">Contraseña de autenticación</label><input type="password" id="f-auth-pass" name="auth_pass" $req minlength="8" maxlength="64" autocomplete="new-password">$ajuda_pass</div>
      <div class="camp" data-priv><label for="f-priv">Cifrado</label>
        <select id="f-priv" name="priv_proto"><option $(sel "$priv" AES)>AES</option><option $(sel "$priv" DES)>DES</option></select></div>
      <div class="camp" data-priv><label for="f-priv-pass">Contraseña de cifrado</label><input type="password" id="f-priv-pass" name="priv_pass" $req minlength="8" maxlength="64" autocomplete="new-password">$ajuda_pass</div>
EOF
}

# Script: amaga els camps de xifrat si el nivell és "només autenticació"
script_credencials() {
	cat <<'EOF'
<script>
document.querySelectorAll('[data-nivell]').forEach(function (s) {
  var f = s.closest('form');
  function actualitza() {
    var priv = s.value === 'authPriv';
    f.querySelectorAll('[data-priv]').forEach(function (c) {
      c.hidden = !priv;
      c.querySelectorAll('input').forEach(function (i) { i.disabled = !priv; });
    });
  }
  s.addEventListener('change', actualitza);
  actualitza();
});
</script>
EOF
}
