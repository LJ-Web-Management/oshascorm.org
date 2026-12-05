// oshascorm.org settings. Edit here, then run: python3 scripts/build.py
//
// checkoutMode
//   'request'  Checkout sends the order (courses, seats, SCORM version, LMS, contact)
//              to orderEmail. No card is charged; the team invoices and delivers the
//              SCORM ZIP. Works today with no backend changes.
//   'card'     Stripe card + hazwoper-osha.com API, the same flow as datacentertraining.us
//              (createPaymentMethod -> /add_new_user -> /add_order -> confirmCardPayment),
//              with SCORM fields added to add_order (see checkout.js). Only carts where
//              every course has an LMS id use it; anything else falls back to 'request'.
//              Before confirming, checkout compares the Stripe PaymentIntent amount with
//              the total the buyer saw and stops if they differ.
//              Turn on only after hazwoper-osha.com confirms add_order handles SCORM
//              orders: charges these seat-tier prices and triggers SCORM package delivery.
//              Test first with scripts/test_lms_order.js.
window.OSC_CONFIG = {
  checkoutMode: 'request',
  orderEmail: 'info@oshascorm.org',
  phone: '1-866-429-6742',
  stripePublishableKey: 'pk_live_doCHB0jglD5eISjEmB1vB6mb00xIg51noK',
  apiBaseUrl: 'https://hazwoper-osha.com/api',
  orderFrom: 'oshascorm.org',
  orderType: 'scorm'
};

window.OSC_CONFIG.basePath = "/oshascorm.org"; // set by build.py (BASE)
