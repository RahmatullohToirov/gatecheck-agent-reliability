"""Exercise local files, a release extraction, or the live Pages URL."""

import argparse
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
    t.evaluate("document.fonts.ready")
    if url.startswith("file:"):
        assert all(u.startswith("file:") for u in network)
    expect(t.locator("#from")).to_have_text("TAS")
    expect(t.locator("#to")).to_have_text("IST")
    expect(t.locator("#route option")).to_have_count(256)
    expect(t.locator(".status").first).to_contain_text("1 booking")
    expect(t.locator(".status").last).to_contain_text("2 bookings")
    fits(t)
    t.locator(".switch").click()
    expect(t.locator(".status").first).to_contain_text("Deferred")
    expect(t.locator(".status").last).to_contain_text("Deferred")
    logs = t.locator(".timeline").all_text_contents()
    assert logs[0] == logs[1]
    t.locator(".switch").click()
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
    assert not errors, errors
    assert not [u for u in network if not u.startswith("blob:")], network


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
