---
name: ponte-5stellew
description: Controlla da remoto lo stato del motore cloud autonomo "5 Stelle W" o invia un reel di Giovanni Curro appena montato al pool Combo cloud. Consuma pochissimi token perche il motore gira interamente su server web esterno.
---

# Ponte Cloud 5 Stelle W (Zero-Load per Claude Pro)

L'agente `5 Stelle W` gira 24/7 in autonomia sul tuo server web cloud, fuori da Claude Code.
Usa questa skill **solo** quando Giovanni chiede esplicitamente di:
1. Inviare un reel appena prodotto in `strategia-politica/montatore/output/` al pool Combo di `5 Stelle W`:
   ```bash
   curl -u "$DASHBOARD_USER:$DASHBOARD_PASSWORD" \
     -F "file=@strategia-politica/montatore/output/<file.mp4>" \
     -F "keywords=<parole_chiave>" \
     -F "summary=<sintesi_1_frase>" \
     "$CLOUD_5STELLEW_URL/upload-curro"
   ```
2. Forzare una scansione immediata del radar:
   ```bash
   curl -X POST -u "$DASHBOARD_USER:$DASHBOARD_PASSWORD" "$CLOUD_5STELLEW_URL/trigger"
   ```
Non leggere mai log lunghi o file video dentro Claude: lascia fare tutto al server web.
