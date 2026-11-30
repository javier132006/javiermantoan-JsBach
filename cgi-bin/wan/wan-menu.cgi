#!/bin/bash
# La interfície nova ja no fa servir menús en iframes: redirigim a la pàgina WAN
echo "Status: 302 Found"
echo "Location: /jsbach/wan/wan.cgi"
echo ""
