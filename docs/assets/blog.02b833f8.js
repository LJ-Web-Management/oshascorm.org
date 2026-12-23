// Search, sorting and page numbers on /blog. Every post card is already in the
// page (build.py), so without JavaScript the full list still shows.
document.addEventListener('DOMContentLoaded', function () {
  var PAGE_SIZE = 20;
  var list = document.getElementById('blogList');
  if (!list) return;
  var search = document.getElementById('blogSearch'), sort = document.getElementById('blogSort');
  var none = document.getElementById('blogNone'), pages = document.getElementById('blogPages');
  var cards = Array.prototype.slice.call(list.children);
  var current = 1;

  function button(label, page, name, disabled) {
    var b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.setAttribute('aria-label', name);
    b.disabled = disabled;
    if (page === current && !disabled) b.setAttribute('aria-current', 'page');
    b.addEventListener('click', function () {
      current = page;
      render();
      search.scrollIntoView({ block: 'center' });
    });
    pages.appendChild(b);
  }

  function render() {
    var words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var hits = cards.filter(function (c) {
      var text = c.textContent.toLowerCase();
      return words.every(function (w) { return text.indexOf(w) !== -1; });
    });
    var key = sort.value.split('-')[0], up = sort.value.split('-')[1] === 'asc' ? 1 : -1;
    hits.sort(function (a, b) { return up * a.dataset[key].localeCompare(b.dataset[key]); });

    var total = Math.max(1, Math.ceil(hits.length / PAGE_SIZE));
    current = Math.min(current, total);
    cards.forEach(function (c) { c.hidden = true; });
    hits.forEach(function (c, i) {
      c.hidden = Math.floor(i / PAGE_SIZE) + 1 !== current;
      list.appendChild(c);
    });
    none.hidden = hits.length > 0;

    pages.textContent = '';
    if (total === 1) return;
    button('‹', current - 1, 'Previous page', current === 1);
    var last = 0;
    for (var p = 1; p <= total; p++) {
      if (p !== 1 && p !== total && Math.abs(p - current) > 1) continue;
      if (p - last > 1) {
        var gap = document.createElement('span');
        gap.textContent = '…';
        pages.appendChild(gap);
      }
      button(p, p, 'Page ' + p, false);
      last = p;
    }
    button('›', current + 1, 'Next page', current === total);
  }

  function restart() { current = 1; render(); }
  search.addEventListener('input', restart);
  sort.addEventListener('change', restart);
  render();
});
