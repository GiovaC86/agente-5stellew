# Informativa sulla privacy — 5 Stelle W

**Ultimo aggiornamento: 21 dicembre 2026**

Questa informativa descrive il trattamento dei dati connesso al progetto software **5 Stelle W**, che automatizza la selezione di contenuti video pubblici, la creazione di clip verticali 9:16 e la loro distribuzione sui canali social configurati.

> **Da completare prima di usare questa informativa per la registrazione o la pubblicazione:**
> Titolare del trattamento e contatto email: **[DA COMPILARE: titolare/contatto email]**.
> Il titolare deve inserire i propri dati reali e verificare che l’informativa corrisponda alla configurazione effettiva del servizio.

## 1. Chi tratta i dati

Il titolare del trattamento è **[DA COMPILARE: titolare/contatto email]**. Per richieste relative ai dati personali è possibile usare il contatto email che il titolare completerà in questo campo.

## 2. Come funziona il progetto

Il workflow eseguito tramite GitHub Actions può leggere feed RSS e URL di video pubblici, scaricare contenuti selezionati, trascriverne l’audio, generare un piano di montaggio e didascalie, produrre un video 9:16 e inviarlo ai servizi configurati.

Il codice può pubblicare su Facebook e YouTube quando sono configurate le relative credenziali; l’invio a Instagram dipende anche dalla disponibilità di un URL video accessibile. Il pacchetto video e i testi vengono inviati a Telegram se il bot è configurato. Il client TikTok Content Posting API è opzionale e non effettua chiamate senza le credenziali e il token GitHub per la rotazione del refresh token. La modalità predefinita è `draft`, che invia il video alla inbox TikTok per il completamento da parte dell’utente; la modalità `publish` richiede configurazione esplicita, autorizzazioni e audit TikTok. La privacy del post dipende dall’impostazione configurata e dalle opzioni consentite dall’account.

## 3. Dati trattati e finalità

Il progetto può trattare:

- URL, titoli, nomi dei canali e altri metadati associati a video e feed pubblici, per selezionare i contenuti da elaborare;
- audio e immagini dei video selezionati, trascrizioni con riferimenti temporali e, se presente, materiale d’archivio fornito dall’operatore, per creare il montaggio;
- testi e didascalie generati, file video risultanti e informazioni tecniche sull’esito dei cicli di elaborazione;
- identificativi degli account, credenziali API, token e, se configurati, cookie necessari alle funzioni di download o pubblicazione.

I dati sono trattati per gestire l’elaborazione editoriale automatizzata, generare e distribuire i contenuti, mantenere lo storico tecnico delle attività e diagnosticare errori.

La trascrizione viene elaborata localmente dal workflow. Metadati e testo della trascrizione possono essere inviati al fornitore di intelligenza artificiale configurato per generare il piano di montaggio e le didascalie. Il progetto usa Gemini per impostazione predefinita, ma può essere configurato con un servizio compatibile alternativo. Si applicano anche le informative e le condizioni del fornitore selezionato.

## 4. Base giuridica

Il titolare deve determinare e documentare la base giuridica applicabile a ciascun trattamento e verificare i diritti relativi ai contenuti e alle persone eventualmente riprese o citate. Questa informativa non sostituisce tale valutazione.

## 5. Destinatari e servizi esterni

In base alla configurazione, i dati strettamente necessari possono essere trattati da:

- GitHub, per repository, esecuzione dei workflow, conservazione dello storico e hosting GitHub Pages;
- il fornitore AI configurato, per la generazione editoriale;
- YouTube e altri servizi dai quali provengono feed o video pubblici;
- Meta (Facebook e Instagram), Google/YouTube, Telegram e TikTok se la funzione di pubblicazione è configurata e autorizzata.

Questi servizi operano secondo le proprie condizioni e informative. Il trattamento può comportare trasferimenti verso paesi diversi da quello dell’interessato, secondo le modalità e le garanzie dichiarate dai rispettivi fornitori.

## 6. Conservazione e pubblicità

I file video caricati come artifact GitHub Actions sono configurati per una conservazione di 7 giorni. Lo storico tecnico presente nel repository (`state/`) può essere conservato nei commit finché il titolare non lo rimuove. I dati pubblicati sui social sono soggetti alle impostazioni e ai tempi di conservazione delle rispettive piattaforme; il titolare non può controllarne autonomamente ogni copia o condivisione.

Le pagine HTML di questa informativa e dei termini sono statiche e non includono tracker o cookie di terze parti. GitHub può trattare dati tecnici di accesso secondo la propria informativa.

## 7. Diritti e contatti

Per esercitare i diritti previsti dalla normativa applicabile, inclusi accesso, rettifica, cancellazione, limitazione, opposizione e reclamo all’autorità di controllo competente, contattare **[DA COMPILARE: titolare/contatto email]**. Il titolare valuterà e gestirà le richieste secondo la legge applicabile.

## 8. Modifiche

Il titolare può aggiornare questa informativa quando cambia il progetto o la sua configurazione. La data in cima indica l’ultimo aggiornamento pubblicato.
