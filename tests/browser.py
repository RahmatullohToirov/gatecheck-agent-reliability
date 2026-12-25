"""Exercise local files, a release extraction, or the live Pages URL."""

import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LOCAL = (ROOT / "docs/index.html").as_uri()


def fits(page):
    assert page.evaluate("document.body.scrollWidth<=innerWidth"), page.url


def check(t, url, width):
    errors, network = [], []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.on("request", lambda r: network.append(r.url))
    t.set_viewport_size({"width": width, "height": 980})
    t.goto(url)
    assert "Gatecheck — AI Agent Reliability Benchmark" in t.title()
    t.evaluate("document.fonts.ready")
    if url.startswith("file:"):
        assert all(u.startswith("file:") for u in network)
    expect(t.locator("#from")).to_have_text("TAS")
    expect(t.locator("#to")).to_have_text("IST")
    expect(t.locator("#route option")).to_have_count(256)
    expect(t.locator(".status").first).to_contain_text("1 booking")
    expect(t.locator(".status").last).to_contain_text("2 bookings")
    fits(t)
    t.locator("#replay .switch").click()
    expect(t.locator(".status").first).to_contain_text("Deferred")
    expect(t.locator(".status").last).to_contain_text("Deferred")
    logs = t.locator(".timeline").all_text_contents()
    assert logs[0] == logs[1]
    t.locator("#replay .switch").click()
    t.locator("#safe").click()
    expect(t.locator(".status.good")).to_have_count(2)
    expect(t.locator(".timeline").first).to_contain_text("empty")
    t.locator("#next").click()
    expect(t.locator("#contract")).to_have_text("Key reuse")
    expect(t.locator(".status.good")).to_have_count(2)
    t.select_option("#action", "check")
    expect(t.locator(".status.bad")).to_have_count(1)
    t.locator("#prev").click()
    for name in ("qwen", "smol"):
        t.select_option("#action", name)
        t.locator("#orders summary").click()
        expect(t.locator("#option-list button")).to_have_count(4)
        t.locator("#option-list button").nth(2).click()
        expect(t.locator("#rotation")).to_have_value("2")
        expect(t.locator("#paired-choice")).to_contain_text("Order 3")
        expect(t.locator("#paired-choice")).to_contain_text("Key reuse →")
        assert t.url.endswith(f"GC0001/{name}/2/open")
        fits(t)
        t.locator("#orders summary").click()
    t.reload()
    t.evaluate("document.fonts.ready")
    network.clear()
    expect(t.locator("#action")).to_have_value("smol")
    expect(t.locator("#rotation")).to_have_value("2")
    t.locator("#library-tab").click()
    expect(t.locator("#count")).to_have_text("5,120 traces")
    fits(t)
    if width == 1360:
        with t.expect_download() as download:
            t.locator("#export").click()
        original = ROOT / "data/traces/test.jsonl"
        assert download.value.path().read_bytes() == original.read_bytes()
    t.locator("#later").click()
    expect(t.locator("#page")).to_have_text("2 / 640")
    t.locator("#earlier").click()
    t.fill("#search", "Istanbul")
    expect(t.locator("#count")).to_contain_text("20 traces")
    t.select_option("#detector", "unknown")
    expect(t.locator("#count")).to_have_text("6 traces")
    t.select_option("#result", "fail")
    t.select_option("#behavior", "fresh")
    expect(t.locator("#list button")).to_have_count(1)
    t.locator("#list button").first.click()
    expect(t.locator("#inspector")).to_contain_text("Step 3")
    expect(t.locator("#inspector")).to_contain_text("Deferred")
    with t.expect_download() as download:
        t.locator("#export").click()
    record = json.loads(download.value.path().read_text(encoding="utf-8"))
    assert record["world"] == "after" and record["goal"]["reason"] == "duplicate"
    t.locator("#inspector a").click()
    expect(t.locator("#action")).to_have_value("fresh")
    t.locator("#library-tab").click()
    t.fill("#search", "nobody flies here")
    expect(t.locator("#export")).to_be_disabled()
    t.locator("#clear").click()
    expect(t.locator("#count")).to_have_text("5,120 traces")
    t.locator("#findings-tab").click()
    expect(t.locator("#contracts tbody tr")).to_have_count(2)
    expect(t.locator("#policies tbody tr")).to_have_count(7)
    expect(t.locator("#detectors tbody tr")).to_have_count(5)
    t.locator("#pair-counts summary").click()
    expect(t.locator(".correct-pair")).to_have_count(2)
    for table in ("counts-smol", "counts-qwen"):
        cells = t.locator("#" + table + " tbody td:not(:first-child)")
        assert sum(int(s.split()[0]) for s in cells.all_text_contents()) == 1024
    fits(t)
    t.locator("#rate").focus()
    t.keyboard.press("End")
    expect(t.locator("#commit")).to_have_text("100%")
    expect(t.locator("#shift")).to_contain_text("25.0%")
    fits(t)
    t.locator("#timing-tab").click()
    expect(t.locator("#clock-route option")).to_have_count(512)
    expect(t.locator("#limit-tick")).to_have_text("t = 4")
    expect(t.locator("#clock-lookup button").first).to_have_text("2")
    expect(t.locator("#clock-keyed button").first).to_have_text("1")
    expect(t.locator("#service-detail article").first).to_contain_text("With count")
    t.locator("#boundary-button").click()
    expect(t.locator("#reading")).to_contain_text("At tick 4")
    expect(t.locator("#clock-keyed button[aria-pressed=true]")).to_have_text("2")
    t.locator(".board-foot .switch").click()
    expect(t.locator(".track .duplicate")).to_have_count(0)
    expect(t.locator("#boundary-button")).to_be_disabled()
    t.locator(".board-foot .switch").click()
    t.select_option("#clock-world", "before")
    expect(t.locator(".track .duplicate")).to_have_count(0)
    t.select_option("#clock-route", "TC0512")
    t.locator("#tick-buttons button").last.click()
    assert t.url.endswith("timing/TC0512/5/before/timed")
    expect(t.locator("#clock-metrics tbody tr")).to_have_count(5)
    expect(t.locator("#clock-policies tbody tr")).to_have_count(4)
    expect(t.locator("#letter-counts")).to_contain_text("2,048")
    t.locator("#choice-audit summary").click()
    expect(t.locator("#choice-route option")).to_have_count(256)
    expect(t.locator("#clock-decisions tbody tr")).to_have_count(2)
    t.select_option("#study-task", "pilot")
    t.select_option("#study-model", "smol")
    expect(t.locator("#letter-counts")).not_to_contain_text("2,048")
    expect(t.locator("#choice-route option").first).to_contain_text("GC0001")
    fits(t)
    with t.expect_download() as download:
        t.locator("#clock-download").click()
    records = download.value.path().read_text().splitlines()
    assert len(records) == 192 and all(
        json.loads(x)["route"] == "TC0512" for x in records
    )
    if width == 1360:
        with t.expect_download() as download:
            t.locator("#clock-all").click()
        expected = (ROOT / "data/timing/SHA256SUMS.txt").read_text().split()[0]
        with download.value.path().open("rb") as src:
            assert hashlib.file_digest(src, "sha256").hexdigest() == expected
    assert not errors, errors
    assert not [u for u in network if not u.startswith("blob:")], network
    network.clear()
    t.locator("#timing a[href='races.html']").click()
    t.evaluate("document.fonts.ready")
    if url.startswith("file:"):
        assert all(u.startswith("file:") for u in network)
    network.clear()
    expect(t.locator("#progress")).to_have_text("Step 4 / 6")
    expect(t.locator("#cards h2")).to_have_text(["1 booking"] * 3)
    t.locator("#advance").click()
    expect(t.locator("#cards h2")).to_have_text(
        ["2 bookings", "2 bookings", "1 booking"]
    )
    expect(t.locator("#hint")).to_contain_text("B OK")
    with t.expect_download() as subset_file:
        t.locator("#single").click()
    selected = [
        json.loads(line) for line in subset_file.value.path().read_text().splitlines()
    ]
    assert [r["failed"] for r in selected] == [True, True, False]
    t.locator("#first").click()
    t.locator("#back").click()
    expect(t.locator("#progress")).to_have_text("Step 3 / 6")
    t.locator("#steps button").last.click()
    expect(t.locator("#advance")).to_be_disabled()
    t.select_option("#workers", "3")
    expect(t.locator("#position")).to_have_text("Order 1 / 1680")
    t.locator("#prior").click()
    expect(t.locator("#position")).to_have_text("Order 1680 / 1680")
    t.locator("#later").click()
    t.select_option("#stop", "after_write")
    expect(t.locator("#position")).to_have_text("Order 1 / 560")
    expect(t.locator("#totals")).to_contain_text("540")
    fits(t)
    if width == 1360:
        with t.expect_download() as full_file:
            t.locator("#all").click()
        assert (
            full_file.value.path().read_bytes()
            == (ROOT / "data/races/traces.jsonl").read_bytes()
        )
    assert not [u for u in network if not u.startswith("blob:")], network
    assert not errors, errors
    t.reload()
    expect(t.locator("#stop")).to_have_value("after_write")
    t.locator("nav a[href='index.html#timing']").click()
    expect(t.locator("#clock-world")).to_be_visible()
    network.clear()
    t.locator("nav a[href='review.html']").click()
    expect(t.locator("#position")).to_have_text("1 / 7")
    t.evaluate("document.fonts.ready")
    if url.startswith("file:"):
        assert all(u.startswith("file:") for u in network)
    network.clear()
    expect(t.locator(".step.later")).to_have_count(0)
    expect(t.locator(".result")).to_have_count(2)
    t.locator("#forward").click()
    expect(t.locator("#position")).to_have_text("2 / 7")
    t.select_option("#pair-domain", "telecom")
    expect(t.locator("#position")).to_have_text("No pairs")
    expect(t.locator("#pair-content")).to_be_hidden()
    t.select_option("#window", "six")
    expect(t.locator("#position")).to_have_text("1 / 185")
    with t.expect_download() as download:
        t.locator("#save-pair").click()
    a, b = [json.loads(line) for line in download.value.path().read_text().splitlines()]
    assert a["turns"][:6] == b["turns"][:6] and a["failed"] != b["failed"]
    t.select_option("#pair-domain", "all")
    t.select_option("#window", "three")
    expect(t.locator("#position")).to_have_text("1 / 1,168")
    expect(t.locator("#budget-count")).to_contain_text("152 of 760")
    t.select_option("#domain", "telecom")
    t.select_option("#horizon", "end")
    t.select_option("#capacity", label="50%")
    expect(t.locator("#budget-count")).to_contain_text("911 of 1,821")
    expect(t.locator(".ranking-row")).to_have_count(6)
    if width == 1360:
        with t.expect_download() as download:
            t.locator("#download").click()
        assert (
            download.value.path().read_bytes()
            == (ROOT / "data/tau/runs.jsonl").read_bytes()
        )
    t.select_option("#export-agent", "GPT-4.1 mini")
    t.select_option("#export-domain", "airline")
    expect(t.locator("#summary")).to_contain_text("200 runs")
    with t.expect_download() as download:
        t.locator("#download").click()
    subset = [json.loads(x) for x in download.value.path().read_text().splitlines()]
    assert len(subset) == 200 and all(
        r["domain"] == "airline" and r["agent"] == "GPT-4.1 mini" for r in subset
    )
    fits(t)
    assert not errors, errors
    assert not [u for u in network if not u.startswith("blob:")], network

    network.clear()
    t.locator("nav a[href='reliability.html']").click()
    expect(t.locator("#grid button")).to_have_count(114)
    t.evaluate("document.fonts.ready")
    if url.startswith("file:"):
        assert all(u.startswith("file:") for u in network)
    network.clear()
    expect(t.locator("#grid button.group0")).to_have_count(5)
    expect(t.locator("#grid button.group1")).to_have_count(16)
    expect(t.locator("#scoreboard")).to_contain_text("−9.6")
    expect(t.locator("#task-summary")).to_have_text("From 4 of 4 to 3 of 4")
    t.locator("#grid button").first.click()
    expect(t.locator("#sheet .bit1").last).to_be_visible()
    expect(t.locator("#sheet tbody tr").last.locator(".bit1")).to_have_count(4)
    t.locator("#grid button").first.press("ArrowRight")
    expect(t.locator("#cursor")).to_have_text("2 / 114")
    t.locator("#prev").click()
    t.locator("#prev").click()
    expect(t.locator("#cursor")).to_have_text("114 / 114")
    t.locator("#next-task").click()
    expect(t.locator("#cursor")).to_have_text("1 / 114")
    task = t.locator("#task-id").inner_text()
    for agent in ("o4-mini", "GPT-4.1"):
        t.select_option("#agent", agent)
        for control in ("solo", "shared"):
            t.select_option("#control", control)
            for plan in ("none", "oracle"):
                t.select_option("#plan", plan)
                expect(t.locator("#task-id")).to_have_text(task)
                assert t.url.endswith(f"#{agent}/{control}/{plan}/{task}")
                expect(t.locator("#grid button")).to_have_count(114)
                fits(t)
    expect(t.locator("#grid button.group0")).to_have_count(6)
    expect(t.locator("#grid button.group1")).to_have_count(28)
    t.select_option("#k", "1")
    expect(t.locator("#subsets td")).to_have_text(["72.8%", "72.8%", "56.6%", "56.6%"])
    with t.expect_download() as download:
        t.locator("#complete").click()
    source = ROOT / "reports/reliability/tasks.tsv"
    assert download.value.path().read_bytes() == source.read_bytes()
    with t.expect_download() as download:
        t.locator("#subset").click()
    rows = download.value.path().read_text().splitlines()
    assert len(rows) == 229
    assert rows[1:] == [
        line
        for line in source.read_text().splitlines()
        if line.startswith("GPT-4.1\tshared\toracle\t")
    ]
    assert not [u for u in network if not u.startswith("blob:")], network
    t.reload()
    expect(t.locator("#task-id")).to_have_text(task)
    expect(t.locator("#plan")).to_have_value("oracle")
    fits(t)
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=LOCAL)
    args = parser.parse_args()
    with sync_playwright() as p, p.chromium.launch() as browser:
        for width in (1360, 820, 390, 320):
            page = browser.new_page()
            check(page, args.url, width)
            page.close()
            print("Passed", width)
