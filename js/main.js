/* ============================================================
   main.js – Navigation, Progress-Tracking, gemeinsame Funktionen
   ============================================================ */

const STORAGE_KEY = 'immo_training_progress';

/* ── Progress-Tracking ── */
function getProgress() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {}; } catch { return {}; }
}
function setDayDone(day) {
  const p = getProgress();
  p[day] = true;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(p));
  updateNavBadges();
}
function updateNavBadges() {
  const p = getProgress();
  document.querySelectorAll('.nav-day-btn[data-day]').forEach(btn => {
    const d = btn.dataset.day;
    if (p[d]) btn.classList.add('done');
  });
}

/* ── Checklist Interaction ── */
function initChecklists() {
  document.querySelectorAll('.checklist li').forEach(li => {
    li.addEventListener('click', () => {
      li.classList.toggle('checked');
      const check = li.querySelector('.checklist-check');
      if (check) check.textContent = li.classList.contains('checked') ? '✓' : '';
    });
  });
}

/* ── Tabs ── */
function initTabs() {
  document.querySelectorAll('.tabs').forEach(tabsEl => {
    const btns = tabsEl.querySelectorAll('.tab-btn');
    const contents = tabsEl.nextElementSibling;
    btns.forEach(btn => {
      btn.addEventListener('click', () => {
        btns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const target = btn.dataset.tab;
        document.querySelectorAll('.tab-content').forEach(c => {
          c.classList.toggle('active', c.dataset.tab === target);
        });
      });
    });
    if (btns.length) btns[0].click();
  });
}

/* ── Day-Done Button ── */
function initDayDoneBtn() {
  const btn = document.getElementById('mark-done-btn');
  if (!btn) return;
  const day = btn.dataset.day;
  const p = getProgress();
  if (p[day]) btn.textContent = '✓ Abgeschlossen';

  btn.addEventListener('click', () => {
    setDayDone(day);
    btn.textContent = '✓ Abgeschlossen';
    btn.style.background = 'var(--success)';
  });
}

/* ── Number Formatting ── */
function fmt(n, decimals = 0) {
  return new Intl.NumberFormat('de-DE', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  }).format(n);
}
function fmtEur(n, decimals = 0) { return fmt(n, decimals) + ' €'; }
function fmtPct(n, decimals = 1) { return fmt(n, decimals) + ' %'; }

/* ── Range Input Labels ── */
function initRangeInputs() {
  document.querySelectorAll('input[type="range"][data-display]').forEach(input => {
    const display = document.getElementById(input.dataset.display);
    if (!display) return;
    const update = () => {
      const val = parseFloat(input.value);
      const type = input.dataset.type || 'number';
      if (type === 'eur') display.textContent = fmtEur(val);
      else if (type === 'pct') display.textContent = fmtPct(val);
      else display.textContent = fmt(val);
    };
    input.addEventListener('input', update);
    update();
  });
}

/* ── Smooth Scroll für Anchor Links ── */
function initSmoothScroll() {
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    a.addEventListener('click', e => {
      const target = document.querySelector(a.getAttribute('href'));
      if (target) { e.preventDefault(); target.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
    });
  });
}

/* ── Tooltip (einfach) ── */
function initTooltips() {
  document.querySelectorAll('[data-tip]').forEach(el => {
    el.style.cursor = 'help';
    el.title = el.dataset.tip;
  });
}

/* ── Init ── */
document.addEventListener('DOMContentLoaded', () => {
  updateNavBadges();
  initChecklists();
  initTabs();
  initDayDoneBtn();
  initRangeInputs();
  initSmoothScroll();
  initTooltips();
});

/* ── Globale Exports ── */
window.immoDev = { fmt, fmtEur, fmtPct, getProgress, setDayDone };
