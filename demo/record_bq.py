"""Record the BigQuery console scenes from a Chrome window the user signed in to (CDP on :9333).

Only read-only actions: open dataset/table pages, preview tables, run one SELECT, open job history.
Writes demo/out/frames_bq/ (frames, concat list, marks.json with the kept pieces of each scene).
"""
import json
import time

from playwright.sync_api import sync_playwright

from record_app import OUT, Screencast

PROJECT = "project-fdece30a-a899-451f-ae2"
CONSOLE = f"https://console.cloud.google.com/bigquery?project={PROJECT}"
RUN_ID = "18761a47d180"
JOIN_SQL = [
    "SELECT e.rule_id, e.failing_column, e.failing_value,",
    "c.customer_id, c.full_name_en, c.email, c.phone",
    "FROM `dq_results.rule_exceptions` AS e",
    "JOIN `dq_raw.customers` AS c ON c.customer_id = e.record_key",
    f"WHERE e.run_id = '{RUN_ID}' AND e.table_name = 'customers'",
    "ORDER BY e.rule_id",
]


def table_url(dataset, table):
    return f"{CONSOLE}&ws=!1m5!1m4!4m3!1s{PROJECT}!2s{dataset}!3s{table}"


class Pieces:
    """Keep only chosen stretches of the screencast (page loads are cut out)."""

    def __init__(self, page):
        self.page, self.marks, self.open = page, {}, None

    def keep(self, scene, seconds):
        start = time.time()
        self.page.wait_for_timeout(int(seconds * 1000))
        self.marks.setdefault(scene, {"pieces": []})["pieces"].append([start, time.time()])

    def load(self, url, ready_text=None):
        self.page.goto(url)
        if ready_text:
            self.page.get_by_text(ready_text).first.wait_for(timeout=60000)
        self.page.wait_for_timeout(3500)


def main():
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp("http://localhost:9333")
        pg = next(x for c in b.contexts for x in c.pages if "cloud.google.com" in x.url)
        pg.set_viewport_size({"width": 1440, "height": 810})
        pg.bring_to_front()
        r = Pieces(pg)
        cast = Screencast(pg, OUT / "frames_bq")

        # s11: source dataset with its synthetic=true label, then the customers table
        r.load(f"{CONSOLE}&ws=!1m4!1m3!3m2!1s{PROJECT}!2sdq_raw", "transactions")
        r.keep("s11_bq_raw", 4)
        pg.get_by_role("tab", name="Details").first.click()
        pg.wait_for_timeout(2500)
        r.keep("s11_bq_raw", 6)
        r.load(table_url("dq_raw", "customers"), "Schema")
        pg.get_by_role("tab", name="Preview").first.click()
        pg.wait_for_timeout(4000)
        r.keep("s11_bq_raw", 8)

        # s12: results tables
        r.load(table_url("dq_results", "rule_results"), "Schema")
        pg.get_by_role("tab", name="Preview").first.click()
        pg.wait_for_timeout(4000)
        r.keep("s12_bq_results", 8)
        r.load(table_url("dq_results", "rule_exceptions"), "Schema")
        r.keep("s12_bq_results", 4)
        pg.get_by_role("tab", name="Preview").first.click()
        pg.wait_for_timeout(4000)
        r.keep("s12_bq_results", 7)

        # s13: join exceptions back to the source, then job history
        r.load(CONSOLE, "SQL query")
        pg.get_by_role("button", name="SQL query").first.click()
        pg.wait_for_timeout(3000)
        pg.locator(".monaco-editor").first.click()
        start = time.time()
        for i, line in enumerate(JOIN_SQL):
            if i:
                pg.keyboard.press("Enter")
            pg.keyboard.insert_text(line)
            pg.wait_for_timeout(450)
        pg.wait_for_timeout(800)
        pg.keyboard.press("Escape")  # close the autocomplete popup
        pg.keyboard.press("Meta+Enter")
        pg.get_by_text("Query results").first.wait_for(timeout=60000)
        pg.wait_for_timeout(3000)
        r.marks.setdefault("s13_bq_join", {"pieces": []})["pieces"].append([start, time.time()])
        r.keep("s13_bq_join", 6)
        pg.get_by_text("Job history", exact=True).first.click()
        pg.wait_for_timeout(5000)
        r.keep("s13_bq_join", 7)

        t0 = cast.stop()
    marks = {s: {"pieces": [[round(a - t0, 2), round(z - t0, 2)] for a, z in m["pieces"]]} for s, m in r.marks.items()}
    (OUT / "frames_bq" / "marks.json").write_text(json.dumps(marks, indent=1))
    print(json.dumps(marks))


if __name__ == "__main__":
    main()
