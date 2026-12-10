/* Table fit (Dec 10, Sean: the Sharp board was cut off on the right at in-between desktop widths).
   Rule: a table never runs past its box. If a table is wider than its box, it scrolls sideways inside its own
   .tscroll frame, and a visible hint line sits above the frame. Re-checked after every redraw and on resize.
   Checked by research/design_refs/audit1210/width_sweep.mjs (360-1600 px). */
(function () {
  const SCROLLS = s => /auto|scroll/.test(s.overflowX);
  const HINT = 'Scroll sideways for more columns →';
  let busy = false, t = 0;
  function frameOf(tb) { // nearest ancestor that already scrolls sideways (stop at the first one that clips)
    for (let a = tb.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a); if (SCROLLS(s)) return a; if (/hidden|clip/.test(s.overflowX)) return null;
    }
    return null;
  }
  function fit() {
    if (busy) return; busy = true;
    try {
      for (const tb of document.querySelectorAll('table')) {
        if (!tb.offsetParent || tb.closest('.tscroll') || SCROLLS(getComputedStyle(tb))) continue;
        const p = tb.parentElement; if (!p) continue;
        if (frameOf(tb)) continue;
        if (tb.getBoundingClientRect().width > p.clientWidth + 1) {
          const w = document.createElement('div'); w.className = 'tscroll';
          p.insertBefore(w, tb); w.appendChild(tb);
        }
      }
      const boxes = new Set([...document.querySelectorAll('.tscroll,.pk-tw')]);
      for (const tb of document.querySelectorAll('table')) { if (!tb.offsetParent) continue; if (SCROLLS(getComputedStyle(tb))) { boxes.add(tb); continue; } const f = frameOf(tb); if (f) boxes.add(f); }
      for (const b of boxes) {
        if (b.matches('#tabs,.tabs,.pk-tabs,nav')) continue;
        const over = b.offsetParent && b.scrollWidth > b.clientWidth + 1;
        let h = b.previousElementSibling; if (!(h && h.classList.contains('scroll-hint'))) h = null;
        if (over && !h) { h = document.createElement('div'); h.className = 'scroll-hint'; h.setAttribute('aria-hidden', 'true'); h.textContent = HINT; b.parentElement.insertBefore(h, b); }
        if (over) b.setAttribute('data-scroll-hint', ''); else { b.removeAttribute('data-scroll-hint'); if (h) h.remove(); }
      }
    } finally { busy = false; }
  }
  const later = () => { clearTimeout(t); t = setTimeout(fit, 80); };
  new MutationObserver(m => { if (!busy) later(); }).observe(document.documentElement, { childList: true, subtree: true });
  addEventListener('resize', later); addEventListener('load', later); document.addEventListener('toggle', later, true);
  later();
  window.fitTables = fit;
})();
