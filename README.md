# JSBach

Herramienta para convertir un PC con Linux en un router y administrarlo desde una interfaz web o una consola. Está hecha con scripts en Bash. Proyecto del curso 2026-2027 de la especialización en ciberseguridad.

> **Versión 0.01.** Desarrollado en Ubuntu 26.04.

## Instalación

> Guía paso a paso para una máquina recién instalada: [INSTALACION_LIMPIA.md](INSTALACION_LIMPIA.md).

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

No se activa nada en la red hasta que pulses **Iniciar**. Al final, el instalador muestra qué tarjeta ha elegido como WAN y cuáles como puertos de la LAN: revísalo antes de iniciar nada, sobre todo si administras el equipo por SSH. Si vuelves a ejecutar el instalador, conserva la base de datos y la configuración que ya existan (también `switchs.conf`, la lista de switchs y sus configuraciones).

Sin terminal (por ejemplo, desde un script), la contraseña del primer usuario web se lee de un fichero:

```bash
sudo JSBACH_WEB_PASSWORD_FILE=/root/pw.txt ./install/install_jsb
```

Abre **http://localhost:8080/jsbach/main/main.cgi** (o, desde la LAN, **http://10.0.1.1:8080/jsbach/main/main.cgi**) y entra con `admin`.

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
| `-h` | Muestra la ayuda (una opción desconocida muestra la ayuda y termina con error) |

## Qué hace

Cada función es un **módulo** con las órdenes `iniciar`, `aturar` (detener), `configurar` y `estat` (estado).

| Módulo | Qué hace |
|--------|----------|
| `wan` | Conexión a Internet por DHCP o con IP fija. JSBach controla la red en lugar de NetworkManager (ver abajo). |
| `lan` | Red interna sobre el bridge `br0`: VLAN (red y puerta de enlace) y puertos físicos con VLAN sin etiqueta y etiquetadas. |
| `enrutar` | Reenvío de paquetes IPv4 y NAT (`MASQUERADE`) para que la LAN salga a Internet por la WAN. |
| `switchs` | Switchs TP-Link (y Cisco) por telnet: lista de switchs, y guardar, descargar, cargar y enviar su configuración por TFTP. |
| `copies` | Copias de seguridad de la base de datos, la configuración WAN y los switchs (lista, `switchs.conf` y configuraciones guardadas). |
| `model` | Plantilla. `scripts/scr_nova_funcio <nombre>` la copia para crear un módulo nuevo. |

### Interfaz web

Hecha con [Tabler](https://tabler.io) (iconos de Tabler Icons y gráficas con uPlot), copiados dentro del proyecto para que funcione sin Internet. Tema claro u oscuro según el sistema, con un botón para cambiarlo. Los estados, el mapa y las gráficas se actualizan solos cada pocos segundos.

- **Panel:** CPU, memoria, disco, temperatura y tiempo encendido del router; mapa de la red (Internet, WAN, router, LAN, VLAN y puertos) y tráfico en tiempo real de la WAN y la LAN.
- **WAN, LAN y Enrutar:** iniciar, detener y configurar cada módulo.
- **Switchs:** lista con su estado; salvar la configuración de un switch en JSBach, enviarla, descargarla y cargar un fichero.
- **Copias:** crear, descargar y restaurar copias de seguridad.
- **Registro:** quién ejecutó cada orden, cuándo y con qué resultado.

### Consola

`system/client_jsbach` es una consola interactiva con historial. Habla con el servicio por el socket `/run/jsbach.sock`, que solo pueden usar root y la web, así que se ejecuta con `sudo /usr/local/JSBach/system/client_jsbach`. Algunas órdenes:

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

- **Acceso:** el servicio `jsbach_srv` escucha en un socket Unix (`/run/jsbach.sock`, `root:www-data`, permisos 660): solo root y la web pueden darle órdenes. La web pide usuario y contraseña y solo escucha en `127.0.0.1:8080` y en la IP de la LAN `10.0.1.1:8080`, nunca en la WAN.
- **Ficheros:** todo `/usr/local/JSBach` es de `root:root` y solo root puede modificarlo, porque el servicio lo ejecuta como root. Las contraseñas de los switchs (lista, `switchs.conf`, configuraciones y copias de seguridad) solo las puede leer root.
- **Web:** las acciones solo se ejecutan con un formulario POST de la propia web (con `Origin` o `Referer` del mismo servidor). Un enlace, una imagen o un formulario de otra página no ejecutan nada.
- **Cortafuegos de la WAN:** al iniciar la WAN no se acepta ninguna conexión nueva que entre por ella (ni la web ni SSH) y no se reenvía nada de la WAN a la LAN si no es una respuesta. Para abrir puertos TCP a la WAN, edita `scripts/wan/tallafocs.conf` (`WAN_PORTS_OBERTS="22"`) y reinicia la WAN.
- **Datos:** los scripts validan todo lo que reciben, igual desde la web que desde la consola: IPs, redes que no se solapan, interfaces que existen, VLAN en uso, etc. Las VLAN 1 y 2 no se pueden borrar ni renombrar.
- **Parar lo que se inició:** al detener la WAN o el enrutamiento se deshace la configuración con la que se iniciaron, aunque después se haya cambiado.
- **Sin dobles:** no se puede iniciar algo que ya está en marcha ni detener algo parado.
- **Copias automáticas:** antes de cada cambio de configuración se guarda una copia (se conservan las 10 últimas).
- **NetworkManager:** en Ubuntu Desktop, NetworkManager se quedaría la WAN por DHCP y sacaría los puertos del bridge. El instalador lo desactiva al arrancar el equipo y JSBach lo detiene al iniciar la WAN o la LAN; detener la WAN no lo vuelve a arrancar. Para volver a usarlo: `sudo systemctl enable --now NetworkManager NetworkManager-wait-online`. En Ubuntu Server no hay NetworkManager y no se hace nada.
- **SSH:** `wan iniciar` y `lan iniciar` se niegan si la sesión SSH con la que se administra el equipo pasa por la tarjeta WAN o por un puerto del bridge, porque la cortarían. Si es lo que quieres, desde la consola: `wan iniciar forcar` o `lan iniciar forcar`.
- **Ubuntu 26.04:** Apache ejecuta los CGI en un entorno aislado (sin `/proc` y con un espacio de nombres propio). Por eso la web habla con el servicio con `socat` (no con `nc`, que AppArmor bloquea ahí) y los datos del equipo del panel (CPU, memoria, carga) los da el servicio (`sistema estat`).
- **Reinstalar:** los ficheros de configuración que se conservan (`switchs.conf`, `tallafocs.conf`...) reciben las variables nuevas de la versión instalada, sin tocar las que ya tenían.
- **Reinicios:** al encender el equipo se vuelven a iniciar los módulos que estaban activos, en orden: WAN, LAN y Enrutar.

## Switchs

Módulo `switchs` (`scripts/switchs`). Los switchs se guardan en `scripts/switchs/llista`, una línea por switch (`nombre|ip|cred|usuario|contraseña|enable|tipo`). Ese fichero tiene permisos 600 y no se sube al repositorio porque lleva contraseñas. Los valores por defecto (usuario, contraseña, IP del servidor TFTP, carpeta de configuraciones) están en `scripts/switchs/switchs.conf`.

En el switch hay que activar **telnet** y tener un usuario administrador. La IP del switch tiene que ser de una red de la LAN (normalmente `10.0.1.2`, en la VLAN 1).

- **Salvar conf**: el switch TP-Link envía su configuración al servidor TFTP del router (`copy startup-config tftp ip-address 10.0.1.1 filename <nombre>.conf`) y JSBach la guarda en `scripts/switchs/confs/<nombre>.conf`. En un Cisco se lee el `running-config` por telnet.
- **Enviar conf**: el switch descarga la configuración guardada (`copy tftp startup-config ...`). Hay que reiniciarlo para que se aplique.
- **Descargar** y **Cargar**: bajar la configuración guardada o subir un fichero como configuración de un switch.

El servidor TFTP es `tftpd-hpa` (`/etc/default/tftpd-hpa`: `10.0.1.1:69`, `/srv/tftp`, opciones `--secure --create`). El instalador activa `net.ipv4.ip_nonlocal_bind` (`/etc/sysctl.d/90-jsbach.conf`) para que arranque aunque la LAN aún no tenga la IP `10.0.1.1`; además, al iniciar la LAN se arranca si no estaba en marcha.

Protección del TFTP: cada copia usa un nombre de fichero aleatorio (`<nombre>-<16 hex>`, o `.cfg` si el switch lo añade) que se borra de `/srv/tftp` en cuanto termina, y solo las IP de los switchs de la lista pueden hablar con el puerto UDP 69 (cadena `JSBACH_TFTP` de iptables). Así otro equipo de la LAN no puede leer ni falsificar la configuración de un switch.

```
switchs estat
switchs configurar guardar sw-aula1 10.0.1.2 tplink
switchs configurar editar sw-aula1 10.0.1.3
switchs configurar salvar_conf sw-aula1
switchs configurar enviar_conf sw-aula1
switchs configurar mostrar
switchs configurar esborrar sw-aula1
```

### Pendiente de comprobar con un switch real

Los switchs solo se han probado con un emulador. Con un TL-SG2210MP real hay que comprobar:

1. Que cada línea enviada por telnet (`texto CR NUL CR LF`) cuenta como **un** Enter.
2. Si al entrar con un usuario propio sin `enable` el switch queda en `#`; si queda en `>`, no puede ejecutar `copy`.
3. Que acepta `copy startup-config tftp ip-address <ip> filename <nombre>` y `copy tftp startup-config ...` con nombres de fichero de unos 25 caracteres con `-` (`<switch>-<16 hex>`, sin extensión), y cuánto tarda (JSBach espera como máximo `SW_ESPERA_TFTP` = 20 s). Si el switch añade `.cfg` al nombre, JSBach lo acepta igual: al salvar busca `<nombre>` y `<nombre>.cfg`, y al enviar ofrece los dos.
4. Los textos de error y de éxito de `copy tftp startup-config`.
5. Que el inicio de sesión no tarda más que las esperas fijas (`SW_ESPERA` = 1 s por paso).
6. Que guardar el `startup-config` (y no el `running-config`) es lo que se quiere.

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
