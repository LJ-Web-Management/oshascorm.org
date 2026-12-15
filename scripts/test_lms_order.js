#!/usr/bin/env node
// Builds the add_new_user + add_order requests that oshascorm.org's card checkout sends for a
// SCORM order, so you can check them with the hazwoper-osha.com team before turning on
// checkoutMode: 'card' in assets/config.js.
//
//   node scripts/test_lms_order.js --item norm-worker-safety-training --seats 25 --email you+test@example.com
//   node scripts/test_lms_order.js --item norm-worker-safety-training --seats 25 --email you+test@example.com --send
//   node scripts/test_lms_order.js --item norm-worker-safety-training --seats 25 --email you+test@example.com --po 4500012345
//
// Without --send it only prints the requests (nothing leaves this machine).
// With --send it calls the LIVE API: it creates a real LMS user and a real pending order.
// No card is charged: no Stripe payment method is attached. The response shows whether
// add_order accepts order_type 'scorm' and, if it returns a PaymentIntent client secret,
// you can compare that intent's amount in the Stripe dashboard with expected_total.
//
// Options: --item <product handle> (repeatable as --items a,b)  --seats <tier, default lowest>
//          --email <address>  --first <name> --last <name>  --scorm "SCORM 1.2"|"SCORM 2004 (4th Edition)"
//          --api <base url> (default from assets/config.js)  --send
//          --once            a one-time purchase (unlimited use, priced as the 100-seat tier) instead of a subscription
//          --po <PO number>  build the purchase-order request checkout sends instead (payment_method 'cod' +
//                            po_number, no Stripe), as hazwoper-osha.com's own "Pay by Purchase Order" does

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const k = process.argv[i].replace(/^--/, '');
  const next = process.argv[i + 1];
  if (next && !next.startsWith('--')) { args[k] = next; i++; } else args[k] = true;
}

const ctx = { window: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'assets', 'config.js'), 'utf8'), ctx);
const cfg = ctx.window.OSC_CONFIG;
const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, 'catalog.json'), 'utf8'));
const byHandle = Object.fromEntries(catalog.products.map((p) => [p.handle, p]));

const handles = (typeof args.items === 'string' ? args.items : (typeof args.item === 'string' ? args.item : '')).split(',').filter(Boolean);
if (!handles.length || typeof args.email !== 'string') {
  console.error('Usage: node scripts/test_lms_order.js --item <product handle> [--seats N] --email <address> [--send]');
  process.exit(1);
}

const lines = handles.map((h) => {
  const p = byHandle[h];
  if (!p) { console.error('Unknown product handle "' + h + '" (library courses have no LMS id and cannot use card checkout).'); process.exit(1); }
  if (!p.lms_id) { console.error('"' + h + '" has no LMS course id in catalog.json' + (p.lms_note ? ': ' + p.lms_note : '.')); process.exit(1); }
  const seats = args.seats ? Number(args.seats) : (args.once ? 100 : p.variants[0].seats); // build.py ONCE_SEATS
  // The site prices LMS courses from the course page's bulk table (build.py product_tiers).
  const row = p.lms_price && p.lms_price.bulk.find((b) => b[0] <= seats && seats <= b[1]);
  if (!row) { console.error(h + ': no LMS bulk price for ' + seats + ' seats (run scripts/import/scrape_lms_prices.py).'); process.exit(1); }
  const unit = row[2];
  return { p, seats, unit, total: Math.round(unit * seats * 100) / 100 };
});

const api = (typeof args.api === 'string' ? args.api : cfg.apiBaseUrl).replace(/\/$/, '');
const first = args.first || 'OSHASCORM';
const last = args.last || 'API Test';
const scorm = typeof args.scorm === 'string' ? args.scorm : 'SCORM 1.2';
const expected = Math.round(lines.reduce((s, l) => s + l.total, 0) * 100) / 100;
const po = typeof args.po === 'string' ? args.po.trim() : '';
const once = !!args.once;
// The same notes checkout.js (scormNote) sends, in order_notes and customer_notes.
const notes = (po ? 'PURCHASE ORDER ' + po + ' (invoice, NET 30)\n' : '') +
  ['SCORM PACKAGE ORDER (' + scorm + '): deliver every course below as a SCORM package (ZIP) for the buyer\'s LMS (API test), not as online course seats.']
    .concat(lines.map((l) => once
      ? 'ONE-TIME PURCHASE, SCORM package (unlimited use, no seat limit; priced as ' + l.seats + ' seats): ' + l.p.title
      : 'SUBSCRIPTION, SCORM package (12 months, updates included): ' + l.p.title + ' x' + l.seats)).join('\n') +
  '\nAPI test - please ignore';
if (args.po !== undefined && !/^[a-zA-Z0-9\s]{5,}$/.test(po)) { console.error('--po needs at least 5 letters, digits or spaces (the rule checkout uses).'); process.exit(1); }

const userPayload = { first_name: first, last_name: last, email: args.email, user_name: first + ' ' + last, user_role_id: 2, phone: '' };
const orderPayload = (customerId) => ({
  customer_id: customerId,
  payment_method: po ? 'cod' : 'stripe',
  ...(po ? { po_number: po } : { payment_method_id: '' }),
  order_type: cfg.orderType,
  order_status: 'pending',
  order_from: cfg.orderFrom,
  delivery_format: 'scorm',
  scorm_version: scorm,
  lms_platform: 'API test',
  order_notes: notes,
  customer_notes: notes,
  currency: 'usd',
  expected_total: expected,
  billing_first_name: first, billing_last_name: last, billing_name: first + ' ' + last,
  billing_email: args.email, billing_phone: '', billing_company: 'API test - please ignore', reg_company: 'API test - please ignore',
  billing_address_1: '', billing_address_2: '', billing_city: '', billing_state: '', billing_postcode: '', billing_country: 'US',
  shipping_address_1: '', shipping_address_2: '', shipping_city: '', shipping_state: '', shipping_postcode: '', shipping_country: 'US',
  courses: lines.map((l) => ({
    course_id: l.p.lms_id, quantity: l.seats, seat_tier: l.seats, unit_price: l.unit, line_total: l.total,
    sku: l.p.sku, delivery_format: 'scorm', scorm_version: scorm,
    purchase_type: once ? 'one_time' : 'subscription', license_term: once ? 'perpetual' : '12_months', seat_limit: once ? 'unlimited' : l.seats,
    users: []
  }))
});

const post = async (url, body, token) => {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify(body) });
  const text = await res.text();
  let parsed; try { parsed = JSON.parse(text); } catch (e) { parsed = text; }
  return { status: res.status, body: parsed };
};
// Tokens and client secrets are credentials: print their length, never the value.
const SECRET_KEYS = /^(token|checkout_token|access_token|clientSecret|client_secret|password)$/i;
const redact = (x) => JSON.stringify(x, (k, v) => (SECRET_KEYS.test(k) && typeof v === 'string' ? '<' + v.length + ' chars, hidden>' : v), 2);
const show = (label, x) => console.log('\n== ' + label + '\n' + (typeof x === 'string' ? x : redact(x)));

// Reads a PaymentIntent's amount the way checkout.js does (stripe.retrievePaymentIntent):
// publishable key + client secret, read-only.
const readIntent = async (clientSecret) => {
  const id = clientSecret.split('_secret_')[0];
  const res = await fetch('https://api.stripe.com/v1/payment_intents/' + id + '?client_secret=' + encodeURIComponent(clientSecret),
    { headers: { Authorization: 'Bearer ' + cfg.stripePublishableKey } });
  const j = await res.json();
  return res.ok ? { id: j.id, amount: j.amount, currency: j.currency, status: j.status } : { error: (j.error && j.error.message) || res.status };
};

(async () => {
  lines.forEach((l) => console.log(l.p.title + ': ' + l.seats + ' seats = $' + l.total.toFixed(2) + ' -> LMS course ' + l.p.lms_id + ' (' + (l.p.lms_name || '') + ')'));
  console.log('expected_total: $' + expected.toFixed(2));
  if (!args.send) {
    show('POST ' + api + '/add_new_user', userPayload);
    show('POST ' + api + '/add_order  (Authorization: Bearer <token or checkout_token from add_new_user>)', orderPayload('<user_id from add_new_user>'));
    console.log('\nDry run: nothing sent. Add --send to call the live API.');
    return;
  }
  const user = await post(api + '/add_new_user', userPayload);
  show('add_new_user -> HTTP ' + user.status, user.body);
  const b = user.body || {};
  const customerId = b.user_id || (b.data && b.data.user_id) || (b.success && b.success.user_id) || (b.user && b.user.user_id) || (b.is_duplicate && Number(b.existing_email)) || 0;
  const token = b.token || b.checkout_token || '';
  if (!token) { console.log('\nNo token or checkout_token in the add_new_user response; checkout would stop here.'); process.exitCode = 1; return; }
  const order = await post(api + '/add_order', orderPayload(customerId), token);
  show('add_order -> HTTP ' + order.status, order.body);
  const ok = order.status >= 200 && order.status < 300 && order.body && order.body.success !== false && !order.body.error;
  const secret = order.body && (order.body.clientSecret || order.body.client_secret);
  if (typeof secret === 'string' && secret.includes('_secret_')) {
    const pi = await readIntent(secret);
    show('PaymentIntent (expected ' + Math.round(expected * 100) + ' usd cents)', pi);
    if (pi.amount !== undefined) console.log(pi.amount === Math.round(expected * 100) && pi.currency === 'usd'
      ? 'Amount matches: card checkout would charge the seat-tier price.'
      : 'Amount does NOT match: card checkout\'s guard would stop and offer the order as a request.');
  }
  console.log('\n' + (ok
    ? 'add_order accepted the request. In the LMS admin, open the order for ' + args.email + ' and check: order type SCORM (not online seats), ' +
      'seat counts, and the amount. If it returned a clientSecret, the PaymentIntent amount must be ' + Math.round(expected * 100) + ' cents.'
    : 'add_order did NOT accept the request. The response above says why.'));
  process.exitCode = ok ? 0 : 1;
})().catch((err) => { console.error('Request failed:', err.message); process.exit(1); });
