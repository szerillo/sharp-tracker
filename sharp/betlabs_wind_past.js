// Bet Labs past picks for the three wind screens (12/17, Sean via Kirk: refresh the wind verdicts weekly). Read only: two GET requests
// per screen from a signed-in Bet Labs page (sportsinsights.actionnetwork.com), no clicks, nothing in the account changes.
// Per screen: the 2026-season rows of SportEvents.GetGames (the screen's own past-picks list) and Bet Labs' saved this-season record
// (SeasonWins/Losses/Pushes from the screen page), fetched at the same moment so the two can be checked against each other.
// Rows: [date, visitor, home, Bet Labs avg wind, result, units (x100), line, visitor score, home score], the format of
// data/research/betlabs_wind_picks_2026.json. A screen that fails (login page, error reply, no SportEvents) goes to `errors`, never to an
// empty list. Used as the --fn body of `openclaw browser evaluate` by tools/betting/wind_verdicts_job.sh; merged by
// sharp/research/wind_picks_merge.py.
async () => {
  const IDS = [1772775, 769171, 1783043], FROM = '2026-08-01';
  const P = t => JSON.parse(t.replace(/^[^(]*\(/, '').replace(/\);?\s*$/, ''));
  const dd = s => { const [m, d, y] = String(s).split('/').map(Number); return `${y < 100 ? 2000 + y : y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`; };
  const out = { pulled: new Date().toISOString().replace(/\.\d+Z$/, 'Z'), host: location.host, screens: {}, errors: [] };
  for (const id of IDS) {
    try {
      const t = await (await fetch(`/dataservice/betlabsDataService.ashx?Task=SportEvents.GetGames&screenId=${id}&callback=jsonCallback&_=${Date.now()}`, { credentials: 'include' })).text();
      let j; try { j = P(t); } catch (e) { throw new Error('reply is not Bet Labs data (signed out?)'); }
      const ev = ((Array.isArray(j) ? j[0] : j) || {}).SportEvents;
      if (!Array.isArray(ev)) throw new Error('no SportEvents in reply');
      const rows = [];
      for (const e of ev) {
        const d = dd(e.Event_Date); if (d < FROM) continue;
        const wk = Object.keys(e).find(k => /wind/i.test(k));
        rows.push([d, e['Visitor Team'], e['Home Team'], wk ? e[wk] : null, e.Result, e['Units Won'], e.Odds, e['Visitor Score'], e['Home Score']]);
      }
      rows.sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
      const html = await (await fetch(`/betlabs/screen?ScreenId=${id}`, { credentials: 'include' })).text();
      const k = html.indexOf(',Screen:{'); if (k < 0) throw new Error('screen page has no saved-screen block (signed out?)');
      const blk = html.slice(k, k + 20000), num = n => { const m = blk.match(new RegExp('[,{]' + n + '\\s*:\\s*(-?\\d+(?:\\.\\d+)?)')); return m ? Math.round(+m[1]) : null; };
      const sid = num('ScreenId'); if (sid !== id) throw new Error(`screen page block is for ${sid}, not ${id}`);
      out.screens[id] = { rows, season: [num('SeasonWins'), num('SeasonLosses'), num('SeasonPushes') || 0] };
    } catch (e) { out.errors.push(`${id}: ${String(e.message || e).slice(0, 80)}`); }
  }
  return JSON.stringify(out);
}
