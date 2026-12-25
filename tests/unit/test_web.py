import re

import pytest
from fastapi.testclient import TestClient

from pckit.fake import client_error
from went_live import demo, intake
from went_live.web.app import create_app

HOST = "http://127.0.0.1:8767"
SAME = {"Origin": HOST}


@pytest.fixture
def world(settings, now):
    svc = demo.build(settings, session_gap=0)
    client = TestClient(create_app(svc, background=False), base_url=HOST)
    return svc, client


def launch_for(svc, company_word):
    names = {s["Id"]: s["Customer"]["Account"]["CompanyName"] for s in svc.selling_client.list_opportunities(Catalog="Sandbox")["OpportunitySummaries"]}
    for row in svc.db.list():
        if company_word in names[row["opportunity_id"]]:
            return row
    raise AssertionError(company_word)


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_host_guard_refuses_other_host(world):
    svc, client = world
    other = TestClient(create_app(svc), base_url="http://evil.example.com")
    assert other.get("/").status_code == 400
    assert client.get("/").status_code == 200


def test_post_needs_same_origin(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    url = f"/launch/{row['id']}/propose"
    assert client.post(url, follow_redirects=False).status_code == 403
    assert client.post(url, headers={"Origin": "http://evil.example.com"}, follow_redirects=False).status_code == 403
    assert client.post(url, headers=SAME, follow_redirects=False).status_code == 303


def test_board_lists_the_launches_by_state(world):
    svc, client = world
    html = client.get("/").text
    assert html.count('data-testid="tile"') == 4
    assert 'data-state="evidence_ready"' in html and 'data-state="not_live"' in html
    assert "Harbour Loom Foods (fictional)" in html


def test_board_shows_the_meter_with_source_and_date(world):
    svc, client = world
    text = text_of(client.get("/").text)
    assert "2 launched in the last 365 days" in text
    assert "Next tier Select: 1 more launched. The monthly amount is reached." in text and "$0.00" not in text
    assert "https://aws.amazon.com/partners/services-tiers/" in text and "2026-12-19" in text
    assert "Counted from your records. AWS decides tiers." in text


def test_board_empty_state(settings, now):
    from went_live.db import Db
    from pckit.approvals import ApprovalStore
    from went_live.services import Services
    from pckit.fake import FakePartnerCentral
    fake = FakePartnerCentral(clock=now)
    svc = Services(settings=settings, db=Db(settings.data_dir), store=ApprovalStore(settings.data_dir), mcp=None,
                   selling_client=fake.client("partnercentral-selling"))
    html = TestClient(create_app(svc), base_url=HOST).get("/").text
    assert 'data-testid="empty"' in html and "Nothing here yet" in html


def test_board_shows_a_read_error_for_the_meter_and_still_loads(world):
    svc, client = world
    def broken(**kw):
        raise client_error("AccessDeniedException", "No access.", "ListOpportunities")
    svc.selling_client.list_opportunities = broken
    html = client.get("/").text
    assert 'data-testid="meter-error"' in html and 'data-testid="tile"' in html


def test_card_shows_proof_and_the_changes(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    text = text_of(client.get(f"/launch/{row['id']}").text)
    assert "Stack status: CREATE_COMPLETE" in text and "Launched" in text and "2027-01-31" in text
    assert "Ask the AWS agent" in text


def test_card_of_a_failed_stack_says_not_live(world):
    svc, client = world
    row = launch_for(svc, "Pinecrest")
    html = client.get(f"/launch/{row['id']}").text
    assert 'data-testid="not-live"' in html and "ROLLBACK_COMPLETE" in html
    assert 'data-testid="approve"' not in html


def test_card_of_an_unapproved_deal_explains(world):
    svc, client = world
    row = launch_for(svc, "Brightwater")
    html = client.get(f"/launch/{row['id']}").text
    assert 'data-testid="not-approved"' in html and "AWS must approve this opportunity first" in html
    assert 'data-testid="approve"' not in html


def test_unknown_launch_is_a_plain_404(world):
    svc, client = world
    r = client.get("/launch/wl-nope")
    assert r.status_code == 404 and "There is no launch with that id" in r.text
    assert client.get("/receipt/wl-nope").status_code == 404


def test_receipt_before_launch_says_so(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    r = client.get(f"/receipt/{row['id']}")
    assert r.status_code == 404 and "not Launched yet" in r.text


def test_approve_without_a_name_shows_why(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    client.post(f"/launch/{row['id']}/propose", headers=SAME)
    r = client.post(f"/launch/{row['id']}/approve", data={"approver": " "}, headers=SAME, follow_redirects=True)
    assert 'data-testid="error"' in r.text and "Type your name first" in r.text
    assert svc.db.get(row["id"])["state"] == "awaiting_approval"


def test_the_whole_path_through_the_pages(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    card = client.post(f"/launch/{row['id']}/propose", headers=SAME, follow_redirects=True).text
    assert "Written by the AWS agent. Check it." in card and 'data-testid="approve"' in card
    done = client.post(f"/launch/{row['id']}/approve", data={"approver": "Dana Reyes"}, headers=SAME, follow_redirects=True)
    assert str(done.url).endswith(f"/receipt/{row['id']}")
    text = text_of(done.text)
    assert "LAUNCHED" in text and "Approved by Dana Reyes" in text
    assert text.count("Written by the AWS agent. Check it.") == 2
    assert "Funding check" in text and "Next steps" in text
    board = text_of(client.get("/").text)
    assert "3 launched in the last 365 days" in board   # it was 2: the meter moved
    assert "The deal numbers for Select are reached. AWS decides tiers." in board
    assert "Numbers for Select are met" not in board


def test_reject_through_the_pages_changes_nothing(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    client.post(f"/launch/{row['id']}/propose", headers=SAME)
    before = dict(svc.selling_client.get_opportunity(Catalog="Sandbox", Identifier=row["opportunity_id"]))
    r = client.post(f"/launch/{row['id']}/reject", data={"approver": "Dana Reyes", "note": "Not yet"}, headers=SAME, follow_redirects=True)
    assert "Rejected" in r.text
    after = svc.selling_client.get_opportunity(Catalog="Sandbox", Identifier=row["opportunity_id"])
    assert after["LifeCycle"]["Stage"] == before["LifeCycle"]["Stage"] == "Committed"


def test_a_refusal_from_aws_is_shown_not_hidden(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    svc.selling_client.update_opportunity = lambda **kw: (_ for _ in ()).throw(client_error(
        "ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
        error_list=[{"FieldName": "project.customerUseCase", "Code": "REQUIRED_FIELD_MISSING",
                     "Message": "project.customerUseCase is required"}]))
    svc.db.update(row["id"], state="awaiting_approval")
    r = client.post(f"/launch/{row['id']}/approve", data={"approver": "Dana Reyes"}, headers=SAME, follow_redirects=True)
    assert 'data-testid="refusal"' in r.text and "project.customerUseCase" in r.text
    assert 'data-testid="stamp"' not in r.text


def test_no_page_shows_a_full_account_number(world):
    svc, client = world
    pages = ["/"] + [f"/launch/{r['id']}" for r in svc.db.list()]
    row = launch_for(svc, "Harbour")
    client.post(f"/launch/{row['id']}/propose", headers=SAME)
    client.post(f"/launch/{row['id']}/approve", data={"approver": "Dana Reyes"}, headers=SAME)
    pages += [f"/receipt/{row['id']}", f"/launch/{row['id']}"]
    accounts = {r["customer_account"] for r in svc.db.list()}
    for url in pages:
        html = client.get(url).text
        for account in accounts:
            assert account not in html, (url, account)


def test_pages_carry_no_demo_label_and_about_explains_it(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    for url in ("/", f"/launch/{row['id']}"):
        html = client.get(url).text
        assert "Demo data" not in html and 'href="/about"' in html
    about = text_of(client.get("/about").text)
    assert "invented" in about and "(fictional)" in about and "example.com" in about


def test_agent_text_masks_a_twelve_digit_number_and_keeps_the_raw_text_local(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    raw = "The account 123456789012 matches. Also 210987654321."
    svc.db.add_note(row["id"], "agent", {"kind": "gaps", "text": raw, "status": "complete", "session_id": "s",
                                         "approval_ids": [], "differences": []})
    html = client.get(f"/launch/{row['id']}").text
    assert "123456789012" not in html and "210987654321" not in html
    assert "1234\u2022\u2022\u2022\u20229012" in html
    assert raw in svc.db.last_note(row["id"], "agent")["text"]     # the raw text stays in the local database


def test_follow_up_text_is_masked_and_cleaned_on_the_receipt(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    client.post(f"/launch/{row['id']}/propose", headers=SAME)
    client.post(f"/launch/{row['id']}/approve", data={"approver": "Dana Reyes"}, headers=SAME)
    svc.db.add_note(row["id"], "followup", {"topic": "funding", "text": "Account 123456789012 <script>x()</script>", "status": "complete", "asked_to_write": False})
    html = client.get(f"/receipt/{row['id']}").text
    assert "123456789012" not in html and "<script>x()" not in html


def test_demo_records_name_an_invented_owner(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    text = text_of(client.get(f"/launch/{row['id']}").text)
    assert "owner Rowan Ashgrove (fictional)" in text
    assert "Pat Owner" not in text


def test_the_create_body_for_live_runs_carries_the_invented_team_member():
    body = demo._body("Some Co (fictional)", "Prospect", "10.00", ("Sam", "Rivera"))
    assert body["OpportunityTeam"][0]["LastName"].endswith("(fictional)")
    assert body["OpportunityTeam"][0]["Email"].endswith("@example.com")


def test_a_grouped_account_number_in_agent_text_is_masked(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    svc.db.add_note(row["id"], "agent", {"kind": "gaps", "text": "Account 1234 5678 9012 and 2109-8765-4321 match.",
                                         "status": "complete", "session_id": "s", "approval_ids": [], "differences": []})
    html = client.get(f"/launch/{row['id']}").text
    for raw in ("1234 5678 9012", "1234-5678-9012", "2109-8765-4321", "123456789012"):
        assert raw not in html
    assert "1234\u2022\u2022\u2022\u20229012" in html and "2109\u2022\u2022\u2022\u20224321" in html


def test_a_grouped_account_number_in_an_aws_error_text_is_masked(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    svc.selling_client.update_opportunity = lambda **kw: (_ for _ in ()).throw(client_error(
        "ValidationException", "x", "UpdateOpportunity", reason="BUSINESS_VALIDATION_FAILED",
        error_list=[{"FieldName": "customer.account.awsAccountId", "Code": "INVALID_VALUE",
                     "Message": "The account 1234-5678-9012 is not linked. Try 2109 8765 4321."}]))
    svc.db.update(row["id"], state="awaiting_approval")
    html = client.post(f"/launch/{row['id']}/approve", data={"approver": "Dana Reyes"}, headers=SAME,
                       follow_redirects=True).text
    assert "1234-5678-9012" not in html and "2109 8765 4321" not in html
    assert "1234\u2022\u2022\u2022\u20229012" in html


def test_keepwhole_wraps_dates_and_masked_accounts_and_escapes():
    from went_live.web.app import keepwhole
    out = str(keepwhole("Due 2027-01-31 for 1234\u2022\u2022\u2022\u20229012 <b>x</b>"))
    assert '<span class="keep">2027-01-31</span>' in out
    assert '<span class="keep">1234\u2022\u2022\u2022\u20229012</span>' in out
    assert "<b>" not in out and "&lt;b&gt;" in out


WARNING = "AWS still needs what the amber box lists. If you approve now, AWS can refuse, and the deal is not marked Launched."
NEED = {"id": "project_somethingnew", "path": "Project.SomethingNew", "check": "present", "locked_after_approval": False,
         "code": "REQUIRED_FIELD_MISSING", "service_text": "Project.SomethingNew is required",
         "plain": "AWS also needs Project.SomethingNew. It said: Project.SomethingNew is required"}


def test_the_decision_box_warns_that_aws_can_refuse_when_the_amber_box_has_points(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    client.post(f"/launch/{row['id']}/propose", headers=SAME)
    svc.db.add_note(row["id"], "need", NEED)
    page = client.get(f"/launch/{row['id']}").text
    assert 'data-testid="blockers"' in page and 'data-testid="approve"' in page
    assert WARNING in text_of(page)
    assert page.index('id="message"') < page.index(WARNING.split(".")[0]) < page.index('data-testid="approve"')        # right above the buttons


def test_the_decision_box_says_nothing_about_a_refusal_when_nothing_is_open(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    page = client.post(f"/launch/{row['id']}/propose", headers=SAME, follow_redirects=True).text
    assert 'data-testid="blockers"' not in page and 'data-testid="approve"' in page
    assert "AWS still needs what the amber box lists" not in text_of(page)


def test_the_buttons_and_the_note_say_what_they_do(world):
    svc, client = world
    row = launch_for(svc, "Harbour")
    page = client.post(f"/launch/{row['id']}/propose", headers=SAME, follow_redirects=True).text
    assert "Note for the agent (needed for Ask again)" in text_of(page)
    assert re.search(r'data-testid="override">Ask again</button>', page)
    assert ">Edit</button>" not in page and "needed to ask the agent again" not in page


def test_the_empty_launched_lane_says_what_the_meter_counts(world):
    svc, client = world
    lane = re.search(r'<section class="lane" data-lane="launched">.*?</section>', client.get("/").text, re.S).group(0)
    assert 'class="lane-empty' in lane
    assert "No deal launched through Went Live yet. The meter counts every launched deal in your account." in text_of(lane)


def test_a_card_with_no_changes_yet_says_so(world):
    svc, client = world
    row = launch_for(svc, "Pinecrest")
    text = text_of(client.get(f"/launch/{row['id']}").text)
    assert "What would change" in text
    assert "Nothing yet. Went Live proposes the change once the stack is live." in text


def test_the_dot_before_the_state_pill_is_its_own_span_so_a_phone_can_drop_it(world):
    svc, client = world
    row = launch_for(svc, "Northgate")
    html = client.get(f"/launch/{row['id']}").text
    assert re.search(r'Account [^<]*<span class="sep" aria-hidden="true">·</span>\s*<span class="badge', html), "the separator before the pill"
    css = (__import__("pathlib").Path(__file__).resolve().parents[2] / "src/went_live/web/static/app.css").read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 520px\)[^{]*\{[^}]*\.meta \.sep \{ display: none; \}", css), "a phone drops the separator"
