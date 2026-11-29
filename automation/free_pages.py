#!/usr/bin/env python3
"""Free public glossary pages: builds the index and publishes one term per day.

These pages are genuinely useful, indexable, and interlink to the blog and tools.
Run standalone:  python automation/free_pages.py            # publish next term
                 python automation/free_pages.py --init     # build index only
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_tools as BT  # noqa: E402
import seo_engine as E  # noqa: E402
from urls import normalize_urls  # noqa: E402

GLO = E.PUBLIC / "tools" / "glossary"

# slug, term, definition, why it matters, how AI improves it
TERMS = [
    ("oee", "OEE (Overall Equipment Effectiveness)", "OEE multiplies availability, performance and quality into a single measure of how effectively a machine or line uses its planned production time.", "It exposes hidden capacity without capex and is the most common entry point for manufacturing improvement.", "AI separates the micro-stops, speed losses and defects that a single OEE number hides, and ranks them by contribution."),
    ("tpm", "TPM (Total Productive Maintenance)", "TPM is a maintenance philosophy where operators and maintenance teams share responsibility for equipment reliability and eliminate losses systematically.", "It reduces unplanned downtime and builds a culture of ownership on the shop floor.", "AI supplies the early-warning signals and loss ranking that make TPM activity targeted rather than routine."),
    ("fmea", "FMEA (Failure Mode and Effects Analysis)", "FMEA is a structured method to identify potential failure modes, rate their severity, occurrence and detection, and prioritise prevention.", "It prevents failures before they reach the customer and is often required by industrial customers.", "AI grounds FMEA in your actual failure history rather than workshop estimates, so risk ratings reflect reality."),
    ("mtbf", "MTBF (Mean Time Between Failures)", "MTBF is the average operating time between unplanned failures for a repairable asset.", "It is a core reliability KPI and a leading indicator of maintenance effectiveness.", "AI predicts when an asset is drifting toward the end of its reliable window, rather than reporting MTBF after the fact."),
    ("mttr", "MTTR (Mean Time To Repair)", "MTTR is the average time taken to restore an asset to working condition after a failure.", "Together with MTBF it determines availability and the real cost of downtime.", "AI retrieves repair history, spare-part availability and SOPs at the moment of failure to shorten diagnosis time."),
    ("cmms", "CMMS (Computerised Maintenance Management System)", "A CMMS records maintenance work orders, asset histories, spare parts and schedules.", "It is the system of record for maintenance and the data source for reliability analysis.", "AI reads CMMS history alongside sensor and quality data to find failure patterns no single system sees."),
    ("mes", "MES (Manufacturing Execution System)", "An MES tracks and controls production execution on the shop floor, from work orders to machine status.", "It connects planning to actual production and supplies the granular data analytics needs.", "AI analyses MES event streams to find the combinations of stops and sequencing that cause losses."),
    ("scada", "SCADA", "SCADA is a control architecture that gathers real-time data from sensors and equipment and lets operators supervise industrial processes.", "It is the live nervous system of the plant and the source of high-frequency process data.", "AI turns SCADA signals into early warnings and contribution scores instead of operator alarms to be ignored."),
    ("digital-twin", "Digital Twin", "A digital twin is a virtual model of a physical asset or process, updated with real data, used to simulate behaviour and test decisions.", "It lets engineers test changes without risking production.", "AI keeps the twin calibrated and uses it to test interventions before they are applied on the line."),
    ("industry-4-0", "Industry 4.0", "Industry 4.0 is the integration of sensors, connectivity, data and analytics into manufacturing to create connected, responsive factories.", "It is the umbrella under which smart manufacturing investment happens.", "AI is the decision layer that turns Industry 4.0 data into action rather than more dashboards."),
    ("six-sigma", "Six Sigma", "Six Sigma is a data-driven methodology to reduce variation and defects using a structured DMAIC cycle.", "It delivers rigorous, statistically defensible improvement.", "AI improves project selection upstream, ensuring Six Sigma effort targets the true constraint."),
    ("theory-of-constraints", "Theory of Constraints (TOC)", "TOC holds that every system has a bottleneck that limits total throughput, and improvement must focus there.", "It prevents effort being spent on non-constraints that cannot raise output.", "AI identifies the constraint dynamically across shifting product mixes and demand."),
    ("lean-manufacturing", "Lean Manufacturing", "Lean is a set of principles for eliminating waste and improving flow, originating from the Toyota Production System.", "It improves throughput and quality without large capital spend.", "AI finds waste that is invisible in aggregate reporting, such as micro-stops and hidden rework."),
    ("kaizen", "Kaizen", "Kaizen means continuous, incremental improvement driven by the people doing the work.", "It builds sustained improvement capability rather than one-off projects.", "AI supplies the quantified priorities that focus kaizen events on the highest-impact losses."),
    ("takt-time", "Takt Time", "Takt time is the available production time divided by customer demand, setting the pace a line must meet.", "It aligns production rate with actual demand.", "AI recalculates takt-sensitive scheduling as demand shifts and flags lines that cannot meet pace."),
    ("cycle-time", "Cycle Time", "Cycle time is the time to complete one unit or one process step.", "It drives throughput and delivery performance.", "AI separates true process time from waiting and variability that inflate observed cycle time."),
    ("smed", "SMED (Single-Minute Exchange of Die)", "SMED is a method to reduce changeover time to under ten minutes by separating internal and external setup tasks.", "Shorter changeovers enable smaller batches and more flexible production.", "AI identifies the specific changeover steps and sequences that dominate lost time."),
    ("bom", "BOM (Bill of Materials)", "A BOM lists the components, quantities and structure required to build a product.", "It underpins costing, planning and material requirements.", "AI detects BOM-driven cost and quality anomalies by comparing actual consumption with the standard."),
    ("mrp", "MRP (Material Requirements Planning)", "MRP calculates what materials are needed, when, based on demand, BOMs and inventory.", "It prevents both stock-outs and excess inventory.", "AI improves the demand and lead-time inputs that MRP depends on, reducing nervousness and buffers."),
    ("wip", "WIP (Work in Process)", "WIP is inventory that has started production but is not yet finished.", "Excess WIP ties up capital and hides quality and flow problems.", "AI links WIP levels to bottleneck behaviour and quality risk."),
    ("first-pass-yield", "First-Pass Yield (FPY)", "FPY is the share of units that pass all quality checks without rework or scrap on the first attempt.", "It is a cleaner quality signal than final yield because it exposes hidden rework.", "AI finds the multivariable causes of FPY loss across material, machine and shift factors."),
    ("scrap-rate", "Scrap Rate", "Scrap rate is the proportion of production that must be discarded as waste.", "It is a direct cost and often the fastest savings lever.", "AI attributes scrap to specific variable combinations rather than to the loudest suspect."),
    ("throughput", "Throughput", "Throughput is the rate at which a system produces finished output.", "It determines revenue capacity from existing assets.", "AI identifies the constraint and the losses limiting throughput at any moment."),
    ("bottleneck", "Bottleneck", "A bottleneck is the constraint that limits the output of the whole system.", "Improving anything else does not raise total output.", "AI detects shifting bottlenecks as product mix and demand change."),
    ("inventory-turns", "Inventory Turns", "Inventory turns measure how many times inventory is sold and replaced over a period.", "Higher turns release working capital and reduce obsolescence risk.", "AI forecasts demand and lead-time risk so inventory can be reduced without stock-outs."),
    ("predictive-maintenance", "Predictive Maintenance (PdM)", "Predictive maintenance uses data and models to forecast equipment failure so maintenance happens just in time.", "It reduces unplanned downtime and unnecessary maintenance.", "AI combines sensor, maintenance and quality data to predict failures with context, not just anomalies."),
    ("condition-monitoring", "Condition Monitoring", "Condition monitoring tracks parameters such as vibration, temperature and current to assess equipment health.", "It provides the raw signals for reliability decisions.", "AI interprets multi-signal condition data and ranks which asset needs attention first."),
    ("anomaly-detection", "Anomaly Detection", "Anomaly detection identifies data points that deviate significantly from expected behaviour.", "It surfaces emerging problems before they become failures.", "AI distinguishes meaningful anomalies from noise by considering operating context."),
    ("root-cause-analysis", "Root Cause Analysis (RCA)", "RCA is a structured process to find the underlying cause of a problem rather than its symptom.", "Fixing symptoms lets problems recur.", "Multivariable AI scores the contribution of interacting causes instead of chasing one variable at a time."),
    ("spc", "SPC (Statistical Process Control)", "SPC uses control charts to monitor process stability and detect variation beyond normal limits.", "It catches drift before defects are produced.", "AI extends SPC to multivariable processes where no single chart captures the interaction."),
    ("rag", "RAG (Retrieval-Augmented Generation)", "RAG grounds a language model's answer in retrieved documents so responses cite real enterprise evidence.", "It reduces hallucination and makes AI answers auditable.", "Harmony AI's Advanced-RAG retrieves ERP, quality and maintenance records before reasoning."),
    ("llm", "LLM (Large Language Model)", "An LLM is a model trained on large text corpora to understand and generate language.", "It makes enterprise knowledge accessible in natural language.", "Grounded in your data, an LLM becomes a decision assistant rather than a generic chatbot."),
    ("erp", "ERP (Enterprise Resource Planning)", "ERP integrates core business processes such as finance, procurement, production and inventory into one system.", "It is the financial and operational system of record.", "AI joins ERP cost data with shop-floor signals to connect operations to margin."),
    ("kpi", "KPI (Key Performance Indicator)", "A KPI is a measurable value that shows how effectively an objective is being achieved.", "It focuses attention and accountability.", "AI ensures KPIs reflect causal drivers rather than convenient proxies."),
]

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{term} in Manufacturing: Definition &amp; AI Impact | Harmony AI</title>
<meta name="description" content="{short} Learn what {term} means in manufacturing and how AI improves it.">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{site}/tools/glossary/{slug}.html">
<meta property="og:type" content="article">
<meta property="og:title" content="{term} in Manufacturing | Harmony AI">
<meta property="og:description" content="{short}">
<meta property="og:url" content="{site}/tools/glossary/{slug}.html">
<meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/assets/tools.css">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-GXFS7WLC4G"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-GXFS7WLC4G');</script>
<script type="application/ld+json">
{ld}
</script>
</head>
<body>
{nav}
<div class="hero">
  <span class="badge">Free Glossary &middot; {letter}</span>
  <h1>{term}</h1>
  <p>{short}</p>
</div>
<div class="wrap">
  <section class="card">
    <h2>Definition</h2>
    <p>{definition}</p>
    <h2>Why it matters in manufacturing</h2>
    <p>{why}</p>
    <h2>How AI improves it</h2>
    <p>{ai}</p>
  </section>
  <section class="card">
    <h2>Related free tools</h2>
    <div class="grid">
      <div class="tool-card"><h3>OEE Calculator</h3><p>Measure availability, performance and quality.</p><a class="btn" href="/tools/oee-calculator.html">Open &rarr;</a></div>
      <div class="tool-card"><h3>Cost Savings Calculator</h3><p>Size scrap, energy and inventory savings.</p><a class="btn" href="/tools/manufacturing-cost-savings-calculator.html">Open &rarr;</a></div>
      <div class="tool-card"><h3>AI Readiness Assessment</h3><p>Score your plant in two minutes.</p><a class="btn" href="/tools/ai-readiness-assessment.html">Open &rarr;</a></div>
    </div>
  </section>
  {cta}
  <section class="card">
    <strong>More terms</strong>
    <p><a href="/tools/glossary/">Browse the full manufacturing AI glossary &rarr;</a> &middot; <a href="/blog/">Read our articles &rarr;</a></p>
  </section>
  <p class="hashtags">#Manufacturing #ManufacturingAI #IndustrialAI #{tag} #Glossary #HarmonyAI</p>
</div>
{footer}
</body>
</html>
"""


def term_page(item) -> str:
    slug, term, definition, why, ai = item
    short = definition if len(definition) < 155 else definition[:152] + "..."
    ld = json.dumps({
        "@context": "https://schema.org", "@type": "DefinedTerm",
        "name": term, "description": definition,
        "inDefinedTermSet": {"@type": "DefinedTermSet", "name": "Manufacturing AI Glossary",
                             "url": f"{E.SITE}/tools/glossary/"},
        "url": f"{E.SITE}/tools/glossary/{slug}.html",
    }, indent=2, ensure_ascii=False)
    tag = re.sub(r"[^A-Za-z0-9]", "", term.split("(")[0])
    return PAGE.format(term=term, short=short, definition=definition, why=why, ai=ai,
                       slug=slug, site=E.SITE, og=E.CFG["og_image"], nav=BT.NAV,
                       footer=BT.FOOTER, cta=BT.cta_block(), ld=ld,
                       letter=term[0].upper(), tag=tag)


def build_index():
    built = []
    for item in TERMS:
        if (GLO / f"{item[0]}.html").exists():
            built.append(item)
    built.sort(key=lambda x: x[1].lower())
    links = "\n".join(f'<li><a href="/tools/glossary/{s}.html">{t}</a> &mdash; {d}</li>'
                      for s, t, d, _, _ in built)
    html = BT.head("Manufacturing AI Glossary | Harmony AI",
                   "A growing glossary of manufacturing, quality and industrial AI terms with plain definitions and how AI improves each one.",
                   "/tools/glossary/", None, None) + f"""
<div class="hero">
  <span class="badge">Free Glossary</span>
  <h1>Manufacturing AI Glossary</h1>
  <p>Plain-language definitions of the manufacturing, quality and AI terms that matter on the shop floor.</p>
</div>
<div class="wrap">
  <section class="card">
    <h2>Terms</h2>
    <ul class="clean">{links if links else '<li>Terms will appear here as they are published.</li>'}</ul>
  </section>
  {BT.cta_block()}
  <p class="hashtags">#Manufacturing #ManufacturingAI #IndustrialAI #Glossary #HarmonyAI</p>
</div>
{BT.FOOTER}
</body>
</html>
"""
    (GLO / "index.html").write_text(normalize_urls(html), encoding="utf-8")
    return len(built)


def publish_next_term() -> str | None:
    for item in TERMS:
        path = GLO / f"{item[0]}.html"
        if not path.exists():
            path.write_text(normalize_urls(term_page(item)), encoding="utf-8")
            build_index()
            return item[0]
    build_index()
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true")
    args = ap.parse_args()
    if args.init:
        print(f"glossary index rebuilt with {build_index()} terms")
        return 0
    slug = publish_next_term()
    print(f"published glossary term: {slug}" if slug else "glossary complete; index refreshed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
