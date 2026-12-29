// Page-reading expressions for loggers/flashscore_tennis.mjs (read-only: textContent / attributes only, no clicks).
export const LIST_JS = `(() => {
  const out = []; let header = '';
  for (const el of document.querySelectorAll('.headerLeague__wrapper, [id^="g_2_"]')) {
    if (!el.id) { header = (el.textContent || '').replace(/\\s+/g, ' ').trim(); continue; }
    const a = el.querySelector('a.eventRowLink'); const t = s => ((el.querySelector(s) || {}).textContent || '').trim();
    // 12/19: Flashscore's 12/17 redesign renamed the row parts (.event__homeParticipant, [data-testid=wcl-stageTime]); old names kept as fallbacks
    const tm = el.querySelector('.event__time, [data-testid="wcl-stageTime"] [data-testid="wcl-simple-text-01"], [data-testid="wcl-stageTime"]');
    out.push({ mid: el.id.replace('g_2_', ''), url: a ? a.href : '', home: t('.event__participant--home, .event__homeParticipant [data-testid="wcl-simple-text-01"], .event__homeParticipant'),
               away: t('.event__participant--away, .event__awayParticipant [data-testid="wcl-simple-text-01"], .event__awayParticipant'),
               header, cls: el.className, time: tm ? (tm.textContent || '').trim() : '' });
  }
  return out;
})()`;

export const DETAIL_JS = `(() => {
  const all = s => [...document.querySelectorAll(s)];
  const parts = side => all('.smh__part.smh__' + side).map(e => [String(e.className), ((e.firstChild && e.firstChild.nodeType === 3 ? e.firstChild.nodeValue : e.textContent) || '').trim()]);   // games only: a tiebreak score is a <sup> after the games
  return { title: document.title, status: all('.detailScore__status, .fixedHeaderDuel__detailStatus').map(e => (e.textContent || '').trim()),
           home: parts('home'), away: parts('away'),
           crumbs: all('[data-testid="wcl-breadcrumbs"], .detail__breadcrumbs--content').map(e => (e.textContent || '').replace(/\\s+/g, ' ').trim()).slice(0, 2),
           start: ((document.querySelector('.duelParticipant__startTime') || {}).textContent || '').trim() };
})()`;

