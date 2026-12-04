/* Swift Mobile Auto Care: Google Ads tag and conversion tracking (every page loads this file)

   Runs only on the live site (swiftmobileautocare.com), so local previews and the GitHub test
   runs never send visits or conversions to Google Ads.

   Conversion labels: in Google Ads, create a website conversion action for each kind below and
   set it up manually with code. Its event snippet contains 'send_to': 'AW-18517990370/<label>':
   paste the <label> part below. A conversion whose label is empty isn't sent.

   Google's domains are allowed in the Content-Security-Policy in vercel.json, and privacy.html
   tells visitors about this tracking. Keep both in step if this changes. */
(function () {
  "use strict";
  if (location.hostname !== "swiftmobileautocare.com") return;

  const TAG_ID = "AW-18517990370";
  const LABELS = {
    booking: "4P5UCOLa7sQdEOK3iP5E", // booking request sent (computers: emailed to us; phones: messages app opened with it)
    fleet: "mpChCPvS7sQdEOK3iP5E", // fleet quote request sent (same)
    contact: "HIwTCI3i7sQdEOK3iP5E", // tap on a Call, Text or WhatsApp link
  };

  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag("js", new Date());
  window.gtag("config", TAG_ID);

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

  // Call / Text / WhatsApp taps. The "tap here to text your request" link shown after a booking
  // isn't counted again: the booking already was.
  document.addEventListener("click", (e) => {
    const link = e.target.closest && e.target.closest('a[href^="tel:"], a[href^="sms:"], a[href^="https://wa.me/"]');
    if (link && !link.classList.contains("sms-fallback")) convert("contact");
  });

  // Sent by script.js when a booking or fleet quote request goes out. It carries only the kind of
  // form and the request's key: nothing the customer typed reaches Google.
  document.addEventListener("swift:request-sent", (e) => {
    convert(e.detail.form === "fleet" ? "fleet" : "booking", e.detail.key);
  });
})();
