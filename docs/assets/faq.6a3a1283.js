// /pages/faq: filter every FAQ question as you type (data in #faqSearchData, written by build.py).
document.addEventListener('DOMContentLoaded', function () {
  var input = document.getElementById('faqSearch'), data = document.getElementById('faqSearchData');
  if (!input || !data) return;
  var rows = JSON.parse(data.textContent), list = document.getElementById('faqSearchResults'),
      count = document.getElementById('faqSearchCount'), cards = document.getElementById('faqCards');
  var base = (window.OSC_CONFIG && window.OSC_CONFIG.basePath) || '';
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var run = function () {
    var words = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) { list.hidden = true; list.innerHTML = ''; count.textContent = ''; cards.hidden = false; return; }
    var hits = rows.filter(function (r) { var hay = (r[0] + ' ' + r[2]).toLowerCase(); return words.every(function (w) { return hay.indexOf(w) !== -1; }); });
    count.textContent = hits.length + (hits.length === 1 ? ' question matches' : ' questions match') + ' "' + input.value.trim() + '"';
    list.innerHTML = hits.map(function (r) {
      return '<li><a href="' + base + r[1] + '">' + esc(r[0]) + '</a><span class="muted small">' + esc(r[2]) + '</span></li>';
    }).join('');
    list.hidden = false; cards.hidden = true;
  };
  var q = new URLSearchParams(location.search).get('q');
  if (q) input.value = q;
  input.addEventListener('input', run);
  run();
});
