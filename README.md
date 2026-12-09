# Swift Mobile Auto Care website

The website for Swift Mobile Auto Care LLC (mobile oil changes, Staten Island): five static pages and one small
Python function that emails booking and fleet-quote requests to the business. Hosted on Vercel. There's no build step
and no runtime dependencies.

```
index.html  fleet.html  about.html            pages (header, menu and footer are repeated in each)
privacy.html  404.html
styles.css  script.js  ads.js                 shared by every page (ads.js: Google Ads + Analytics, live site only)
api/request.py                                POST /api/request: emails a form request (Gmail SMTP)
api/health.py                                 GET  /api/health: checks email still works, for a monitor
fonts/  img/                                  self-hosted fonts (OFL licensed) and photos
video/                                        the home hero's background video and its stills
vercel.json                                   security headers and caching
scripts/dev_server.py                         local server that behaves like Vercel
tests/                                        Python tests (API, page consistency) and browser tests (tests/e2e)
```

## How a request reaches the business

- **Phones:** after "Send booking request", the messaging app opens with the whole request written out, addressed
  to (347) 479-6149. The customer hits send and it arrives as a text from their own number, so you reply in the
  same thread. Nothing is emailed: if they never hit send, nothing reaches you.
- **Computers and tablets:** the request is emailed to `oilchange@swiftmobileautocare.com` and the customer sees
  "Request received". If it can't be sent (no connection, Gmail problem, too many requests), they see "We couldn't
  send your request" with a Try again button and your number. Nothing they typed is lost.
- Each emailed request has a key, so a retry or a double click doesn't send a second email. Changing the form
  after sending makes it a new request ("Send updated request").

## Run it locally

```sh
python3 scripts/dev_server.py        # http://127.0.0.1:8000
```

Emails are faked: they're kept in memory and listed at http://127.0.0.1:8000/__dev/outbox. To really send, set
`SMTP_USER` and `SMTP_PASS` and add `--real-smtp`. The server applies the headers in `vercel.json`, so a
Content-Security-Policy problem shows up locally the same way it would in production.

## Tests

```sh
python3 -m unittest discover -s tests      # API behaviour and page consistency (no installs needed)

cd tests/e2e
npm ci && npm run install-browsers         # first time only
npm test                                   # desktop Chrome, iPhone Safari and Android Chrome
PYTHON=python npm test                     # the same where "python3" isn't a command (Windows)
npx html-validate ../../*.html             # HTML validation
```

GitHub Actions runs all of them on every push and pull request (`.github/workflows/ci.yml`).

## Editing content

The phone number and prices are written out in several places, on purpose (no build step). After changing them,
run `python3 -m unittest discover -s tests`: `tests/test_site.py` fails if any copy disagrees.

- **Phone number:** every `tel:`, `sms:` and `wa.me` link, the shown numbers, the `"telephone"` in each page's
  JSON-LD, and `BUSINESS.phoneE164` in `script.js`. Update `PHONE_E164` and `PHONE_DISPLAY` in
  `tests/test_site.py` too.
- **Prices:** the services list in `index.html`, the `data-price` on each booking-form checkbox, and the "$99" (tax
  included) text on all pages.
- **Google rating:** the stars, rating and review count ("5.0 · 6 Google reviews") are typed by hand from the
  Google Business Profile, twice in `index.html`: under the hero buttons and in the reviews band near the bottom.
  Update both when the profile changes; `tests/test_site.py` fails if they disagree. Keep the rating out of the
  JSON-LD (no `aggregateRating`): Google doesn't allow a business to mark up ratings about itself or copied from
  Google, and misused review markup can get a manual action.
- **Photos:** when replacing a photo, give it a new file name (browsers keep `/img/` files for a week).
- **Link preview image:** `og-service-vehicle.jpg` (1200x630, a still from the hero video with the logo), named
  in each page's `og:image` and in the home page's JSON-LD. Use a new file name when replacing it: Facebook,
  WhatsApp and others cache previews by address.
- **Fonts:** files in `/fonts/` are cached for a year. If one changes, change its name (they include a version).
- **Sitemap dates:** when a page's text, links or JSON-LD change, set its `<lastmod>` in `sitemap.xml` to that day.
  Google re-checks pages whose date moves. Skip it for changes that touch none of those, such as a script tag or a style.

## Settings (Vercel > Project > Settings > Environment Variables)

| Variable | Needed | What it is |
|---|---|---|
| `SMTP_USER` | yes | Google Workspace address that sends the emails |
| `SMTP_PASS` | yes | An [app password](https://support.google.com/accounts/answer/185833) for that address |
| `NOTIFY_TO` | no | Where computer requests are emailed (defaults to `oilchange@swiftmobileautocare.com`) |
| `HEALTH_TOKEN` | for monitoring | A long random string (at least 16 characters) that unlocks `/api/health` |

Changing the Google account's password cancels its app passwords. When that happens, the site can't send email
until `SMTP_PASS` is replaced, so the monitor below matters. A separate sending account (for example
`website@swiftmobileautocare.com`) limits the damage if the app password ever leaks: it only opens that mailbox.

## Monitoring: know when requests stop arriving

1. Set `HEALTH_TOKEN` in Vercel and redeploy.
2. In an uptime monitor (UptimeRobot, Better Stack, etc.), add an HTTP check of
   `https://swiftmobileautocare.com/api/health?token=<HEALTH_TOKEN>`, **once an hour**, alerting to the owner's
   phone or email. It answers 200 when Gmail accepts the login and 503 (with the kind of failure) when it doesn't.
   Polling much more often isn't wise: Google may flag an account that logs in constantly.
3. Optionally, alert on the function logs. Each line is JSON without customer details. The events are
   `email_sent`, `email_failed`, `rate_limited`, `duplicate_ignored`, `honeypot` and `unexpected_error`. Any
   `email_failed` or `unexpected_error` means requests aren't getting through.

## Hero video

The home page's top section plays a silent loop behind the headline: `video/hero-work-best-tall.mp4` on phones
and `video/hero-work-best-wide.mp4` from 900px wide (a center crop), chosen by `script.js`. A still from the same
footage (`video/hero-work-tall.jpg` / `-wide.jpg`, set in `styles.css`) shows at once and stays when the video
doesn't play. The video isn't downloaded at all with reduced motion or Data Saver on, pauses while scrolled out of
view, and has a pause button (anything moving for over 5 seconds needs one).

It was cut from the owner's 1-minute phone video (kept outside this repo) with ffmpeg: four shots, 20 seconds,
H.264, no sound. To replace it, keep each file small (`tests/test_site.py` fails above 4 MB per video and
200 KB per still) and **give the new files new names**, because browsers keep `/video/` files for a week:

```sh
# vertical (phones) and a horizontal center crop (computers) from a 2160x3840 phone video
ffmpeg -i in.mp4 -an -vf "scale=720:1280,fps=24" -c:v libx264 -preset slow -crf 34 -pix_fmt yuv420p -movflags +faststart tall.mp4
ffmpeg -i in.mp4 -an -vf "crop=2160:1215:0:(ih-1215)/2,scale=1280:720,fps=24" -c:v libx264 -preset slow -crf 34 -pix_fmt yuv420p -movflags +faststart wide.mp4
ffmpeg -ss 18.8 -i in.mp4 -frames:v 1 -vf "scale=720:1280" -q:v 10 tall.jpg
```

## Google Ads

`ads.js` loads the Google tag (`AW-18517990370`) on every page, **only on swiftmobileautocare.com**, so local
previews and the CI browser tests never contact Google. It reports three conversions:

| Conversion | Counted when | Label in `ads.js` |
|---|---|---|
| Booking request | a booking is sent: emailed from a computer, or the messages app opens with it on a phone | `booking` |
| Fleet quote request | a fleet quote is sent, the same way | `fleet` |
| Contact tap | a Call, Text or WhatsApp link is tapped | `contact` |

- **Turning one on:** in Google Ads, create a website conversion action and set it up manually with code. Its event
  snippet contains `'send_to': 'AW-18517990370/<label>'`: put the `<label>` part in `LABELS` in `ads.js`. An
  empty label sends nothing.
- A request's key is sent as `transaction_id`, so a request sent twice counts once. Nothing typed into a form
  reaches Google: `script.js` only fires a `swift:request-sent` event naming the form.
- On phones a booking counts when the messages app opens, because the site can't see whether the text was sent.
- The Content-Security-Policy in `vercel.json` allows the tag's domains. Google's published list leaves out
  `googleads.g.doubleclick.net` for scripts, but the tag needs it (it was blocked in a test). Adding another
  Google product (Analytics, Maps) means adding its domains too; `tests/test_site.py` checks the current ones.
- **Google Analytics** (`G-NGPSZN6B6F`, `GA_ID` in `ads.js`, added 2026-12-09) gets page views and three events:
  `booking_request`, `fleet_quote_request` and `contact_tap` (parameter `method`: call / text / whatsapp), sent
  only to Analytics. Mark them as key events in Analytics if wanted, but don't import them into Google Ads: Ads
  already counts the same actions. Keep **user-provided data collection** off in Analytics: the privacy page
  promises nothing typed in a form goes to Google. Analytics loads its own Google script (about 185 KB), after
  the page.
- `privacy.html` tells visitors about this tracking. Update it, and its "Last updated" date, if that changes.
- After deploying, open the live site with Google Tag Assistant (https://tagassistant.google.com) to check the
  tag and conversions fire. Pause any ad blocker for both sites first: it blocks the tag, and Tag Assistant then
  finds no tags.
- **Tag Assistant needs two things in `vercel.json`:** no `Cross-Origin-Opener-Policy: same-origin` header
  (Tag Assistant talks to the window it opens, and that header cuts the link), and `style-src` / `font-src`
  allowing its debug badge (`'unsafe-inline'`, `www.googletagmanager.com`, `fonts.googleapis.com`,
  `fonts.gstatic.com`). The tag reports any blocked request to Tag Assistant as "CSP blocking Google scripts".
  `tests/test_site.py` checks both.

## GitHub settings

- **`main` is protected** by the ruleset "Protect main": force-pushes and deleting the branch are blocked, normal
  pushes work. Run `git pull` before editing on another computer, then push.
- **Security:** secret scanning with push protection, Dependabot alerts and security updates, and CodeQL code
  scanning (default setup) are on.
- **Dependabot** (`.github/dependabot.yml`) proposes monthly, grouped updates for the workflow's actions and the
  test tools in `tests/e2e`; CI runs on each proposal.

## Abuse protection

`/api/request` needs no login, so it's protected by:
- a hidden honeypot field;
- a size limit;
- at most 8 requests per IP address per 10 minutes;
- at most 60 emails per hour per server instance.

The last two live in memory and reset when Vercel starts a fresh instance. They slow a flood down but aren't a
hard guarantee.

## Launch checklist (things outside this code)

Status on 2026-12-04, checked from outside (DNS and the live site) and with the owner. An open item is either
not done yet or can only be confirmed in the Vercel or Google dashboards.

- [x] **Domain:** the site is live on Vercel at `swiftmobileautocare.com`, the apex is the main address and `www`
      redirects to it. The pages' canonical links and sitemap use the apex.
- [x] **Permanent redirects (308):** `www.swiftmobileautocare.com` and the old `swift-mobile.vercel.app` both
      redirect to the apex, keeping the path (Vercel > Project > Settings > Domains).
- [x] **Email DNS kept:** the Google MX record and the SPF (`v=spf1 include:_spf.google.com ~all`) and DKIM
      (`google._domainkey`) TXT records are in place.
- [x] **DMARC record** (added 2026-12-03):
      `_dmarc  TXT  "v=DMARC1; p=none; rua=mailto:oilchange@swiftmobileautocare.com"`. `p=none` only collects
      reports. Once they show the site's and the inbox's mail passing for a few weeks, consider `p=quarantine` so
      others can't send mail that pretends to come from the domain.
- [x] **Settings** (2026-12-09): `HEALTH_TOKEN` is set in Vercel (Production), `/api/health` with it answers
      `{"ok": true}` (so `SMTP_USER` and `SMTP_PASS` work), and UptimeRobot checks it once an hour. Without the
      right token it answers 404, so it can't be checked from outside. Keep the token out of this repo.
- [x] **Vercel Web Analytics** is enabled (the pages load `/_vercel/insights/script.js`).
- [x] **Vercel Speed Insights** is enabled, and since 2026-12-09 the pages load `/_vercel/speed-insights/script.js`
      (real visitors' load times, in the project's Speed Insights tab). It's on the standard (free) tier: 10,000 data
      points per 30 days, after which collection pauses until the window rolls on. Plus would cost $10 a month.
- [x] **Account settings** (2026-12-09):
  - UptimeRobot also checks the home page every 5 minutes.
  - Vercel Spend Management sends an alert if usage spikes.
  - Google Analytics keeps data for 14 months, filters out the owner's own visits (internal traffic), and is linked
    to Google Ads and Search Console.
  - The Google Business Profile's website link carries
    `?utm_source=google&utm_medium=organic&utm_campaign=business_profile`, and its appointment link is `/#book`.
  - Google Ads counts calls made straight from the ads (call asset with call reporting).
- [x] **Development files stay private:** https://swiftmobileautocare.com/README.md and `/tests/test_api.py`
      answer 404 (`.vercelignore` keeps them off the site).
- [x] **Google Ads conversions:** the three conversion actions exist and their labels are in `ads.js` (2026-12-03).
- [x] **Check Google Ads tracking live** (2026-12-09): Tag Assistant connects to the site and the tag and
      conversions fire. Pause any ad blocker on tagassistant.google.com and this site first.
- [x] **Vercel plan:** Pro (the free Hobby plan is for non-commercial use only).
- [x] **Real requests** (2026-12-09): a booking from a phone (the text arrives) and from a computer, plus a fleet
      quote from a computer (both emails reach oilchange@).
