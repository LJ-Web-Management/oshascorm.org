// Browser-saved cart: [{ key: 'p:<product handle>' | 'l:<library handle>', seats: <tier seat count>, plan: 'sub' | 'once' }].
// plan: 'sub' = 12-month subscription with updates (minimum 10 seats), 'once' = one-time purchase of the SCORM
// file with unlimited use and no renewal, carried as the 100-seat tier it is priced at; both pay by card.
// Prices are never stored here; cart and checkout look them up in window.OSC_ITEMS (catalog.js).
(function () {
  var KEY = 'osc_cart_v1';
  var listeners = [];

  var read = function () {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(v) ? v.filter(function (l) { return l && typeof l.key === 'string' && l.seats > 0; }) : [];
    } catch (e) { return []; }
  };
  var write = function (lines) {
    try { localStorage.setItem(KEY, JSON.stringify(lines)); } catch (e) {}
    emit();
  };
  var emit = function () {
    updateCount();
    listeners.forEach(function (fn) { try { fn(); } catch (e) {} });
  };
  var updateCount = function () {
    var n = read().length;
    Array.prototype.forEach.call(document.querySelectorAll('[data-cart-count]'), function (el) {
      el.textContent = String(n);
      el.hidden = n === 0;
    });
  };

  // The tier for an exact seat count, as { seats, total, regular, perSeat }, or null.
  var tierFor = function (item, seats) {
    if (!item) return null;
    for (var i = 0; i < item.tiers.length; i++) {
      var t = item.tiers[i];
      if (t[0] === Number(seats)) return { seats: t[0], total: t[1], regular: t[2], perSeat: Math.round(t[1] / t[0] * 100) / 100 };
    }
    return null;
  };

  window.OSCCart = {
    lines: read,
    add: function (key, seats, plan) {
      plan = plan === 'once' ? 'once' : 'sub';
      var lines = read();
      var found = lines.filter(function (l) { return l.key === key; })[0];
      if (found) { found.seats = Number(seats); found.plan = plan; } else lines.push({ key: key, seats: Number(seats), plan: plan });
      write(lines);
    },
    setSeats: function (key, seats) {
      write(read().map(function (l) { return l.key === key ? { key: key, seats: Number(seats), plan: l.plan || 'sub' } : l; }));
    },
    remove: function (key) { write(read().filter(function (l) { return l.key !== key; })); },
    clear: function () { write([]); },
    onChange: function (fn) { listeners.push(fn); },
    tierFor: tierFor,
    // Lines joined with catalog data; drops lines whose course or seat tier no longer exists.
    detailed: function () {
      var items = window.OSC_ITEMS || {};
      var out = [];
      read().forEach(function (l) {
        var item = items[l.key];
        // A one-time line is always priced at the 100-seat tier, whatever seat count an older cart saved.
        var seats = l.seats;
        if (item && l.plan === 'once') {
          var below = item.tiers.filter(function (t) { return t[0] <= 100; });
          seats = (below.length ? below[below.length - 1] : item.tiers[0])[0];
        }
        var tier = tierFor(item, seats);
        if (item && tier) out.push({ key: l.key, item: item, tier: tier, plan: l.plan === 'once' ? 'once' : 'sub' });
      });
      return out;
    },
    money: function (n) {
      return '$' + Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }
  };

  window.addEventListener('storage', function (e) { if (e.key === KEY) emit(); });
  document.addEventListener('DOMContentLoaded', updateCount);
})();
