/* Winners Circle art (Dec 10): four 16x16 pixel sprites for this site, placed by hand on the grid below, one character per pixel.
   They join the portal kit set (window.PK_ICONS) as runs of <rect>s, crisp edges, exactly like pk-icons.js.
   ticket = bet slip, chip = $ chip, watch = stopwatch (line moves), checker = checkered results flag.  '.' = empty. */
(function () {
  var PAL = { k: '#151412', w: '#ffffff', c: '#f4ecd2', g: '#00813a', d: '#0b5a2a', y: '#c99a2e', r: '#b5121b', s: '#a9a493' };
  var ART = {
    ticket: [
      '................',
      '..kkkkkkkkkkkk..',
      '..kwwwwwwwwwwk..',
      '..kwggggggggwk..',
      '..kwwwwwwwwwwk..',
      '..kwkkkkkkwwwk..',
      '..kwwwwwwwwwwk..',
      '..kwkkkwkkkkwk..',
      '..kwwwwwwwwwwk..',
      '..kwkkkkkwwwwk..',
      '..kwwwwwwwwwwk..',
      '..kwwwwwyyyywk..',
      '..kwwwwwyyyywk..',
      '..kwwwwwwwwwwk..',
      '..kwkwkwkwkwkk..',
      '...k.k.k.k.k.k..'],
    chip: [
      '.....kkkkkk.....',
      '...kkwwrrwwkk...',
      '..krrrrrrrrrrk..',
      '.kwrrcccccccrwk.',
      '.kwrcccgcccccwk.',
      'krrccggggggccrrk',
      'krrcggcgccccccrk',
      'krrccggggggccrrk',
      'kwwcccccgcggcwwk',
      'kwwccggggggccwwk',
      'krrccccgcccccrrk',
      '.krrccccccccrrk.',
      '.kwrrccccccrrwk.',
      '..krrrrrrrrrrk..',
      '...kkwwrrwwkk...',
      '.....kkkkkk.....'],
    watch: [
      '......kkkk......',
      '.......kk.......',
      '.....kkkkkk..k..',
      '...kkyyyyyykkkk.',
      '..kyywwwwwwyyk..',
      '.kywwwwkwwwwwyk.',
      '.kywwwwkwwwwwyk.',
      'kywwwwwkwwwwwwyk',
      'kywwwwwkkkkwwwyk',
      'kywwwwwwwwwwwwyk',
      'kywwwwwwwwwwwwyk',
      '.kywwwwwwwwwwyk.',
      '.kyywwwwwwwwyyk.',
      '..kkyyyyyyyykk..',
      '....kkkkkkkk....',
      '................'],
    checker: [
      '.y..............',
      'kyk.............',
      '.kkkkkkkkkkkkk..',
      '.kkwwkkwwkkwwk..',
      '.kkwwkkwwkkwwkk.',
      '.kwkkwwkkwwkkwk.',
      '.kwkkwwkkwwkkwwk',
      '.kkwwkkwwkkwwkkk',
      '.kkwwkkwwkkwwkk.',
      '.kwkkwwkkwwkkk..',
      '.kwkkkkkkkkk....',
      '.kk.............',
      '.kk.............',
      '.kk.............',
      'kkkk............',
      'kkkk............']
  };
  function rects(rows) {
    var out = '';
    rows.forEach(function (row, y) {
      if (row.length !== 16) throw new Error('sprite row ' + y + ' is ' + row.length + ' wide');
      for (var x = 0; x < 16;) {
        var ch = row[x], n = 1;
        while (x + n < 16 && row[x + n] === ch) n++;
        if (ch !== '.') out += '<rect x="' + x + '" y="' + y + '" width="' + n + '" height="1" fill="' + PAL[ch] + '"/>';
        x += n;
      }
    });
    return out;
  }
  window.PK_ICONS = window.PK_ICONS || {};
  Object.keys(ART).forEach(function (k) { window.PK_ICONS[k] = rects(ART[k]); });
  window.WC_ART = ART; window.WC_PAL = PAL;
})();
