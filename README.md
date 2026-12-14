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
2. Instala las dependencias con `apt`: `socat`, `sqlite3`, `apache2`, `apache2-utils`, `netcat-openbsd`, `dhcpcd-base`, `iptables`, `tftpd-hpa` y `telnet`. También deja `tftpd-hpa` escuchando en `10.0.1.1` con la carpeta `/srv/tftp`.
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
| `switchs` | Switchs TP-Link (y Cisco) por telnet: lista de switchs, y guardar, descargar, cargar y enviar su configuración por TFTP. |
| `copies` | Copias de seguridad de la base de datos y la configuración WAN. |
| `model` | Plantilla. `scripts/scr_nova_funcio <nombre>` la copia para crear un módulo nuevo. |

### Interfaz web

Hecha con [Tabler](https://tabler.io) (iconos de Tabler Icons y gráficas con uPlot), copiados dentro del proyecto para que funcione sin Internet. Tema claro u oscuro según el sistema, con un botón para cambiarlo. Los estados, el mapa y las gráficas se actualizan solos cada pocos segundos.

- **Panel:** CPU, memoria, disco, temperatura y tiempo encendido del router; mapa de la red (Internet, WAN, router, LAN, VLAN y puertos) y tráfico en tiempo real de la WAN y la LAN.
- **WAN, LAN y Enrutar:** iniciar, detener y configurar cada módulo.
- **Switchs:** lista con su estado; salvar la configuración de un switch en JSBach, enviarla, descargarla y cargar un fichero.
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
switchs estat
switchs configurar guardar sw-aula1 10.0.1.2 tplink propies admin CLAVE CLAVE
switchs configurar salvar_conf sw-aula1
switchs configurar enviar_conf sw-aula1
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

Módulo `switchs` (`scripts/switchs`). Los switchs se guardan en `scripts/switchs/llista`, una línea por switch (`nombre|ip|cred|usuario|contraseña|enable|tipo`). Ese fichero tiene permisos 600 y no se sube al repositorio porque lleva contraseñas. Los valores por defecto (usuario, contraseña, IP del servidor TFTP, carpeta de configuraciones) están en `scripts/switchs/switchs.conf`.

En el switch hay que activar **telnet** y tener un usuario administrador. La IP del switch tiene que ser de una red de la LAN (normalmente `10.0.1.2`, en la VLAN 1).

- **Salvar conf**: el switch TP-Link envía su configuración al servidor TFTP del router (`copy startup-config tftp ip-address 10.0.1.1 filename <nombre>.conf`) y JSBach la guarda en `scripts/switchs/confs/<nombre>.conf`. En un Cisco se lee el `running-config` por telnet.
- **Enviar conf**: el switch descarga la configuración guardada (`copy tftp startup-config ...`). Hay que reiniciarlo para que se aplique.
- **Descargar** y **Cargar**: bajar la configuración guardada o subir un fichero como configuración de un switch.

El servidor TFTP es `tftpd-hpa` (`/etc/default/tftpd-hpa`: `10.0.1.1:69`, `/srv/tftp`, opciones `--secure --create`). Si arranca el equipo y la LAN aún no tiene la IP `10.0.1.1`, el servicio falla: inicia la LAN y ejecuta `sudo systemctl restart tftpd-hpa`.

```
switchs estat
switchs configurar guardar sw-aula1 10.0.1.2 tplink
switchs configurar editar sw-aula1 10.0.1.3
switchs configurar salvar_conf sw-aula1
switchs configurar enviar_conf sw-aula1
switchs configurar mostrar
switchs configurar esborrar sw-aula1
```

## Dónde se guarda cada cosa

| Qué | Dónde |
|-----|-------|
| Programa | `/usr/local/JSBach` |
| Base de datos y configuración WAN | `scripts/bd/jsbach.db`, `scripts/wan/wan.conf` (no se suben al repositorio) |
| Copias de seguridad | `/var/lib/jsbach/copies` |
| Lista de switchs (con contraseñas, solo root) | `scripts/switchs/llista` (no se sube al repositorio) |
| Configuraciones de los switchs | `scripts/switchs/confs` (no se suben al repositorio) |
| Carpeta del servidor TFTP | `/srv/tftp` |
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
