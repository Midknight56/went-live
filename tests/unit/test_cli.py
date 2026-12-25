import pytest

from went_live import cli, demo, runtime


@pytest.fixture
def services(settings, now, monkeypatch):
    svc = demo.build(settings, session_gap=0)
    monkeypatch.setattr(runtime, "settings_from_env", lambda: settings)
    monkeypatch.setattr(runtime, "real_services", lambda s: svc)
    monkeypatch.setattr(runtime, "need_key", lambda s: None)      # the stand in needs no key; test_keyfile.py covers the stop
    return svc


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_notify_then_status_masks_the_account(services, capsys):
    code, out, _ = run(capsys, "notify", "--opportunity", "O16579500", "--account", "123456789012",
                       "--stack", "wentlive-demo-z", "--region", "us-east-2", "--run-id", "r1")
    assert code == 0 and out.strip().startswith("wl-")
    code, out, _ = run(capsys, "status")
    assert "O16579500" in out and "123456789012" not in out and "1234\u2022\u2022\u2022\u20229012" in out


def test_notify_with_a_bad_id_stops_with_words(services, capsys):
    code, out, err = run(capsys, "notify", "--opportunity", "X1", "--account", "123456789012", "--stack", "s", "--region", "r")
    assert code == 2 and "opportunity id" in err


def test_approve_needs_by(services, capsys):
    with pytest.raises(SystemExit):
        cli.main(["approve", "wl-x"])


def test_the_path_from_the_command_line(services, capsys):
    row = next(r for r in services.db.list() if r["state"] == "evidence_ready" and r["stack_id"] == "wentlive-demo-a")
    code, out, _ = run(capsys, "propose", row["id"])
    assert code == 0 and out.splitlines()[0] == "approval"
    code, out, _ = run(capsys, "approve", row["id"], "--by", "Dana Reyes")
    assert code == 0 and "launched" in out and out.count("Written by the AWS agent. Check it.") == 2
    code, out, _ = run(capsys, "meter")
    assert "Launched in the last 365 days: 3" in out


def test_meter_prints_source_and_date(services, capsys):
    code, out, _ = run(capsys, "meter")
    assert "AWS decides tiers" in out and "2026-12-19" in out


def test_meter_prints_the_next_tier_line_the_board_shows(services, capsys):
    from went_live import tiers
    code, out, _ = run(capsys, "meter")
    meter = tiers.meter(services.settings, client=services.selling_client)
    assert tiers.next_tier_line(meter.next_tier) in out.splitlines()
    assert "$0.00" not in out


def test_the_command_line_masks_a_grouped_number_in_an_aws_refusal(services, capsys):
    from pckit.fake import client_error
    row = next(r for r in services.db.list() if r["state"] == "evidence_ready" and r["stack_id"] == "wentlive-demo-a")
    services.selling_client.update_opportunity = lambda **kw: (_ for _ in ()).throw(client_error(
        "ValidationException", "x", "UpdateOpportunity",
        error_list=[{"FieldName": "customer.account.awsAccountId", "Code": "INVALID_VALUE",
                     "Message": "The account 1234 5678 9012 is not linked."}]))
    services.db.update(row["id"], state="awaiting_approval")
    code, out, err = run(capsys, "approve", row["id"], "--by", "Dana Reyes", "--no-followups")
    assert "1234 5678 9012" not in out + err and "1234\u2022\u2022\u2022\u20229012" in out


def test_a_stack_that_fails_leaves_the_deal_not_live_and_the_pipeline_step_ends_with_exit_code_2(services, capsys):
    from pckit import clock
    services.cfn.add("wentlive-demo-bad", "CREATE_FAILED", clock.utcnow())
    code, launch, _ = run(capsys, "notify", "--opportunity", "O16579501", "--account", "123456789012",
                          "--stack", "wentlive-demo-bad", "--region", "us-east-2", "--run-id", "r2")
    assert code == 0
    code, out, _ = run(capsys, "watch-stack", launch.strip())
    assert code == 0 and out.strip() == "not_live"          # the watch ends and says so; it is the next command that stops
    code, out, err = run(capsys, "evidence", launch.strip())
    assert code == 2 and "not live" in err
    assert services.db.get(launch.strip())["state"] == "not_live"
