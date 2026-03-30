/* ============================================================
   calculators.js – Alle Finanzrechner
   Abhängigkeiten: main.js (fmt, fmtEur, fmtPct)
   ============================================================ */

/* ── Hilfsfunktionen ── */
const fmt    = (n, d=0) => new Intl.NumberFormat('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}).format(n);
const fmtEur = (n, d=0) => fmt(n,d) + ' €';
const fmtPct = (n, d=2) => fmt(n,d) + ' %';

/* ── Annuität berechnen ── */
function calcAnnuity(principal, annualRate, annualRepayment) {
  const monthlyRate = annualRate / 100 / 12;
  const monthlyTotal = principal * (annualRate / 100 + annualRepayment / 100) / 12;
  return {
    monthlyRate,
    monthlyTotal,
    monthlyInterest: principal * monthlyRate,
    monthlyRepayment: monthlyTotal - principal * monthlyRate
  };
}

/* ── Tilgungsplan (n Jahre) ── */
function calcAmortizationSchedule(principal, annualRate, annualRepayment, years) {
  const monthly = principal * (annualRate / 100 + annualRepayment / 100) / 12;
  const mRate = annualRate / 100 / 12;
  let balance = principal;
  const schedule = [];
  for (let y = 1; y <= years; y++) {
    let yearInterest = 0, yearRepayment = 0;
    for (let m = 0; m < 12; m++) {
      const interest = balance * mRate;
      const repayment = Math.min(monthly - interest, balance);
      balance = Math.max(0, balance - repayment);
      yearInterest += interest;
      yearRepayment += repayment;
      if (balance <= 0) break;
    }
    schedule.push({ year: y, balance: Math.round(balance), yearInterest: Math.round(yearInterest), yearRepayment: Math.round(yearRepayment) });
    if (balance <= 0) break;
  }
  return schedule;
}

/* ============================================================
   RECHNER 1 – Annuitätsrechner (Tag 1)
   ============================================================ */
function initAnnuityCalculator() {
  const el = document.getElementById('calc-annuity');
  if (!el) return;

  const inputs = {
    betrag:   el.querySelector('#ann-betrag'),
    zins:     el.querySelector('#ann-zins'),
    tilgung:  el.querySelector('#ann-tilgung'),
  };
  const displays = {
    betrag:   el.querySelector('#ann-betrag-val'),
    zins:     el.querySelector('#ann-zins-val'),
    tilgung:  el.querySelector('#ann-tilgung-val'),
  };
  const results = {
    rate:       el.querySelector('#ann-rate'),
    zinsen:     el.querySelector('#ann-zinsen'),
    trat:       el.querySelector('#ann-tilg-rate'),
    gesamt:     el.querySelector('#ann-gesamt'),
    restschuld: el.querySelector('#ann-restschuld'),
  };

  function update() {
    const P = parseFloat(inputs.betrag.value);
    const r = parseFloat(inputs.zins.value);
    const t = parseFloat(inputs.tilgung.value);
    displays.betrag.textContent  = fmtEur(P);
    displays.zins.textContent    = fmtPct(r);
    displays.tilgung.textContent = fmtPct(t);

    const { monthlyTotal, monthlyInterest, monthlyRepayment } = calcAnnuity(P, r, t);
    const schedule = calcAmortizationSchedule(P, r, t, 10);
    const lastYear = schedule[schedule.length - 1];

    if (results.rate)       results.rate.textContent       = fmtEur(monthlyTotal);
    if (results.zinsen)     results.zinsen.textContent     = fmtEur(monthlyInterest);
    if (results.trat)       results.trat.textContent       = fmtEur(monthlyRepayment);
    if (results.gesamt)     results.gesamt.textContent     = fmtEur(monthlyTotal * 12);
    if (results.restschuld) results.restschuld.textContent = fmtEur(lastYear ? lastYear.balance : 0);

    if (window._annuityChart) updateAnnuityChart(P, r, t);
  }

  Object.values(inputs).forEach(i => i && i.addEventListener('input', update));
  update();
}

function updateAnnuityChart(P, r, t) {
  const schedule = calcAmortizationSchedule(P, r, t, 30);
  const ch = window._annuityChart;
  if (!ch) return;
  ch.data.labels = schedule.map(s => 'J.' + s.year);
  ch.data.datasets[0].data = schedule.map(s => Math.round(s.yearInterest));
  ch.data.datasets[1].data = schedule.map(s => Math.round(s.yearRepayment));
  ch.update();
}

function initAnnuityChart() {
  const canvas = document.getElementById('chart-annuity');
  if (!canvas) return;
  const P = 500000, r = 3.8, t = 2;
  const schedule = calcAmortizationSchedule(P, r, t, 30);

  window._annuityChart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: schedule.map(s => 'J.' + s.year),
      datasets: [
        { label: 'Zinsen', data: schedule.map(s => s.yearInterest), backgroundColor: '#c9a84c', stack: 'a' },
        { label: 'Tilgung', data: schedule.map(s => s.yearRepayment), backgroundColor: '#1a2744', stack: 'a' }
      ]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { position: 'top' },
        tooltip: {
          callbacks: { label: ctx => ctx.dataset.label + ': ' + fmtEur(ctx.parsed.y) }
        }
      },
      scales: {
        x: { stacked: true },
        y: { stacked: true, ticks: { callback: v => fmtEur(v) } }
      }
    }
  });
}

/* ============================================================
   RECHNER 2 – Tilgungsrechner mit Sondertilgung (Tag 4)
   ============================================================ */
function initRepaymentCalculator() {
  const el = document.getElementById('calc-repayment');
  if (!el) return;

  const inputs = {
    betrag:   el.querySelector('#rep-betrag'),
    zins:     el.querySelector('#rep-zins'),
    tilgung:  el.querySelector('#rep-tilgung'),
    sonder:   el.querySelector('#rep-sonder'),
  };
  const displays = {
    betrag:  el.querySelector('#rep-betrag-val'),
    zins:    el.querySelector('#rep-zins-val'),
    tilgung: el.querySelector('#rep-tilgung-val'),
    sonder:  el.querySelector('#rep-sonder-val'),
  };

  function update() {
    const P = parseFloat(inputs.betrag.value);
    const r = parseFloat(inputs.zins.value);
    const t = parseFloat(inputs.tilgung.value);
    const sonder = parseFloat(inputs.sonder.value);

    displays.betrag.textContent  = fmtEur(P);
    displays.zins.textContent    = fmtPct(r);
    displays.tilgung.textContent = fmtPct(t);
    displays.sonder.textContent  = fmtEur(sonder);

    const monthly = P * (r / 100 + t / 100) / 12;
    const mRate = r / 100 / 12;
    let balance = P, balanceNoS = P;
    const labels = [], dataWith = [], dataWithout = [];

    for (let y = 1; y <= 30; y++) {
      for (let m = 0; m < 12; m++) {
        const int = balance * mRate;
        const rep = Math.min(monthly - int, balance);
        balance = Math.max(0, balance - rep);
        const int2 = balanceNoS * mRate;
        const rep2 = Math.min(monthly - int2, balanceNoS);
        balanceNoS = Math.max(0, balanceNoS - rep2);
      }
      balance = Math.max(0, balance - sonder);
      labels.push('J.' + y);
      dataWith.push(Math.round(balance));
      dataWithout.push(Math.round(balanceNoS));
      if (balance <= 0 && balanceNoS <= 0) break;
    }

    const rate = el.querySelector('#rep-rate');
    if (rate) rate.textContent = fmtEur(monthly);
    const rs10 = el.querySelector('#rep-restschuld10');
    if (rs10) rs10.textContent = fmtEur(dataWith[9] || 0);
    const ersparnis = el.querySelector('#rep-ersparnis');
    if (ersparnis) ersparnis.textContent = fmtEur((dataWithout[9] || 0) - (dataWith[9] || 0));

    if (window._repChart) {
      window._repChart.data.labels = labels;
      window._repChart.data.datasets[0].data = dataWith;
      window._repChart.data.datasets[1].data = dataWithout;
      window._repChart.update();
    } else {
      const canvas = document.getElementById('chart-repayment');
      if (canvas) {
        window._repChart = new Chart(canvas, {
          type: 'line',
          data: {
            labels,
            datasets: [
              { label: 'Restschuld mit Sondertilgung', data: dataWith, borderColor: '#16a34a', backgroundColor: 'rgba(22,163,74,.1)', fill: true, tension: .4 },
              { label: 'Restschuld ohne Sondertilgung', data: dataWithout, borderColor: '#c9a84c', backgroundColor: 'rgba(201,168,76,.1)', fill: true, tension: .4, borderDash: [5,5] }
            ]
          },
          options: {
            responsive: true,
            plugins: { tooltip: { callbacks: { label: ctx => ctx.dataset.label + ': ' + fmtEur(ctx.parsed.y) } } },
            scales: { y: { ticks: { callback: v => fmtEur(v) } } }
          }
        });
      }
    }
  }

  Object.values(inputs).forEach(i => i && i.addEventListener('input', update));
  update();
}

/* ============================================================
   RECHNER 3 – MFH Cashflow-Rechner (Tag 6)
   ============================================================ */
function initMFHCalculator() {
  const el = document.getElementById('calc-mfh');
  if (!el) return;

  const inputs = {
    kaufpreis:   el.querySelector('#mfh-kaufpreis'),
    einheiten:   el.querySelector('#mfh-einheiten'),
    miete:       el.querySelector('#mfh-miete'),
    ek:          el.querySelector('#mfh-ek'),
    zins:        el.querySelector('#mfh-zins'),
    tilgung:     el.querySelector('#mfh-tilgung'),
    bewirtsch:   el.querySelector('#mfh-bewirtsch'),
  };
  const displays = {
    kaufpreis:  el.querySelector('#mfh-kaufpreis-val'),
    einheiten:  el.querySelector('#mfh-einheiten-val'),
    miete:      el.querySelector('#mfh-miete-val'),
    ek:         el.querySelector('#mfh-ek-val'),
    zins:       el.querySelector('#mfh-zins-val'),
    tilgung:    el.querySelector('#mfh-tilgung-val'),
    bewirtsch:  el.querySelector('#mfh-bewirtsch-val'),
  };

  function update() {
    const kaufpreis   = parseFloat(inputs.kaufpreis.value);
    const einheiten   = parseFloat(inputs.einheiten.value);
    const miete       = parseFloat(inputs.miete.value);
    const ekPct       = parseFloat(inputs.ek.value);
    const zins        = parseFloat(inputs.zins.value);
    const tilgung     = parseFloat(inputs.tilgung.value);
    const bewirtschPct= parseFloat(inputs.bewirtsch.value);

    if (displays.kaufpreis)  displays.kaufpreis.textContent  = fmtEur(kaufpreis);
    if (displays.einheiten)  displays.einheiten.textContent  = fmt(einheiten);
    if (displays.miete)      displays.miete.textContent      = fmtEur(miete);
    if (displays.ek)         displays.ek.textContent         = fmtPct(ekPct);
    if (displays.zins)       displays.zins.textContent       = fmtPct(zins);
    if (displays.tilgung)    displays.tilgung.textContent    = fmtPct(tilgung);
    if (displays.bewirtsch)  displays.bewirtsch.textContent  = fmtPct(bewirtschPct);

    const nebenkostenPct = 8.5;
    const nebenkosten    = kaufpreis * nebenkostenPct / 100;
    const gesamtinvest   = kaufpreis + nebenkosten;
    const eigenkapital   = gesamtinvest * ekPct / 100;
    const darlehen       = gesamtinvest - eigenkapital;

    const bruttomiete    = einheiten * miete * 12;
    const bewirtsch      = bruttomiete * bewirtschPct / 100;
    const nettomiete     = bruttomiete - bewirtsch;
    const nettomieteM    = nettomiete / 12;

    const { monthlyTotal } = calcAnnuity(darlehen, zins, tilgung);
    const cashflowM      = nettomieteM - monthlyTotal;
    const cashflowJ      = cashflowM * 12;
    const bruttoRendite  = bruttomiete / kaufpreis * 100;
    const nettoRendite   = nettomiete / gesamtinvest * 100;
    const ekRendite      = cashflowJ / eigenkapital * 100;

    const set = (id, val) => { const e = el.querySelector('#' + id); if (e) e.textContent = val; };
    set('mfh-r-nebenkosten',   fmtEur(nebenkosten));
    set('mfh-r-gesamtinvest',  fmtEur(gesamtinvest));
    set('mfh-r-eigenkapital',  fmtEur(eigenkapital));
    set('mfh-r-darlehen',      fmtEur(darlehen));
    set('mfh-r-bruttomiete',   fmtEur(bruttomiete / 12));
    set('mfh-r-bewirtsch',     fmtEur(bewirtsch / 12));
    set('mfh-r-nettomiete',    fmtEur(nettomieteM));
    set('mfh-r-kreditrate',    fmtEur(monthlyTotal));
    set('mfh-r-cashflow',      fmtEur(cashflowM));
    set('mfh-r-bruttorendite', fmtPct(bruttoRendite));
    set('mfh-r-nettorendite',  fmtPct(nettoRendite));
    set('mfh-r-ekrendite',     fmtPct(ekRendite));

    const cashflowEl = el.querySelector('#mfh-r-cashflow');
    if (cashflowEl) {
      cashflowEl.style.color = cashflowM >= 0 ? 'var(--success)' : 'var(--danger)';
    }

    updateMFHChart(bruttomiete/12, bewirtsch/12, monthlyTotal, cashflowM);
  }

  Object.values(inputs).forEach(i => i && i.addEventListener('input', update));
  update();
}

function updateMFHChart(bruttomiete, bewirtsch, kreditrate, cashflow) {
  const canvas = document.getElementById('chart-mfh-cashflow');
  if (!canvas) return;

  const data = {
    labels: ['Bruttomiete', '– Bewirtschaftung', '= Nettomiete', '– Kreditrate', '= Cashflow'],
    datasets: [{
      data: [bruttomiete, -bewirtsch, bruttomiete - bewirtsch, -kreditrate, cashflow],
      backgroundColor: [
        '#1a2744', '#dc2626', '#253360', '#d97706',
        cashflow >= 0 ? '#16a34a' : '#dc2626'
      ],
      borderRadius: 4
    }]
  };

  if (window._mfhChart) {
    window._mfhChart.data = data;
    window._mfhChart.update();
  } else {
    window._mfhChart = new Chart(canvas, {
      type: 'bar',
      data,
      options: {
        indexAxis: 'y',
        responsive: true,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: ctx => fmtEur(ctx.parsed.x) } }
        },
        scales: {
          x: { ticks: { callback: v => fmtEur(v) } }
        }
      }
    });
  }
}

/* ============================================================
   RECHNER 4 – Aufteiler-Rechner (Tag 8)
   ============================================================ */
function initAufteilerCalculator() {
  const el = document.getElementById('calc-aufteiler');
  if (!el) return;

  const inputs = {
    kaufpreis:   el.querySelector('#auf-kaufpreis'),
    einheiten:   el.querySelector('#auf-einheiten'),
    flaeche:     el.querySelector('#auf-flaeche'),
    sanierung:   el.querySelector('#auf-sanierung'),
    verkaufspreis: el.querySelector('#auf-verkaufspreis'),
    zinssatz:    el.querySelector('#auf-zinssatz'),
    laufzeit:    el.querySelector('#auf-laufzeit'),
  };
  const displays = {
    kaufpreis:   el.querySelector('#auf-kaufpreis-val'),
    einheiten:   el.querySelector('#auf-einheiten-val'),
    flaeche:     el.querySelector('#auf-flaeche-val'),
    sanierung:   el.querySelector('#auf-sanierung-val'),
    verkaufspreis: el.querySelector('#auf-verkaufspreis-val'),
    zinssatz:    el.querySelector('#auf-zinssatz-val'),
    laufzeit:    el.querySelector('#auf-laufzeit-val'),
  };

  function update() {
    const kaufpreis    = parseFloat(inputs.kaufpreis.value);
    const einheiten    = parseFloat(inputs.einheiten.value);
    const flaeche      = parseFloat(inputs.flaeche.value);
    const sanierung    = parseFloat(inputs.sanierung.value);
    const verkaufsPqm  = parseFloat(inputs.verkaufspreis.value);
    const zinssatz     = parseFloat(inputs.zinssatz.value);
    const laufzeit     = parseFloat(inputs.laufzeit.value);

    if (displays.kaufpreis)    displays.kaufpreis.textContent    = fmtEur(kaufpreis);
    if (displays.einheiten)    displays.einheiten.textContent    = fmt(einheiten);
    if (displays.flaeche)      displays.flaeche.textContent      = fmt(flaeche) + ' m²';
    if (displays.sanierung)    displays.sanierung.textContent    = fmtEur(sanierung);
    if (displays.verkaufspreis) displays.verkaufspreis.textContent = fmtEur(verkaufsPqm) + '/m²';
    if (displays.zinssatz)     displays.zinssatz.textContent     = fmtPct(zinssatz);
    if (displays.laufzeit)     displays.laufzeit.textContent     = fmt(laufzeit) + ' Monate';

    const gesamtflaeche    = einheiten * flaeche;
    const nebenkosten      = kaufpreis * 0.085;
    const aufteilungskosten = einheiten * 1500 + 10000;
    const finanzkosten     = (kaufpreis + nebenkosten + sanierung) * (zinssatz / 100) * (laufzeit / 12);
    const vertriebskosten  = einheiten * flaeche * verkaufsPqm * 0.03;
    const gesamtkosten     = kaufpreis + nebenkosten + sanierung + aufteilungskosten + finanzkosten + vertriebskosten;

    const erloese          = einheiten * flaeche * verkaufsPqm;
    const gewinn           = erloese - gesamtkosten;
    const marge            = gewinn / erloese * 100;
    const roi              = gewinn / (kaufpreis + nebenkosten) * 100;
    const breakEvenPqm     = gesamtkosten / gesamtflaeche;

    const set = (id, val) => { const e = el.querySelector('#' + id); if (e) e.textContent = val; };
    set('auf-r-nebenkosten',      fmtEur(nebenkosten));
    set('auf-r-sanierung',        fmtEur(sanierung));
    set('auf-r-aufteilung',       fmtEur(aufteilungskosten));
    set('auf-r-finanzkosten',     fmtEur(finanzkosten));
    set('auf-r-vertrieb',         fmtEur(vertriebskosten));
    set('auf-r-gesamtkosten',     fmtEur(gesamtkosten));
    set('auf-r-erloese',          fmtEur(erloese));
    set('auf-r-gewinn',           fmtEur(gewinn));
    set('auf-r-marge',            fmtPct(marge));
    set('auf-r-roi',              fmtPct(roi));
    set('auf-r-breakeven',        fmtEur(breakEvenPqm) + '/m²');

    const gewinnEl = el.querySelector('#auf-r-gewinn');
    if (gewinnEl) gewinnEl.style.color = gewinn >= 0 ? 'var(--success)' : 'var(--danger)';

    updateAufteilerChart(kaufpreis, nebenkosten, sanierung, aufteilungskosten, finanzkosten, vertriebskosten);
    updateBreakEvenChart(gesamtkosten, gesamtflaeche, breakEvenPqm, verkaufsPqm);
  }

  Object.values(inputs).forEach(i => i && i.addEventListener('input', update));
  update();
}

function updateAufteilerChart(kaufpreis, nebenkosten, sanierung, aufteilung, finanz, vertrieb) {
  const canvas = document.getElementById('chart-aufteiler-kosten');
  if (!canvas) return;

  const data = {
    labels: ['Kaufpreis', 'Nebenkosten', 'Sanierung', 'Aufteilung/Notar', 'Finanzierungskosten', 'Vertrieb'],
    datasets: [{
      data: [kaufpreis, nebenkosten, sanierung, aufteilung, finanz, vertrieb],
      backgroundColor: ['#1a2744','#253360','#c9a84c','#d97706','#6b7280','#374151'],
      hoverOffset: 6
    }]
  };

  if (window._aufteilerChart) {
    window._aufteilerChart.data = data;
    window._aufteilerChart.update();
  } else {
    window._aufteilerChart = new Chart(canvas, {
      type: 'doughnut',
      data,
      options: {
        responsive: true,
        plugins: {
          legend: { position: 'right' },
          tooltip: { callbacks: { label: ctx => ctx.label + ': ' + fmtEur(ctx.parsed) } }
        }
      }
    });
  }
}

function updateBreakEvenChart(gesamtkosten, flaeche, breakEvenPqm, aktuellerPqm) {
  const canvas = document.getElementById('chart-aufteiler-breakeven');
  if (!canvas) return;

  const prices = [];
  const profits = [];
  const start = Math.max(800, breakEvenPqm - 600);
  for (let p = start; p <= start + 2000; p += 100) {
    prices.push(p);
    profits.push(Math.round(p * flaeche - gesamtkosten));
  }

  const data = {
    labels: prices.map(p => fmtEur(p) + '/m²'),
    datasets: [{
      label: 'Gewinn/Verlust',
      data: profits,
      borderColor: '#1a2744',
      backgroundColor: profits.map(p => p >= 0 ? 'rgba(22,163,74,.2)' : 'rgba(220,38,38,.2)'),
      fill: true,
      tension: .4
    }]
  };

  if (window._breakEvenChart) {
    window._breakEvenChart.data = data;
    window._breakEvenChart.update();
  } else {
    window._breakEvenChart = new Chart(canvas, {
      type: 'line',
      data,
      options: {
        responsive: true,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: ctx => 'Gewinn: ' + fmtEur(ctx.parsed.y) } },
          annotation: {}
        },
        scales: {
          y: {
            ticks: { callback: v => fmtEur(v) },
            grid: { color: ctx => ctx.tick.value === 0 ? '#dc2626' : 'rgba(0,0,0,.05)' }
          }
        }
      }
    });
  }
}

/* ============================================================
   RECHNER 5 – Rendite-Vergleich (Tag 5)
   ============================================================ */
function initWealthChart() {
  const canvas = document.getElementById('chart-wealth');
  if (!canvas) return;

  const labels = Array.from({length: 21}, (_, i) => 'Jahr ' + i);
  const ekStart = 100000;

  // MFH: 100k EK, Kaufpreis 500k, Wertsteigerung 2% p.a.
  const mfhData = labels.map((_, i) => Math.round(ekStart + (500000 * Math.pow(1.02, i) - 500000) + i * 12 * 800));
  // ETF: 7% p.a. Rendite
  const etfData = labels.map((_, i) => Math.round(ekStart * Math.pow(1.07, i)));
  // Sparkonto: 3% p.a.
  const sparData = labels.map((_, i) => Math.round(ekStart * Math.pow(1.03, i)));

  new Chart(canvas, {
    type: 'line',
    data: {
      labels,
      datasets: [
        { label: 'Mehrfamilienhaus', data: mfhData, borderColor: '#1a2744', backgroundColor: 'rgba(26,39,68,.1)', fill: true, tension: .4, borderWidth: 2 },
        { label: 'ETF-Portfolio', data: etfData, borderColor: '#c9a84c', backgroundColor: 'rgba(201,168,76,.1)', fill: true, tension: .4, borderWidth: 2 },
        { label: 'Sparkonto/TG', data: sparData, borderColor: '#6b7280', backgroundColor: 'rgba(107,114,128,.1)', fill: true, tension: .4, borderWidth: 2, borderDash: [4,4] }
      ]
    },
    options: {
      responsive: true,
      plugins: {
        tooltip: { callbacks: { label: ctx => ctx.dataset.label + ': ' + fmtEur(ctx.parsed.y) } }
      },
      scales: { y: { ticks: { callback: v => fmtEur(v) } } }
    }
  });
}

/* ============================================================
   RECHNER 6 – Hebeleffekt (Tag 9)
   ============================================================ */
function initLeverageChart() {
  const canvas = document.getElementById('chart-leverage');
  if (!canvas) return;

  const ekProzente  = [100, 80, 60, 40, 20];
  const wertsteigerung = 0.02;
  const kaufpreis = 1000000;

  const ekRenditen = ekProzente.map(ekPct => {
    const ek = kaufpreis * ekPct / 100;
    const gewinn = kaufpreis * wertsteigerung;
    return +(gewinn / ek * 100).toFixed(1);
  });

  new Chart(canvas, {
    type: 'bar',
    data: {
      labels: ekProzente.map(p => p + '% EK'),
      datasets: [{
        label: 'EK-Rendite bei 2% Wertsteigerung',
        data: ekRenditen,
        backgroundColor: ['#6b7280','#253360','#1a2744','#c9a84c','#16a34a'],
        borderRadius: 4
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: ctx => 'EK-Rendite: ' + fmtPct(ctx.parsed.y, 1) } }
      },
      scales: { y: { ticks: { callback: v => fmtPct(v, 0) } } }
    }
  });
}

/* ── Init ── */
document.addEventListener('DOMContentLoaded', () => {
  initAnnuityChart();
  initAnnuityCalculator();
  initRepaymentCalculator();
  initMFHCalculator();
  initAufteilerCalculator();
  initWealthChart();
  initLeverageChart();
});
