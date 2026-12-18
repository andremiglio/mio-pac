# Il mio PAC, sotto controllo

Un robot che tiene in ordine il mio piano di accumulo (PAC) in 5 ETF.

Ogni giorno di Borsa, dopo la chiusura, GitHub Actions:
1. scarica i prezzi in euro dei 5 strumenti (Borsa Italiana, via Yahoo Finance);
2. ripercorre il piano mese per mese, dividendo ogni versamento in modo da riportare verso il peso obiettivo chi è rimasto indietro, senza mai vendere;
3. calcola valore, pesi attuali, scostamenti e come dividere il prossimo versamento;
4. ripete lo stesso calcolo come simulazione dal 2021, per confrontarlo con una divisione fissa;
5. salva `dati.json`, che la pagina `index.html` legge.

| Strumento | ISIN | Peso |
|---|---|---|
| iShares Nasdaq 100 UCITS ETF (Acc) | IE00B53SZB19 | 40% |
| Xtrackers II Eurozone Government Bond UCITS ETF 1C | LU0290355717 | 15% |
| Amundi Euro Government Bond 1-3Y UCITS ETF Acc | LU1650487413 | 15% |
| Invesco Physical Gold ETC | IE00B579F325 | 20% |
| iShares Core MSCI Europe UCITS ETF EUR (Acc) | IE00B4K48X80 | 10% |

Gli importi nei file pubblici sono in "quote di versamento" (1 = un versamento mensile): gli euro si vedono solo nella pagina, sul dispositivo di chi scrive il proprio versamento.

Progetto personale e dimostrativo, non è una consulenza finanziaria.
