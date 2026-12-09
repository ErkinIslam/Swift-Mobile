"""Consistency checks across the static pages. Run: python3 -m unittest discover -s tests

The phone number, prices, header and footer are written out in each page (there's no build
step), so these tests are what keeps the copies in sync."""

import json
import os
import re
import sys
import unittest
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["index.html", "fleet.html", "about.html", "privacy.html", "404.html"]
PHONE_E164 = "+13474796149"
PHONE_DISPLAY = "(347) 479-6149"
# Server-side limits in api/request.py: a form field may not allow more than these
SERVER_MAX = {"name": 100, "phone": 40, "company": 100}


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__(convert_charrefs=True)
        self.name = name
        self.elements = []  # (tag, attrs dict)
        self.ids = set()
        self.text = []
        self.jsonld = []
        self._in_jsonld = False
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            self.source = f.read()
        self.feed(self.source)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.elements.append((tag, a))
        if "id" in a:
            if a["id"] in self.ids:
                raise AssertionError(f"{self.name}: duplicate id {a['id']}")
            self.ids.add(a["id"])
        self._in_jsonld = tag == "script" and a.get("type") == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_jsonld = False

    def handle_data(self, data):
        if self._in_jsonld:
            self.jsonld.append(data)
        else:
            self.text.append(data)

    def all(self, tag=None, attr=None):
        return [a for t, a in self.elements if (tag is None or t == tag) and (attr is None or attr in a)]


PARSED = {name: Page(name) for name in PAGES}


class PhoneNumberTests(unittest.TestCase):
    def test_every_phone_link_uses_the_business_number(self):
        for name, page in PARSED.items():
            for a in page.all("a", "href"):
                href = a["href"]
                with self.subTest(page=name, href=href[:40]):
                    if href.startswith(("tel:", "sms:")):
                        self.assertEqual(href.split(":", 1)[1], PHONE_E164)
                    if "wa.me/" in href:
                        self.assertEqual(href, "https://wa.me/" + PHONE_E164[1:])

    def test_displayed_numbers_match(self):
        for name, page in PARSED.items():
            for found in re.findall(r"\(\d{3}\)\s\d{3}-\d{4}", " ".join(page.text)):
                self.assertEqual(found, PHONE_DISPLAY, name)

    def test_structured_data_and_script(self):
        for name, page in PARSED.items():
            for block in page.jsonld:
                data = json.loads(block)  # also checks it's valid JSON
                phones = re.findall(r'"telephone":\s*"([^"]+)"', json.dumps(data))
                for phone in phones:
                    self.assertEqual(re.sub(r"\D", "", phone), PHONE_E164[1:], name)
        with open(os.path.join(ROOT, "script.js"), encoding="utf-8") as f:
            self.assertIn(f'phoneE164: "{PHONE_E164}"', f.read())


class PriceTests(unittest.TestCase):
    def test_form_prices_match_the_price_list(self):
        page = PARSED["index.html"]
        listed = {}
        for m in re.finditer(r'<li><span>([^<]+?)(?:<span class="option-sub">.*?</span>)?</span><span class="addon-price">\$(\d+)',
                             page.source):
            listed[m.group(1).strip()] = m.group(2)
        main = re.search(r'<h3>Oil Change</h3>\s*<p class="price">\$(\d+)', page.source).group(1)
        listed["Oil Change"] = main
        boxes = [a for a in page.all("input") if a.get("name") == "service"]
        self.assertEqual(len(boxes), 7)
        for box in boxes:
            with self.subTest(service=box["value"]):
                self.assertIn(box["value"], listed, "service in the form but not in the price list")
                self.assertEqual(box["data-price"], listed[box["value"]])

    def test_oil_change_price_is_the_same_everywhere(self):
        price = re.search(r'value="Oil Change" data-price="(\d+)"', PARSED["index.html"].source).group(1)
        for name in PAGES:
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                text = f.read()
            for found in re.findall(r"\$(\d+)(?: \+ (?:parts|oil)|,? tax included| for any)", text):
                self.assertEqual(found, price, name)
            # Prices include tax (owner's decision, 2026-12-03): say "tax included", never "+ tax"
            self.assertNotIn("+ tax", text, name)


class ReviewTests(unittest.TestCase):
    def test_google_rating_is_the_same_everywhere(self):
        # Typed by hand from the Business Profile (README: Editing content)
        found = []
        for name, page in PARSED.items():
            text = " ".join(" ".join(page.text).split())
            found += re.findall(r"Rated (\d\.\d) out of 5 · (\d+) Google reviews?", text)
        self.assertGreaterEqual(len(found), 2, "the rating should be in the hero and the reviews band")
        self.assertEqual(len(set(found)), 1, f"the rating differs between copies: {found}")

    def test_no_review_markup_in_structured_data(self):
        # Google doesn't allow a business to mark up ratings about itself, or ratings copied
        # from Google, so the rating stays visible text only
        for name, page in PARSED.items():
            for block in page.jsonld:
                self.assertNotIn("aggregateRating", block, name)
                self.assertNotIn('"review"', block, name)


class LinkTests(unittest.TestCase):
    def test_internal_links_and_anchors_exist(self):
        for name, page in PARSED.items():
            for tag, attr in [("a", "href"), ("img", "src"), ("link", "href"), ("script", "src")]:
                for el in page.all(tag, attr):
                    url = el[attr]
                    parts = urlsplit(url)
                    if parts.scheme or url.startswith("//") or url.startswith("/_vercel/"):
                        continue
                    path = unquote(parts.path)
                    target = name if path == "" else ("index.html" if path == "/" else path.lstrip("/"))
                    with self.subTest(page=name, url=url):
                        self.assertTrue(os.path.exists(os.path.join(ROOT, target)), "missing file")
                        if parts.fragment and target in PARSED:
                            self.assertIn(parts.fragment, PARSED[target].ids, "missing anchor")
            for el in page.all("img", "srcset"):
                for candidate in el["srcset"].split(","):
                    src = candidate.strip().split()[0]
                    self.assertTrue(os.path.exists(os.path.join(ROOT, src)), f"{name}: {src}")

    def test_label_and_aria_targets_exist(self):
        for name, page in PARSED.items():
            for attr in ["for", "aria-controls", "aria-labelledby", "aria-describedby"]:
                for el in page.all(None, attr):
                    for ref in el[attr].split():
                        self.assertIn(ref, page.ids, f"{name}: {attr}={ref}")

    def test_external_links_open_safely(self):
        for name, page in PARSED.items():
            for a in page.all("a", "target"):
                self.assertIn("noopener", a.get("rel", ""), f"{name}: {a.get('href')}")

    def test_sitemap_lists_real_pages(self):
        with open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8") as f:
            urls = re.findall(r"<loc>https://swiftmobileautocare\.com/([^<]*)</loc>", f.read())
        self.assertEqual(sorted(u or "index.html" for u in urls), ["about.html", "fleet.html", "index.html", "privacy.html"])


class FormTests(unittest.TestCase):
    def test_field_limits_fit_the_server(self):
        for name in ["index.html", "fleet.html"]:
            for el in PARSED[name].all(None, "name"):
                if el.get("name") in SERVER_MAX:
                    with self.subTest(page=name, field=el.get("id")):
                        self.assertIn("maxlength", el)
                        self.assertLessEqual(int(el["maxlength"]), SERVER_MAX[el["name"]])
            for el in PARSED[name].all("textarea"):
                if el.get("name") == "notes":
                    self.assertLessEqual(int(el["maxlength"]), 1900)  # the server keeps 2,000 per line

    def test_every_validated_field_has_an_error_message(self):
        with open(os.path.join(ROOT, "script.js"), encoding="utf-8") as f:
            script = f.read()
        for field in re.findall(r'"((?:f|q)-[a-z]+)": (?:\(|phoneRule)', script):
            page = PARSED["index.html" if field.startswith("f-") else "fleet.html"]
            with self.subTest(field=field):
                self.assertIn(field, page.ids)
                self.assertIn(field + "-err", page.ids)

    def test_forms_have_all_result_panels(self):
        for name in ["index.html", "fleet.html"]:
            for cls in ["form-sms", "form-sent", "form-failed", "form-retry", "form-hp"]:
                self.assertIn(cls, PARSED[name].source, f"{name}: .{cls}")


class SharedLayoutTests(unittest.TestCase):
    @staticmethod
    def nav_targets(page):
        """Main nav links, written the same way whatever page they're on ("#faq", "fleet.html")."""
        nav = re.search(r'<nav class="nav" aria-label="Main">(.*?)</nav>', page.source, re.S).group(1)
        return [re.sub(r"^/|^index\.html", "", href) for href in re.findall(r'href="([^"]+)"', nav)]

    def test_main_nav_is_the_same_on_every_page(self):
        expected = self.nav_targets(PARSED["index.html"])
        for name in PAGES[1:]:
            self.assertEqual(self.nav_targets(PARSED[name]), expected, name)

    def test_every_page_loads_the_shared_assets(self):
        for name, page in PARSED.items():
            loaded = " ".join(x for _, a in page.elements for x in [a.get("href"), a.get("src")] if x)
            for asset in ["styles.css", "script.js", "ads.js", "fonts/lexend-latin-v26.woff2", "fonts/source-sans-3-latin-v20.woff2"]:
                self.assertIn(asset, loaded, f"{name}: {asset}")

    def test_every_page_loads_vercels_measuring_scripts(self):
        # Vercel serves both files once Web Analytics and Speed Insights are on in the project.
        # The privacy page has to name each tool the pages load.
        tools = {"/_vercel/insights/script.js": "Vercel Web Analytics",
                 "/_vercel/speed-insights/script.js": "Vercel Speed Insights"}
        for name, page in PARSED.items():
            scripts = [a["src"] for a in page.all("script", "src")]
            for src in tools:
                self.assertIn(src, scripts, name)
        for tool in tools.values():
            self.assertIn(tool, PARSED["privacy.html"].source)

    def test_no_third_party_requests(self):
        allowed = ("https://www.instagram.com", "https://www.tiktok.com", "https://www.facebook.com",
                   "https://wa.me", "https://g.page", "https://www.evrionllc.com", "https://swiftmobileautocare.com",
                   "https://schema.org", "https://policies.google.com", "https://myadcenter.google.com",
                   "https://tools.google.com/dlpage/gaoptout")
        for name, page in PARSED.items():
            for tag, attr in [("img", "src"), ("link", "href"), ("script", "src")]:
                for el in page.all(tag, attr):
                    url = el[attr]
                    if tag == "link" and el.get("rel") in ("canonical",):
                        continue
                    self.assertFalse(url.startswith(("http:", "https:", "//")), f"{name}: loads {url}")
            for url in re.findall(r'href="(https?://[^"]+)"', page.source):
                self.assertTrue(url.startswith(allowed), f"{name}: unexpected link {url}")



class SharedImageTests(unittest.TestCase):
    def test_link_preview_and_structured_data_images_exist(self):
        # og:image and JSON-LD images are absolute URLs on the live site, so nothing else checks they exist
        site = "https://swiftmobileautocare.com/"
        for name, page in PARSED.items():
            urls = [a["content"] for a in page.all("meta", "content") if a.get("property") == "og:image"]
            for block in page.jsonld:
                data = json.loads(block)
                for key in ("image", "logo"):
                    value = data.get(key, [])
                    urls += value if isinstance(value, list) else [value]
            for url in urls:
                with self.subTest(page=name, url=url):
                    self.assertTrue(url.startswith(site), "should be on the live site")
                    self.assertTrue(os.path.isfile(os.path.join(ROOT, url[len(site):])), "file missing")


class HeroVideoTests(unittest.TestCase):
    def test_videos_and_stills_exist_and_stay_small(self):
        # A phone's original video is tens of MB: only compressed copies belong on the site (README: Hero video)
        found = []
        for name, page in PARSED.items():
            for el in page.all("video"):
                found += [v for k, v in el.items() if k.startswith("data-src")]
        with open(os.path.join(ROOT, "styles.css"), encoding="utf-8") as f:
            stills = re.findall(r'url\("(video/[^"]+)"\)', f.read())
        self.assertTrue(found and stills, "the home hero should have its video and stills")
        for path in found + stills:
            with self.subTest(file=path):
                full = os.path.join(ROOT, path)
                self.assertTrue(os.path.isfile(full), "missing")
                limit = 4_000_000 if path.endswith(".mp4") else 200_000
                self.assertLessEqual(os.path.getsize(full), limit)


class GoogleAdsTests(unittest.TestCase):
    """ads.js loads Google Ads and Analytics on the live site; vercel.json must allow them and privacy.html explain them."""

    @staticmethod
    def csp():
        with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as f:
            rules = json.load(f)["headers"]
        value = next(h["value"] for r in rules for h in r["headers"] if h["key"] == "Content-Security-Policy")
        return {d.split()[0]: d.split()[1:] for d in value.split(";") if d.strip()}

    def test_tag_only_runs_on_the_live_site(self):
        with open(os.path.join(ROOT, "ads.js"), encoding="utf-8") as f:
            script = f.read()
        self.assertIn('if (location.hostname !== "swiftmobileautocare.com") return;', script)
        self.assertRegex(script, r'TAG_ID = "AW-\d+"')
        self.assertRegex(script, r'GA_ID = "G-[A-Z0-9]+"')
        self.assertIn('window.gtag("config", GA_ID);', script)

    def test_privacy_policy_explains_google_analytics(self):
        with open(os.path.join(ROOT, "privacy.html"), encoding="utf-8") as f:
            policy = f.read()
        self.assertIn("Google Analytics", policy)
        self.assertIn("https://tools.google.com/dlpage/gaoptout", policy)

    def test_security_policy_allows_the_google_tag(self):
        csp = self.csp()
        for directive, sources in {
            # googleads.g.doubleclick.net isn't in Google's CSP list for scripts, but the tag loads its
            # remarketing ping as a script from there (seen blocked in a test, 2026-12-03)
            "script-src": ["https://www.googletagmanager.com", "https://www.googleadservices.com",
                           "https://googleads.g.doubleclick.net", "https://www.google.com"],
            # *.google-analytics.com / *.analytics.google.com: Google Analytics (Google's CSP list for GA4).
            # ad.doubleclick.net in img-src: the Ads tag falls back to an image when its fetch there fails
            # (seen blocked in a test, 2026-12-09).
            "img-src": ["https://www.googletagmanager.com", "https://googleads.g.doubleclick.net", "https://www.google.com",
                        "https://*.google-analytics.com", "https://ad.doubleclick.net"],
            "connect-src": ["https://www.googletagmanager.com", "https://www.googleadservices.com",
                            "https://googleads.g.doubleclick.net", "https://www.google.com",
                            "https://*.google-analytics.com", "https://*.analytics.google.com"],
            "frame-src": ["https://www.googletagmanager.com"],
            # Tag Assistant's debug badge (loaded with ?gtm_debug=x) uses inline styles, its own stylesheet
            # and Google's fonts. gtag.js reports each block to Tag Assistant as "CSP blocking Google scripts".
            "style-src": ["'unsafe-inline'", "https://www.googletagmanager.com", "https://fonts.googleapis.com"],
            "font-src": ["https://fonts.gstatic.com"],
        }.items():
            for source in sources:
                self.assertIn(source, csp.get(directive, []), f"{directive} {source}")

    def test_tag_assistant_can_reach_the_page(self):
        # Tag Assistant opens the site in a new window and talks to it through window.opener.
        # Cross-Origin-Opener-Policy "same-origin" or "same-origin-allow-popups" cuts that link, and
        # Tag Assistant then finds no tags (2026-12-09).
        with open(os.path.join(ROOT, "vercel.json"), encoding="utf-8") as f:
            rules = json.load(f)["headers"]
        coop = [h["value"] for r in rules for h in r["headers"] if h["key"].lower() == "cross-origin-opener-policy"]
        self.assertTrue(all(v == "unsafe-none" for v in coop), coop)

    def test_every_page_links_the_privacy_policy(self):
        for name, page in PARSED.items():
            hrefs = [a["href"] for a in page.all("a", "href")]
            self.assertTrue(any(h in ("privacy.html", "/privacy.html") for h in hrefs), name)


if __name__ == "__main__":
    unittest.main()
