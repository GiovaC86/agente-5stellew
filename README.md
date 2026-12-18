# 5 Stelle W — Edizione 100% Gratuita (Serverless su GitHub Actions + API)

Zero costi fissi di VPS, zero abbonamenti a tool di scheduling e **zero token consumati su Claude Pro**. Paghi esclusivamente i centesimi della chiave API LLM (o usi il piano gratuito di Gemini Flash / Groq).

## Dove gira gratis sul Web?
1. **Calcolo & Rendering Remotion (0 €/mese):** gira sui runner cloud gratuiti di **GitHub Actions** (`.github/workflows/autonomous_5stellew.yml`), che si accendono da soli 3 volte al giorno (`08:15`, `13:15`, `19:15`), scaricano la clip, eseguono `faster-whisper` + **Remotion**, pubblicano e si spengono.
   - *Nota sui minuti gratuiti GitHub:* un repository privato GitHub Free include **2.000 minuti/mese gratis** (~130-180 esecuzioni al mese, perfette per 3 cicli al giorno). Se tieni il codice in un repo pubblico (le chiavi restano segrete e criptate in *GitHub Secrets*), i minuti sono **illimitati**.
2. **Pubblicazione Social (0 €/mese):** usa le API ufficiali gratuite dirette (`src/agent/direct_free_publishers.py`):
   - **Facebook (`facebook.com/5stellew`)** e **Instagram Reels**: Meta Graph API ufficiale (gratuita).
   - **YouTube Shorts**: YouTube Data API v3 ufficiale (gratuita).
   - **Bot Telegram**: ti recapita gratis ogni MP4 montato con le didascalie già pronte per TikTok e X (finché l'app developer TikTok non è approvata, pubblichi su TikTok/X in 5 secondi con 1 tap da Telegram, senza pagare i 30-100 €/mese degli scheduler commerciali o delle API a pagamento di X).

## Setup in 5 minuti (tutto da Browser, senza terminale)
1. Crea un nuovo repository su **GitHub** (es. `agente-5stellew`) e carica il contenuto di questa cartella.
2. Vai su **Settings -> Secrets and variables -> Actions -> New repository secret** e inserisci:
   - `GEMINI_API_KEY` (la tua chiave API)
   - `FB_PAGE_ID_5STELLEW` e `FB_PAGE_ACCESS_TOKEN` (token pagina permanente da Meta for Developers)
   - `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` (creato gratis con `@BotFather`)
   - *(Opzionali)* `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` e `IG_BUSINESS_USER_ID`
3. Vai nella scheda **Actions** del repository GitHub dal browser e clicca **"Run workflow"**: vedrai il primo reel animato *5 Stelle W* generato e pubblicato in cloud a costo zero.
4. Per alimentare il **Formato Combo (Conte + Giovanni Currò)**, carica quando vuoi qualche tuo reel `.mp4` nella cartella `data/curro_archive/` del repository direttamente dal browser di GitHub.
