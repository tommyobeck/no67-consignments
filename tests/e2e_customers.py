# Existing customers: details saved with one document can be picked on the next.
# Run with the app and mock started: python3 tests/e2e_customers.py
import json, sys
from playwright.sync_api import sync_playwright

APP = "http://localhost:3100"
results = []
def check(name, cond, detail=""):
    results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.route("**/fonts.g*/**", lambda r: r.abort())
    pg.goto(APP + "/admin/login"); pg.fill("input[name=password]", "test-password-123"); pg.click("button[type=submit]"); pg.wait_for_url(APP + "/admin")
    fill = lambda label, v, nth=0: pg.get_by_label(label, exact=True).nth(nth).fill(v)

    # First document: a company consignor with full details
    pg.goto(APP + "/admin/new?type=consignment")
    check("no picker before any customers", pg.locator("#customer-search").count() == 0)
    pg.click("button:has-text('Company or business')")
    fill("Company name", "Carter Holdings Ltd"); fill("Email", "James@Carter.co.uk"); fill("Person signing", "James Carter"); fill("Their position", "Director")
    fill("Telephone", "07700 900123"); fill("Address", "2 Bond Street, London")
    fill("Make", "Rolex"); fill("Model", "Datejust")
    pg.locator("button[value=email]").click(); pg.wait_for_url("**/admin/agreements/**")
    req = json.load(open("/tmp/mock-out/last-request.json"))
    contact = json.loads(req["submitters"][0]["metadata"]["contact"])
    check("full contact saved with the document", contact["phone"] == "07700 900123" and contact["type"] == "company" and contact["signatoryName"] == "James Carter", str(contact))

    # Second document: a purchase, picking the same customer
    pg.goto(APP + "/admin/new?type=purchase")
    pg.fill("#customer-search", "carter")
    pg.wait_for_selector(".picker-results button")
    check("customer found by name", "Carter Holdings Ltd" in pg.inner_text(".picker-results"))
    pg.click(".picker-results button")
    check("company type selected", pg.locator("button.pill:has-text('Company or business')").get_attribute("aria-pressed") == "true")
    check("details filled in",
          pg.get_by_label("Company name", exact=True).input_value() == "Carter Holdings Ltd"
          and pg.get_by_label("Email", exact=True).input_value() == "james@carter.co.uk"
          and pg.get_by_label("Telephone", exact=True).input_value() == "07700 900123"
          and pg.get_by_label("Address", exact=True).input_value() == "2 Bond Street, London"
          and pg.get_by_label("Person signing", exact=True).input_value() == "James Carter")
    fill("Telephone", "07700 900999")
    check("fields still editable after picking", pg.get_by_label("Telephone", exact=True).input_value() == "07700 900999")
    pg.screenshot(path="/tmp/e2e-shots/10-customer-picker.png", full_page=False)

    # Search by email too
    pg.goto(APP + "/admin/new?type=consignment")
    pg.fill("#customer-search", "bond")
    pg.wait_for_timeout(300)
    check("no false matches", pg.locator(".picker-results button").count() == 0)
    pg.fill("#customer-search", "carter.co")
    pg.wait_for_selector(".picker-results button")
    check("customer found by email", pg.locator(".picker-results button").count() == 1)
    b.close()
print(f"{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
