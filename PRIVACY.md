# Informativa sulla privacy — 5 Stelle W

**Ultimo aggiornamento: 22 dicembre 2026**

Questa informativa descrive il trattamento dei dati connesso al progetto software **5 Stelle W**, che monta in formato verticale 9:16 i video forniti dall’operatore e, su sua richiesta, li invia ai canali social configurati.

## 1. Chi tratta i dati

Il titolare del trattamento è Giovanni Currò, email: giovanni.curro9@gmail.com. Per richieste relative ai dati personali è possibile scrivere a questo indirizzo.

## 2. Come funziona il progetto

Il workflow, avviato manualmente tramite GitHub Actions, preleva un file video caricato dall’operatore nel repository GitHub, ne trascrive l’audio, genera un piano di montaggio e didascalie e produce un video 9:16. Non scarica video da YouTube o da altre piattaforme. L’invio ai servizi social configurati avviene solo se l’operatore lo seleziona espressamente al momento dell’avvio.

Il codice può pubblicare su Facebook e YouTube quando sono configurate le relative credenziali; l’invio a Instagram dipende anche dalla disponibilità di un URL video accessibile. Il pacchetto video e i testi vengono inviati a Telegram se il bot è configurato. Il client TikTok Content Posting API è opzionale e non effettua chiamate senza le credenziali e il token GitHub per la rotazione del refresh token. La modalità predefinita è `draft`, che invia il video alla inbox TikTok per il completamento da parte dell’utente; la modalità `publish` richiede configurazione esplicita, autorizzazioni e audit TikTok. La privacy del post dipende dall’impostazione configurata e dalle opzioni consentite dall’account.

## 3. Dati trattati e finalità

Il progetto può trattare:

- nome del file, titolo e nome dell’oratore indicati dall’operatore, per identificare il contenuto da elaborare;
- audio e immagini dei video selezionati, trascrizioni con riferimenti temporali e, se presente, materiale d’archivio fornito dall’operatore, per creare il montaggio;
- testi e didascalie generati, file video risultanti e informazioni tecniche sull’esito dei cicli di elaborazione;
- identificativi degli account, credenziali API e token necessari alle funzioni di elaborazione o pubblicazione.

I dati sono trattati per gestire l’elaborazione editoriale automatizzata, generare e distribuire i contenuti, mantenere lo storico tecnico delle attività e diagnosticare errori.

La trascrizione viene elaborata localmente dal workflow. Metadati e testo della trascrizione possono essere inviati al fornitore di intelligenza artificiale configurato per generare il piano di montaggio e le didascalie. Il progetto usa Gemini per impostazione predefinita, ma può essere configurato con un servizio compatibile alternativo. Si applicano anche le informative e le condizioni del fornitore selezionato.

## 4. Base giuridica

Il trattamento si fonda sul legittimo interesse del titolare a realizzare e diffondere contenuti di informazione e comunicazione politica (art. 6, par. 1, lett. f, GDPR). Per le altre persone riconoscibili nei video, il titolare acquisisce il consenso o verifica, prima della pubblicazione, un’altra base giuridica idonea. I dati che rivelano opinioni politiche sono trattati solo in presenza di una condizione prevista dall’art. 9 GDPR, ad esempio se resi manifestamente pubblici dall’interessato.

## 5. Destinatari e servizi esterni

In base alla configurazione, i dati strettamente necessari possono essere trattati da:

- GitHub, per repository, esecuzione dei workflow, conservazione dello storico e hosting GitHub Pages;
- il fornitore AI configurato, per la generazione editoriale;
- Meta (Facebook e Instagram), Google/YouTube, Telegram e TikTok se la funzione di pubblicazione è configurata e autorizzata.

Questi servizi operano secondo le proprie condizioni e informative. Il trattamento può comportare trasferimenti verso paesi diversi da quello dell’interessato, secondo le modalità e le garanzie dichiarate dai rispettivi fornitori.

## 6. Conservazione e pubblicità

I file video caricati come artifact GitHub Actions sono configurati per una conservazione di 7 giorni. Lo storico tecnico presente nel repository (`state/`) può essere conservato nei commit finché il titolare non lo rimuove. I dati pubblicati sui social sono soggetti alle impostazioni e ai tempi di conservazione delle rispettive piattaforme; il titolare non può controllarne autonomamente ogni copia o condivisione.

Le pagine HTML di questa informativa e dei termini sono statiche e non includono tracker o cookie di terze parti. GitHub può trattare dati tecnici di accesso secondo la propria informativa.

## 7. Diritti e contatti

Per esercitare i diritti previsti dalla normativa applicabile, inclusi accesso, rettifica, cancellazione, limitazione, opposizione e reclamo all’autorità di controllo competente, contattare Giovanni Currò, email: giovanni.curro9@gmail.com. Il titolare valuterà e gestirà le richieste secondo la legge applicabile.

## 8. Modifiche

Il titolare può aggiornare questa informativa quando cambia il progetto o la sua configurazione. La data in cima indica l’ultimo aggiornamento pubblicato.
