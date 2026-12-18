// Motore di calcolo di "PAC sotto controllo". Gira nel browser; funziona anche con Node per i test.
// Tutti gli importi sono in euro. Nessun dato lascia il dispositivo.
(function (root) {
  const mi = s => { const [y, m] = s.split('-').map(Number); return y * 12 + m - 1; };   // "2021-03" -> indice mese
  const ms = i => `${Math.floor(i / 12)}-${String(i % 12 + 1).padStart(2, '0')}`;

  // prezzo di un ETF nel mese di indice i (giorno di acquisto), null se non c'è
  const prezzo = (e, i) => { const k = i - mi(e.dal); return k >= 0 && k < e.m.length ? e.m[k] : null; };
  const ultimoMese = e => mi(e.dal) + e.m.length - 1;

  // Divide un versamento: prima a chi è sotto il peso obiettivo, senza vendere niente.
  function dividi(v, valori, pesi) {
    const ids = Object.keys(pesi);
    const tot = ids.reduce((s, k) => s + (valori[k] || 0), 0) + v;
    const manca = Object.fromEntries(ids.map(k => [k, Math.max(0, tot * pesi[k] - (valori[k] || 0))]));
    const s = ids.reduce((a, k) => a + manca[k], 0);
    return Object.fromEntries(ids.map(k => [k, s > 0 ? v * manca[k] / s : v * pesi[k]]));
  }

  // Trasforma la divisione ideale in ordini veri: niente ordini sotto il minimo del broker, euro interi.
  function ordini(v, ideale, minimo) {
    let ids = Object.keys(ideale).filter(k => ideale[k] > 1e-9);
    const out = Object.fromEntries(Object.keys(ideale).map(k => [k, 0]));
    if (!ids.length || v <= 0) return out;
    for (;;) {
      const s = ids.reduce((a, k) => a + ideale[k], 0);
      const alloc = Object.fromEntries(ids.map(k => [k, v * ideale[k] / s]));
      const sotto = ids.filter(k => alloc[k] < minimo);
      if (!sotto.length || ids.length === 1) {
        const intero = Number.isInteger(v);
        const base = Object.fromEntries(ids.map(k => [k, intero ? Math.floor(alloc[k]) : Math.floor(alloc[k] * 100) / 100]));
        let resto = Math.round((v - ids.reduce((a, k) => a + base[k], 0)) * (intero ? 1 : 100));
        ids.slice().sort((a, b) => (alloc[b] - base[b]) - (alloc[a] - base[a])).forEach(k => {
          if (resto > 0) { base[k] += intero ? 1 : 0.01; resto--; }
        });
        ids.forEach(k => out[k] = Math.round(base[k] * 100) / 100);
        return out;
      }
      sotto.sort((a, b) => alloc[a] - alloc[b]);
      ids = ids.filter(k => k !== sotto[0]);
    }
  }

  // Rendimento annuo del denaro investito (flussi: [anni dall'inizio, importo]; versamenti negativi)
  function irr(flussi) {
    const f = r => flussi.reduce((s, [t, v]) => s + v / Math.pow(1 + r, t), 0);
    let lo = -0.99, hi = 3;
    if (f(lo) * f(hi) > 0) return null;
    for (let k = 0; k < 200; k++) { const mid = (lo + hi) / 2; if (f(lo) * f(mid) <= 0) hi = mid; else lo = mid; }
    return (lo + hi) / 2;
  }

  // Ripercorre un PAC mese per mese.
  // modo: 'suggerito' (versamento a chi è sotto peso), 'fisso' (sempre gli stessi pesi),
  //       'vendi' (pesi fissi e ogni gennaio vende i sovrappeso per tornare ai pesi, pagando le tasse)
  function simula(etf, pesi, opz, modo) {
    const ids = Object.keys(pesi);
    const E = Object.fromEntries(ids.map(k => [k, etf[k]]));
    const inizio = Math.max(mi(opz.inizio), ...ids.map(k => mi(E[k].dal)));
    const fine = Math.min(...ids.map(k => ultimoMese(E[k])));
    const q = {}, costo = {};
    ids.forEach(k => { q[k] = 0; costo[k] = 0; });
    let versato = 0, tasse = 0, maxScost = 0, venduto = 0;
    const flussi = [], storia = [], serie = [];
    for (let i = inizio; i <= fine; i++) {
      const p = Object.fromEntries(ids.map(k => [k, prezzo(E[k], i)]));
      const valori = Object.fromEntries(ids.map(k => [k, q[k] * p[k]]));
      const tot = ids.reduce((s, k) => s + valori[k], 0);
      if (tot > 0) {
        const pp = Object.fromEntries(ids.map(k => [k, valori[k] / tot * 100]));
        ids.forEach(k => { maxScost = Math.max(maxScost, Math.abs(pp[k] - pesi[k] * 100)); });
        storia.push({ mese: ms(i), pesi: pp });
      }
      const v = i === inizio && opz.primo > 0 ? opz.primo : opz.mensile;
      const acq = modo === 'suggerito' ? dividi(v, valori, pesi) : Object.fromEntries(ids.map(k => [k, v * pesi[k]]));
      ids.forEach(k => { q[k] += acq[k] / p[k]; costo[k] += acq[k]; });
      versato += v;
      flussi.push([(i - inizio) / 12, -v]);
      serie.push({ mese: ms(i), versato, valore: ids.reduce((s, k) => s + q[k] * p[k], 0) });
      if (modo === 'vendi' && i > inizio && i % 12 === 0) {           // gennaio: ribilancia vendendo
        const val = Object.fromEntries(ids.map(k => [k, q[k] * p[k]]));
        const t = ids.reduce((s, k) => s + val[k], 0);
        let cassa = 0;
        ids.forEach(k => {
          const eccesso = val[k] - t * pesi[k];
          if (eccesso > 0.005) {
            const quote = eccesso / p[k], medio = costo[k] / q[k];
            const guadagno = eccesso - quote * medio;
            const tassa = Math.max(0, guadagno) * (E[k].tassa / 100);
            q[k] -= quote; costo[k] -= quote * medio; tasse += tassa; venduto += eccesso; cassa += eccesso - tassa;
          }
        });
        if (cassa > 0) {
          const compra = dividi(cassa, Object.fromEntries(ids.map(k => [k, q[k] * p[k]])), pesi);
          ids.forEach(k => { q[k] += compra[k] / p[k]; costo[k] += compra[k]; });
        }
      }
    }
    const ultimo = Object.fromEntries(ids.map(k => [k, E[k].ultimo]));
    const valori = Object.fromEntries(ids.map(k => [k, q[k] * ultimo[k]]));
    const valore = ids.reduce((s, k) => s + valori[k], 0);
    const tassaUscita = ids.reduce((s, k) => s + Math.max(0, valori[k] - costo[k]) * E[k].tassa / 100, 0);
    const dataFine = ids.map(k => E[k].data).sort()[0];
    const anni = (mi(dataFine.slice(0, 7)) - inizio) / 12 + (Number(dataFine.slice(8, 10)) - 1) / 365;
    const r = irr(flussi.concat([[anni, valore]]));
    return {
      modo, inizio: ms(inizio), fine: ms(fine), mesi: fine - inizio + 1, versato, valore, tasse, venduto,
      tassaUscita, netto: valore - tassaUscita, maxScost, storia, serie,
      rendimento: anni > 0.5 && r != null ? r * 100 : null,
      pesiFinali: Object.fromEntries(ids.map(k => [k, valore ? valori[k] / valore * 100 : 0])),
    };
  }

  // Come si è comportato un mix di ETF (investimento unico, pesi mantenuti ogni mese)
  function profilo(etf, pesi, da) {
    const ids = Object.keys(pesi);
    const s = Math.max(mi(da), ...ids.map(k => mi(etf[k].dal))), f = Math.min(...ids.map(k => ultimoMese(etf[k])));
    let v = 1, picco = 1, calo = 0, annoPrima = 1, peggiorAnno = 0;
    for (let i = s + 1; i <= f; i++) {
      let r = 0;
      ids.forEach(k => { r += pesi[k] * (prezzo(etf[k], i) / prezzo(etf[k], i - 1) - 1); });
      v *= 1 + r; picco = Math.max(picco, v); calo = Math.min(calo, v / picco - 1);
      if (i % 12 === 0) { peggiorAnno = Math.min(peggiorAnno, v / annoPrima - 1); annoPrima = v; }
    }
    return { da: ms(s), rendimento: (Math.pow(v, 12 / (f - s)) - 1) * 100, calo: calo * 100, peggiorAnno: peggiorAnno * 100 };
  }

  // Cosa comprare questo mese
  function questoMese(pesi, posseduto, versamento, minimo) {
    const ideale = dividi(versamento, posseduto, pesi);
    return { ideale, ordini: ordini(versamento, ideale, minimo) };
  }

  const API = { mi, ms, prezzo, ultimoMese, dividi, ordini, irr, simula, questoMese, profilo };
  if (typeof module !== 'undefined') module.exports = API; else root.Motore = API;
})(this);
