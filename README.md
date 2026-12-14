# JSBach

Herramienta para convertir un PC con Linux en un router y administrarlo desde una interfaz web o una consola. Está hecha con scripts en Bash. Proyecto del curso 2026-2027 de la especialización en ciberseguridad.

> **Versión 0.01.** Desarrollado en Ubuntu 26.04.

## Instalación

```bash
git clone https://github.com/javier132006/javiermantoan-JsBach.git
cd javiermantoan-JsBach
sudo ./install/install_jsb
```

El instalador necesita Internet y hace todo:

1. Copia el proyecto a `/usr/local/JSBach`.
2. Instala las dependencias con `apt`: `socat`, `sqlite3`, `apache2`, `apache2-utils`, `netcat-openbsd`, `dhcpcd-base`, `iptables`, `expect`, `openssh-client`, `snmp` y `dnsmasq-base`.
3. Crea la base de datos y la configuración **a partir del PC donde se ejecuta**:
   - la WAN es la interfaz que tiene salida a Internet (DHCP);
   - las demás tarjetas Ethernet se añaden al bridge como puertos de la VLAN 1;
   - se crean las VLAN por defecto 1 (Admin) y 2 (DMZ).
4. Activa el servicio `jsbach_srv` y el de arranque automático.
5. Configura la web en Apache y pide la contraseña del usuario `admin`.

No se activa nada en la red hasta que pulses **Iniciar**. Si vuelves a ejecutar el instalador, conserva la base de datos y la configuración que ya existan.

Abre **http://localhost:8080/jsbach/main/main.cgi** y entra con `admin`.

### Opciones del instalador

| Opción | Qué hace |
|--------|----------|
| *(ninguna)* | Instalación completa |
| `-f` | Solo copia los ficheros |
| `-a` | Solo instala las dependencias |
| `-d` | Solo crea la base de datos y la WAN de este PC (si no existen) |
| `-s` | Solo instala los servicios y la web |
| `-w` | Solo configura la web en Apache |
| `-u [usuario]` | Crea un usuario de la web o cambia su contraseña |
| `-x` | Desinstala: detiene los módulos y quita servicios y web (conserva los datos) |

## Qué hace

Cada función es un **módulo** con las órdenes `iniciar`, `aturar` (detener), `configurar` y `estat` (estado).

| Módulo | Qué hace |
|--------|----------|
| `wan` | Conexión a Internet por DHCP o con IP fija. Al iniciarla, JSBach toma el control de la red en lugar de NetworkManager. |
| `lan` | Red interna sobre el bridge `br0`: VLAN (red y puerta de enlace) y puertos físicos con VLAN sin etiqueta y etiquetadas. |
| `enrutar` | Reenvío de paquetes IPv4 y NAT (`MASQUERADE`) para que la LAN salga a Internet por la WAN. |
| `switch` | Switchs TP-Link (Omada) por SNMPv3: estado, VLAN y puertos. Envía al switch las VLAN del router, guarda su configuración (por SSH) y hace copias en JSBach. |
| `tftp` | Servidor TFTP con **dnsmasq** (solo TFTP, sin DNS ni DHCP) en la VLAN 1, para que los switches se descarguen su configuración al restaurarlos. |
| `copies` | Copias de seguridad de la base de datos y la configuración WAN. |
| `model` | Plantilla. `scripts/scr_nova_funcio <nombre>` la copia para crear un módulo nuevo. |

### Interfaz web

Hecha con [Tabler](https://tabler.io) (iconos de Tabler Icons y gráficas con uPlot), copiados dentro del proyecto para que funcione sin Internet. Tema claro u oscuro según el sistema, con un botón para cambiarlo. Los estados, el mapa y las gráficas se actualizan solos cada pocos segundos.

- **Panel:** CPU, memoria, disco, temperatura y tiempo encendido del router; mapa de la red (Internet, WAN, router, LAN, VLAN y puertos) y tráfico en tiempo real de la WAN y la LAN.
- **WAN, LAN y Enrutar:** iniciar, detener y configurar cada módulo.
- **Switchs:** lista de switchs con su estado; en cada uno, qué VLAN lleva cada puerto, enviar la configuración, guardarla en el switch y copias.
- **Copias:** crear, descargar y restaurar copias de seguridad.
- **Registro:** quién ejecutó cada orden, cuándo y con qué resultado.

### Consola

`system/client_jsbach` es una consola interactiva con historial. Algunas órdenes:

```
wan estat
wan configurar guardar dhcp enp6s0
lan configurar vlan guardar 10 Invitados 10.0.10.0/24 10.0.10.1/24
lan configurar bridge guardar enp1s0f1 10 0
enrutar iniciar
switch llistar
switch estat sw-aula1
switch configurar port sw-aula1 49155 1/0/3 10 0
switch enviar sw-aula1
switch salvar sw-aula1
copies llistar
registre 20
```

## Protecciones

- **Acceso:** el servicio `jsbach_srv` (puerto 1234) solo acepta conexiones desde el propio equipo, y la web pide usuario y contraseña.
- **Datos:** los scripts validan todo lo que reciben, igual desde la web que desde la consola: IPs, redes que no se solapan, interfaces que existen, VLAN en uso, etc. Las VLAN 1 y 2 no se pueden borrar ni renombrar.
- **Parar lo que se inició:** al detener la WAN o el enrutamiento se deshace la configuración con la que se iniciaron, aunque después se haya cambiado.
- **Sin dobles:** no se puede iniciar algo que ya está en marcha ni detener algo parado.
- **Copias automáticas:** antes de cada cambio de configuración se guarda una copia (se conservan las 10 últimas).
- **Reinicios:** al encender el equipo se vuelven a iniciar los módulos que estaban activos, en orden: WAN, LAN y Enrutar.

## Switchs

Pensado para el switch **TP-Link SG2210MP (Omada)** y otros TP-Link Omada/JetStream con la MIB de VLAN de TP-Link (`TPLINK-DOT1Q-VLAN-MIB`). JSBach comprueba al consultarlo que el switch es compatible.

En el switch hay que:

1. Dejarlo en **modo independiente (Standalone)**. Si lo adopta un controlador Omada, el controlador puede deshacer los cambios.
2. Activar **SNMP** y crear un usuario **SNMPv3** con permiso de lectura y escritura (Maintenance → SNMP).
3. Para el botón **Guardar en el switch**: activar **SSH** y usar un usuario administrador. JSBach entra por SSH y ejecuta `copy running-config startup-config`, porque TP-Link no permite guardar por SNMP.

- **Enviar configuración** crea las VLAN del router que falten (nombre de 16 caracteres como máximo) y configura los puertos elegidos: acceso a una VLAN, o troncal con VLAN sin etiqueta y etiquetadas. Los puertos gestionados salen de las VLAN que no les tocan; el resto no se tocan.
- **Guardar en el switch** guarda la configuración en marcha como configuración de arranque (por SSH).
- **Copia en JSBach** guarda la **configuración completa** del switch (`show running-config` por SSH) en `/var/lib/jsbach/switchs/<switch>/` (las 10 últimas; solo las lee root). Sin usuario SSH solo puede guardar un resumen de VLAN y puertos por SNMP.
- **Restaurar / importar**: el switch se descarga una copia por TFTP desde JSBach con `copy tftp startup-config ip-address 10.0.1.1 filename ...` y queda como configuración de arranque. Sirve para el mismo switch o para uno nuevo que sustituya a otro. Antes se hace una copia de cómo estaba, y después la web ofrece **Reiniciar el switch** para aplicarla.

### Servidor TFTP (dnsmasq)

El TFTP de dnsmasq es de **solo lectura** (los switches pueden descargar, no subir), por eso las copias se hacen por SSH y dnsmasq se usa para restaurarlas. Escucha solo en la VLAN 1 (`br0.1`, `10.0.1.1`), así que necesita la LAN en marcha, y se detiene al detener la LAN. La carpeta que sirve (`/var/lib/jsbach/tftp`) está vacía salvo durante una restauración, cuando contiene solo la copia que se está importando, con un nombre aleatorio. Si el servidor está parado, JSBach lo enciende solo durante la importación.

```
tftp iniciar | aturar | estat
switch copia sw-aula1
switch restaurar sw-nuevo sw-aula1 sw-aula1_20261214-094518.cfg
switch reiniciar sw-nuevo
```

La columna del PVID cambia según el firmware de TP-Link; JSBach la detecta sola.

## Dónde se guarda cada cosa

| Qué | Dónde |
|-----|-------|
| Programa | `/usr/local/JSBach` |
| Base de datos y configuración WAN | `scripts/bd/jsbach.db`, `scripts/wan/wan.conf` (no se suben al repositorio) |
| Copias de seguridad | `/var/lib/jsbach/copies` |
| Contraseñas SNMPv3 y SSH de los switchs (solo root) | `/var/lib/jsbach/snmp` |
| Copias de la configuración de los switchs | `/var/lib/jsbach/switchs` |
| Carpeta del servidor TFTP (vacía salvo al restaurar) | `/var/lib/jsbach/tftp` |
| Registro de transferencias TFTP | `/var/log/jsbach/tftp.log` |
| Módulos que se inician al arrancar | `/var/lib/jsbach/moduls_actius` |
| Registro de órdenes | `/var/log/jsbach/ordres.log` |
| Usuarios de la web | `/etc/apache2/jsbach.htpasswd` |

## Estructura

```
cgi-bin/    interfaz web (CGI en Bash); static/ tiene Tabler, iconos, uPlot y sus licencias (LLICENCIES.md)
install/    instalador, servicios systemd y configuración de Apache
scripts/    módulos, base de datos y validaciones comunes (utils/utils)
system/     consola (jsbach_cli), cliente (client_jsbach) y arranque automático
```

## Autor

Javier Mantoan Dominguez · [LinkedIn](https://www.linkedin.com/in/javier-mantoan-dominguez) · [Portfolio](https://javier132006.github.io)
