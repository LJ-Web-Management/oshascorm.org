// oshascorm.org: header search and menu, hero slideshow, carousels, course tabs, seat picker,
// modals, collection filters / sort / pagination, cart page.
document.addEventListener('DOMContentLoaded', function () {
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var Cart = window.OSCCart;
  var money = Cart.money;
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  // The site's path prefix ("/oshascorm.org" on the github.io address, "" on oshascorm.org); build.py sets it.
  var B = (window.OSC_CONFIG && window.OSC_CONFIG.basePath) || '';

  // ---------------------------------------------------------------- header
  var toggle = $('#navToggle'), nav = $('#mainNav');
  if (toggle && nav) toggle.addEventListener('click', function () {
    var open = nav.classList.toggle('open');
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  var drawer = $('#searchDrawer');
  $$('[data-search-toggle]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (!drawer) return;
      e.preventDefault();
      drawer.hidden = !drawer.hidden;
      if (!drawer.hidden) $('input', drawer).focus();
    });
  });
  $$('[data-search-close]').forEach(function (b) { b.addEventListener('click', function () { drawer.hidden = true; }); });

  // ---------------------------------------------------------------- modals (guarantee, video)
  var openModal = function (m) { m.hidden = false; document.body.style.overflow = 'hidden'; };
  var closeModal = function (m) {
    m.hidden = true; document.body.style.overflow = '';
    $$('video', m).forEach(function (v) { v.pause(); });
    if (m.hasAttribute('data-temp')) m.remove();
  };
  document.addEventListener('click', function (e) {
    var opener = e.target.closest('[data-open-modal]');
    if (opener) { var m = document.getElementById(opener.getAttribute('data-open-modal')); if (m) openModal(m); return; }
    var modal = e.target.closest('.modal');
    if (modal && (e.target === modal || e.target.closest('[data-close-modal]'))) closeModal(modal);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') $$('.modal').forEach(function (m) { if (!m.hidden) closeModal(m); });
  });
  $$('[data-video]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var m = document.createElement('div');
      m.className = 'modal'; m.setAttribute('data-temp', ''); m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true');
      m.innerHTML = '<div class="modal-box"><button type="button" class="modal-close" data-close-modal aria-label="Close">&times;</button>' +
        '<video controls autoplay playsinline src="' + esc(a.getAttribute('href')) + '"></video></div>';
      document.body.appendChild(m);
      openModal(m);
    });
  });

  // ---------------------------------------------------------------- hero slideshow (no autoplay, as on Shopify)
  $$('[data-slideshow]').forEach(function (show) {
    var track = $('.slides', show), slides = $$('.slide', show), dots = $$('.slide-dots button', show);
    var go = function (i) {
      track.style.transform = 'translateX(' + (-100 * i) + '%)';
      slides.forEach(function (s, j) { if (j === i) s.removeAttribute('aria-hidden'); else s.setAttribute('aria-hidden', 'true'); });
      dots.forEach(function (d, j) { d.setAttribute('aria-current', j === i ? 'true' : 'false'); });
    };
    dots.forEach(function (d, i) { d.addEventListener('click', function () { go(i); }); });
  });

  // ---------------------------------------------------------------- carousels
  $$('[data-carousel]').forEach(function (c) {
    var track = $('.carousel-track', c), prev = $('[data-prev]', c), next = $('[data-next]', c);
    var step = function () { var item = track.firstElementChild; return item ? item.getBoundingClientRect().width + parseFloat(getComputedStyle(track).columnGap || 0) : track.clientWidth; };
    var update = function () {
      prev.disabled = track.scrollLeft <= 2;
      next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
    };
    prev.addEventListener('click', function () { track.scrollBy({ left: -step(), behavior: 'smooth' }); });
    next.addEventListener('click', function () { track.scrollBy({ left: step(), behavior: 'smooth' }); });
    track.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    update();
  });

  // ---------------------------------------------------------------- course tabs
  $$('[role=tablist]').forEach(function (list) {
    var btns = $$('[role=tab]', list);
    var select = function (btn) {
      btns.forEach(function (b) {
        var on = b === btn;
        b.setAttribute('aria-selected', on ? 'true' : 'false');
        b.tabIndex = on ? 0 : -1;
        var panel = document.getElementById(b.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
    };
    btns.forEach(function (b, i) {
      b.addEventListener('click', function () { select(b); });
      b.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
        if (j === null) return;
        var n = btns[(j + btns.length) % btns.length];
        select(n); n.focus();
      });
    });
  });

  // ---------------------------------------------------------------- seat picker (course pages)
  $$('[data-picker]').forEach(function (box) {
    var tiers = JSON.parse(box.getAttribute('data-tiers'));
    var key = box.getAttribute('data-key');
    // One-time purchase: no seat choice, carried in the cart as the 100-seat tier it is priced at.
    var onceSeats = Number(box.getAttribute('data-once-seats'));
    var range = $('[data-range]', box);
    var current = 0;
    var show = function (i) {
      current = i;
      var t = tiers[i], save = Math.round((t[2] - t[1]) * 100) / 100;
      range.value = String(i + 1);
      range.setAttribute('aria-valuetext', t[0] + ' seats');
      $('[data-seats]', box).textContent = t[0];
      $('[data-per]', box).textContent = money(t[1] / t[0]);
      $('[data-reg]', box).textContent = money(t[2]) + ' USD';
      $('[data-total]', box).textContent = money(t[1]) + ' USD';
      $('[data-save]', box).textContent = money(save);
      $('[data-list]', box).textContent = money(Math.max.apply(null, tiers.map(function (x) { return x[2] / x[0]; })));
      $('[data-reg]', box).hidden = !(save > 0);
      $('[data-save-row]', box).hidden = !(save > 0);
    };
    range.addEventListener('input', function () { show(Number(range.value) - 1); });
    var want = Number(new URLSearchParams(location.search).get('seats'));
    var start = tiers.findIndex(function (t) { return t[0] === want; });
    show(start >= 0 ? start : 0);
    var addBtn = $('[data-add-to-cart]', box), added = $('[data-added]', box);
    var plan = 'sub';
    var markInCart = function () {
      var line = Cart.lines().filter(function (l) { return l.key === key; })[0];
      var seats = plan === 'once' ? onceSeats : tiers[current][0];
      var same = line && line.seats === seats && (line.plan || 'sub') === plan;
      $('span', addBtn).textContent = !line ? 'Add to cart' : same ? 'In your cart' :
        'Update cart (' + (plan === 'once' ? 'one-time purchase' : seats + ' seats, subscription') + ')';
      added.hidden = !line;
    };
    range.addEventListener('input', markInCart);
    addBtn.addEventListener('click', function () {
      Cart.add(key, plan === 'once' ? onceSeats : tiers[current][0], plan);
      markInCart();
      added.classList.toggle('pop', false); void added.offsetWidth; added.classList.toggle('pop', true);
    });
    Cart.onChange(markInCart);
    markInCart();

    // Subscription / one-time switch
    var toggle = $('[data-plan-toggle]', box);
    var setPlan = function (p) {
      plan = p;
      toggle.setAttribute('data-plan', p);
      $$('input', toggle).forEach(function (r) { r.checked = r.value === p; });
      $$('[data-plan-panel]', box).forEach(function (el) { el.hidden = el.getAttribute('data-plan-panel') !== p; });
      $$('[data-plan-show]', box).forEach(function (el) { el.hidden = el.getAttribute('data-plan-show') !== p; });
      markInCart();
    };
    var inCart = Cart.lines().filter(function (l) { return l.key === key; })[0];
    if (inCart && inCart.plan === 'once') setPlan('once');
    if (location.search.indexOf('plan=once') >= 0) setPlan('once');
    $$('input', toggle).forEach(function (r) { r.addEventListener('change', function () { if (r.checked) setPlan(r.value); }); });
    $$('[data-plan-go]', box).forEach(function (b) {
      b.addEventListener('click', function () { setPlan(b.getAttribute('data-plan-go')); $('input:checked', toggle).focus(); });
    });
  });

  // ---------------------------------------------------------------- listings: filter, sort, paginate
  var paginate = function (grid, items, nav, page) {
    var per = Number(grid.getAttribute('data-per-page')) || 15;
    var pages = Math.max(1, Math.ceil(items.length / per));
    page = Math.min(Math.max(1, page || 1), pages);
    items.forEach(function (el, i) { el.hidden = i < (page - 1) * per || i >= page * per; });
    if (!nav) return page;
    if (pages < 2) { nav.innerHTML = ''; return page; }
    var link = function (n, label, cur) {
      return cur ? '<li><span aria-current="page">' + n + '</span></li>' : '<li><a href="?page=' + n + '" data-page="' + n + '"' + (label ? ' aria-label="' + label + '"' : '') + '>' + (label ? (n < page ? '&lsaquo;' : '&rsaquo;') : n) + '</a></li>';
    };
    var out = [];
    if (page > 1) out.push(link(page - 1, 'Previous page'));
    for (var n = 1; n <= pages; n++) {
      if (n === 1 || n === pages || Math.abs(n - page) <= 1) out.push(link(n, '', n === page));
      else if (out[out.length - 1] !== '<li><span>&hellip;</span></li>') out.push('<li><span>&hellip;</span></li>');
    }
    if (page < pages) out.push(link(page + 1, 'Next page'));
    nav.innerHTML = '<ul class="pagination">' + out.join('') + '</ul>';
    return page;
  };
  var urlPage = function () { return Number(new URLSearchParams(location.search).get('page')) || 1; };
  var setUrlPage = function (n) {
    var u = new URL(location.href);
    if (n > 1) u.searchParams.set('page', n); else u.searchParams.delete('page');
    history.replaceState({}, '', u.toString());
  };

  $$('[data-grid]').forEach(function (grid) {
    var root = grid.closest('[data-listing]') || grid.parentNode;
    var nav = $('[data-pagination]', root);
    var all = $$(':scope > li', grid);
    var sortSel = $('[data-sort]', root), count = $('[data-count]', root);
    var min = $('[data-price-min]', root), max = $('[data-price-max]', root);
    var checks = $$('[data-facet-coll]', root);
    var page = urlPage();
    var cmp = {
      'manual': function (a, b) { return a.dataset.featured - b.dataset.featured; },
      'best-selling': function (a, b) { return a.dataset.best - b.dataset.best; },
      'title-ascending': function (a, b) { return a.dataset.title.localeCompare(b.dataset.title); },
      'title-descending': function (a, b) { return b.dataset.title.localeCompare(a.dataset.title); },
      'price-ascending': function (a, b) { return a.dataset.price - b.dataset.price; },
      'price-descending': function (a, b) { return b.dataset.price - a.dataset.price; },
      'created-ascending': function (a, b) { return (a.dataset.created || '').localeCompare(b.dataset.created || ''); },
      'created-descending': function (a, b) { return (b.dataset.created || '').localeCompare(a.dataset.created || ''); }
    };
    var apply = function () {
      var list = all.slice();
      if (sortSel && cmp[sortSel.value]) list.sort(cmp[sortSel.value]);
      var colls = checks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
      var lo = min && min.value !== '' ? Number(min.value) : null, hi = max && max.value !== '' ? Number(max.value) : null;
      var shown = list.filter(function (el) {
        var ok = true;
        if (colls.length) ok = colls.some(function (h) { return (' ' + el.dataset.colls + ' ').indexOf(' ' + h + ' ') !== -1; });
        if (ok && (lo !== null || hi !== null) && el.dataset.prices) {
          ok = el.dataset.prices.split(' ').some(function (p) { p = Number(p); return (lo === null || p >= lo) && (hi === null || p <= hi); });
        }
        if (!ok) el.hidden = true;
        return ok;
      });
      list.forEach(function (el) { grid.appendChild(el); });
      if (count) count.textContent = shown.length + (shown.length === 1 ? ' product' : ' products');
      page = paginate(grid, shown, nav, page);
      return shown;
    };
    var reset = function () { page = 1; setUrlPage(1); apply(); };
    if (sortSel) sortSel.addEventListener('change', reset);
    checks.forEach(function (c) { c.addEventListener('change', reset); });
    [min, max].forEach(function (i) { if (i) i.addEventListener('input', reset); });
    $$('[data-show-more]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        var extra = $$('[data-extra]', b.parentNode), hide = !extra[0].hidden;
        extra.forEach(function (li) { li.hidden = hide; });
        b.textContent = hide ? '+ Show more' : '- Show less';
      });
    });
    if (nav) nav.addEventListener('click', function (e) {
      var a = e.target.closest('[data-page]');
      if (!a) return;
      e.preventDefault();
      page = Number(a.getAttribute('data-page'));
      setUrlPage(page);
      apply();
      grid.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    apply();
  });

  // ---------------------------------------------------------------- cart page
  var cartPage = $('[data-cart-page]');
  if (cartPage) {
    var linesEl = $('[data-cart-lines]', cartPage), summary = $('[data-cart-summary]', cartPage);
    var render = function () {
      var rows = Cart.detailed();
      $('[data-cart-empty]', cartPage).hidden = rows.length > 0;
      $('[data-cart-full]', cartPage).hidden = rows.length === 0;
      if (!rows.length) return;
      var subtotal = 0, regular = 0;
      linesEl.innerHTML = rows.map(function (r) {
        subtotal += r.tier.total; regular += r.plan === 'once' ? r.tier.total : r.tier.regular;
        var opts = r.item.tiers.map(function (t) {
          return '<option value="' + t[0] + '"' + (t[0] === r.tier.seats ? ' selected' : '') + '>' + t[0] + ' seats</option>';
        }).join('');
        return '<div class="cart-line" data-key="' + esc(r.key) + '">' +
          '<a href="' + B + r.item.u + '"><img src="' + B + (r.item.i || '/images/placeholder.svg') + '" alt="" width="120" height="80" loading="lazy"></a>' +
          '<div class="cl-info"><a href="' + B + r.item.u + (r.plan === 'once' ? '?plan=once' : '?seats=' + r.tier.seats) + '">' + esc(r.item.t) + '</a>' +
          (r.plan === 'once' ? '<span class="small">One-time purchase · unlimited use, no seat limit</span></div>' :
          '<span class="small">Subscription · ' + money(r.tier.perSeat) + ' per seat · per year</span>' +
          '<label class="small">Seats <select data-seats>' + opts + '</select></label></div>') +
          '<div class="cl-price">' + (r.plan !== 'once' && r.tier.regular > r.tier.total ? '<s>' + money(r.tier.regular) + '</s>' : '') + '<strong>' + money(r.tier.total) + '</strong>' +
          '<button type="button" class="link-btn" data-remove>Remove</button></div></div>';
      }).join('');
      $('[data-cart-subtotal]', summary).textContent = money(subtotal);
      var save = Math.round((regular - subtotal) * 100) / 100;
      $('[data-cart-save]', summary).textContent = money(save);
      $('[data-cart-save-row]', summary).hidden = !(save > 0);
    };
    linesEl.addEventListener('change', function (e) {
      if (e.target.matches('[data-seats]')) Cart.setSeats(e.target.closest('.cart-line').dataset.key, Number(e.target.value));
    });
    linesEl.addEventListener('click', function (e) {
      if (e.target.matches('[data-remove]')) Cart.remove(e.target.closest('.cart-line').dataset.key);
    });
    Cart.onChange(render);
    render();
  }

  // ---------------------------------------------------------------- home LMS marquee: pause / resume
  var marquee = $('[data-lms-marquee]'), pauseBtn = $('[data-lms-pause]');
  if (marquee && pauseBtn) pauseBtn.addEventListener('click', function () {
    var paused = marquee.classList.toggle('is-paused');
    pauseBtn.setAttribute('aria-pressed', paused ? 'true' : 'false');
    $('span', pauseBtn).textContent = paused ? 'Resume scrolling' : 'Pause scrolling';
  });
});

// A link to a question inside a closed <details> (FAQ pages): open it and scroll to it.
(function () {
  var openTarget = function () {
    if (!location.hash) return;
    var el = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    var box = el && el.closest('details');
    if (box && !box.open) { box.open = true; el.scrollIntoView(); }
  };
  document.addEventListener('DOMContentLoaded', openTarget);
  window.addEventListener('hashchange', openTarget);
})();
