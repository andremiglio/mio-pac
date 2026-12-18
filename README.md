# PAC sotto controllo

Il ribilanciatore per chi investe ogni mese in ETF dall'Italia: **andremiglio.github.io/mio-pac**

Scegli i tuoi ETF e i pesi obiettivo, scrivi quanto hai già e quanto versi ogni mese. La pagina ti dice:

- **cosa comprare questo mese**, in euro interi, dando di più agli ETF rimasti sotto il loro peso, senza vendere niente e senza ordini sotto il minimo del tuo broker;
- **cosa sarebbe successo** con il tuo piano, con i prezzi veri dall'anno che scegli, confrontando tre metodi: versamento a chi è sotto peso, divisione fissa, divisione fissa con vendite ogni gennaio;
- **quante tasse eviti** rispetto a ribilanciare vendendo, con le aliquote italiane (26% su azioni, oro ed ETF misti; 12,5% sugli ETF di titoli di Stato).

Esempio già caricato: il mio piano (Nasdaq 100 40%, titoli di Stato eurozona 15%, titoli di Stato 1-3 anni 15%, oro 20%, Europa 10%).

## Come è fatto

- `etf_lista.json`: 20 ETF tra i più diffusi in Italia.
- `prezzi.py`: ogni giorno di Borsa, dopo la chiusura, GitHub Actions scarica i prezzi in euro (Borsa Italiana via Yahoo Finance), toglie i prezzi anomali e salva in `prezzi.json` il prezzo del 2 di ogni mese, l'ultimo prezzo e le variazioni.
- `motore.js`: tutti i calcoli, nel browser. I dati inseriti restano sul dispositivo di chi usa la pagina.
- `index.html`: la pagina.

Stima semplificata: non considera minusvalenze, bollo, commissioni e costi degli ETF già inclusi nei prezzi. Progetto dimostrativo, non è una consulenza finanziaria.
