#!/usr/bin/env python3
"""Switch simulat per a les proves de JSBach (telnet + client TFTP).

NOMÉS PER A PROVES: comprova JSBach contra el comportament que s'espera
d'un switch, no contra un switch real.

  fakeswitch.py serve <ip> <tplink|tplink-cfg|cisco> <dir_estat>
      Escolta telnet a <ip>:23. Usuari admin / contrasenya admin / enable admin.
      tplink-cfg: com tplink, però afegeix ".cfg" al nom dels fitxers TFTP.
      Estat a <dir_estat>/<ip>.startup (i .running per a cisco).
  fakeswitch.py tftp-get <ip_origen> <servidor> <fitxer> <desti>
  fakeswitch.py tftp-put <ip_origen> <servidor> <fitxer> <origen>
"""
import os
import socket
import struct
import sys
import threading

USUARI, PASSWORD, ENABLE = b"admin", b"admin", b"admin"
CONFIG_INICIAL = {
    "tplink": "#\nhostname SG2210MP\n#\nvlan 1\n name System-VLAN\n#\nuser name admin privilege admin secret 5 $1$abc$def\n#\nend\n",
    "cisco": "!\nhostname CiscoSW\n!\ninterface Vlan1\n ip address 10.0.1.3 255.255.255.0\n!\n",
}


# ---------------------------------------------------------------- TFTP
def tftp(origen, servidor, nom, mode, dades=b""):
    """mode "get": torna les dades; mode "put": envia dades. Excepció si falla."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((origen, 0))
    s.settimeout(3)
    op = 1 if mode == "get" else 2
    s.sendto(struct.pack("!H", op) + nom.encode() + b"\0octet\0", (servidor, 69))
    try:
        if mode == "get":
            rebut, bloc = b"", 1
            while True:
                paquet, adreca = s.recvfrom(1024)
                codi, num = struct.unpack("!HH", paquet[:4])
                if codi == 5:
                    raise OSError("TFTP error: " + paquet[4:].decode(errors="replace"))
                if codi == 3 and num == bloc:
                    rebut += paquet[4:]
                    s.sendto(struct.pack("!HH", 4, num), adreca)
                    if len(paquet) - 4 < 512:
                        return rebut
                    bloc += 1
        else:
            paquet, adreca = s.recvfrom(1024)
            codi, num = struct.unpack("!HH", paquet[:4])
            if codi != 4 or num != 0:
                raise OSError("TFTP error: " + paquet[4:].decode(errors="replace"))
            bloc = 1
            while True:
                tros = dades[(bloc - 1) * 512:bloc * 512]
                s.sendto(struct.pack("!HH", 3, bloc) + tros, adreca)
                paquet, _ = s.recvfrom(1024)
                codi, num = struct.unpack("!HH", paquet[:4])
                if codi != 4 or num != bloc:
                    raise OSError("TFTP error")
                if len(tros) < 512:
                    return b""
                bloc += 1
    finally:
        s.close()


# ---------------------------------------------------------------- telnet
def linies(conn):
    """Llegeix línies (fins a CR o LF) i treu NUL i les ordres IAC del telnet."""
    buf = b""
    while True:
        dades = conn.recv(4096)
        if not dades:
            return
        i = 0
        while i < len(dades):
            b = dades[i]
            if b == 255 and i + 1 < len(dades):  # IAC
                ordre = dades[i + 1]
                if ordre in (251, 252, 253, 254):
                    i += 3
                    continue
                if ordre == 250:  # SB ... IAC SE
                    fi = dades.find(b"\xff\xf0", i)
                    i = len(dades) if fi < 0 else fi + 2
                    continue
                i += 2
                continue
            if b in (13, 10):
                if buf:
                    yield buf
                buf = b""
            elif b != 0:
                buf += bytes([b])
            i += 1


class Sessio:
    def __init__(self, conn, ip, tipus, dir_estat):
        self.conn, self.ip, self.tipus, self.dir = conn, ip, tipus, dir_estat
        self.cisco = tipus == "cisco"
        self.host = "CiscoSW" if self.cisco else "SG2210MP"

    def fitxer(self, quin):
        return os.path.join(self.dir, f"{self.ip}.{quin}")

    def llegeix(self, quin):
        try:
            with open(self.fitxer(quin)) as f:
                return f.read()
        except FileNotFoundError:
            return CONFIG_INICIAL["cisco" if self.cisco else "tplink"]

    def desa(self, quin, text):
        with open(self.fitxer(quin), "w") as f:
            f.write(text)

    def diu(self, text):
        self.conn.sendall(text.replace("\n", "\r\n").encode())

    def run(self):
        l = linies(self.conn)
        try:
            self.diu("Username:" if self.cisco else "User:")
            usuari = next(l)
            self.diu(usuari.decode(errors="replace") + "\nPassword:")
            if next(l) != PASSWORD or usuari != USUARI:
                self.diu("\nLogin invalid.\n")
                return
            privilegi, config = False, False
            self.diu(f"\n{self.host}>")
            for linia in l:
                ordre = linia.decode(errors="replace").strip()
                self.diu(ordre + "\n")  # eco, com un switch real
                if ordre == "exit" and not config:
                    return
                if ordre == "enable":
                    self.diu("Password:")
                    privilegi = next(l) == ENABLE
                    if not privilegi:
                        self.diu("\n% Bad secrets\n")
                elif config:
                    if ordre == "end":
                        config = False
                    elif ordre.startswith("bad"):
                        self.diu("                ^\n% Invalid input detected at '^' marker.\n")
                    else:
                        self.desa("running", self.llegeix("running").rstrip("\n").removesuffix("end").rstrip("\n") + "\n" + ordre + "\n")
                elif not privilegi:
                    self.diu("Error: Bad command\n" if not self.cisco else "% Invalid input detected at '^' marker.\n")
                elif self.cisco:
                    self.cisco_ordre(ordre)
                    if ordre == "configure terminal":
                        config = True
                else:
                    self.tplink_ordre(ordre)
                self.diu(f"{self.host}{'(config)' if config else ''}{'#' if privilegi else '>'}")
        except StopIteration:
            return

    def cisco_ordre(self, ordre):
        if ordre == "show running-config":
            conf = self.llegeix("running")
            self.diu(f"Building configuration...\n\nCurrent configuration : {len(conf)} bytes\n{conf}end\n\n")
        elif ordre == "write memory":
            self.desa("startup", self.llegeix("running"))
            self.diu("Building configuration...\n[OK]\n")
        elif ordre in ("terminal length 0", "configure terminal"):
            pass
        else:
            self.diu("% Invalid input detected at '^' marker.\n")

    def tplink_ordre(self, ordre):
        p = ordre.split()
        if len(p) == 7 and p[0] == "copy" and p[3] == "ip-address" and p[5] == "filename":
            servidor, nom = p[4], p[6] + (".cfg" if self.tipus == "tplink-cfg" else "")
            try:
                if p[1:3] == ["startup-config", "tftp"]:
                    tftp(self.ip, servidor, nom, "put", self.llegeix("startup").encode() + b"\0")
                    self.diu("Start to backup the startup-config file...\nBackup user config file OK!\n")
                elif p[1:3] == ["tftp", "startup-config"]:
                    self.desa("startup", tftp(self.ip, servidor, nom, "get").decode(errors="replace"))
                    self.diu("Start to load user config file...\nOperation OK!\n")
                else:
                    self.diu("Error: Bad command\n")
            except OSError as e:
                self.diu(f"Error: TFTP transfer failed ({e})\n")
        elif ordre:
            self.diu("Error: Bad command\n")


def serve(ip, tipus, dir_estat):
    os.makedirs(dir_estat, exist_ok=True)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((ip, 23))
    srv.listen(5)
    while True:
        conn, _ = srv.accept()

        def atendre(c=conn):
            try:
                Sessio(c, ip, tipus, dir_estat).run()
            except OSError:
                pass
            finally:
                c.close()

        threading.Thread(target=atendre, daemon=True).start()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "serve" and len(a) == 4:
        serve(a[1], a[2], a[3])
    elif a and a[0] == "tftp-get" and len(a) == 5:
        with open(a[4], "wb") as f:
            f.write(tftp(a[1], a[2], a[3], "get"))
    elif a and a[0] == "tftp-put" and len(a) == 5:
        with open(a[4], "rb") as f:
            tftp(a[1], a[2], a[3], "put", f.read())
    else:
        sys.exit(__doc__)
