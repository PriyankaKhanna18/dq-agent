"""Record the app scenes of the demo with Playwright (headless Chrome, 1920x1080 video).

  part review:    Home, then review of RUN_ID, then approve-all and submit (executes the run!)
  part dashboard: data quality dashboard

Writes frames, an ffmpeg concat list and marks.json (scene start/end seconds) to demo/out/frames_app_<part>/.
"""
import json
import shutil
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out"
URL = "http://localhost:8501"
RUN_ID = "18761a47d180"
REVIEWER = "Priyanka"
DRY = bool(int(__import__("os").environ.get("DRY", "0")))  # rehearse without submitting


class Screencast:
    """Capture page frames over CDP (Page.startScreencast) into a folder plus an ffmpeg concat list."""

    def __init__(self, page, folder: Path, cdp=None):
        self.folder, self.frames = folder, []
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        self.cdp = cdp or page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self._frame)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 90, "maxWidth": 1920, "maxHeight": 1080})

    def _frame(self, ev):
        path = self.folder / f"{len(self.frames):06d}.jpg"
        path.write_bytes(__import__("base64").b64decode(ev["data"]))
        self.frames.append((path.name, ev["metadata"]["timestamp"]))
        self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

    def stop(self) -> float:
        end = time.time()
        self.cdp.send("Page.stopScreencast")
        lines = []
        for i, (name, ts) in enumerate(self.frames):
            nxt = self.frames[i + 1][1] if i + 1 < len(self.frames) else end
            lines += [f"file '{name}'", f"duration {max(nxt - ts, 0.001):.4f}"]
        lines.append(f"file '{self.frames[-1][0]}'")
        (self.folder / "frames.txt").write_text("\n".join(lines) + "\n")
        return self.frames[0][1]


class Rec:
    def __init__(self, page):
        self.page, self.marks = page, {}

    def mark(self, scene, edge):
        self.marks.setdefault(scene, {})[edge] = time.time()

    def pause(self, s):
        self.page.wait_for_timeout(int(s * 1000))

    def scroll(self, px, seconds):
        steps = max(1, int(seconds / 0.04))
        self.page.mouse.move(850, 450)
        for _ in range(steps):
            self.page.mouse.wheel(0, px / steps)
            self.page.wait_for_timeout(40)

    def scroll_to(self, locator, seconds, offset=110):
        y = locator.bounding_box()["y"] - offset
        self.scroll(y, seconds)


def review(r: Rec):
    pg = r.page
    r.mark("s07_home", "start")
    pg.goto(URL)
    pg.get_by_text("Overall data quality score").first.wait_for(timeout=60000)
    r.pause(5)
    r.scroll(380, 3)
    r.pause(4)
    r.scroll(-380, 1.5)
    r.mark("s07_home", "end")

    r.mark("s08_review", "start")
    pg.get_by_text("Review rules").first.click()
    pg.get_by_label("Reviewer name").wait_for()
    r.pause(1)
    pg.get_by_label("Reviewer name").press_sequentially(REVIEWER, delay=90)
    pg.get_by_label("Run ID (resume an earlier run)").press_sequentially(RUN_ID, delay=90)
    pg.get_by_label("Run ID (resume an earlier run)").press("Enter")
    pg.get_by_text("Approval round").first.wait_for(timeout=120000)
    r.pause(5)
    r.scroll(450, 3)          # R01 card: plain English, owner/severity, preview, failing examples
    r.pause(4)
    r21 = pg.get_by_role("heading", name="R21").first
    r.scroll_to(r21, 7)       # glide through the cards to the UAE phone rule
    r.pause(8)
    r.mark("s08_review", "end")

    r.mark("s09_approve", "start")
    pending = [h.inner_text().split(" ·")[0].strip() for h in pg.locator("h3").all() if " · " in h.inner_text()]
    i = pending.index("R21")
    group = pg.get_by_role("radiogroup").nth(i)
    group.get_by_text("edit", exact=True).click()
    r.pause(3.5)              # severity / owner / parameters become editable
    group.get_by_text("reject", exact=True).click()
    r.pause(1.5)
    group.get_by_text("approve", exact=True).click()
    r.pause(1)
    sql = pg.get_by_text("Compiled SQL").nth(i)
    sql.click()
    r.pause(4)
    sql.click()
    submit = pg.get_by_role("button", name="Submit decisions")
    r.scroll_to(submit, 3.5, offset=450)
    r.pause(1)
    if DRY:
        r.mark("s09_approve", "end")
        return
    submit.click()
    r.pause(2)
    r.mark("s09_approve", "end")

    pg.get_by_text("Executed").first.wait_for(timeout=600000)
    pg.mouse.wheel(0, -20000)
    r.pause(1)
    r.mark("s10_done", "start")
    r.pause(5)
    r.scroll(500, 3)
    r.pause(5)
    r.mark("s10_done", "end")


def dashboard(r: Rec):
    pg = r.page
    pg.goto(URL + "/dashboard")
    pg.get_by_text("Score trend across runs").first.wait_for(timeout=60000)
    r.pause(2)
    r.mark("s14_dashboard", "start")
    r.pause(4)
    r.scroll(700, 3)
    r.pause(3)
    r.scroll_to(pg.get_by_text("Score trend across runs").first, 3, offset=80)
    r.pause(5)
    r.mark("s14_dashboard", "end")


def main(part):
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_context(viewport={"width": 1440, "height": 810}, device_scale_factor=4 / 3).new_page()
        cast = Screencast(pg, OUT / f"frames_app_{part}")
        r = Rec(pg)
        {"review": review, "dashboard": dashboard}[part](r)
        t0 = cast.stop()
        b.close()
    r.marks = {k: {e: round(t - t0, 2) for e, t in v.items()} for k, v in r.marks.items()}
    (OUT / f"frames_app_{part}" / "marks.json").write_text(json.dumps(r.marks, indent=1))
    print(json.dumps(r.marks))


if __name__ == "__main__":
    main(sys.argv[1])
