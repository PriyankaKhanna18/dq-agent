"""Render the demo's title and explainer slides to 1920x1080 PNGs (demo/out/slides/)."""
import csv
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out" / "slides"

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;background:#0b1424;color:#e8edf5;font-family:-apple-system,'Helvetica Neue',Arial,sans-serif;
 padding:96px 120px;display:flex;flex-direction:column;overflow:hidden}
.kicker{color:#5eb3ff;font-size:28px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;margin-bottom:22px}
h1{font-size:84px;line-height:1.05;font-weight:700;letter-spacing:-.02em}
h2{font-size:60px;line-height:1.1;font-weight:700;letter-spacing:-.01em;margin-bottom:48px}
p.lead{font-size:34px;color:#a9b6c9;margin-top:36px;line-height:1.4;max-width:1500px}
.row{display:flex;gap:36px}
.card{flex:1;background:#13203a;border:1px solid #233457;border-radius:22px;padding:40px}
.card h3{font-size:36px;margin-bottom:18px}
.card p{font-size:27px;color:#a9b6c9;line-height:1.45}
.num{font-size:64px;font-weight:700;color:#5eb3ff;margin-bottom:12px}
.bad{color:#ff7a6b}.good{color:#4fd1a1}
.foot{margin-top:auto;font-size:22px;color:#6c7a91}
.flow{display:flex;align-items:center;gap:14px;flex-wrap:nowrap}
.step{background:#13203a;border:1px solid #233457;border-radius:16px;padding:24px 22px;font-size:25px;text-align:center;flex:1;min-height:150px;
 display:flex;flex-direction:column;justify-content:center;gap:10px}
.step b{font-size:28px}.step span{color:#a9b6c9;font-size:21px}
.step.h{border-color:#f5b94a}.step.llm{border-color:#5eb3ff}
.arrow{color:#4a5b7a;font-size:34px}
table{border-collapse:collapse;width:100%;font-size:21px}
td{padding:7px 14px;border-bottom:1px solid #1c2a45;vertical-align:top}
td.id{color:#5eb3ff;font-weight:700;width:70px}
td.tag{color:#a9b6c9;width:170px;font-size:18px}
tr.unfit td{color:#f5b94a}
.legend{display:flex;gap:36px;font-size:26px;margin-top:18px;color:#a9b6c9}
.dot{display:inline-block;width:18px;height:18px;border-radius:50%;margin-right:10px;vertical-align:middle}
"""


def page(body: str) -> str:
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def decay_svg() -> str:
    # Illustrative only: hand-maintained score decays between clean-ups; agent-maintained stays flat.
    w, h, x0, y0 = 1680, 600, 90, 30
    months = 24

    def y(score):  # 80..100 %
        return y0 + (100 - score) / 20 * (h - 80)

    manual, s = [], 98.0
    for m in range(months + 1):
        if m in (9, 18):
            s = 97.0  # clean-up project
        manual.append((m, s))
        s -= 0.85
    agent = [(m, 98.6 - (0.25 if m % 3 == 1 else 0)) for m in range(months + 1)]

    def path(pts):
        return " ".join(f"{'M' if i == 0 else 'L'}{x0 + m / months * (w - x0 - 40):.0f},{y(v):.0f}" for i, (m, v) in enumerate(pts))

    grid = "".join(
        f"<line x1='{x0}' x2='{w - 40}' y1='{y(v):.0f}' y2='{y(v):.0f}' stroke='#1c2a45'/>"
        f"<text x='{x0 - 18}' y='{y(v) + 8:.0f}' fill='#6c7a91' font-size='22' text-anchor='end'>{v}%</text>"
        for v in (80, 85, 90, 95, 100))
    ticks = "".join(
        f"<text x='{x0 + m / months * (w - x0 - 40):.0f}' y='{h - 20}' fill='#6c7a91' font-size='22' text-anchor='middle'>Month {m + (m == 23)}</text>"
        for m in (0, 6, 12, 18, 23))
    marks = "".join(
        f"<text x='{x0 + m / months * (w - x0 - 40):.0f}' y='{y(97) + 44:.0f}' fill='#ff7a6b' font-size='22' text-anchor='start' dx='14'>← clean-up project</text>"
        for m in (9, 18))
    return (f"<svg width='{w}' height='{h}'>{grid}{ticks}{marks}"
            f"<path d='{path(manual)}' fill='none' stroke='#ff7a6b' stroke-width='6' stroke-linejoin='round'/>"
            f"<path d='{path(agent)}' fill='none' stroke='#4fd1a1' stroke-width='6' stroke-linejoin='round'/></svg>")


def rules_table() -> str:
    tags = {"R01": "completeness", "R02": "completeness", "R03": "completeness", "R04": "completeness",
            "R05": "range", "R06": "range", "R07": "range", "R08": "range", "R09": "uniqueness", "R10": "uniqueness",
            "R11": "uniqueness", "R12": "reference list", "R13": "reference list", "R14": "cross-table",
            "R15": "reference list", "R16": "data type", "R17": "data type", "R18": "data type", "R19": "format",
            "R20": "format", "R21": "format", "R22": "format", "R23": "script", "R24": "script", "R25": "conditional"}
    rows = list(csv.DictReader(open(ROOT / "data" / "rules_25.csv")))
    half = (len(rows) + 1) // 2

    def tbl(rs):
        return "<table>" + "".join(
            f"<tr class='{'unfit' if r['rule_id'] in ('R14', 'R25') else ''}'><td class='id'>{r['rule_id']}</td>"
            f"<td>{r['text']}</td><td class='tag'>{tags[r['rule_id']]}</td></tr>" for r in rs) + "</table>"
    return f"<div class='row' style='gap:48px'><div style='flex:1'>{tbl(rows[:half])}</div><div style='flex:1'>{tbl(rows[half:])}</div></div>"


SLIDES = {
    "s01_title": page("""
<div style='margin:auto 0'>
<div class='kicker'>Data quality, run by agents</div>
<h1>DQ Rule Agent</h1>
<p class='lead'>From data quality rules written in plain English to approved, executable, scored and versioned checks on Google BigQuery.</p>
<p class='lead' style='color:#e8edf5;margin-top:60px'>The LLM interprets. <span style='color:#5eb3ff'>Code compiles, checks and executes.</span></p>
</div>
<div class='foot'>Demo · client demo_bank · run 18761a47d180</div>"""),
    "s02_problem": page("""
<div class='kicker'>Today: the consultant-led lifecycle</div>
<h2>Every rule is hand-built, then hand-maintained</h2>
<div class='flow'>
<div class='step'><b>Business writes rule</b><span>English, in a spreadsheet</span></div><div class='arrow'>→</div>
<div class='step h'><b>Consultant interprets</b><span>workshops, clarifications</span></div><div class='arrow'>→</div>
<div class='step h'><b>Builds mapping</b><span>tool-specific logic</span></div><div class='arrow'>→</div>
<div class='step h'><b>Tests & deploys</b><span>change tickets</span></div><div class='arrow'>→</div>
<div class='step h'><b>Maintains</b><span>every schema or business change</span></div>
</div>
<p class='lead'>Platforms such as Informatica Data Quality are powerful, but each step in amber depends on scarce, specialist people.</p>"""),
    "s03_cost": page("""
<div class='kicker'>Where the money goes</div>
<h2>Three costs of the traditional approach</h2>
<div class='row'>
<div class='card'><div class='num bad'>1</div><h3>Consultants</h3><p>Hours to days of specialist time per rule. A few hundred rules becomes months of billable work before anything runs.</p></div>
<div class='card'><div class='num bad'>2</div><h3>Maintenance</h3><p>Rules break when schemas change and owners move on. Licences, support and re-work renew every year.</p></div>
<div class='card'><div class='num bad'>3</div><h3>Quality decay</h3><p>Coverage falls behind the data between clean-up projects, so scores drift down and trust erodes.</p></div>
</div>
<div class='foot'>Qualitative comparison; figures vary by programme.</div>"""),
    "s04_decay": page(f"""
<div class='kicker'>Why scores fall</div>
<h2 style='margin-bottom:24px'>Hand-maintained rules decay. Agent-maintained rules hold.</h2>
{decay_svg()}
<div class='legend'><span><span class='dot' style='background:#ff7a6b'></span>Maintained by people, between clean-up projects</span>
<span><span class='dot' style='background:#4fd1a1'></span>Maintained by agents: continuous re-run, drift flagged</span></div>
<div class='foot'>Illustrative chart, not measured data.</div>"""),
    "s05_arch": page("""
<div class='kicker'>How it works</div>
<h2>Only one step needs a person</h2>
<div class='flow'>
<div class='step'><b>Profile</b><span>BigQuery stats, no LLM</span></div><div class='arrow'>→</div>
<div class='step llm'><b>Draft</b><span>LLM + client memory → typed spec</span></div><div class='arrow'>→</div>
<div class='step'><b>Validate</b><span>tables, columns, figures</span></div><div class='arrow'>→</div>
<div class='step'><b>Compile</b><span>SQL from templates</span></div><div class='arrow'>→</div>
<div class='step'><b>Preview</b><span>counts + failing rows</span></div><div class='arrow'>→</div>
<div class='step h'><b>Review</b><span>approve · edit · reject</span></div><div class='arrow'>→</div>
<div class='step'><b>Execute</b><span>BigQuery + Git evidence</span></div>
</div>
<div class='row' style='margin-top:56px'>
<div class='card'><h3 class='good'>LLM never writes SQL that runs</h3><p>SQL comes only from deterministic templates, with values bound as query parameters.</p></div>
<div class='card'><h3 class='good'>Every figure is checked</h3><p>The validator rejects any table, column or number not in the profile, and retries the drafter.</p></div>
<div class='card'><h3 class='good'>Every decision is evidence</h3><p>Spec, SQL, preview, reviewer and versions are committed to Git per rule.</p></div>
</div>"""),
    "s06_rules": page(f"""
<div class='kicker'>The input</div>
<h2 style='margin-bottom:30px;font-size:52px'>25 rules, written the way the business writes them</h2>
{rules_table()}
<div class='foot' style='margin-top:18px'><span style='color:#f5b94a'>Amber</span>: cross-table or conditional rules the agent flags instead of forcing into a template (23 of 25 fit).</div>"""),
    "s15_close": page("""
<div class='kicker'>Versus a consultant-led programme</div>
<h2>English to production in minutes, maintained by agents</h2>
<div class='row'>
<div class='card'><div class='num'>~90 s</div><h3>to draft 25 rules</h3><p>One model call, about 14,000 tokens, with client memory on.</p></div>
<div class='card'><div class='num'>1 step</div><h3>for people</h3><p>A techno-functional reviewer approves, edits or rejects. Everything else is automated.</p></div>
<div class='card'><div class='num'>0 LLM</div><h3>to keep monitoring</h3><p>Approved SQL re-runs in BigQuery on a schedule; exceptions land in a table.</p></div>
<div class='card'><div class='num'>100%</div><h3>auditable</h3><p>Every approved rule has its spec, SQL, preview and decision in Git.</p></div>
</div>
<div class='foot'>Measured on the 25-rule sample with Cohere command-a; masking is designed but not yet exercised (synthetic data).</div>"""),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for name, html in SLIDES.items():
            pg.set_content(html)
            pg.screenshot(path=str(OUT / f"{name}.png"))
            print("wrote", name)
        b.close()


if __name__ == "__main__":
    main()
