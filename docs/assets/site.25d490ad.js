// oshascorm.org: navigation, course tabs, seat picker, listings, directory, cart page, contact form.
document.addEventListener('DOMContentLoaded', function () {
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var Cart = window.OSCCart;
  var money = Cart.money;
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  // The site's path prefix ("/oshascorm.org" on the github.io address, "" on oshascorm.org); build.py sets it.
  var B = (window.OSC_CONFIG && window.OSC_CONFIG.basePath) || '';

  // ---------------------------------------------------------------- navigation
  var toggle = $('#navToggle'), nav = $('#mainNav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  $$('.menu-btn').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = btn.getAttribute('aria-expanded') !== 'true';
      $$('.menu-btn').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.has-menu')) $$('.menu-btn').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') $$('.menu-btn').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
  });

  // ---------------------------------------------------------------- course tabs
  $$('.tabs').forEach(function (list) {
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
        var next = btns[(j + btns.length) % btns.length];
        select(next); next.focus();
      });
    });
  });

  // ---------------------------------------------------------------- seat picker (course pages)
  $$('.seat-picker').forEach(function (box) {
    var tiers = JSON.parse(box.getAttribute('data-tiers'));
    var key = box.getAttribute('data-key');
    var range = $('.sp-range', box);
    var radios = $$('input[name=seats]', box);
    var current = 0;
    var show = function (i) {
      current = i;
      var t = tiers[i];
      range.value = String(i + 1);
      range.setAttribute('aria-valuetext', t[0] + ' seats');
      radios.forEach(function (r) { r.checked = Number(r.value) === t[0]; });
      $('[data-sp-per]', box).textContent = money(t[1] / t[0]);
      $('[data-sp-reg]', box).textContent = money(t[2]) + ' USD';
      $('[data-sp-total]', box).textContent = money(t[1]) + ' USD';
      var save = Math.round((t[2] - t[1]) * 100) / 100;
      $('[data-sp-save]', box).textContent = money(save);
      $('[data-sp-save-row]', box).hidden = !(save > 0);
      $('[data-sp-reg]', box).hidden = !(save > 0);
    };
    range.addEventListener('input', function () { show(Number(range.value) - 1); });
    radios.forEach(function (r, i) { r.addEventListener('change', function () { if (r.checked) show(i); }); });
    // ?seats=N preselects a tier (links from the cart use it)
    var want = Number(new URLSearchParams(location.search).get('seats'));
    var start = tiers.findIndex ? tiers.findIndex(function (t) { return t[0] === want; }) : -1;
    show(start >= 0 ? start : 0);

    var added = $('[data-sp-added]', box);
    $('[data-add-to-cart]', box).addEventListener('click', function () {
      Cart.add(key, tiers[current][0]);
      added.innerHTML = 'Added ' + tiers[current][0] + ' seats to your cart. <a href="' + B + '/cart">View cart</a> or <a href="' + B + '/checkout">check out</a>.';
      added.hidden = false;
    });
    $('[data-buy-now]', box).addEventListener('click', function () {
      Cart.add(key, tiers[current][0]);
      location.href = B + '/checkout';
    });
  });

  // ---------------------------------------------------------------- collection listings: sort + discipline filter
  $$('[data-listing]').forEach(function (bar) {
    var grid = $('[data-grid]');
    if (!grid) return;
    var cards = $$('.card', grid);
    var original = cards.slice();
    var sortSel = $('[data-sort]', bar), filterSel = $('[data-filter-collection]', bar), count = $('[data-count]', bar);
    var apply = function () {
      var mode = sortSel ? sortSel.value : '';
      var list = original.slice();
      var by = {
        az: function (a, b) { return a.dataset.title.localeCompare(b.dataset.title); },
        za: function (a, b) { return b.dataset.title.localeCompare(a.dataset.title); },
        low: function (a, b) { return a.dataset.price - b.dataset.price; },
        high: function (a, b) { return b.dataset.price - a.dataset.price; },
        new: function (a, b) { return (b.dataset.created || '').localeCompare(a.dataset.created || ''); },
        old: function (a, b) { return (a.dataset.created || '').localeCompare(b.dataset.created || ''); }
      }[mode];
      if (by) list.sort(by);
      var coll = filterSel ? filterSel.value : '';
      var shown = 0;
      list.forEach(function (c) {
        var ok = !coll || (' ' + c.dataset.colls + ' ').indexOf(' ' + coll + ' ') !== -1;
        c.hidden = !ok;
        if (ok) shown++;
        grid.appendChild(c);
      });
      if (count) count.textContent = shown + (shown === 1 ? ' product' : ' products');
    };
    if (sortSel) sortSel.addEventListener('change', apply);
    if (filterSel) filterSel.addEventListener('change', apply);
  });

  // ---------------------------------------------------------------- courses directory: search + category
  var dirBar = $('[data-directory]');
  if (dirBar) {
    var input = $('[data-dir-search]', dirBar), catSel = $('[data-dir-category]', dirBar), dirCount = $('[data-dir-count]', dirBar);
    var groups = $$('.dir-group');
    var params = new URLSearchParams(location.search);
    if (params.get('category')) catSel.value = params.get('category');
    if (params.get('q')) input.value = params.get('q');
    var filter = function () {
      var words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      var cat = catSel.value, total = 0;
      groups.forEach(function (g) {
        var n = 0;
        var catOk = !cat || g.dataset.category === cat;
        $$('li', g).forEach(function (li) {
          var ok = catOk && words.every(function (w) { return li.dataset.title.indexOf(w) !== -1; });
          li.hidden = !ok;
          if (ok) n++;
        });
        g.hidden = n === 0;
        total += n;
      });
      dirCount.textContent = total + (total === 1 ? ' course' : ' courses');
      $('[data-dir-empty]').hidden = total > 0;
    };
    input.addEventListener('input', filter);
    catSel.addEventListener('change', function () {
      filter();
      var u = new URL(location.href);
      if (catSel.value) u.searchParams.set('category', catSel.value); else u.searchParams.delete('category');
      history.replaceState({}, '', u.toString());
    });
    filter();
  }

  // ---------------------------------------------------------------- cart page
  var cartPage = $('[data-cart-page]');
  if (cartPage) {
    var linesEl = $('[data-cart-lines]', cartPage), summary = $('[data-cart-summary]', cartPage);
    var render = function () {
      var rows = Cart.detailed();
      if (!rows.length) {
        linesEl.innerHTML = '<div class="empty"><p>Your cart is empty.</p><a class="btn btn-primary" href="' + B + '/collections/all">Browse courses</a></div>';
        summary.hidden = true;
        return;
      }
      var subtotal = 0, regular = 0;
      linesEl.innerHTML = rows.map(function (r) {
        subtotal += r.tier.total; regular += r.tier.regular;
        var opts = r.item.tiers.map(function (t) {
          return '<option value="' + t[0] + '"' + (t[0] === r.tier.seats ? ' selected' : '') + '>' + t[0] + ' seats</option>';
        }).join('');
        return '<div class="cart-line" data-key="' + esc(r.key) + '">' +
          '<a class="cl-img" href="' + B + r.item.u + '"><img src="' + B + (r.item.i || '/images/placeholder.svg') + '" alt="" width="120" height="80" loading="lazy"></a>' +
          '<div class="cl-info"><a href="' + B + r.item.u + '?seats=' + r.tier.seats + '">' + esc(r.item.t) + '</a>' +
          '<span class="muted small">' + money(r.tier.perSeat) + ' per seat · per year</span>' +
          '<label class="small">Seats <select data-seats>' + opts + '</select></label></div>' +
          '<div class="cl-price">' + (r.tier.regular > r.tier.total ? '<s>' + money(r.tier.regular) + '</s>' : '') + '<strong>' + money(r.tier.total) + '</strong>' +
          '<button type="button" class="link-btn" data-remove>Remove</button></div></div>';
      }).join('');
      summary.hidden = false;
      $('[data-cart-subtotal]', summary).textContent = money(subtotal);
      var save = Math.round((regular - subtotal) * 100) / 100;
      $('[data-cart-save]', summary).textContent = money(save);
      $('[data-cart-save-row]', summary).hidden = !(save > 0);
    };
    linesEl.addEventListener('change', function (e) {
      if (!e.target.matches('[data-seats]')) return;
      Cart.setSeats(e.target.closest('.cart-line').dataset.key, Number(e.target.value));
    });
    linesEl.addEventListener('click', function (e) {
      if (!e.target.matches('[data-remove]')) return;
      Cart.remove(e.target.closest('.cart-line').dataset.key);
    });
    Cart.onChange(render);
    render();
  }

  // ---------------------------------------------------------------- contact form -> email
  var form = $('#contactForm');
  if (form) {
    var q = new URLSearchParams(location.search);
    if (q.get('topic') && form.topic.querySelector('option[value="' + q.get('topic') + '"]')) form.topic.value = q.get('topic');
    if (q.get('course')) form.course.value = q.get('course').replace(/-/g, ' ');
    if (q.get('topic') === 'quote' && !form.message.value) {
      form.message.value = 'I would like a quote for ' + (q.get('course') ? q.get('course').replace(/-/g, ' ') : 'SCORM courses') + '.\nNumber of seats: \nSCORM version (1.2 / 2004): \nWhite-label needed (yes/no): ';
    }
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.reportValidity()) return;
      var cfg = window.OSC_CONFIG || {};
      var topicLabel = form.topic.options[form.topic.selectedIndex].text;
      var body = [
        form.message.value, '',
        'Name: ' + form.name.value, 'Email: ' + form.email.value,
        'Phone: ' + (form.phone.value || '-'), 'Company: ' + (form.company.value || '-'),
        'Course: ' + (form.course.value || '-'), '', 'Sent from oshascorm.org/pages/contact'
      ].join('\n');
      location.href = 'mailto:' + (cfg.orderEmail || 'info@oshascorm.org') + '?subject=' + encodeURIComponent(topicLabel + ' – ' + form.name.value) + '&body=' + encodeURIComponent(body);
    });
  }
});
