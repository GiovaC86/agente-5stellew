# 5 Stelle W — Montaggio dei propri video su GitHub Actions

Carichi un tuo video, avvii il montaggio dal browser e scarichi un reel 9:16 con sottotitoli, grafica *5 Stelle W* e didascalie pronte. Non scarica nulla da YouTube e **non pubblica nulla** se non lo chiedi.

## Come montare un video
1. Apri **Releases** nel repository ed entra nella bozza **video-sorgenti** (matita *Edit*). Se non esiste: *Draft a new release*, tag e titolo `video-sorgenti`.
2. Trascina il file (MP4, MOV o M4V, fino a 2 GB) nell'area degli allegati e premi **Save draft**, non *Publish*: finché è una bozza la vede solo chi può modificare il repository.
3. Apri **Actions → 5 Stelle W — Monta un mio video → Run workflow**. Indica il nome del file se nella release ce n'è più di uno.
4. A fine esecuzione apri la pagina della run e scarica **reel-5stellew-…** da *Artifacts*: contiene l'MP4 e un `.txt` con le didascalie. Resta disponibile 7 giorni.

I video fino a 65 secondi vengono montati per intero; da quelli più lunghi l'IA sceglie il passaggio migliore. Ricontrolla sempre sottotitoli, dati e didascalie prima di pubblicare.

Il repository è pubblico: Artifact e log sono accessibili ad altri utenti GitHub. Usa solo materiale che può diventare pubblico.

## Pubblicazione
È disattivata. La casella **PUBBLICA SUBITO** di *Run workflow* invia il video, senza ulteriori conferme, a tutti i canali con credenziali configurate. Le credenziali non vengono passate al programma se la casella è vuota.

## Bozze su TikTok
La casella **BOZZA** di *Run workflow* invia il reel solo alla inbox TikTok dell'account collegato: lo completi e pubblichi tu dall'app. La didascalia non viaggia con la bozza, copiala dal file `.txt`.

Collegamento, da fare una volta:
1. Nel portale TikTok apri la scheda **Sandbox** e copia *Client key* e *Client secret* (non quelli di Production).
2. Su GitHub crea un token *fine-grained* limitato a questo repository, con permesso **Secrets: Read and write**.
3. In *Settings → Secrets and variables → Actions* aggiungi `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` e `TIKTOK_REFRESH_TOKEN_STORE_TOKEN` (il token del punto 2).
4. Apri la [pagina di collegamento](https://giovac86.github.io/agente-5stellew/tiktok-demo.html), incolla la *Client key*, costruisci il link, autorizza e copia il codice.
5. Avvia subito **Actions → 5 Stelle W — Collega TikTok** con quel codice: `TIKTOK_REFRESH_TOKEN` viene salvato da solo.

Se il token GitHub scade o TikTok revoca l'accesso, ripeti il collegamento.

## Se l'esecuzione è rossa
Non è stato prodotto un MP4 oppure un passaggio è fallito: il motivo è nel log del passaggio segnato in rosso.

## Secrets (Settings → Secrets and variables → Actions)
- `GEMINI_API_KEY`: necessaria per scegliere il taglio e scrivere le didascalie. La trascrizione viene inviata a Gemini.
- Solo per pubblicare: `FB_PAGE_ID_5STELLEW`, `FB_PAGE_ACCESS_TOKEN`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- `YT_COOKIES_B64` non è più usato dal workflow e può essere eliminato.
