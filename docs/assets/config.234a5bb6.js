// oshascorm.org settings. Edit here, then run: python3 scripts/build.py
//
// checkoutMode
//   'request'  Checkout sends the order (courses, seats, SCORM version, LMS, contact)
//              to orderEmail. No card is charged; the team invoices and delivers the
//              SCORM ZIP. Works today with no backend changes.
//   'card'     Stripe card + hazwoper-osha.com API, the same flow as datacentertraining.us
//              (createPaymentMethod -> /add_new_user -> /add_order -> confirmCardPayment).
//              add_order charges the LMS price (list price x the course's bulk discount), so
//              products with an LMS course are priced that way (build.py product_tiers, from
//              scripts/import/scrape_lms_prices.py). Carts with any course lacking an LMS id
//              go by 'request'. Before confirming, checkout compares the Stripe PaymentIntent
//              amount with the total the buyer saw and stops if they differ.
window.OSC_CONFIG = {
  checkoutMode: 'card',
  orderEmail: 'info@oshascorm.org',
  phone: '1-866-429-6742',
  stripePublishableKey: 'pk_live_doCHB0jglD5eISjEmB1vB6mb00xIg51noK',
  apiBaseUrl: 'https://hazwoper-osha.com/api',
  orderFrom: 'oshascorm.org',
  orderType: 'scorm'
};

window.OSC_CONFIG.basePath = "/oshascorm.org"; // set by build.py (BASE)
