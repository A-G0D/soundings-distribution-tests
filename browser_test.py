"""Optional end-to-end test. Uses existing Chromium and an isolated temporary database."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from app import ROOT, server
from reports import replay


def download(page, selector, path):
    with page.expect_download() as event:
        page.locator(selector).click()
    event.value.save_as(path)
    return json.loads(path.read_bytes())


def exercise(page, tmp):
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    loc = page.locator
    expect(loc("h1:visible")).to_have_text("Shift detected")
    expect(loc(".rank button")).to_have_count(7)
    loc('[data-field="1"]').click()
    expect(loc("#distribution h2")).to_have_text("Major axis")
    loc(".bin").first.focus()
    expect(loc("#tip")).to_contain_text("Incoming")
    loc("#dataset").select_option("bean")
    loc("#case").select_option("real")
    loc("#size").select_option("32")
    loc("#seed").fill("17")
    loc("#run").click()
    expect(loc("#output")).to_contain_text("SEKER vs SIRA")
    report = download(page, "#export", tmp / "demo.json")
    replay(report)
    loc("#save").click()
    expect(loc("#save")).to_have_text("Saved")
    page.reload()
    loc('[data-page="saved"]').click()
    loc("[data-report]").click()
    expect(loc("#seed")).to_have_value("17")
    assert report == download(page, "#export", tmp / "saved.json")
    loc('[data-page="bench"]').click()
    loc("#benchData").select_option("raisin")
    loc("#benchN").select_option("128")
    expect(loc("#evidence")).to_contain_text("96 streams")
    download(page, "#benchExport", tmp / "out.json")
    assert (tmp / "out.json").read_bytes() == (ROOT / "evaluation.json").read_bytes()
    loc('[data-page="review"]').click()
    loc("#dataset").select_option("custom")
    a, b = tmp / "a.csv", tmp / "b.csv"
    a.write_bytes(
        (
            "\ufeffWeight,Height\r\n" + "\r\n".join(f"{i},{i}" for i in range(32))
        ).encode()
    )
    b.write_text("Height,Weight\n" + "1,1\n" * 19)
    loc("#reference").set_input_files(a)
    loc("#incoming").set_input_files(b)
    loc("#run").click()
    expect(loc("#error")).to_contain_text("identical column")
    b.write_text("Weight,Height\n" + "2,2\n" * 23)
    loc("#incoming").set_input_files(b)
    loc("#run").click()
    expect(loc("#output")).to_contain_text("Too few rows")
    replay(download(page, "#export", tmp / "csv.json"), a, b)
    loc("#save").click()
    expect(loc("#save")).to_have_text("Saved")
    for width in [390, 768, 1280]:
        page.set_viewport_size({"width": width, "height": 840})
        for key in ["bench", "saved", "review"]:
            loc(f'[data-page="{key}"]').click()
            loc(
                {
                    "bench": "#evidence table",
                    "saved": "[data-report]",
                    "review": "#distribution",
                }[key]
            ).first.wait_for()
            assert page.evaluate("document.body.scrollWidth <= innerWidth"), (
                width,
                key,
            )
    expect(loc("[data-report]")).to_have_count(2)
    assert not errors, errors


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as p:
        tmp = Path(folder)
        with server(0, tmp / "test.sqlite") as s:
            Thread(target=s.serve_forever, daemon=True).start()
            try:
                browser = p.chromium.launch(
                    executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium")
                )
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{s.server_port}")
                exercise(page, tmp)
                print(f"Browser checks passed in Chromium {browser.version}")
                browser.close()
            finally:
                s.shutdown()
