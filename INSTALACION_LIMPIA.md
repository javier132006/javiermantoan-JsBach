# Instalar JSBach en una máquina limpia (paso a paso)

Guía para instalar JSBach desde cero en un Ubuntu recién instalado (Desktop o Server, 24.04 o 26.04) y dejarlo funcionando como router. Para las pruebas con el switch, sigue después con [PASO_A_PASO.md](PASO_A_PASO.md) a partir de la **Parte 2**.

Haz los pasos en orden. En cada uno se dice qué tiene que salir; si sale otra cosa, para y mira **«Si algo sale mal»** al final.

> **Importante:** haz la instalación **delante del equipo** (teclado y pantalla), no por SSH. Al iniciar la WAN o la LAN, JSBach se queda con la red del equipo: detiene NetworkManager y, si tu sesión SSH pasa por una de esas tarjetas, se cortaría (JSBach se niega a hacerlo, pero mejor no depender de eso).

---

## 0. Antes de empezar

Apunta los nombres de tus tarjetas de red:

```bash
ip -br link
```

Te saldrá algo como `enp6s0`, `enp1s0f0`, `enp1s0f1`… Decide:

| Qué | Cuál es | Ejemplo |
|-----|---------|---------|
| **WAN**: la tarjeta con el cable que va a Internet | | `enp6s0` |
| **LAN**: la tarjeta (o tarjetas) que irán al switch o a los PCs | | `enp1s0f1` |

Comprueba que **ahora tienes Internet** por la tarjeta WAN (la instalación descarga paquetes):

```bash
ping -c 2 archive.ubuntu.com
```

Deja **desconectado el cable de la LAN** hasta el paso 6.

---

## 1. Conseguir el código

**Opción A: con el zip** (por ejemplo, en un USB). Cópialo a tu carpeta personal y descomprímelo:

```bash
cd ~
unzip javiermantoan-JsBach-fix-v3.zip
cd javiermantoan-JsBach-fix
```

(Si no tienes `unzip`: `sudo apt install -y unzip`, o descomprímelo con el explorador de archivos.)

**Opción B: con git.** Mientras los arreglos no estén en `main`, hay que bajar la rama de la pull request:

```bash
sudo apt install -y git
cd ~
git clone -b fix/informe-proves-vm https://github.com/javier132006/javiermantoan-JsBach.git
cd javiermantoan-JsBach
```

(Cuando se haga el merge, basta con `git clone https://github.com/javier132006/javiermantoan-JsBach.git`.)

---

## 2. Instalar

Desde la carpeta del proyecto:

```bash
sudo ./install/install_jsb
```

Tarda unos minutos (instala `apache2`, `socat`, `tftpd-hpa`, etc.). Hacia el final te pedirá **la contraseña del usuario `admin` de la web**, dos veces (no se ve mientras escribes). Usa una de **8 caracteres o más** y apúntala.

Al final debe salir **`🎉 JSBach instal·lat`** y, un poco más arriba, un recuadro como este:

```
┌─ Revisa-ho a la web abans d'iniciar res ─────────
│ WAN:              enp6s0
│ Ports de la LAN:  enp1s0f1
```

Comprueba que **la WAN y los puertos de la LAN son los que apuntaste en el paso 0**. Si no lo son, no pasa nada: lo cambias en la web en el paso 4.

---

## 3. Comprobar que todo está en marcha

```bash
systemctl is-active jsbach_srv apache2 tftpd-hpa
```

Tienen que salir **tres `active`**.

```bash
ls -l /run/jsbach.sock
```

Tiene que salir `srw-rw---- 1 root www-data … /run/jsbach.sock`.

```bash
echo "wan estat" | sudo nc -U /run/jsbach.sock
```

Tiene que salir `DESACTIVAT` (la WAN todavía no está iniciada; es lo normal).

---

## 4. Entrar en la web y revisar la configuración

Abre en el navegador del equipo:

**http://localhost:8080/jsbach/main/main.cgi**

Usuario `admin` y la contraseña del paso 2.

Comprueba:

1. **Panel:** se ven CPU, memoria, disco y tiempo encendido (con números, no vacíos). **No** debe salir el aviso rojo «No hay conexión con el servicio jsbach_srv».
2. **WAN:** modo **DHCP** y la tarjeta WAN correcta. Si no es la tuya, cámbiala y pulsa Guardar.
3. **LAN:**
   - VLAN 1 (Admin) `10.0.1.0/24`, puerta de enlace `10.0.1.1/24`, y VLAN 2 (DMZ) `10.0.2.0/24`.
   - En los puertos del bridge, tu tarjeta LAN en **VLAN 1 sin etiqueta**. Si falta, añádela; si sobra alguna (por ejemplo, la WAN o una que no uses), quítala.

---

## 5. Iniciar la WAN

En **WAN**, pulsa **Iniciar**.

- Debe quedar **Activo** en unos segundos (en DHCP la IP puede tardar hasta 10 s; recarga la página).
- **Es normal** que el icono de red de Ubuntu diga «desconectado»: NetworkManager se ha detenido y ahora la red la lleva JSBach.
- Comprueba que sigue habiendo Internet:

```bash
ping -c 2 archive.ubuntu.com
```

Si no se activa, mira «Si algo sale mal».

---

## 6. Iniciar la LAN

1. Conecta ahora el cable de la LAN (al switch o a un PC).
2. En **LAN**, pulsa **Iniciar**.
3. Comprueba que el router tiene su IP en la VLAN 1:

```bash
ip -br a show br0.1
```

Tiene que salir `br0.1 … 10.0.1.1/24`.

```bash
systemctl is-active tftpd-hpa
```

Tiene que salir `active` (lo necesitarán los switches).

---

## 7. Iniciar Enrutar (salida a Internet para la LAN)

En **Enrutar**, pulsa **Iniciar**. Debe quedar **Activo** y en «Reenvío IPv4» debe poner **activado**.

**Prueba desde un PC de la LAN.** JSBach **no da IP por DHCP** a la LAN, así que pon al PC una IP fija:

| Campo | Valor |
|-------|-------|
| IP | `10.0.1.10` |
| Máscara | `255.255.255.0` (`/24`) |
| Puerta de enlace | `10.0.1.1` |
| DNS | `1.1.1.1` (o `8.8.8.8`) |

Desde ese PC:

- `ping 10.0.1.1` → responde el router.
- `ping 1.1.1.1` → sale a Internet.
- En el navegador, **http://10.0.1.1:8080/jsbach/main/main.cgi** abre la web del router (pide usuario y contraseña).

---

## 8. Hacer una copia de seguridad

En **Copias**, pulsa **Crear copia ahora**. Así, si algo se tuerce en las pruebas, puedes volver a este punto con **Restaurar**.

A partir de aquí, para el switch, sigue con [PASO_A_PASO.md](PASO_A_PASO.md) desde la **Parte 2** (la Parte 1 ya la has hecho con esta guía).

---

## 9. Comprobar el reinicio (opcional, pero recomendable)

```bash
sudo reboot
```

Al volver a arrancar, sin tocar nada, la WAN, la LAN y Enrutar deben estar otra vez **Activo** en la web (JSBach vuelve a iniciar los módulos que estaban en marcha, en ese orden).

---

## Si algo sale mal

| Qué pasa | Qué hacer |
|----------|-----------|
| La web dice **«No hay conexión con el servicio jsbach_srv»** | `sudo systemctl restart jsbach_srv` y recarga. Si sigue: `journalctl -u jsbach_srv -n 30 --no-pager` |
| Un botón dice que ha ido mal | Abre el desplegable **«Salida del script»**: la línea `Error: …` dice el motivo |
| **WAN no se activa** (DHCP) | `sudo bash -c 'source /usr/local/JSBach/scripts/wan/wan_iniciar_aturar; fnc_wan_atura_dhcpcd enp6s0'` (con tu tarjeta WAN) y vuelve a pulsar Iniciar |
| WAN o LAN dicen **«hi ha una sessió SSH per …»** | Lo estás haciendo por SSH por esa tarjeta. Hazlo desde la consola del equipo |
| La LAN no sale a Internet | Comprueba que WAN, LAN **y** Enrutar están en Activo, y la IP/puerta de enlace del PC (paso 7) |
| Ver qué se ha hecho y con qué resultado | Página **Registro** de la web, o `sudo tail -n 30 /var/log/jsbach/ordres.log` |
| Errores de la web | `sudo tail -n 30 /var/log/apache2/error_jsbach.log` |
| Olvidaste la contraseña de la web | `sudo /usr/local/JSBach/install/install_jsb -u admin` |

### Volver a dejar el equipo como estaba

1. En la web, detén **Enrutar**, después **LAN** y después **WAN**.
2. Si quieres quitar JSBach (los datos se conservan en `/usr/local/JSBach`):

```bash
sudo /usr/local/JSBach/install/install_jsb -x
```

(Pide escribir `SI` para confirmar.)

3. Vuelve a activar NetworkManager para recuperar la red normal de Ubuntu:

```bash
sudo systemctl enable --now NetworkManager NetworkManager-wait-online
```
