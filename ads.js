/* Swift Mobile Auto Care: Google Ads and Google Analytics (every page loads this file)

   Runs only on the live site (swiftmobileautocare.com), so local previews and the GitHub test
   runs never send visits or conversions to Google.

   Google Analytics (GA_ID) gets page views plus three events: booking_request, fleet_quote_request
   and contact_tap (with method call / text / whatsapp). Mark them as key events in Analytics if
   wanted, but don't import them into Google Ads: Ads already counts the same actions itself.

   Conversion labels: in Google Ads, create a website conversion action for each kind below and
   set it up manually with code. Its event snippet contains 'send_to': 'AW-18517990370/<label>':
   paste the <label> part below. A conversion whose label is empty isn't sent.

   Google's domains are allowed in the Content-Security-Policy in vercel.json, and privacy.html
   tells visitors about this tracking. Keep both in step if this changes. */
(function () {
  "use strict";
  if (location.hostname !== "swiftmobileautocare.com") return;

  const TAG_ID = "AW-18517990370"; // Google Ads
  const GA_ID = "G-NGPSZN6B6F"; // Google Analytics (web stream for swiftmobileautocare.com)
  const LABELS = {
    booking: "4P5UCOLa7sQdEOK3iP5E", // booking request sent (computers: emailed to us; phones: messages app opened with it)
    fleet: "mpChCPvS7sQdEOK3iP5E", // fleet quote request sent (same)
    contact: "HIwTCI3i7sQdEOK3iP5E", // tap on a Call, Text or WhatsApp link
  };

  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag("js", new Date());
  window.gtag("config", TAG_ID);
  window.gtag("config", GA_ID);

  const tag = document.createElement("script");
  tag.async = true;
  tag.src = "https://www.googletagmanager.com/gtag/js?id=" + TAG_ID;
  document.head.appendChild(tag);

  // transactionId: Google Ads counts the same request once, even if it's sent again
  const convert = (kind, transactionId) => {
    if (!LABELS[kind]) return;
    const params = { send_to: TAG_ID + "/" + LABELS[kind] };
    if (transactionId) params.transaction_id = transactionId;
    window.gtag("event", "conversion", params);
  };

  // Google Analytics event. send_to keeps it out of Google Ads, which has its own conversions above.
  const track = (name, params) => window.gtag("event", name, { ...params, send_to: GA_ID });

  // Call / Text / WhatsApp taps. The "tap here to text your request" link shown after a booking
  // isn't counted again: the booking already was.
  document.addEventListener("click", (e) => {
    const link = e.target.closest && e.target.closest('a[href^="tel:"], a[href^="sms:"], a[href^="https://wa.me/"]');
    if (!link || link.classList.contains("sms-fallback")) return;
    convert("contact");
    const href = link.getAttribute("href");
    track("contact_tap", { method: href.startsWith("tel:") ? "call" : href.startsWith("sms:") ? "text" : "whatsapp" });
  });

  // Sent by script.js when a booking or fleet quote request goes out. It carries only the kind of
  // form and the request's key: nothing the customer typed reaches Google.
  document.addEventListener("swift:request-sent", (e) => {
    const fleet = e.detail.form === "fleet";
    convert(fleet ? "fleet" : "booking", e.detail.key);
    track(fleet ? "fleet_quote_request" : "booking_request");
  });
})();
