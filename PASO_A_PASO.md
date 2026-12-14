# Paso a paso: probar JSBach con el switch

Datos de este montaje:

| Qué | Valor |
|-----|-------|
| Tarjeta de Internet (WAN) | `enp6s0` |
| Tarjeta hacia el switch (LAN) | `enp1s0f1` |
| IP del router en la VLAN 1 | `10.0.1.1/24` |
| IP que tendrá el switch | `10.0.1.2/24` (puerta de enlace `10.0.1.1`) |
| Switch de fábrica | `192.168.0.1`, usuario `admin`, contraseña `admin` |
| Web de JSBach | http://localhost:8080/jsbach/main/main.cgi (usuario `admin`) |

Regla de oro: **con Internet puesto no hay cable del switch, y al revés**. Por eso el orden importa. Haz los pasos en este orden y no te saltes ninguno.

---

## Parte 1. Con Internet (sin cable del switch)

### 1.1 Instalar el servidor TFTP

```bash
sudo /usr/local/JSBach/install/install_jsb -a
```

Instala `tftpd-hpa` y `telnet` y escribe `/etc/default/tftpd-hpa` (`10.0.1.1:69`, carpeta `/srv/tftp`). Gracias a `net.ipv4.ip_nonlocal_bind` (que activa el instalador), `tftpd-hpa` arranca aunque todavía no exista la IP `10.0.1.1`.

Comprueba que ha quedado instalado:

```bash
dpkg -l tftpd-hpa telnet | grep ^ii
```

Deben salir las dos líneas.

### 1.2 Asegurarte de que la web está al día

```bash
systemctl is-active jsbach_srv apache2 jsbach_arrencada
```

Deben salir tres `active`. Entra en la web: debe verse el menú Panel, WAN, LAN, Enrutar, Switchs, Copias y Registro.

### 1.3 Iniciar la WAN

En **WAN**, pulsa **Iniciar**. Debe quedar en **Activo** y seguir habiendo Internet. Si no se activa:

```bash
sudo bash -c 'source /usr/local/JSBach/scripts/wan/wan_iniciar_aturar; fnc_wan_atura_dhcpcd enp6s0'
```

y vuelve a pulsar Iniciar. (Es el arreglo del `dhcpcd` atascado.)

Cuando ya no necesites Internet, **detén la WAN** (botón Detener). NetworkManager no vuelve a arrancar: desde que se inicia la WAN o la LAN, la red del equipo la controla JSBach.

---

## Parte 2. Dejar el switch preparado (LAN parada)

El switch está de fábrica: `192.168.0.1`, `admin` / `admin`.

### 2.1 Cable y IP temporal

1. Comprueba en la web que la **LAN está detenida** (si no, deténla).
2. Conecta el cable del switch a `enp1s0f1` y comprueba que hay enlace:

```bash
sudo ip link set enp1s0f1 up
cat /sys/class/net/enp1s0f1/carrier
```

Debe salir `1`. Si sale `0`, revisa cable y que el switch esté encendido.

3. Pon una IP temporal en la red del switch y haz ping:

```bash
sudo ip addr add 192.168.0.10/24 dev enp1s0f1
ping -c 2 192.168.0.1
```

Si no responde, el switch no está de fábrica o tiene otra IP (prueba `sudo ip addr add 10.0.1.10/24 dev enp1s0f1` y `ping -c 2 10.0.1.2`).

### 2.2 Configurar el switch por su web

Entra en `http://192.168.0.1` (si `https://` falla, prueba `http://`) con `admin` / `admin`. Los menús cambian un poco según el firmware, así que busca el apartado equivalente:

1. **IP del switch:** cámbiala a `10.0.1.2`, máscara `255.255.255.0`, puerta de enlace `10.0.1.1`. Al guardar se perderá la conexión: es lo esperado.
2. **Telnet:** actívalo (suele estar en *Security → Access Security → Telnet*). JSBach entra por telnet.
3. **Usuario:** el que uses debe ser administrador. JSBach usa por defecto `admin` / `admin` (fichero `scripts/switchs/switchs.conf`). Si cambias la contraseña, tendrás que ponerla al añadir el switch en JSBach (credenciales «Propias»).
4. Pulsa **Save** para dejarlo guardado en el switch.

### 2.3 Quitar la IP temporal

```bash
sudo ip addr del 192.168.0.10/24 dev enp1s0f1
```

---

## Parte 3. Montar la LAN y probar

### 3.1 Comprobar la LAN en la web

En **LAN** debe verse la VLAN 1 (Admin, `10.0.1.0/24`, puerta de enlace `10.0.1.1/24`) y `enp1s0f1` como puerto del bridge, **sin etiqueta en la VLAN 1**. Si no está, añádelo.

### 3.2 Iniciar la LAN

En **LAN**, pulsa **Iniciar**. Deben aparecer `br0` y `br0.1` con la IP `10.0.1.1`:

```bash
ip -br a show br0.1
```

### 3.3 Comprobar el TFTP

Al iniciar la LAN, JSBach arranca `tftpd-hpa` si no estaba en marcha. Compruébalo:

```bash
systemctl is-active tftpd-hpa
```

Debe salir `active`. Si falla, mira el motivo con `journalctl -u tftpd-hpa -n 20 --no-pager`.

### 3.4 Comprobar que el switch responde

```bash
ping -c 2 10.0.1.2
```

Si no responde: revisa la IP guardada en el switch, el cable (debe ir al puerto del switch que está en la VLAN 1, normalmente el 1) y que `enp1s0f1` esté en el bridge.

### 3.5 Comprobar el switch en JSBach

En **Switchs** debe verse `switch_clase` (`10.0.1.2`) como **Activo**. Si no está, añádelo con el formulario: nombre, IP `10.0.1.2`, tipo TP-Link y credenciales «Por defecto» (o «Propias» con tu usuario y contraseña).

---

## Parte 4. Las pruebas que pide el profesor

### 4.1 Estado del switch

La tabla de **Switchs** muestra nombre, IP, estado (Activo / Detenido), tipo y credenciales.

### 4.2 Guardar la configuración del switch en JSBach

1. Pulsa **Salvar conf** en `switch_clase` y confirma.
2. Debe salir «Configuración de switch_clase guardada en JSBach» y la columna **Configuración guardada** debe pasar a tener fecha.
3. Pulsa **Descargar** y comprueba que el fichero tiene la configuración (empieza por `!SG2210MP` y acaba en `end`).

Si falla, la salida del script (desplegable «Salida del script») dice el motivo. Los fallos típicos:
- «no es pot arribar al switch»: no hay IP o cable (paso 3.4).
- «respon al ping però no al telnet»: telnet desactivado en el switch (paso 2.2).
- «el servidor TFTP no està en marxa»: paso 3.3.
- «no ha enviat la configuració per TFTP»: el switch no llega a `10.0.1.1`, o la contraseña es otra.

### 4.3 Restaurar la configuración en un switch reseteado o nuevo

1. Con la configuración ya guardada (4.2), cambia algo en el switch o haz un **reset de fábrica**, y vuelve a ponerle la IP `10.0.1.2` y el telnet (paso 2.2).
2. En **Switchs**, pulsa **Enviar conf** en `switch_clase` y confirma.
3. Debe salir «Configuración enviada a switch_clase». La configuración queda como arranque del switch.
4. **Reinicia el switch** (apágalo y enciéndelo) para que se aplique.
5. Comprueba entrando al switch que tiene otra vez lo que guardaste.

También puedes subir un fichero propio con **Cargar un fichero de configuración** y después enviarlo con **Enviar conf**.

---

## Si algo sale mal

- **Ver qué ha pasado:** página **Registro** de la web (quién ejecutó qué y con qué resultado) o `journalctl -u tftpd-hpa -n 30 --no-pager`.
- **Volver a lo anterior:** página **Copias** (crear y restaurar copias de seguridad). Antes de cada cambio de configuración se guarda una copia automática.
- **Dejar el equipo con su red normal:** detén Enrutar, LAN y WAN desde la web y vuelve a activar NetworkManager: `sudo systemctl enable --now NetworkManager NetworkManager-wait-online`.
- **El switch no deja entrar de ninguna manera:** reset de fábrica (botón Reset unos 10 segundos con el switch encendido) y vuelta al paso 2.

## Pruebas rápidas desde la consola (opcional)

```bash
echo "switchs estat" | sudo nc -U /run/jsbach.sock
echo "switchs configurar mostrar" | sudo nc -U /run/jsbach.sock
```
