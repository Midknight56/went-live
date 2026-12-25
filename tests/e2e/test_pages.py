import pytest

from went_live import demo, intake
from tests.e2e.conftest import VIEWPORTS, measure

pytestmark = pytest.mark.e2e


def meter_launched(page):
    return int(page.locator('[data-testid="meter-launched"]').inner_text())


def test_e2e_launch_happy(site, open_page):
    """A deploy is noticed, the card shows the proof, one yes marks it Launched, the stamp shows, the meter moves."""
    svc = site.services
    oid = demo.add_deal(svc, "Lakeside Bakery Group (fictional)", contact=("Priya", "Nair"))
    lid = intake.notify(svc.db, oid, "314159265358", "wentlive-demo-e", "us-east-2", "run-77")
    svc.cfn.add("wentlive-demo-e", "CREATE_COMPLETE", __import__("pckit.clock", fromlist=["x"]).utcnow())
    assert intake.watch_stack(svc.settings, svc.db, lid, "demo", cfn=svc.cfn, sleep=lambda s: None) == "noticed"
    page = open_page("/")
    before = meter_launched(page)
    page.locator('[data-testid="tile"]', has_text="Lakeside Bakery Group (fictional)").click()
    page.get_by_role("button", name="Write the record").click()
    assert "Went Live record" in page.locator('[data-testid="evidence"]').inner_text()
    page.get_by_test_id("propose").click()
    page.get_by_test_id("agent-text").wait_for()
    assert "Written by the AWS agent. Check it." in page.get_by_test_id("agent-text").text_content()
    assert page.get_by_test_id("changes").is_visible()
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("stamp").wait_for()
    assert page.get_by_test_id("stamp").inner_text() == "LAUNCHED"
    assert "Dana Reyes" in page.get_by_test_id("receipt").inner_text()
    page.get_by_text("The card").click()
    assert page.get_by_test_id("state").inner_text() == "Launched"
    page.goto(site.base + "/")
    assert meter_launched(page) == before + 1


def test_e2e_failed_stack_shows_not_live(site, open_page):
    row = site.launch("Pinecrest")
    page = open_page(f"/launch/{row['id']}")
    assert page.get_by_test_id("state").inner_text() == "Not live"
    assert "ROLLBACK_COMPLETE" in page.get_by_test_id("not-live").inner_text()
    assert page.get_by_test_id("approve").count() == 0
    assert page.get_by_test_id("propose").count() == 0
    measure(page, allow_empty=True)


def test_e2e_unapproved_opportunity_explains(site, open_page):
    row = site.launch("Brightwater")
    page = open_page(f"/launch/{row['id']}")
    text = page.get_by_test_id("not-approved").inner_text()
    assert "AWS must approve this opportunity first" in text
    assert page.get_by_test_id("approve").count() == 0
    page.get_by_test_id("propose").click()  # asking the agent is refused in words, nothing is sent
    assert site.services.mcp.calls == []


def test_e2e_bad_name_is_refused_in_words(site, open_page):
    row = site.launch("Harbour")
    page = open_page(f"/launch/{row['id']}")
    page.get_by_test_id("propose").click()
    page.fill("#approver", " ")
    page.get_by_test_id("approve").click()
    # the browser's own required field check stops an empty name first; a blank of spaces reaches the server
    page.get_by_test_id("error").wait_for()
    assert "Type your name first" in page.get_by_test_id("error").inner_text()
    assert page.get_by_test_id("state").inner_text() == "Waiting for your yes"


def test_e2e_phone_card_fits(site, open_page):
    row = site.launch("Harbour")
    page = open_page(f"/launch/{row['id']}", "phone")
    page.get_by_test_id("propose").click()
    page.get_by_test_id("decide-form").wait_for()
    measure(page)


@pytest.mark.parametrize("viewport", list(VIEWPORTS))
def test_every_page_fits_at_every_size(site, open_page, viewport):
    harbour = site.launch("Harbour")
    pine = site.launch("Pinecrest")
    open_page.allow_404()
    page = open_page("/", viewport)
    measure(page)
    for path in (f"/launch/{harbour['id']}", f"/launch/{pine['id']}", "/launch/wl-nope", "/receipt/wl-nope", "/about"):
        page.goto(site.base + path)
        measure(page, allow_empty=True)
    page.goto(site.base + f"/launch/{harbour['id']}")
    page.get_by_test_id("propose").click()
    page.get_by_test_id("decide-form").wait_for()
    measure(page)
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("stamp").wait_for()
    measure(page, allow_empty=True)


def test_the_measure_catches_a_bad_button(site, open_page):
    """The spacing check must fail when a button is wrong, or it proves nothing."""
    row = site.launch("Harbour")
    page = open_page(f"/launch/{row['id']}", "phone")
    measure(page)
    page.add_style_tag(content=".btn { padding: 2px !important; margin-left: -10px; }")
    with pytest.raises(AssertionError, match="padding"):
        measure(page)


def test_the_audit_catches_a_cut_field_name_and_a_small_target(site, open_page):
    row = site.launch("Harbour")
    page = open_page(f"/launch/{row['id']}", "phone")
    assert page.locator(".path:visible").count() >= 4   # the field names are on the phone card
    measure(page)
    page.add_style_tag(content=".path { word-break: break-all; display: inline-block; width: 60px; }")
    with pytest.raises(AssertionError, match="field name cut"):
        measure(page)
    page.reload()
    page.add_style_tag(content=".crumbs a { min-height: 20px !important; }")
    with pytest.raises(AssertionError, match="touch targets"):
        measure(page)


def test_the_audit_catches_a_value_cut_inside_a_word(site, open_page):
    row = site.launch("Harbour")
    page = open_page(f"/launch/{row['id']}", "laptop")
    measure(page)
    page.add_style_tag(content="td { width: 40px; overflow-wrap: anywhere !important; } .keep { white-space: normal !important; }")
    with pytest.raises(AssertionError, match="value cut inside"):
        measure(page)


def test_about_page_and_footer_link(site, open_page):
    page = open_page("/")
    assert "Demo data" not in page.content()
    page.get_by_role("link", name="About").click()
    assert "invented" in page.get_by_test_id("about-demo").inner_text()
    measure(page)  # the crumb link and the footer link are controls too


def test_a_long_aws_refusal_fits_the_phone(site, open_page):
    """AWS's real refusal holds long web addresses. They must wrap, not widen the page."""
    from pckit.fake import client_error
    row = site.launch("Harbour")
    site.services.selling_client.update_opportunity = lambda **kw: (_ for _ in ()).throw(client_error(
        "ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
        error_list=[{"FieldName": "relatedEntityIdentifiers.solutions", "Code": "BUSINESS_VALIDATION_EXCEPTION",
                     "Message": 'Specify a valid solution. See <a href="x">https://partnercentral.awspartner.com/partnercentral2/s/offeringlistview</a> and https://docs.aws.amazon.com/partner-central/latest/builder-guide/creating-a-solution.html for more.'}]))
    site.services.db.update(row["id"], state="awaiting_approval")   # the direct route: no agent request waits
    page = open_page(f"/launch/{row['id']}", "phone")
    page.fill("#approver", "Dana Reyes")
    page.get_by_test_id("approve").click()
    page.get_by_test_id("refusal").wait_for()
    assert "<wbr>" not in page.locator("body").inner_text()
    measure(page)
