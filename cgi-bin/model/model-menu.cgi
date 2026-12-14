#!/bin/bash
# Plantilla: el menú de cada mòdul és a pagina_inici (utils/comu.sh).
# Aquesta pàgina només porta a la pàgina del mòdul.
echo "Status: 303 See Other"
echo "Location: /jsbach/model/model.cgi"
echo "Content-Type: text/plain; charset=utf-8"
echo ""
echo "Vegeu /jsbach/model/model.cgi"
