# JSBach

Herramienta para administrar un servidor Linux que hace de router, hecha con scripts en Bash. Proyecto del curso 2026-2027 de la especialización en ciberseguridad.

> **Estado: en desarrollo (versión 0.01).** El instalador todavía no está terminado y la interfaz web aún no tiene pantallas para los módulos `wan` y `enrutar`.

## Qué hace

Cada función del sistema es un **módulo** con las mismas órdenes: `iniciar`, `aturar`, `configurar` y `estat` (estado).

| Módulo | Qué hace |
|--------|----------|
| `wan` | Configura la conexión a internet (por DHCP o manual) y comprueba su estado: NetworkManager, IPv6 y servidor DNS. |
| `enrutar` | Activa y desactiva el reenvío de paquetes IPv4 y el NAT (`MASQUERADE` con iptables) para que la red interna salga por la WAN. |
| `model` | Módulo plantilla. `scripts/scr_nova_funcio <nombre>` lo copia para crear un módulo nuevo y lo registra en la consola. |

## Cómo se usa

- **Consola por red:** `system/jsbach_cli` recibe una orden por TCP (servicio systemd con `socat`, ver `install/jsbach_srv.service`) y la pasa al módulo que toca. `system/client_jsbach` es el cliente interactivo, con historial.
- **Interfaz web:** scripts CGI en `cgi-bin/` servidos con Apache (configuración en `install/jsbach_cgi_bin_site.conf`).

Ejemplo de órdenes en la consola:

```
wan estat
wan configurar guardar dhcp <interfaz>
enrutar iniciar
enrutar aturar
```

## Estructura

```
cgi-bin/    interfaz web (scripts CGI)
install/    instalador, variables de instalación, servicio systemd y configuración de Apache
scripts/    módulos (wan, enrutar, model), scripts de base de datos y utilidades comunes
system/     consola (jsbach_cli) y cliente (client_jsbach)
```

## Pendiente

- Terminar el instalador (copia de ficheros y activación del servicio).
- Completar la interfaz web (faltan las pantallas de `wan` y `enrutar`).

## Aviso

La consola por red no tiene autenticación todavía. Úsala solo en un entorno de laboratorio aislado.

## Autor

Javier Mantoan Dominguez · [LinkedIn](https://www.linkedin.com/in/javier-mantoan-dominguez) · [Portfolio](https://javier132006.github.io)
