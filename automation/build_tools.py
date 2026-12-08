#!/usr/bin/env python3
"""Build the public 'Free Tools' hub and calculators (idempotent)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from urls import normalize_urls

TOOLS = Path(__file__).resolve().parent.parent / "public" / "tools"
SITE = "https://harmony-business-ai.xyz"
OG = f"{SITE}/assets/Harmony Business Intelligence.png"

NAV = """<div class="navbar">
  <a href="/"><img src="/assets/Harmony.png" alt="Harmony Business Intelligence"></a>
  <div class="nav-links">
    <a href="/">Home</a>
    <a href="/tools/">Free Tools</a>
    <a href="/blog/">Blog</a>
    <a href="/support.html">Support</a>
    <a class="cta" href="/try-live">Try Live Now</a>
  </div>
</div>"""

FOOTER = """<footer>
  <p>&copy; 2026 Harmony Systems Worldwide, Inc. &middot; Patent-Pending IP: Arjit&rsquo;s Theory &ndash; The Art of Problem Solving&trade;</p>
  <p><a href="/">Home</a> | <a href="/tools/">Free Tools</a> | <a href="/blog/">Blog</a> | <a href="/support.html">Support</a> | <a href="/terms.html">Terms</a> | <a href="/privacy.html">Privacy</a></p>
</footer>"""


def head(title: str, desc: str, path: str, extra_ld: dict | None = None, faq: list | None = None) -> str:
    ld = []
    app = {"@context": "https://schema.org", "@type": "WebApplication",
           "name": title, "url": f"{SITE}{path}", "applicationCategory": "BusinessApplication",
           "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"},
           "publisher": {"@type": "Organization", "name": "Harmony Business Intelligence", "url": SITE}}
    ld.append(json.dumps(app, indent=2))
    if extra_ld:
        ld.append(json.dumps(extra_ld, indent=2))
    if faq:
        ld.append(json.dumps({"@context": "https://schema.org", "@type": "FAQPage",
                              "mainEntity": [{"@type": "Question", "name": q,
                                              "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}, indent=2))
    ldhtml = "\n".join(f'<script type="application/ld+json">\n{x}\n</script>' for x in ld)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{OG}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/assets/tools.css">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-GXFS7WLC4G"></script>
<script>
window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}
gtag('js',new Date());gtag('config','G-GXFS7WLC4G');
</script>
{ldhtml}
</head>
<body>
{NAV}"""


def faq_block(faq: list) -> str:
    items = "\n".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in faq)
    return f'<section class="card faq"><h2>Frequently asked questions</h2>{items}</section>'


def cta_block() -> str:
    return ('<section class="card" style="text-align:center;">'
            '<h2>Want the full analysis, not just a number?</h2>'
            '<p>Harmony Business Intelligence turns these estimates into a multivariable diagnosis of your plant &mdash; '
            'downtime, yield, energy and margin together.</p>'
            '<a class="btn btn-teal" href="https://harmony-business-intelligence.streamlit.app/" target="_blank" rel="noopener">Try Harmony Live</a> '
            '<a class="btn" href="/support.html" style="margin-left:8px;">Request a Demo</a></section>')


def page(title, desc, path, hero_h1, hero_p, calculator_html, js, explain_html,
         faqs, hashtags, extra_ld=None) -> str:
    return (head(title, desc, path, extra_ld, faqs) + f"""
<div class="hero">
  <span class="badge">Free Tool &middot; No signup</span>
  <h1>{hero_h1}</h1>
  <p>{hero_p}</p>
</div>
<div class="wrap">
{calculator_html}
{explain_html}
{faq_block(faqs)}
{cta_block()}
<p class="hashtags">{hashtags}</p>
</div>
{FOOTER}
<script>
{js}
</script>
</body>
</html>
""")


OEE = {
    "file": "oee-calculator.html",
    "title": "Free OEE Calculator for Manufacturing | Harmony Business Intelligence",
    "desc": "Calculate Overall Equipment Effectiveness (OEE) instantly from availability, performance and quality. Free manufacturing OEE calculator with benchmarks and improvement tips.",
    "h1": "Free OEE Calculator",
    "hero": "Enter your line data to calculate OEE, availability, performance and quality, then see where the biggest improvement is hiding.",
    "calc": """
<section class="card">
  <h2>Enter line data</h2>
  <div class="row">
    <div><label>Planned production time (minutes)</label><input type="number" id="ppt" value="480"></div>
    <div><label>Downtime (minutes)</label><input type="number" id="dt" value="48"></div>
    <div><label>Ideal cycle time (seconds per unit)</label><input type="number" id="ct" value="30"></div>
    <div><label>Total units produced</label><input type="number" id="total" value="760"></div>
    <div><label>Good (first-pass) units</label><input type="number" id="good" value="722"></div>
  </div>
  <div class="result" id="out"></div>
  <p class="note">World-class OEE is often cited as 85%. Most plants run between 55% and 70% &mdash; the gap is usually found in micro-stops and changeover time, not in major breakdowns.</p>
</section>""",
    "js": """
function calc(){
  const ppt=+document.getElementById('ppt').value||0,
        dt=+document.getElementById('dt').value||0,
        ct=+document.getElementById('ct').value||0,
        total=+document.getElementById('total').value||0,
        good=+document.getElementById('good').value||0;
  const runtime=Math.max(ppt-dt,0);
  const a=ppt>0?runtime/ppt:0;
  const p=runtime>0&&ct>0?Math.min((ct*total)/(runtime*60),1):0;
  const q=total>0?good/total:0;
  const oee=a*p*q;
  const pct=x=>(x*100).toFixed(1)+'%';
  document.getElementById('out').innerHTML=
    '<div class="big">'+pct(oee)+'</div><div class="sub">Overall Equipment Effectiveness</div>'+
    '<table><tr><th>Availability</th><td>'+pct(a)+'</td><th>Performance</th><td>'+pct(p)+'</td><th>Quality</th><td>'+pct(q)+'</td></tr></table>';
}
['ppt','dt','ct','total','good'].forEach(id=>document.getElementById(id).addEventListener('input',calc));
calc();
""",
    "explain": """
<section class="card">
  <h2>How OEE is calculated</h2>
  <p>OEE = Availability &times; Performance &times; Quality. Availability measures the share of planned time the line actually ran. Performance compares actual output to the ideal rate. Quality is the share of output that passed first time.</p>
  <h2>Why your OEE stalls below 70%</h2>
  <ul class="clean">
    <li><strong>Micro-stops</strong> that are too short to log but add up across a shift.</li>
    <li><strong>Changeover time</strong> consuming availability on high-mix lines.</li>
    <li><strong>Speed loss</strong> from running below ideal cycle to protect quality.</li>
    <li><strong>Hidden rework</strong> that quality metrics miss until month end.</li>
  </ul>
  <p>Traditional OEE reporting tells you the composite number fell. Multivariable AI diagnosis tells you which combination of stops, speed loss and defects caused it, and which one to fix first.</p>
</section>""",
    "faqs": [
        ("What is a good OEE score?", "85% is the widely cited world-class benchmark, with 90% availability, 95% performance and 99% quality. Many discrete manufacturers operate between 55% and 70%."),
        ("Does OEE include planned downtime?", "No. OEE uses planned production time after subtracting planned breaks and scheduled maintenance. Only unplanned stops reduce availability."),
        ("How do I improve OEE fastest?", "Usually by attacking micro-stops and changeover time, which are the least visible but highest-volume losses. A contribution analysis ranks them by actual impact."),
    ],
    "hashtags": "#OEE #Manufacturing #OverallEquipmentEffectiveness #LeanManufacturing #TPM #ManufacturingAI #IndustrialAI #FactoryEfficiency #HarmonyAI",
}

PM = {
    "file": "predictive-maintenance-roi-calculator.html",
    "title": "Predictive Maintenance ROI Calculator | Harmony Business Intelligence",
    "desc": "Estimate the ROI, payback period and annual savings of a predictive maintenance programme from your downtime cost and expected failure reduction.",
    "h1": "Predictive Maintenance ROI Calculator",
    "hero": "Estimate whether predictive maintenance pays for your plant, using your own downtime cost and expected failure reduction.",
    "calc": """
<section class="card">
  <h2>Enter maintenance economics</h2>
  <div class="row">
    <div><label>Cost per hour of unplanned downtime (INR)</label><input type="number" id="cph" value="50000"></div>
    <div><label>Unplanned downtime hours per year</label><input type="number" id="hours" value="120"></div>
    <div><label>Expected downtime reduction (%)</label><input type="number" id="red" value="30"></div>
    <div><label>Annual programme cost (INR)</label><input type="number" id="cost" value="800000"></div>
  </div>
  <div class="result" id="out"></div>
</section>""",
    "js": """
function fmt(n){return 'INR '+Math.round(n).toLocaleString('en-IN');}
function calc(){
  const cph=+document.getElementById('cph').value||0,
        hours=+document.getElementById('hours').value||0,
        red=(+document.getElementById('red').value||0)/100,
        cost=+document.getElementById('cost').value||0;
  const current=cph*hours;
  const saved=current*red;
  const net=saved-cost;
  const roi=cost>0?(net/cost*100):0;
  const payback=saved>0?(cost/(saved/12)):0;
  document.getElementById('out').innerHTML=
    '<div class="big">'+fmt(net)+'</div><div class="sub">Estimated net annual benefit</div>'+
    '<table><tr><th>Current downtime cost</th><td>'+fmt(current)+'</td></tr>'+
    '<tr><th>Savings from reduction</th><td>'+fmt(saved)+'</td></tr>'+
    '<tr><th>ROI</th><td>'+roi.toFixed(0)+'%</td></tr>'+
    '<tr><th>Payback</th><td>'+(payback>0?payback.toFixed(1)+' months':'n/a')+'</td></tr></table>';
}
['cph','hours','red','cost'].forEach(id=>document.getElementById(id).addEventListener('input',calc));
calc();
""",
    "explain": """
<section class="card">
  <h2>What this estimate assumes</h2>
  <p>The model multiplies your downtime cost by the expected reduction in failure hours. Real programmes also carry false-alarm handling and analyst time, which is why the programme cost field is deliberately conservative.</p>
  <h2>When predictive maintenance pays</h2>
  <ul class="clean">
    <li>Failures are expensive and stop the whole line.</li>
    <li>Degradation is gradual and gives weeks of warning.</li>
    <li>The asset is critical and has no cheap redundancy.</li>
  </ul>
  <h2>When it does not</h2>
  <p>Low-cost assets, instantaneous failures and lines with large buffers rarely justify sophisticated detection. Applying it everywhere is a common way to spend without saving.</p>
</section>""",
    "faqs": [
        ("What ROI should I expect from predictive maintenance?", "It varies by asset, but programmes on critical assets with expensive downtime commonly exceed 200% ROI in year one. This calculator estimates it from your own inputs."),
        ("What is a realistic downtime reduction?", "Ten to thirty percent is a common planning range for well-instrumented critical assets. Claims above fifty percent should be scrutinised."),
    ],
    "hashtags": "#PredictiveMaintenance #MaintenanceROI #ReliabilityEngineering #ManufacturingAI #IndustrialAI #DowntimeReduction #ConditionMonitoring #HarmonyAI",
}

COST = {
    "file": "manufacturing-cost-savings-calculator.html",
    "title": "Manufacturing Cost Savings Calculator | Harmony Business Intelligence",
    "desc": "Estimate annual savings from reducing scrap, energy use and inventory carrying cost in manufacturing, with a free interactive calculator.",
    "h1": "Manufacturing Cost Savings Calculator",
    "hero": "Estimate the annual savings available from scrap, energy and inventory improvements across your plant.",
    "calc": """
<section class="card">
  <h2>Enter cost baselines</h2>
  <div class="row">
    <div><label>Annual material &amp; production cost (INR)</label><input type="number" id="mat" value="50000000"></div>
    <div><label>Current scrap rate (%)</label><input type="number" id="scrap" value="4"></div>
    <div><label>Target scrap reduction (%)</label><input type="number" id="sred" value="25"></div>
    <div><label>Annual energy cost (INR)</label><input type="number" id="energy" value="12000000"></div>
    <div><label>Target energy reduction (%)</label><input type="number" id="ered" value="8"></div>
    <div><label>Average inventory value (INR)</label><input type="number" id="inv" value="30000000"></div>
    <div><label>Inventory carrying cost (%)</label><input type="number" id="carry" value="18"></div>
    <div><label>Target inventory reduction (%)</label><input type="number" id="ired" value="10"></div>
  </div>
  <div class="result" id="out"></div>
</section>""",
    "js": """
function fmt(n){return 'INR '+Math.round(n).toLocaleString('en-IN');}
function calc(){
  const g=id=>+document.getElementById(id).value||0;
  const scrapSave=g('mat')*(g('scrap')/100)*(g('sred')/100);
  const energySave=g('energy')*(g('ered')/100);
  const invSave=g('inv')*(g('carry')/100)*(g('ired')/100);
  const total=scrapSave+energySave+invSave;
  document.getElementById('out').innerHTML=
    '<div class="big">'+fmt(total)+'</div><div class="sub">Estimated annual savings</div>'+
    '<table><tr><th>Scrap reduction</th><td>'+fmt(scrapSave)+'</td></tr>'+
    '<tr><th>Energy reduction</th><td>'+fmt(energySave)+'</td></tr>'+
    '<tr><th>Inventory carrying</th><td>'+fmt(invSave)+'</td></tr></table>';
}
['mat','scrap','sred','energy','ered','inv','carry','ired'].forEach(id=>document.getElementById(id).addEventListener('input',calc));
calc();
""",
    "explain": """
<section class="card">
  <h2>Where these savings come from</h2>
  <p>Scrap reduction returns material and capacity that was being consumed twice. Energy reduction usually comes from scheduling and load management rather than new equipment. Inventory reduction releases working capital tied up by demand and lead-time uncertainty.</p>
  <h2>Why the three interact</h2>
  <p>Cutting inventory without improving demand visibility raises stock-out risk. Cutting energy without understanding load profiles can hurt throughput. Multivariable AI scores these trade-offs together rather than optimising one pool at the expense of another.</p>
</section>""",
    "faqs": [
        ("Are these savings realistic?", "Individually yes, but only if the causes are diagnosed rather than assumed. Use this as a sizing tool, then verify with a baseline."),
        ("How quickly can savings be realised?", "Energy and scrap improvements often show within a quarter; inventory and working-capital benefits typically take two to three quarters."),
    ],
    "hashtags": "#CostReduction #Manufacturing #EnergyEfficiency #ScrapReduction #WorkingCapital #ManufacturingAI #IndustrialAI #HarmonyAI",
}

AIQ = {
    "file": "ai-readiness-assessment.html",
    "title": "Free AI Readiness Assessment for Manufacturers | Harmony Business Intelligence",
    "desc": "Score your manufacturing plant's AI readiness across data, process, people and leadership, and get prioritised next steps. Free, no signup.",
    "h1": "Manufacturing AI Readiness Assessment",
    "hero": "Eight questions, two minutes. Find out where your plant stands and what to fix first before investing in industrial AI.",
    "calc": """
<section class="card">
  <h2>Answer eight questions</h2>
  <div id="quiz"></div>
  <button class="btn btn-teal" onclick="score()" style="margin-top:18px;">See my score</button>
  <div class="result" id="out" style="display:none;"></div>
</section>""",
    "js": """
const Q=[
 "We record OEE, downtime and scrap consistently for each line.",
 "Machine, quality and ERP data can be joined without manual spreadsheets.",
 "We have a baseline for cost of downtime and cost of scrap.",
 "Maintenance is planned from condition data, not only from the calendar.",
 "Production scheduling uses demand forecasts rather than fixed rules.",
 "A named owner is accountable for digital/analytics initiatives.",
 "Shop-floor teams trust the data and act on dashboards.",
 "Leadership has funded at least one analytics project beyond a pilot."
];
const O=["Not yet","Partially","Mostly","Fully"];
const box=document.getElementById('quiz');
Q.forEach((q,i)=>{
  const l=document.createElement('label'); l.textContent=(i+1)+'. '+q; box.appendChild(l);
  const s=document.createElement('select'); s.id='q'+i;
  O.forEach((o,j)=>{const op=document.createElement('option');op.value=j;op.textContent=o;s.appendChild(op);});
  box.appendChild(s);
});
function score(){
  let t=0; for(let i=0;i<Q.length;i++) t+=+document.getElementById('q'+i).value;
  const pct=Math.round(t/(Q.length*3)*100);
  let band,advice;
  if(pct<35){band='Early stage';advice='Start by instrumenting one line and establishing baselines for OEE, downtime and scrap before buying any platform.';}
  else if(pct<65){band='Developing';advice='You have data but it is fragmented. Connect machine, quality and ERP signals and run one multivariable diagnosis on your costliest line.';}
  else if(pct<85){band='Ready';advice='You are ready for a focused predictive-maintenance or yield project with a clear baseline and owner.';}
  else {band='Advanced';advice='Move to system-level optimisation across maintenance, scheduling and margin, and scale proven methods to more lines.';}
  const out=document.getElementById('out'); out.style.display='block';
  out.innerHTML='<div class="big">'+pct+' / 100</div><div class="sub">Readiness: '+band+'</div>'+
    '<p style="margin-top:12px;color:#cbd5e1;">'+advice+'</p>';
}
""",
    "explain": """
<section class="card">
  <h2>What the four readiness pillars mean</h2>
  <ul class="clean">
    <li><strong>Data</strong> &mdash; consistent capture and joinability across machine, quality and ERP.</li>
    <li><strong>Process</strong> &mdash; baselines, condition-based maintenance and forecast-driven scheduling.</li>
    <li><strong>People</strong> &mdash; clear ownership and shop-floor trust in the data.</li>
    <li><strong>Leadership</strong> &mdash; funding beyond pilots and appetite for quantified decisions.</li>
  </ul>
  <p>Most failed industrial AI programmes are strong on technology and weak on baselines and ownership. This assessment weights all four.</p>
</section>""",
    "faqs": [
        ("How is the score calculated?", "Each of eight questions scores 0 to 3; the total is scaled to 100. The bands map to practical next steps rather than a vendor pitch."),
        ("Do I need perfect data to start?", "No. Most plants have usable data that is simply disconnected. One well-chosen line is enough to begin."),
    ],
    "hashtags": "#AIReadiness #ManufacturingAI #Industry40 #DigitalTransformation #SmartManufacturing #ReadinessAssessment #IndustrialAI #HarmonyAI",
}


def build_tool(t):
    html = page(t["title"], t["desc"], f"/tools/{t['file']}", t["h1"], t["hero"],
                t["calc"], t["js"], t["explain"], t["faqs"], t["hashtags"])
    (TOOLS / t["file"]).write_text(normalize_urls(html), encoding="utf-8")
    return t["file"]


def recent_posts(limit: int = 8) -> list[tuple[str, str, str]]:
    import html as _html
    import re
    blog = TOOLS.parent / "blog"
    out = []
    for p in sorted(blog.glob("*.html"), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.name == "index.html":
            continue
        t = p.read_text(encoding="utf-8")
        m = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S) or re.search(r"<title>(.*?)</title>", t, re.S)
        title = _html.unescape(re.sub(r"<[^>]+>", "", m.group(1)).strip()) if m else p.stem
        desc_m = re.search(r'<meta name="description" content="(.*?)"', t, re.S)
        desc = _html.unescape(desc_m.group(1).strip()) if desc_m else ""
        out.append((p.name, title, desc[:150]))
        if len(out) >= limit:
            break
    return out


def posts_block(posts):
    if not posts:
        return ""
    items = "\n".join(
        f'<div class="tool-card"><h3>{_esc(t)}</h3><p>{_esc(d)}</p>'
        f'<a class="btn" href="/blog/{f}">Read article &rarr;</a></div>'
        for f, t, d in posts)
    return (f'<section class="card" style="background:transparent;border:none;padding:8px 0;">'
            f'<h2>Latest manufacturing AI articles</h2>'
            f'<p style="color:#94a3b8;">New research published from our daily AI content engine.</p>'
            f'<div class="grid">{items}</div>'
            f'<p style="margin-top:18px;"><a href="/blog/">Browse all articles &rarr;</a></p></section>')


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def build_hub(entries):
    cards = "\n".join(
        f'<div class="tool-card"><h3>{n}</h3><p>{d}</p><a class="btn" href="/tools/{f}">Open tool &rarr;</a></div>'
        for f, n, d in entries)
    faqs = [
        ("Are these tools really free?", "Yes. Every calculator on this page is free to use with no signup and no email required."),
        ("How accurate are the estimates?", "They are sizing tools based on standard formulas. For a decision, establish a baseline in your own plant and verify the result."),
        ("Can Harmony Business Intelligence do this analysis automatically?", "Yes. Harmony Business Intelligence connects your machine, quality and ERP data and runs the multivariable analysis behind these calculators automatically."),
    ]
    html = (head("Free Manufacturing AI Tools & Calculators | Harmony Business Intelligence",
                 "Free calculators for OEE, predictive maintenance ROI, manufacturing cost savings and AI readiness. No signup required.",
                 "/tools/", None, faqs) + f"""
<div class="hero">
  <span class="badge">Free Tools &middot; No signup</span>
  <h1>Free Manufacturing AI Tools</h1>
  <p>Practical calculators for plant heads, COOs and CFOs. Use them to size an opportunity before you commit budget.</p>
</div>
<div class="wrap">
  <div class="grid">
    {cards}
  </div>
  {posts_block(recent_posts())}
  {faq_block(faqs)}
  {cta_block()}
  <p class="hashtags">#ManufacturingAI #OEE #PredictiveMaintenance #CostReduction #IndustrialAI #FreeTools #HarmonyAI</p>
</div>
{FOOTER}
</body>
</html>
""")
    (TOOLS / "index.html").write_text(normalize_urls(html), encoding="utf-8")


def build_try_live() -> None:
    faqs = [
        ("How do I try Harmony Business Intelligence live?", "Click the Open Live App button. It launches the hosted Harmony Business Intelligence demo in a new tab; no install is required."),
        ("Is the live demo free?", "The live system is free to explore. Full enterprise analyses, market reports and IP leasing are available from the support page."),
        ("What can I test in the live demo?", "Manufacturing cost analysis, predictive maintenance scenarios, market and competitor intelligence, product optimisation and financial analysis."),
        ("Does it work for manufacturing businesses?", "Yes. Harmony Business Intelligence is built for manufacturing and industrial enterprises, covering OEE, downtime, yield, energy, supply chain and margin."),
    ]
    app_url = "https://harmony-business-intelligence.streamlit.app/"
    extra = {
        "@context": "https://schema.org", "@type": "SoftwareApplication",
        "name": "Harmony Business Intelligence - Live Demo",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web",
        "url": f"{SITE}/try-live",
        "potentialAction": {"@type": "ViewAction", "target": app_url},
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR", "availability": "https://schema.org/InStock"},
        "publisher": {"@type": "Organization", "name": "Harmony Business Intelligence", "url": SITE},
    }
    html = head("Try Harmony Business Intelligence Live Now | Free Manufacturing AI Demo",
                "Open the Harmony Business Intelligence live demo now: manufacturing cost analysis, predictive maintenance, market intelligence and financial analytics. No install, free to try.",
                "/try-live", extra, faqs) + f"""
<div class="hero">
  <span class="badge">Live Now &middot; Free to try</span>
  <h1>Try Harmony Business Intelligence Live Now</h1>
  <p>Open the hosted Business Intelligence system and run a real analysis in your browser. No install, no signup to explore.</p>
  <p style="margin-top:22px;">
    <a class="btn btn-teal" href="{app_url}" target="_blank" rel="noopener" style="font-size:18px;padding:15px 30px;">&#9654; Try Live Now</a>
    <a class="btn" href="/support" style="margin-left:10px;">Request a Demo</a>
  </p>
</div>
<div class="wrap">
  <section class="card">
    <h2>What you can try in the live system</h2>
    <div class="grid">
      <div class="tool-card"><h3>Manufacturing cost analysis</h3><p>Break cost into downtime, scrap, energy and inventory drivers.</p></div>
      <div class="tool-card"><h3>Predictive maintenance</h3><p>Estimate failure risk and the ROI of intervention on a critical asset.</p></div>
      <div class="tool-card"><h3>Market intelligence</h3><p>Size markets, map competitors and compare pricing positions.</p></div>
      <div class="tool-card"><h3>Financial analysis</h3><p>Model product profitability and working-capital impact.</p></div>
    </div>
  </section>
  <section class="card">
    <h2>How it works</h2>
    <ul class="clean">
      <li><strong>Open the app</strong> in a new tab - it runs in your browser.</li>
      <li><strong>Pick a business question</strong> such as cost reduction or downtime.</li>
      <li><strong>Review the multivariable diagnosis</strong> and the ranked contributing factors.</li>
      <li><strong>Bring your own data</strong> when you are ready for a private analysis.</li>
    </ul>
    <p style="text-align:center;margin-top:22px;">
      <a class="btn btn-teal" href="{app_url}" target="_blank" rel="noopener">Try Live Now &rarr;</a>
    </p>
  </section>
  {faq_block(faqs)}
  {cta_block()}
  <p class="hashtags">#TryLiveNow #ManufacturingAI #BusinessIntelligence #IndustrialAI #FreeDemo #HarmonyAI</p>
</div>
{FOOTER}
</body>
</html>
"""
    (TOOLS.parent / "try-live.html").write_text(normalize_urls(html), encoding="utf-8")
    print("built try-live.html")


def main():
    entries = []
    for t in (OEE, PM, COST, AIQ):
        f = build_tool(t)
        entries.append((f, t["h1"], t["desc"]))
        print("built", f)
    build_hub(entries)
    print("built index.html")
    build_try_live()


if __name__ == "__main__":
    main()
