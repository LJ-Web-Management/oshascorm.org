// oshascorm.org checkout for SCORM packages.
//
// Two modes (window.OSC_CONFIG.checkoutMode, set in config.js):
//
// 'request' (default) - the order goes to OSC_CONFIG.orderEmail as an email the buyer sends:
//   courses, seat tier, per-seat and line prices, total, SCORM version, LMS, contact details
//   and each course's hazwoper-osha.com LMS id. No card is charged.
//
// 'card' - the datacentertraining.us / eldttraining.us flow against hazwoper-osha.com's API,
//   changed for SCORM packages:
//     1. Stripe createPaymentMethod (card element)
//     2. POST {api}/add_new_user        -> JWT (token | checkout_token) + user id
//     3. POST {api}/add_order (Bearer)  -> courses[] = { course_id: LMS id, quantity: seats, ... }
//        plus order_type 'scorm', delivery_format, scorm_version, lms_platform, per-line seat-tier
//        prices and expected_total, so the LMS can price and fulfill a SCORM package instead of
//        online seats.
//     4. Before confirming, retrieve the PaymentIntent and require its amount to equal the total
//        shown here. A different amount stops checkout without charging (the LMS still has the
//        pending order) and offers to send the order as a request instead.
//   The buyer can pick "Purchase order" instead of a card. That is hazwoper-osha.com's own PO flow
//   (its checkout's "Pay by Purchase Order"): the same /add_new_user, then /add_order with
//   payment_method 'cod' and po_number (5+ letters, digits or spaces, as that checkout requires),
//   and no Stripe step. The LMS records a pending order and the team invoices it on NET 30 terms.
//   Carts with a course that has no LMS id (the course library, five products) use 'request'.
document.addEventListener('DOMContentLoaded', function () {
  var form = document.getElementById('checkoutForm');
  if (!form) return;

  var cfg = window.OSC_CONFIG || {};
  var B = cfg.basePath || ''; // site path prefix, set by build.py
  var Cart = window.OSCCart;
  var money = Cart.money;
  var $ = function (id) { return document.getElementById(id); };
  var val = function (id) { var el = $(id); return el ? el.value.trim() : ''; };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  var errorEl = $('checkoutError'), submitBtn = $('submitBtn'), doneView = $('doneView');
  var stripe = null, card = null, submitting = false, mode = 'request';

  var showError = function (msg) { errorEl.innerHTML = msg; errorEl.hidden = false; errorEl.scrollIntoView({ behavior: 'smooth', block: 'center' }); };
  var clearError = function () { errorEl.hidden = true; errorEl.textContent = ''; };
  var setBusy = function (busy) {
    submitting = busy;
    submitBtn.disabled = busy;
    submitBtn.querySelector('.btn-text').hidden = busy;
    submitBtn.querySelector('.btn-spinner').hidden = !busy;
    form.classList.toggle('is-busy', busy);
  };

  // ---------------------------------------------------------------- order summary
  var order = null;
  var payMethod = function () { var r = form.querySelector('input[name=payMethod]:checked'); return r ? r.value : 'card'; };
  var PO_RE = /^[a-zA-Z0-9\s]{5,}$/; // hazwoper-osha.com checkout's PO number rule
  var planLabel = function (r) { return r.plan === 'once' ? 'One-time purchase, SCORM package, unlimited use' : 'Subscription, SCORM package, 12 months with updates'; };
  var summarize = function () {
    var rows = Cart.detailed();
    var total = 0, regular = 0;
    rows.forEach(function (r) { total += r.tier.total; regular += r.plan === 'once' ? r.tier.total : r.tier.regular; });
    total = Math.round(total * 100) / 100;
    regular = Math.round(regular * 100) / 100;
    return { rows: rows, total: total, regular: regular, allMapped: rows.length > 0 && rows.every(function (r) { return r.item.m > 0; }) };
  };

  var render = function () {
    if (submitting) return;
    order = summarize();
    var box = document.querySelector('[data-co-lines]');
    if (!order.rows.length) {
      box.innerHTML = '<p>Your cart is empty. <a href="' + B + '/collections/all">Browse courses</a></p>';
    } else {
      box.innerHTML = order.rows.map(function (r) {
        return '<div class="co-line">' +
          '<span class="co-thumb"><img src="' + B + (r.item.i || '/images/placeholder.svg') + '" alt="" width="72" height="48" loading="lazy">' + (r.plan === 'once' ? '' : '<span class="co-qty" aria-hidden="true">' + r.tier.seats + '</span>') + '</span>' +
          '<div class="co-info"><strong>' + esc(r.item.t) + '</strong>' +
          '<span class="co-badge' + (r.plan === 'once' ? ' co-badge--once' : '') + '">' + (r.plan === 'once' ? 'One-time purchase' : 'Subscription · 12 months') + '</span>' +
          '<span class="co-meta">SCORM package · ' + (r.plan === 'once' ? 'unlimited use, no seat limit' : r.tier.seats + ' seats × ' + money(r.tier.perSeat) + ' / seat / year') + '</span></div>' +
          '<span class="co-price">' + (r.plan !== 'once' && r.tier.regular > r.tier.total ? '<s>' + money(r.tier.regular) + '</s>' : '') + money(r.tier.total) + '</span></div>';
      }).join('');
    }
    document.querySelector('[data-co-regular]').textContent = money(order.regular);
    var save = Math.round((order.regular - order.total) * 100) / 100;
    document.querySelector('[data-co-save]').textContent = '−' + money(save);
    document.querySelector('[data-co-save-row]').hidden = !(save > 0);
    document.querySelector('[data-co-total]').textContent = money(order.total);
    setMode();
  };

  // ---------------------------------------------------------------- mode
  // mode 'api': card or purchase order through hazwoper-osha.com's API; 'request': emailed order.
  var setMode = function () {
    var wantCard = cfg.checkoutMode === 'card' && !!cfg.stripePublishableKey;
    mode = wantCard && order.allMapped ? 'api' : 'request';
    var po = mode === 'api' && payMethod() === 'po';
    var note = $('modeNote'), submitNote = $('submitNote'), label = submitBtn.querySelector('.btn-text');
    $('billingSection').hidden = mode !== 'api';
    $('paymentSection').hidden = mode !== 'api';
    $('cardPanel').hidden = po;
    $('poPanel').hidden = !po;
    $('poNumber').required = po;
    ['address1', 'city', 'state', 'zip'].forEach(function (id) { $(id).required = mode === 'api'; });
    if (po) {
      note.textContent = 'Pay by purchase order: we invoice your company on NET 30 terms.';
      label.textContent = 'Place order with PO';
      submitNote.textContent = 'Nothing is charged now. The invoice goes to the email address above.';
    } else if (mode === 'api') {
      note.textContent = 'Pay by card or purchase order. Card orders get the SCORM package download link by email within 24 hours.';
      label.textContent = 'Pay ' + money(order.total);
      submitNote.textContent = 'Prefer to be invoiced? Choose Purchase order under Payment.';
      mountCard();
    } else {
      note.textContent = wantCard && order.rows.length
        ? 'Some courses in your cart are confirmed by our team before payment, so this order is sent as a request. We reply with an invoice and deliver your SCORM package within 24 hours of payment.'
        : 'Send your order and our team replies with an invoice (card or purchase order). Your SCORM package is delivered within 24 hours of payment.';
      label.textContent = 'Send order request';
      submitNote.innerHTML = 'This opens your email app with the order addressed to <a href="mailto:' + cfg.orderEmail + '">' + cfg.orderEmail + '</a>. Nothing is charged now.';
    }
    submitBtn.disabled = !order.rows.length;
  };

  var mountCard = function () {
    if (card) return;
    var go = function () {
      if (!window.Stripe) { showError('The card form could not load. Refresh the page, or call ' + esc(cfg.phone || '') + ' to order.'); return; }
      stripe = window.Stripe(cfg.stripePublishableKey);
      card = stripe.elements().create('card', { style: { base: { fontSize: '16px', color: '#121212', fontFamily: 'Poppins, -apple-system, sans-serif', '::placeholder': { color: '#8a8f98' } }, invalid: { color: '#b3261e' } } });
      card.mount('#card-element');
    };
    if (window.Stripe) { go(); return; }
    var s = document.createElement('script');
    s.src = 'https://js.stripe.com/v3/';
    s.onload = go;
    s.onerror = function () { showError('The card form could not load. Refresh the page, or call ' + esc(cfg.phone || '') + ' to order.'); };
    document.head.appendChild(s);
  };

  // ---------------------------------------------------------------- shared order text (request email + records)
  var buyer = function () {
    var v = form.querySelector('input[name=scormVersion]:checked');
    return {
      first: val('firstName'), last: val('lastName'), email: val('email'), phone: val('phone'), company: val('company'),
      scormVersion: v ? v.value : 'SCORM 1.2', lms: val('lmsPlatform'), notes: val('orderNotes'),
      address1: val('address1'), address2: val('address2'), city: val('city'), state: val('state'), zip: val('zip'),
      country: $('country') ? $('country').value : 'US',
      payMethod: mode === 'api' ? payMethod() : 'request',
      po: mode === 'api' && payMethod() === 'po' ? val('poNumber') : ''
    };
  };

  var orderText = function (b, extra) {
    var lines = ['SCORM package order from oshascorm.org', ''];
    order.rows.forEach(function (r, i) {
      lines.push((i + 1) + '. ' + r.item.t + ' [' + planLabel(r) + ']');
      lines.push('   ' + (r.plan === 'once' ? 'Unlimited use (no seat limit) = ' : r.tier.seats + ' seats x ' + money(r.tier.perSeat) + ' = ') + money(r.tier.total) +
        (r.item.m ? ' | LMS course id ' + r.item.m : '') + (r.item.s ? ' | SKU ' + r.item.s : ''));
      lines.push('   https://oshascorm.org' + r.item.u);
    });
    lines.push('', 'Total: ' + money(order.total) + ' USD', '',
      'Delivery: SCORM package (ZIP) for every course, not online seats',
      'SCORM version: ' + b.scormVersion, 'LMS: ' + (b.lms || '-'), '',
      'Name: ' + b.first + ' ' + b.last, 'Company: ' + b.company, 'Email: ' + b.email, 'Phone: ' + b.phone);
    if (b.po) lines.push('', 'Payment: purchase order ' + b.po + ' (NET 30 invoice)');
    if (b.notes) lines.push('', 'Notes: ' + b.notes);
    if (extra) lines.push('', extra);
    return lines.join('\n');
  };

  // ---------------------------------------------------------------- request mode
  var sendRequest = function (b, extra) {
    var subject = 'SCORM order: ' + (order.rows.length === 1 ? order.rows[0].item.t + (order.rows[0].plan === 'once' ? ' (one-time, unlimited use)' : ' (' + order.rows[0].tier.seats + ' seats)') : order.rows.length + ' courses') + ' – ' + b.company;
    var body = orderText(b, extra);
    var href = 'mailto:' + cfg.orderEmail + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(body);
    showDone(
      '<h2>Almost done: send the email</h2>' +
      '<p>Your email app should open with the order addressed to <a href="mailto:' + cfg.orderEmail + '">' + cfg.orderEmail + '</a>. Press send, and we will reply with an invoice. Your SCORM package link follows within 24 hours of payment.</p>' +
      '<p>If no email opened, <a href="' + href + '">open it again</a>, or copy the order below and email it to ' + cfg.orderEmail + '.</p>' +
      '<pre class="order-text" id="orderText"></pre><button type="button" class="btn btn-outline" id="copyOrder">Copy order</button>' +
      '<p><a href="' + B + '/collections/all">Continue browsing</a></p>');
    $('orderText').textContent = 'To: ' + cfg.orderEmail + '\nSubject: ' + subject + '\n\n' + body;
    $('copyOrder').addEventListener('click', function () {
      if (navigator.clipboard) navigator.clipboard.writeText($('orderText').textContent).then(function () { $('copyOrder').textContent = 'Copied'; });
    });
    // window.__oscNoMail lets a test run the flow without opening the mail app.
    if (!window.__oscNoMail) window.location.href = href;
  };

  var showDone = function (html) {
    form.hidden = true;
    document.querySelector('.checkout-header').hidden = true;
    doneView.innerHTML = html;
    doneView.hidden = false;
    doneView.focus();
    window.scrollTo(0, 0);
  };

  // ---------------------------------------------------------------- card mode (hazwoper-osha.com API)
  var apiError = function (data) {
    if (!data) return 'The order could not be created.';
    if (typeof data === 'string') return data;
    if (typeof data.message === 'string') return data.message;
    if (typeof data.error === 'string') return data.error;
    if (data.error && typeof data.error.message === 'string') return data.error.message;
    try { return JSON.stringify(data); } catch (e) { return 'The order could not be created.'; }
  };

  // The order's notes: a SCORM delivery line, then one line per course with its purchase type, so the
  // team sees that every course (one-time or subscription) is a SCORM package, whatever fields the API keeps.
  var scormNote = function (b) {
    return ['SCORM PACKAGE ORDER (' + b.scormVersion + '): deliver every course below as a SCORM package (ZIP) for the buyer\'s LMS' +
      (b.lms ? ' (' + b.lms + ')' : '') + ', not as online course seats.'].concat(order.rows.map(function (r) {
      return r.plan === 'once'
        ? 'ONE-TIME PURCHASE, SCORM package (unlimited use, no seat limit; priced as ' + r.tier.seats + ' seats): ' + r.item.t
        : 'SUBSCRIPTION, SCORM package (12 months, updates included): ' + r.item.t + ' x' + r.tier.seats;
    })).join('\n');
  };

  var apiBase = function () { return (cfg.apiBaseUrl || 'https://hazwoper-osha.com/api').replace(/\/$/, ''); };

  // 2. LMS user (JWT for add_order: `token` for a new email, `checkout_token` for an existing one)
  // Same as datacentertraining.us: a failed call leaves no token, and checkout stops before add_order.
  var lmsUser = async function (b) {
    var token = '', customerId = 0;
    try {
      var userRes = await fetch(apiBase() + '/add_new_user', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ first_name: b.first, last_name: b.last, email: b.email, user_name: b.first + ' ' + b.last, user_role_id: 2, phone: b.phone })
      });
      var u = userRes.ok ? await userRes.json() : null;
      if (u) {
        token = u.token || u.checkout_token || '';
        customerId = u.user_id || (u.data && u.data.user_id) || (u.success && u.success.user_id) || (u.user && u.user.user_id) ||
          (u.is_duplicate && Number(u.existing_email)) || 0;
      }
    } catch (userErr) {
      console.warn('add_new_user API call notice:', userErr);
    }
    if (!token) throw new Error('Unable to initialize checkout session. Please try again.');
    return { token: token, customerId: customerId };
  };

  // 3. SCORM order. method: 'stripe' (card, with the Stripe payment method id) or 'cod' (purchase order).
  var addOrder = async function (b, user, method, paymentMethodId) {
    var name = b.first + ' ' + b.last;
    var notes = (method === 'cod' ? 'PURCHASE ORDER ' + b.po + ' (invoice, NET 30)\n' : '') + scormNote(b) + (b.notes ? '\n' + b.notes : '');
    var payload = {
      customer_id: user.customerId,
      payment_method: method,
      order_type: cfg.orderType || 'scorm',
      order_status: 'pending',
      order_from: cfg.orderFrom || 'oshascorm.org',
      delivery_format: 'scorm',
      scorm_version: b.scormVersion,
      lms_platform: b.lms,
      order_notes: notes,
      customer_notes: notes, // the notes field hazwoper-osha.com's own checkout sends
      currency: 'usd',
      expected_total: order.total,
      billing_first_name: b.first, billing_last_name: b.last, billing_name: name,
      billing_email: b.email, billing_phone: b.phone, billing_company: b.company, reg_company: b.company,
      billing_address_1: b.address1, billing_address_2: b.address2, billing_city: b.city, billing_state: b.state,
      billing_postcode: b.zip, billing_country: b.country,
      shipping_address_1: b.address1, shipping_address_2: b.address2, shipping_city: b.city, shipping_state: b.state,
      shipping_postcode: b.zip, shipping_country: b.country,
      courses: order.rows.map(function (r) {
        return {
          course_id: r.item.m,
          quantity: r.tier.seats,
          seat_tier: r.tier.seats,
          unit_price: r.tier.perSeat,
          line_total: r.tier.total,
          sku: r.item.s,
          delivery_format: 'scorm',
          scorm_version: b.scormVersion,
          purchase_type: r.plan === 'once' ? 'one_time' : 'subscription',
          license_term: r.plan === 'once' ? 'perpetual' : '12_months',
          seat_limit: r.plan === 'once' ? 'unlimited' : r.tier.seats,
          // No learners: a SCORM package is loaded into the buyer's own LMS, so nobody is enrolled in the
          // online course (hazwoper-osha.com's checkout also sends [] when the buyer takes no seat).
          users: []
        };
      })
    };
    if (method === 'cod') payload.po_number = b.po; else payload.payment_method_id = paymentMethodId;
    var orderRes = await fetch(apiBase() + '/add_order', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + user.token }, body: JSON.stringify(payload)
    });
    var data = null;
    try { data = await orderRes.json(); } catch (e) {}
    if (!orderRes.ok || !data || data.success === false || data.error) throw new Error(apiError(data));
    return data;
  };

  // Purchase order: LMS user, then a 'cod' order with the PO number. Nothing goes to Stripe.
  var payByPO = async function (b) {
    var data = await addOrder(b, await lmsUser(b), 'cod');
    return data.order_id || data.id || '';
  };

  var payByCard = async function (b) {
    // 1. Stripe payment method
    var pm = await stripe.createPaymentMethod({
      type: 'card', card: card,
      billing_details: { name: b.first + ' ' + b.last, email: b.email, phone: b.phone,
        address: { line1: b.address1, line2: b.address2, city: b.city, state: b.state, postal_code: b.zip, country: b.country === 'OTHER' ? undefined : b.country } }
    });
    if (pm.error) throw new Error(pm.error.message || 'Your card could not be used.');

    var data = await addOrder(b, await lmsUser(b), 'stripe', pm.paymentMethod.id);
    var orderId = data.order_id || data.id || '';

    // 4. Amount guard, then confirm
    if (data.clientSecret) {
      var got = await stripe.retrievePaymentIntent(data.clientSecret);
      var intent = got && got.paymentIntent;
      var expected = Math.round(order.total * 100);
      if (!intent || intent.currency !== 'usd' || intent.amount !== expected) {
        var e = new Error('price-mismatch');
        e.orderId = orderId;
        e.charged = intent ? intent.amount / 100 : null;
        throw e;
      }
      if (intent.status !== 'succeeded') {
        var conf = await stripe.confirmCardPayment(data.clientSecret, { payment_method: pm.paymentMethod.id });
        if (conf.error) throw new Error(conf.error.message || 'Your card was declined.');
      }
    }
    return orderId;
  };

  // ---------------------------------------------------------------- submit
  form.addEventListener('submit', async function (e) {
    e.preventDefault();
    if (submitting) return;
    clearError();
    render();
    if (!order.rows.length) { showError('Your cart is empty.'); return; }
    if (!form.reportValidity()) return;
    var b = buyer();

    if (mode !== 'api') { sendRequest(b); return; }

    if (b.payMethod === 'po') {
      if (!PO_RE.test(b.po)) { showError('Enter your PO number: at least 5 letters or numbers (spaces are fine; no dashes or symbols).'); $('poNumber').focus(); return; }
      setBusy(true);
      try {
        var poOrderId = await payByPO(b);
        Cart.clear();
        showDone('<h2>Thank you, ' + esc(b.first) + '!</h2>' +
          '<p>Order ' + (poOrderId ? '<strong>#' + esc(poOrderId) + '</strong> ' : '') + 'is placed on purchase order <strong>' + esc(b.po) + '</strong>. Nothing has been charged.</p>' +
          '<p>We verify purchase orders, then email the invoice (NET 30) and your ' + esc(b.scormVersion) + ' package download link to <strong>' + esc(b.email) + '</strong>.</p>' +
          '<p>Questions? Call ' + esc(cfg.phone || '') + ' or email <a href="mailto:' + cfg.orderEmail + '">' + cfg.orderEmail + '</a>.</p>');
      } catch (err) {
        setBusy(false);
        var why = (err && err.message) || 'The order could not be placed.';
        showError(esc(why) + ' <button type="button" class="link-btn" id="asRequest">Send this order as a request instead</button>');
        $('asRequest').addEventListener('click', function () { sendRequest(b, 'Online purchase-order checkout did not complete: ' + why); });
      }
      return;
    }

    if (!stripe || !card) { showError('The card form is still loading. Try again in a moment.'); return; }
    setBusy(true);
    try {
      var orderId = await payByCard(b);
      Cart.clear();
      showDone('<h2>Thank you, ' + esc(b.first) + '!</h2>' +
        '<p>Order ' + (orderId ? '<strong>#' + esc(orderId) + '</strong> ' : '') + 'is paid. Your ' + esc(b.scormVersion) + ' package download link will be emailed to <strong>' + esc(b.email) + '</strong> within 24 hours.</p>' +
        '<p>Questions? Call ' + esc(cfg.phone || '') + ' or email <a href="mailto:' + cfg.orderEmail + '">' + cfg.orderEmail + '</a>.</p>');
    } catch (err) {
      setBusy(false);
      if (err && err.message === 'price-mismatch') {
        var extra = 'Online card payment stopped: hazwoper-osha.com order ' + (err.orderId || '(no id)') + ' asked for ' +
          (err.charged !== null ? money(err.charged) : 'an unknown amount') + ' instead of ' + money(order.total) + '. Nothing was charged.';
        showError('We could not confirm your price online, so <strong>your card was not charged</strong>. ' +
          '<button type="button" class="link-btn" id="asRequest">Send this order as a request instead</button> and we will invoice ' + money(order.total) + '.');
        $('asRequest').addEventListener('click', function () { sendRequest(b, extra); });
      } else {
        showError(esc((err && err.message) || 'Payment failed.') + ' <button type="button" class="link-btn" id="asRequest">Send this order as a request instead</button>');
        $('asRequest').addEventListener('click', function () { sendRequest(b); });
      }
    }
  });

  form.addEventListener('change', function (e) {
    if (e.target.name === 'payMethod') { clearError(); setMode(); }
  });
  Cart.onChange(render);
  render();
});
