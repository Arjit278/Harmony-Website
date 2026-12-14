#!/usr/bin/env python3
"""Build 40+ extra free calculators as backlink assets (idempotent).

Reuses build_tools.page() so every tool gets the same nav, JSON-LD,
FAQ schema, canonical URL and hashtag block as the original four tools.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_tools as BT  # noqa: E402
from urls import normalize_urls  # noqa: E402

JS_WRAP = """
function fmt(n){{
  if(!isFinite(n)) return '&mdash;';
  return Number(n).toLocaleString(undefined,{{maximumFractionDigits:2}});
}}
function calc(){{
  {assigns}
  const rows = (function(){{
    {formula}
  }})();
  const out = document.getElementById('out');
  out.style.display='block';
  out.innerHTML = '<div class="big">'+rows[0][1]+'</div><div class="sub">'+rows[0][0]+'</div>'+
    rows.slice(1).map(r=>'<div style="margin-top:8px;color:#cbd5e1;"><strong>'+r[0]+':</strong> '+r[1]+'</div>').join('');
}}
"""


def tool_page(t: dict) -> str:
    inputs_html = "".join(
        f'<label for="{i["id"]}">{i["label"]}</label>'
        f'<input type="number" id="{i["id"]}" step="any" value="{i["default"]}">'
        for i in t["inputs"])
    calc_html = f"""<section class="card">
  <h2>{t.get('calc_h2', 'Enter your data')}</h2>
  <div class="row">{inputs_html}</div>
  <button class="btn btn-teal" onclick="calc()" style="margin-top:18px;">Calculate</button>
  <div id="out" class="result" style="display:none;"></div>
  <p class="note">Results are estimates for planning. Verify against your own records before committing budget.</p>
</section>"""
    assigns = "\n  ".join(
        f'const {i["id"]} = parseFloat(document.getElementById("{i["id"]}").value)||0;'
        for i in t["inputs"])
    js = JS_WRAP.format(assigns=assigns, formula=t["formula"].strip())
    js += "\ncalc();\n"
    if t.get("custom_js"):
        js += t["custom_js"]
    html = BT.page(t["title"], t["desc"], f"/tools/{t['file']}", t["h1"], t["hero"],
                   calc_html, js, t["explain"], t["faqs"], t["hashtags"])
    (BT.TOOLS / t["file"]).write_text(normalize_urls(html), encoding="utf-8")
    return t["file"]


def E(file, title, desc, h1, hero, inputs, formula, explain, faqs, hashtags, calc_h2=None):
    return {"file": file, "title": title, "desc": desc, "h1": h1, "hero": hero,
            "inputs": inputs, "formula": formula, "explain": explain,
            "faqs": faqs, "hashtags": hashtags, "calc_h2": calc_h2}


MFG_FAQ = [
    ("Is this calculator free?", "Yes — free, no signup, and nothing is stored. Your numbers stay in your browser."),
    ("How accurate is the result?", "It applies the standard formula to the numbers you enter. Treat it as a sizing estimate and validate against plant records."),
]

TOOLS = [
    # ---------------- manufacturing / plant ----------------
    E("downtime-cost-calculator.html",
      "Free Downtime Cost Calculator for Manufacturing | Harmony AI",
      "Calculate the hourly and monthly cost of unplanned downtime from lost hours and operating rate. Free manufacturing downtime cost calculator.",
      "Free Downtime Cost Calculator",
      "Put a rupee figure on lost production hours — the number that decides whether a maintenance or AI project gets funded.",
      [{"id": "hours", "label": "Unplanned downtime hours / month", "default": 40},
       {"id": "rate", "label": "Cost of downtime per hour", "default": 5000}],
      "const total = hours * rate;\nreturn [['Cost per month', fmt(total)], ['Cost per year', fmt(total*12)], ['Cost per working day (÷22)', fmt(total/22)]];",
      """<section class="card"><h2>Why price downtime first</h2>
<p>Most plants underestimate downtime because the number is split across lost output, idle labour, late penalties and recovery overtime. Assigning one credible hourly rate — even a conservative one — changes the conversation: a ₹5,000/hour line losing 40 hours a month is a ₹24 lakh annual problem before any quality fallout.</p>
<p>Harmony AI uses this figure as the anchor for predictive-maintenance and multivariable diagnosis engagements: the first step is always sizing the loss honestly.</p></section>""",
      [("What rate should I use?", "Include lost contribution margin per hour, not just energy. If finance will not give you one, use conservative output value and note the assumption."),
       ("Does this include quality losses?", "No — downtime and scrap are separate. Use the scrap cost calculator for defect losses.")],
      "#DowntimeCost #ManufacturingAI #OEE #PredictiveMaintenance #PlantOperations #HarmonyAI"),

    E("scrap-cost-calculator.html",
      "Free Scrap Cost Calculator for Manufacturers | Harmony AI",
      "Calculate monthly and annual scrap cost from production volume, scrap rate and unit cost. Free manufacturing scrap and yield loss calculator.",
      "Free Scrap Cost Calculator",
      "Turn your scrap percentage into an annual rupee figure — the input every quality-improvement business case needs.",
      [{"id": "units", "label": "Units produced / month", "default": 10000},
       {"id": "pct", "label": "Scrap rate (%)", "default": 3},
       {"id": "unitCost", "label": "Cost per unit", "default": 150}],
      "const scrapUnits = units * pct / 100;\nconst cost = scrapUnits * unitCost;\nreturn [['Scrap cost / month', fmt(cost)], ['Scrap units / month', fmt(scrapUnits)], ['Scrap cost / year', fmt(cost*12)], ['Cost at 1% scrap', fmt(units*0.01*unitCost)]];",
      """<section class="card"><h2>From percentage to P&amp;L</h2>
<p>A 3% scrap rate sounds manageable until it is priced: 10,000 units at ₹150 with 3% scrap is ₹4.5 lakh a month — ₹54 lakh a year of pure material and conversion loss. The last row of the calculator shows what a one-point improvement is worth, which is usually the strongest argument for a defect-elimination project.</p>
<p>Harmony AI pairs this sizing with multivariable diagnosis: which combination of machine condition, batch quality and shift pattern actually drives the scrap, so the fix removes the cost instead of relocating it.</p></section>""",
      [("Is scrap the same as rework?", "No. Scrap is lost value; rework is recoverable at a cost. Price them separately."),
       ("What is a good scrap rate?", "It varies hugely by industry. What matters is the trend and the rupee value of moving it, not a generic benchmark.")],
      "#ScrapCost #QualityAnalytics #YieldImprovement #ManufacturingAI #CostReduction #HarmonyAI"),

    E("cycle-time-calculator.html",
      "Free Cycle Time Calculator for Production Lines | Harmony AI",
      "Calculate cycle time, units per hour and units per shift from total run time and output. Free production cycle time calculator.",
      "Free Cycle Time Calculator",
      "Measure true cycle time against takt and see how much capacity is hiding in the gap.",
      [{"id": "totalMin", "label": "Total run time (minutes)", "default": 480},
       {"id": "units", "label": "Units completed", "default": 400}],
      "const cycleSec = units > 0 ? (totalMin * 60) / units : 0;\nconst uph = cycleSec > 0 ? 3600 / cycleSec : 0;\nreturn [['Cycle time (seconds/unit)', fmt(cycleSec)], ['Units per hour', fmt(uph)], ['Units per 8-hour shift', fmt(uph*8)]];",
      """<section class="card"><h2>Why cycle time decides everything</h2>
<p>Cycle time is the heartbeat of a line. It sets takt compliance, determines how much a downtime hour costs, and exposes micro-stops that never show up in an OEE report alone. Measuring it honestly — including changeovers and short stops — is the first step of any capacity programme.</p>
<p>Compare the result with your takt time calculator. If cycle time exceeds takt, the order book is already telling you where investment belongs.</p></section>""",
      [("Should I include changeovers?", "For a true picture, yes — or measure run-mode cycle separately and track changeover as its own loss."),
       ("How does this relate to OEE?", "Cycle time feeds the performance factor of OEE: actual versus theoretical output.")],
      "#CycleTime #TaktTime #ManufacturingAI #LeanManufacturing #OEE #HarmonyAI"),

    E("takt-time-calculator.html",
      "Free Takt Time Calculator for Production Planning | Harmony AI",
      "Calculate takt time from available production time and customer demand. Free takt time calculator for lean manufacturing and planning.",
      "Free Takt Time Calculator",
      "Match the line to the customer's drumbeat — enter available time and demand to get takt in seconds.",
      [{"id": "availSec", "label": "Available production time (seconds)", "default": 27000},
       {"id": "demand", "label": "Customer demand (units)", "default": 600}],
      "const takt = demand > 0 ? availSec / demand : 0;\nreturn [['Takt time (seconds/unit)', fmt(takt)], ['Required units / hour', demand > 0 ? fmt(3600 / takt) : '&mdash;'], ['Required units / shift', fmt(demand)]];",
      """<section class="card"><h2>Takt: the customer's clock</h2>
<p>Takt time is available time divided by demand. It is not what the machine can do — it is what the order book requires. When actual cycle time runs below takt you have slack; above it, you have a promise you cannot keep without overtime or inventory.</p>
<p>The gap between takt and your measured cycle time is where capacity planning, balancing and AI-assisted scheduling earn their keep.</p></section>""",
      [("What time should I enter?", "Shift time minus breaks, planned maintenance and meetings — the time you can genuinely build."),
       ("What if takt changes daily?", "Recalculate per order mix; mixed-model lines often use a weighted average takt.")],
      "#TaktTime #LeanManufacturing #ProductionPlanning #ManufacturingAI #SmartFactory #HarmonyAI"),

    E("capacity-utilization-calculator.html",
      "Free Capacity Utilization Calculator | Harmony AI",
      "Calculate capacity utilization percentage from actual and maximum output. Free manufacturing capacity utilization calculator with benchmarks.",
      "Free Capacity Utilization Calculator",
      "See how much of your installed capacity actually converts to output — and what the gap is costing.",
      [{"id": "actual", "label": "Actual output (units)", "default": 8200},
       {"id": "maximum", "label": "Maximum theoretical output (units)", "default": 10000}],
      "const pct = maximum > 0 ? (actual / maximum) * 100 : 0;\nconst gap = maximum - actual;\nreturn [['Capacity utilization', fmt(pct)+'%'], ['Unused capacity (units)', fmt(gap)], ['Lost value at ₹100/unit', fmt(gap*100)]];",
      """<section class="card"><h2>Reading utilization honestly</h2>
<p>Utilization below 100% is not automatically bad — some slack absorbs demand spikes. But a persistent gap is either recoverable capacity (downtime, yield, scheduling) or a signal that the asset base is oversized. Only multivariable diagnosis can tell which.</p>
<p>Harmony AI connects utilization to its causes: which losses — micro-stops, changeovers, quality holds — compose the gap, and which of them can be removed this quarter.</p></section>""",
      [("What is a good utilization rate?", "For discrete manufacturing, sustained 85–90% with healthy OEE is typically stronger than 97% with constant firefighting."),
       ("Does this include planned downtime?", "Use the maximum output you could achieve with planned maintenance already scheduled.")],
      "#CapacityUtilization #ManufacturingAI #OEE #ProductionPlanning #PlantOperations #HarmonyAI"),

    E("first-pass-yield-calculator.html",
      "Free First Pass Yield (FPY) Calculator | Harmony AI",
      "Calculate first pass yield and defect rate from units produced and units passing first time. Free FPY calculator for quality teams.",
      "Free First Pass Yield Calculator",
      "Measure the share of units that pass without rework — the truest quality number on the floor.",
      [{"id": "produced", "label": "Units entering the process", "default": 5000},
       {"id": "passed", "label": "Units passing first time", "default": 4750}],
      "const fpy = produced > 0 ? (passed / produced) * 100 : 0;\nconst defects = produced - passed;\nreturn [['First pass yield', fmt(fpy)+'%'], ['Defect units', fmt(defects)], ['Defect rate', fmt(100-fpy)+'%'], ['Cost of defects at ₹150/unit', fmt(defects*150)]];",
      """<section class="card"><h2>Why FPY beats final yield</h2>
<p>Final yield hides rework loops. First pass yield counts only what passed without touch — so it exposes the real cost of poor quality: the labour, capacity and risk buried in second chances. Rolled across several processes it becomes RTY, the number Six Sigma teams trust.</p>
<p>When FPY moves, you need the cause, not the number: Harmony AI's contribution scoring ranks the variables — batch, machine, shift, program version — behind the escapes.</p></section>""",
      [("How is FPY different from OEE quality?", "They measure similar ideas; FPY is process-level and counts rework explicitly, OEE quality folds it into the line metric."),
       ("What is RTY?", "Rolled throughput yield: multiply the FPY of each step to get the yield of the whole route.")],
      "#FirstPassYield #QualityAnalytics #SixSigma #ManufacturingAI #DefectReduction #HarmonyAI"),

    E("mtbf-mttr-calculator.html",
      "Free MTBF and MTTR Calculator for Maintenance Teams | Harmony AI",
      "Calculate MTBF, MTTR and machine availability from operating hours, failures and repair time. Free reliability calculator.",
      "Free MTBF &amp; MTTR Calculator",
      "Get mean time between failures, mean time to repair and availability — the three numbers reliability engineering runs on.",
      [{"id": "opHours", "label": "Operating hours in period", "default": 720},
       {"id": "failures", "label": "Number of failures", "default": 6},
       {"id": "repairHours", "label": "Total repair hours", "default": 24}],
      "const mtbf = failures > 0 ? opHours / failures : 0;\nconst mttr = failures > 0 ? repairHours / failures : 0;\nconst avail = (mtbf + mttr) > 0 ? (mtbf / (mtbf + mttr)) * 100 : 0;\nreturn [['MTBF (hours)', fmt(mtbf)], ['MTTR (hours)', fmt(mttr)], ['Availability', fmt(avail)+'%'], ['Failure rate / 1000h', fmt(failures/opHours*1000)]];",
      """<section class="card"><h2>Reliability's core trio</h2>
<p>MTBF tells you how long the asset runs before failing; MTTR how long recovery takes; availability combines them. Together they size the prize for predictive maintenance: cutting MTTR through better diagnosis or extending MTBF through condition-based action both move availability directly into output.</p>
<p>Harmony AI reads the same failure history to rank contributing factors — lubrication, alignment, supplier batch, operating regime — before the next failure, not after.</p></section>""",
      [("What period should I use?", "A full maintenance cycle — typically 3–12 months — so early-life and random failures average out."),
       ("Should planned maintenance count as failure?", "No. MTBF counts functional failures only; planned stops belong in availability separately.")],
      "#MTBF #MTTR #ReliabilityEngineering #PredictiveMaintenance #MaintenanceAI #HarmonyAI"),

    E("inventory-turnover-calculator.html",
      "Free Inventory Turnover Calculator | Harmony AI",
      "Calculate inventory turnover ratio and days of inventory from COGS and average inventory. Free inventory turnover calculator for finance teams.",
      "Free Inventory Turnover Calculator",
      "See how many times inventory cycles per year and how many days of stock it ties up.",
      [{"id": "cogs", "label": "Cost of goods sold (annual)", "default": 12000000},
       {"id": "avgInv", "label": "Average inventory value", "default": 2000000}],
      "const turns = avgInv > 0 ? cogs / avgInv : 0;\nconst days = turns > 0 ? 365 / turns : 0;\nreturn [['Inventory turnover (×/year)', fmt(turns)], ['Days of inventory', fmt(days)], ['Working capital if turns +0.5', fmt(cogs / ((turns||1) + 0.5))], ['Capital released vs now', fmt(avgInv - cogs / ((turns||1) + 0.5))]];",
      """<section class="card"><h2>Turns as a working-capital lever</h2>
<p>Inventory turnover divides COGS by average inventory. Slow turns mean capital sitting on racks, storage cost accruing and obsolescence risk growing. A one-turn improvement on ₹2 crore average inventory can release significant working capital without a single price change.</p>
<p>Harmony AI links turns to the operating causes — forecast error, supplier lead time, excessive batch sizes — rather than treating it as a finance-only metric.</p></section>""",
      [("Which inventory value do I use?", "Average of opening and closing inventory for the period, ideally at cost."),
       ("Is higher always better?", "Not beyond a point — too few turns can mean stockouts. Compare within your industry and service model.")],
      "#InventoryTurnover #WorkingCapital #SupplyChainAI #ManufacturingFinance #HarmonyAI"),

    E("economic-order-quantity-calculator.html",
      "Free Economic Order Quantity (EOQ) Calculator | Harmony AI",
      "Calculate the economic order quantity that balances ordering and holding costs. Free EOQ calculator with annual ordering cost.",
      "Free Economic Order Quantity Calculator",
      "Find the order size that minimises total ordering and holding cost — the classic inventory formula, ready to use.",
      [{"id": "demand", "label": "Annual demand (units)", "default": 50000},
       {"id": "orderCost", "label": "Cost per order", "default": 250},
       {"id": "holding", "label": "Holding cost per unit / year", "default": 3}],
      "const eoq = (demand > 0 && holding > 0) ? Math.sqrt(2 * demand * orderCost / holding) : 0;\nconst orders = eoq > 0 ? demand / eoq : 0;\nreturn [['EOQ (units/order)', fmt(eoq)], ['Orders per year', fmt(orders)], ['Average inventory (EOQ/2)', fmt(eoq/2)], ['Total annual cost (approx)', fmt(Math.sqrt(2*demand*orderCost*holding) + demand*holding)]];",
      """<section class="card"><h2>Where EOQ helps — and where it does not</h2>
<p>EOQ is the square root of 2×demand×ordering cost÷ holding cost. It is the cheapest first cut at order sizing when demand is steady and costs are known. It ignores quantity discounts, supplier reliability and seasonality — real factors that AI-assisted planning handles by simulating them instead of assuming them away.</p>
<p>Use EOQ to challenge current order patterns; then let a multivariable model test it against lead-time variability and service targets.</p></section>""",
      [("What counts as ordering cost?", "Everything incurred to place an order: PO processing, receiving, inspection — not the unit price."),
       ("What is a realistic holding cost?", "Usually 15–30% of unit value per year: capital, storage, insurance, obsolescence.")],
      "#EOQ #InventoryManagement #SupplyChainAI #LeanManufacturing #WorkingCapital #HarmonyAI"),

    E("safety-stock-calculator.html",
      "Free Safety Stock Calculator for Inventory Planning | Harmony AI",
      "Calculate safety stock from demand and lead-time variability. Free safety stock calculator for supply chain and planning teams.",
      "Free Safety Stock Calculator",
      "Size the buffer that protects service level without burying working capital in the warehouse.",
      [{"id": "maxD", "label": "Maximum daily demand", "default": 120},
       {"id": "maxL", "label": "Maximum lead time (days)", "default": 10},
       {"id": "avgD", "label": "Average daily demand", "default": 90},
       {"id": "avgL", "label": "Average lead time (days)", "default": 7}],
      "const ss = Math.max(0, maxD * maxL - avgD * avgL);\nreturn [['Safety stock (units)', fmt(ss)], ['Cover vs average demand (days)', fmt(ss / (avgD || 1))], ['Buffer value at ₹200/unit', fmt(ss * 200)]];",
      """<section class="card"><h2>Buffer against what, exactly</h2>
<p>The average-method safety stock above uses worst-case minus expected demand and lead time — a practical first pass. Statistical methods using standard deviations and a service-level factor give a tighter number. Either way the trade-off is the same: every unit of buffer is working capital bought to survive variability you have not yet reduced.</p>
<p>Harmony AI attacks the variability itself: forecasting the drivers of demand and lead-time swings so the buffer can shrink without service dropping.</p></section>""",
      [("Which method is right?", "Average method for a quick bound; demand and lead-time standard deviation with a z-score for a service-level target."),
       ("Does safety stock include cycle stock?", "No — cycle stock covers demand between orders; safety stock covers uncertainty only.")],
      "#SafetyStock #SupplyChainAI #InventoryPlanning #DemandForecasting #LeanManufacturing #HarmonyAI"),

    E("reorder-point-calculator.html",
      "Free Reorder Point Calculator | Harmony AI",
      "Calculate the reorder point from average daily demand, lead time and safety stock. Free ROP calculator for procurement teams.",
      "Free Reorder Point Calculator",
      "Know the exact inventory level that should trigger the next order — before a stockout decides for you.",
      [{"id": "add", "label": "Average daily demand", "default": 90},
       {"id": "lead", "label": "Lead time (days)", "default": 7},
       {"id": "ss", "label": "Safety stock (units)", "default": 100}],
      "const rop = add * lead + ss;\nreturn [['Reorder point (units)', fmt(rop)], ['Demand during lead time', fmt(add * lead)], ['Total stock at trigger (incl. safety)', fmt(rop)], ['Days of cover at trigger', fmt(rop / (add || 1))]];",
      """<section class="card"><h2>Reorder point in one line</h2>
<p>ROP = average daily demand × lead time + safety stock. It is the simplest reliable inventory control: when on-hand hits the number, order. The accuracy depends entirely on the honesty of the three inputs — which is why lead-time variability belongs in the safety-stock calculation, not ignored.</p>
<p>When stockouts persist despite correct ROP math, the cause is usually supplier variance or forecast error — a multivariable problem, not an arithmetic one.</p></section>""",
      [("Should I use max or average demand?", "Average for demand during lead time; variability is already carried by safety stock."),
       ("How often should I recalculate?", "Monthly, or whenever supplier lead time or demand regime shifts.")],
      "#ReorderPoint #InventoryManagement #ProcurementAI #SupplyChainAI #StockControl #HarmonyAI"),

    E("labor-cost-per-unit-calculator.html",
      "Free Labor Cost per Unit Calculator | Harmony AI",
      "Calculate direct labour cost per unit from wage rate, crew size, shift hours and output. Free manufacturing labour cost calculator.",
      "Free Labor Cost per Unit Calculator",
      "Convert wages and output into the labour content of one unit — the number costing conversations turn on.",
      [{"id": "rate", "label": "Hourly labour rate (loaded)", "default": 250},
       {"id": "workers", "label": "Workers on the line", "default": 10},
       {"id": "hours", "label": "Hours per shift", "default": 8},
       {"id": "units", "label": "Units per shift", "default": 400}],
      "const daily = rate * workers * hours;\nconst perUnit = units > 0 ? daily / units : 0;\nreturn [['Labour cost / shift', fmt(daily)], ['Labour cost / unit', fmt(perUnit)], ['Labour cost / month (×26 shifts)', fmt(daily*26)], ['Cost if output +10%', fmt(daily / (units*1.1))]];",
      """<section class="card"><h2>Loaded rate, honest denominator</h2>
<p>Use the fully loaded rate — wages plus benefits and statutory cost — and units that actually shipped. The last row shows the leverage of a 10% output gain: labour cost per unit falls without touching a wage. That is the productivity argument for better scheduling, changeover reduction and AI-assisted planning.</p>
<p>Harmony AI treats labour as one contribution factor among many, so trade-offs between overtime, staffing and throughput are quantified rather than debated.</p></section>""",
      [("What is a loaded rate?", "Total employment cost divided by paid hours: salary, benefits, insurance, statutory contributions."),
       ("Should I include indirect labour?", "Separate direct and indirect; include only what scales with the unit for this calculation.")],
      "#LabourCost #ManufacturingFinance #CostReduction #ProductionPlanning #HarmonyAI"),

    E("energy-cost-per-unit-calculator.html",
      "Free Energy Cost per Unit Calculator | Harmony AI",
      "Calculate energy cost per unit from hourly kWh, tariff and units per day. Free manufacturing energy cost calculator.",
      "Free Energy Cost per Unit Calculator",
      "Put a rupee value on every kilowatt-hour baked into a unit — energy is a controllable cost, not weather.",
      [{"id": "kwh", "label": "Energy use per hour (kWh)", "default": 80},
       {"id": "tariff", "label": "Electricity tariff (₹/kWh)", "default": 8},
       {"id": "units", "label": "Units produced per day", "default": 500}],
      "const dayCost = kwh * tariff * 24;\nconst perUnit = units > 0 ? dayCost / units : 0;\nreturn [['Energy cost / day', fmt(dayCost)], ['Energy cost / unit', fmt(perUnit)], ['Energy cost / month', fmt(dayCost*30)], ['Annual energy cost', fmt(dayCost*365)]];",
      """<section class="card"><h2>Energy as a margin lever</h2>
<p>Energy per unit combines consumption intensity with tariff. Plants that measure it per unit — not per month — can see which product families and operating states are energy-hungry and shift load intelligently. Even a ₹0.50 per-unit reduction compounds quickly at volume.</p>
<p>Harmony AI correlates energy intensity with operating states — idle regimes, peak demand charges, equipment condition — so reductions come from smarter operation, not production cuts.</p></section>""",
      [("Should I include peak demand charges?", "If your tariff has them, allocate a share to the period; they can dominate the bill."),
       ("Why per unit instead of per month?", "Per unit survives volume changes and makes product-level decisions possible.")],
      "#EnergyCost #ManufacturingSustainability #CostReduction #SmartManufacturing #HarmonyAI"),

    E("changeover-savings-calculator.html",
      "Free Changeover Time Savings Calculator (SMED) | Harmony AI",
      "Calculate time and cost saved by reducing changeover time. Free SMED changeover reduction savings calculator for manufacturers.",
      "Free Changeover Savings Calculator",
      "Price a SMED project in seconds: fewer changeover minutes multiplied by frequency and hourly rate.",
      [{"id": "oldMin", "label": "Current changeover time (minutes)", "default": 90},
       {"id": "newMin", "label": "Target changeover time (minutes)", "default": 30},
       {"id": "perWeek", "label": "Changeovers per week", "default": 10},
       {"id": "hourRate", "label": "Line cost per hour", "default": 5000}],
      "const savedMin = Math.max(0, oldMin - newMin) * perWeek;\nconst savedHours = savedMin / 60;\nconst cost = savedHours * hourRate;\nreturn [['Time saved / week (hours)', fmt(savedHours)], ['Line cost saved / week', fmt(cost)], ['Saved / year (52 weeks)', fmt(cost*52)], ['Extra units possible / year (at 20/hr)', fmt(savedHours*52*20)]];",
      """<section class="card"><h2>The quiet capacity goldmine</h2>
<p>Changeovers consume capacity that nobody budgets: 90-minute changeovers ten times a week is 15 hours — almost two shifts — gone. Halving the time returns capacity without capital expenditure, which is why SMED remains the highest-ROI lean method in most plants.</p>
<p>Harmony AI adds sequencing intelligence on top: not just faster changeovers, but fewer of them, ordered by cost and constraint — a multivariable scheduling problem the calculator alone cannot solve.</p></section>""",
      [("Does this include lost output during changeover?", "The hourly line cost should already reflect lost contribution; use your own rate for honesty."),
       ("Is SMED only for factories?", "Any repeated setup — packaging lines, moulding, print runs — follows the same economics.")],
      "#SMED #ChangeoverReduction #LeanManufacturing #OEE #ManufacturingAI #HarmonyAI"),

    E("copq-calculator.html",
      "Free Cost of Poor Quality (COPQ) Calculator | Harmony AI",
      "Calculate cost of poor quality from internal failure, external failure and appraisal costs. Free COPQ calculator with percent of revenue.",
      "Free Cost of Poor Quality Calculator",
      "Add up the money poor quality already costs you — most estimates surprise the people who sign the budget.",
      [{"id": "internal", "label": "Internal failure cost (scrap, rework)", "default": 800000},
       {"id": "external", "label": "External failure cost (returns, warranty)", "default": 400000},
       {"id": "appraisal", "label": "Appraisal cost (inspection, testing)", "default": 300000},
       {"id": "revenue", "label": "Annual revenue", "default": 50000000}],
      "const copq = internal + external + appraisal;\nconst pct = revenue > 0 ? (copq / revenue) * 100 : 0;\nreturn [['Total COPQ (annual)', fmt(copq)], ['COPQ as % of revenue', fmt(pct)+'%'], ['COPQ / month', fmt(copq/12)], ['Value at 25% reduction', fmt(copq*0.25)]];",
      """<section class="card"><h2>The classic quality economics</h2>
<p>COPQ aggregates internal failures (scrap, rework), external failures (returns, warranty, reputation) and appraisal (inspection, testing). Studies often place it at 15–25% of revenue — money already lost, sitting in plain sight. Prevention costs less than any of the three categories it replaces.</p>
<p>Harmony AI's diagnosis layer moves spend from appraisal to prevention by finding the interacting causes of failure instead of inspecting them out at the end.</p></section>""",
      [("Should prevention cost be in COPQ?", "Traditional COPQ counts the three failure/appraisal categories; prevention is the investment that reduces them."),
       ("Why is external failure hard to price?", "Include returns, warranty and service visits; goodwill effects are real but usually excluded from the arithmetic.")],
      "#COPQ #QualityAnalytics #CostOfPoorQuality #SixSigma #ManufacturingAI #HarmonyAI"),

    E("ole-calculator.html",
      "Free Overall Labor Effectiveness (OLE) Calculator | Harmony AI",
      "Calculate Overall Labor Effectiveness from availability, performance and quality of the workforce. Free OLE calculator.",
      "Free Overall Labor Effectiveness Calculator",
      "Apply the OEE structure to your people: availability × performance × quality, in one number.",
      [{"id": "a", "label": "Availability (%)", "default": 85},
       {"id": "p", "label": "Performance (%)", "default": 90},
       {"id": "q", "label": "Quality (%)", "default": 95}],
      "const ole = (a/100) * (p/100) * (q/100) * 100;\nreturn [['Overall Labor Effectiveness', fmt(ole)+'%'], ['Largest loss: ' + (a<=p&&a<=q?'Availability':(p<=q?'Performance':'Quality')), fmt(Math.min(a,p,q))+'%'], ['Output if all factors = 95%', fmt(95*95*95/10000)+'%']];",
      """<section class="card"><h2>People metrics with the OEE discipline</h2>
<p>OLE applies the OEE multiplication to labour: are people available when scheduled, working at standard pace, and producing good output? The decomposition matters more than the single number — it separates training and scheduling losses from pace and quality losses, so interventions target the real constraint.</p>
<p>Paired with machine OEE, OLE shows whether the line is limited by assets or by the workforce system around them — a classic multivariable question.</p></section>""",
      [("How is OLE different from OEE?", "OLE measures labour contribution; OEE measures asset output. Running both exposes where the true constraint sits."),
       ("What is performance here?", "Actual units per labour hour versus standard, adjusted for authorised downtime.")],
      "#OLE #LaborProductivity #ManufacturingAI #WorkforceAnalytics #OEE #HarmonyAI"),

    # ---------------- finance / strategy ----------------
    E("break-even-point-calculator.html",
      "Free Break-Even Point Calculator | Harmony AI",
      "Calculate break-even units and revenue from fixed costs, price and variable cost. Free break-even analysis calculator for businesses.",
      "Free Break-Even Point Calculator",
      "How many units must sell before the business covers its costs? Get the answer in seconds.",
      [{"id": "fixed", "label": "Fixed costs (period)", "default": 500000},
       {"id": "price", "label": "Selling price / unit", "default": 1000},
       {"id": "vc", "label": "Variable cost / unit", "default": 600}],
      "const cm = price - vc;\nconst units = cm > 0 ? fixed / cm : 0;\nconst rev = units * price;\nreturn [['Break-even units', fmt(units)], ['Break-even revenue', fmt(rev)], ['Contribution margin / unit', fmt(cm)], ['Margin of safety at 1,500 units', fmt(1500 - units)]];",
      """<section class="card"><h2>The decision every business case needs</h2>
<p>Break-even is fixed costs divided by contribution margin per unit. It frames every pricing, automation and cost project: if a new line cannot reach break-even at realistic volume, no amount of efficiency will save it. The margin-of-safety row shows how much volume can fall before losses start.</p>
<p>Harmony AI models break-even against multivariable cost drivers — downtime, scrap, energy — so the path to covering fixed cost is a list of actions, not a hope.</p></section>""",
      [("What belongs in fixed costs?", "Rent, salaries, depreciation — costs that do not move with unit volume in the period."),
       ("What if price varies by channel?", "Run the calculator per channel, or use a blended realistic price.")],
      "#BreakEven #BusinessFinance #ContributionMargin #PricingStrategy #HarmonyAI"),

    E("contribution-margin-calculator.html",
      "Free Contribution Margin Calculator | Harmony AI",
      "Calculate contribution margin and contribution margin ratio from price and variable cost. Free contribution margin calculator.",
      "Free Contribution Margin Calculator",
      "See what each sale contributes toward fixed costs and profit — the number product decisions live on.",
      [{"id": "price", "label": "Selling price / unit", "default": 1000},
       {"id": "vc", "label": "Variable cost / unit", "default": 600}],
      "const cm = price - vc;\nconst ratio = price > 0 ? (cm / price) * 100 : 0;\nreturn [['Contribution margin / unit', fmt(cm)], ['Contribution margin ratio', fmt(ratio)+'%'], ['CM on 1,000 units', fmt(cm*1000)], ['Profit at 1,000 units & ₹3L fixed', fmt(cm*1000 - 300000)]];",
      """<section class="card"><h2>Rank products by contribution, not revenue</h2>
<p>Contribution margin is price minus variable cost. Two products with identical revenue can differ radically in contribution — and only the one that funds fixed costs deserves shelf space and engineering time. The ratio form lets you compare across price points.</p>
<p>Harmony AI rolls contribution up with downtime, yield and energy drivers so product decisions reflect true plant economics, not list-price illusion.</p></section>""",
      [("Which costs are variable?", "Materials, direct labour, commissions, energy per unit — anything that scales with volume."),
       ("Is contribution margin the same as gross margin?", "No — gross margin also deducts allocated fixed production costs.")],
      "#ContributionMargin #BusinessFinance #PricingStrategy #ProductProfitability #HarmonyAI"),

    E("markup-margin-calculator.html",
      "Free Markup vs Margin Calculator | Harmony AI",
      "Convert between markup and margin percentages from cost and price. Free markup vs margin converter for sales and finance teams.",
      "Free Markup vs Margin Converter",
      "The two most confused percentages in business — enter cost and price, get both correctly.",
      [{"id": "cost", "label": "Cost price", "default": 600},
       {"id": "price", "label": "Selling price", "default": 1000}],
      "const profit = price - cost;\nconst margin = price > 0 ? (profit / price) * 100 : 0;\nconst markup = cost > 0 ? (profit / cost) * 100 : 0;\nreturn [['Margin (on price)', fmt(margin)+'%'], ['Markup (on cost)', fmt(markup)+'%'], ['Profit / unit', fmt(profit)], ['Price for 40% margin', fmt(cost / 0.6)]];",
      """<section class="card"><h2>Margin is not markup</h2>
<p>Margin divides profit by price; markup divides it by cost. A 50% markup is only a 33% margin — a gap that has bankrupted more than one confident pricing decision. The third row flips the question: what price delivers your target margin from this cost?</p>
<p>Use this before any pricing or discount conversation; then let Harmony AI test how volume, mix and plant cost drivers change the answer.</p></section>""",
      [("Why do people mix them up?", "Both describe profit above cost, but on different bases. Always state which one you mean."),
       ("Which should I manage?", "Margin — it maps directly to revenue quality and survives discounting analysis.")],
      "#Markup #Margin #PricingStrategy #BusinessFinance #Profitability #HarmonyAI"),

    E("roi-calculator.html",
      "Free ROI Calculator for Business Projects | Harmony AI",
      "Calculate return on investment from gains and cost. Free ROI calculator for capital projects, AI initiatives and improvement programmes.",
      "Free ROI Calculator",
      "The universal scorecard: gain against cost, for any project from a robot to an AI platform.",
      [{"id": "gain", "label": "Total gain / benefit", "default": 1500000},
       {"id": "invest", "label": "Total investment / cost", "default": 1000000}],
      "const net = gain - invest;\nconst roi = invest > 0 ? (net / invest) * 100 : 0;\nreturn [['ROI', fmt(roi)+'%'], ['Net gain', fmt(net)], ['Benefit : cost ratio', invest > 0 ? fmt(gain/invest)+'×' : '&mdash;'], ['Payback factor', invest > 0 ? fmt(gain/invest) : '&mdash;']];",
      """<section class="card"><h2>ROI in context</h2>
<p>ROI is net gain over investment. It ranks projects but never decides alone: a 200% ROI on ₹10,000 matters less than 40% on ₹1 crore, and timing, risk and strategic fit change the verdict. Pair it with payback and NPV for a complete picture.</p>
<p>Harmony AI's improvement cases always show ROI against a measured baseline — not a vendor projection — so the number survives scrutiny.</p></section>""",
      [("What counts as a benefit?", "Measured cost reduction or incremental contribution — cash effects, not slideware."),
       ("Should benefits be discounted?", "For multi-year projects, yes — use the NPV calculator for that.")],
      "#ROI #BusinessCase #CapitalProjects #AIForBusiness #HarmonyAI"),

    E("npv-calculator.html",
      "Free Net Present Value (NPV) Calculator | Harmony AI",
      "Calculate NPV of an investment from initial cost, annual cash flow, discount rate and horizon. Free NPV calculator.",
      "Free Net Present Value Calculator",
      "Discount future cash flows to today's money and see whether the project actually creates value.",
      [{"id": "initial", "label": "Initial investment", "default": 1000000},
       {"id": "annual", "label": "Annual cash inflow", "default": 300000},
       {"id": "rate", "label": "Discount rate (%/year)", "default": 10},
       {"id": "years", "label": "Horizon (years)", "default": 5}],
      "let npv = -initial;\nconst r = rate / 100;\nconst n = Math.max(1, Math.round(years));\nfor (let t = 1; t <= n; t++) npv += annual / Math.pow(1 + r, t);\nconst total = annual * n;\nreturn [['NPV', fmt(npv)], ['Decision', npv > 0 ? 'Accept (positive NPV)' : 'Reject (negative NPV)'], ['Undiscounted total inflow', fmt(total)], ['Profitability index', initial > 0 ? fmt((npv + initial) / initial) + '×' : '&mdash;']];",
      """<section class="card"><h2>Why discounting matters</h2>
<p>₹3 lakh a year for five years is not ₹15 lakh of value today — money arriving later is worth less, and risk makes it worth less still. NPV applies the discount rate and subtracts the initial outlay; a positive result means the project beats the alternative use of capital at that rate.</p>
<p>Improvement programmes often look trivially attractive undiscounted; NPV keeps the analysis honest about timing.</p></section>""",
      [("What discount rate should I use?", "Your weighted cost of capital, or the return your money would earn elsewhere at similar risk."),
       ("What about uneven cash flows?", "Extend the loop per year with different inflows, or ask Harmony AI to model your actual schedule.")],
      "#NPV #BusinessFinance #CapitalBudgeting #InvestmentAnalysis #HarmonyAI"),

    E("payback-period-calculator.html",
      "Free Payback Period Calculator | Harmony AI",
      "Calculate how long an investment takes to pay back from annual cash flow. Free payback period calculator for project screening.",
      "Free Payback Period Calculator",
      "How many months until the project has returned your money — the screen most boards apply first.",
      [{"id": "initial", "label": "Initial investment", "default": 1000000},
       {"id": "annual", "label": "Annual cash inflow", "default": 250000}],
      "const years = annual > 0 ? initial / annual : Infinity;\nconst months = isFinite(years) ? years * 12 : Infinity;\nreturn [['Payback period', isFinite(months) ? fmt(months) + ' months' : 'Never'], ['Payback (years)', isFinite(years) ? fmt(years) + ' years' : '&mdash;'], ['Cash recovered in year 1', fmt(Math.min(initial, annual))], ['Remaining after year 1', fmt(Math.max(0, initial - annual))]];",
      """<section class="card"><h2>Fast, crude, useful</h2>
<p>Payback divides investment by annual cash inflow. It ignores the time value of money and everything after the payback point — yet it remains the most-used screen because it measures risk exposure: how long capital stays at stake. Use it to rank, NPV to decide.</p>
<p>Harmony AI cases present both: payback for the risk conversation, NPV for the value conversation.</p></section>""",
      [("What if cash flows vary?", "Accumulate month by month until cumulative flow covers the investment."),
       ("Is a shorter payback always better?", "Ceteris paribus yes, but a longer-lived higher-NPV project can still be superior.")],
      "#PaybackPeriod #InvestmentAnalysis #BusinessFinance #CapitalProjects #HarmonyAI"),

    E("profit-margin-calculator.html",
      "Free Profit Margin Calculator | Harmony AI",
      "Calculate profit margin percentage from revenue and cost. Free profit margin calculator with absolute profit and target price.",
      "Free Profit Margin Calculator",
      "Revenue minus cost, as a percentage and a rupee figure — with the price needed for your target margin.",
      [{"id": "revenue", "label": "Revenue", "default": 5000000},
       {"id": "cost", "label": "Total cost", "default": 3800000}],
      "const profit = revenue - cost;\nconst margin = revenue > 0 ? (profit / revenue) * 100 : 0;\nreturn [['Profit', fmt(profit)], ['Profit margin', fmt(margin)+'%'], ['Cost ratio', revenue > 0 ? fmt(cost/revenue*100)+'%' : '&mdash;'], ['Revenue for ₹10L profit at this margin', margin > 0 ? fmt(1000000 / (margin/100)) : '&mdash;']];",
      """<section class="card"><h2>Margin is the health check</h2>
<p>Profit margin converts the bottom line into a comparable rate. It survives volume comparisons, exposes pricing erosion and sets the target for every cost programme. The last row inverts it: the revenue needed to hit a profit goal at the current margin — useful for setting targets that are actually reachable.</p>
<p>Harmony AI decomposes margin movements into volume, mix, price and the plant cost drivers behind them, so a falling margin comes with a cause list attached.</p></section>""",
      [("Gross or net margin?", "This calculator takes any consistent pair — label your inputs. Gross uses production cost; net uses all costs."),
       ("Why does margin fall when revenue rises?", "Usually mix shift or discounting — exactly the multivariable pattern AI diagnosis is built for.")],
      "#ProfitMargin #BusinessFinance #Profitability #PricingStrategy #HarmonyAI"),

    E("cogs-calculator.html",
      "Free Cost of Goods Sold (COGS) Calculator | Harmony AI",
      "Calculate COGS from opening inventory, purchases and closing inventory. Free COGS calculator with gross profit.",
      "Free Cost of Goods Sold Calculator",
      "The inventory equation every accountant knows — and every operator should be able to run.",
      [{"id": "begin", "label": "Opening inventory", "default": 2000000},
       {"id": "purchases", "label": "Purchases during period", "default": 9000000},
       {"id": "end", "label": "Closing inventory", "default": 1800000}],
      "const cogs = begin + purchases - end;\nconst goods = begin + purchases;\nreturn [['COGS', fmt(cogs)], ['Cost of goods available', fmt(goods)], ['Closing as % of available', goods > 0 ? fmt(end/goods*100)+'%' : '&mdash;'], ['Gross profit at ₹15L revenue', fmt(1500000 - cogs)]];",
      """<section class="card"><h2>COGS drives everything downstream</h2>
<p>Opening inventory plus purchases minus closing inventory equals COGS. From it flow gross margin, pricing power and inventory turnover — which makes inventory accuracy a financial control, not just a warehouse concern. Unexplained COGS movement is often the first visible symptom of scrap, shrinkage or miscounted WIP.</p>
<p>Harmony AI reconciles COGS movement to operating causes: which lines, batches and losses moved the number.</p></section>""",
      [("Does COGS include overhead?", "In absorption costing yes; in variable costing only direct costs. State your convention."),
       ("Why does closing inventory matter?", "It defers cost into the next period — a small count error flips margin this period.")],
      "#COGS #BusinessFinance #InventoryAccounting #GrossProfit #ManufacturingFinance #HarmonyAI"),

    E("cagr-calculator.html",
      "Free CAGR Calculator (Compound Annual Growth Rate) | Harmony AI",
      "Calculate compound annual growth rate from start value, end value and years. Free CAGR calculator for business and investment analysis.",
      "Free CAGR Calculator",
      "Smooth any bumpy growth story into one comparable annual rate.",
      [{"id": "start", "label": "Starting value", "default": 1000000},
       {"id": "end", "label": "Ending value", "default": 2500000},
       {"id": "years", "label": "Years", "default": 4}],
      "const cagr = (start > 0 && end > 0 && years > 0) ? (Math.pow(end / start, 1 / years) - 1) * 100 : 0;\nreturn [['CAGR', fmt(cagr)+'%'], ['Total growth', start > 0 ? fmt((end/start - 1)*100)+'%' : '&mdash;'], ['Doubling time (rule of 72)', cagr > 0 ? fmt(72 / cagr) + ' years' : '&mdash;'], ['Value at same rate in ' + (years+2) + ' yrs', fmt(end * Math.pow(1 + cagr/100, 2))]];",
      """<section class="card"><h2>The comparable growth number</h2>
<p>CAGR answers: what constant annual rate turns start into end over the period? It strips out year-to-year volatility so two very different journeys can be compared honestly. It also ignores path risk — a -40% year inside a positive CAGR still happened — so pair it with the actual series when making decisions.</p>
<p>Use CAGR to benchmark product lines, markets and improvement programmes against each other.</p></section>""",
      [("Why not average the yearly rates?", "Arithmetic mean of yearly growth overstates compound results; CAGR is geometric by construction."),
       ("Can CAGR be negative?", "Yes — when the ending value is below the start.")],
      "#CAGR #GrowthRate #BusinessFinance #FinancialAnalysis #HarmonyAI"),

    E("cost-plus-pricing-calculator.html",
      "Free Cost-Plus Pricing Calculator | Harmony AI",
      "Calculate selling price from unit cost and target margin percentage. Free cost-plus pricing calculator for manufacturers.",
      "Free Cost-Plus Pricing Calculator",
      "Turn unit cost and target margin into a defensible price — before sales discounts it away.",
      [{"id": "unitCost", "label": "Unit cost", "default": 600},
       {"id": "targetMargin", "label": "Target margin (%)", "default": 30}],
      "const price = (1 - targetMargin / 100) > 0 ? unitCost / (1 - targetMargin / 100) : 0;\nconst profit = price - unitCost;\nreturn [['Selling price', fmt(price)], ['Profit / unit', fmt(profit)], ['Actual margin check', price > 0 ? fmt(profit/price*100)+'%' : '&mdash;'], ['Price at 40% margin', fmt(unitCost / 0.6)]];",
      """<section class="card"><h2>Cost-plus, done correctly</h2>
<p>Cost-plus pricing divides unit cost by one minus the target margin — not cost times one plus markup. The distinction is the markup-vs-margin trap in pricing form. The check row confirms the realised margin equals the target.</p>
<p>The weakness of cost-plus is that it ignores what the market will pay and what competitors cost. Harmony AI pairs cost floors with market and competitor intelligence so price sits where margin and demand both hold.</p></section>""",
      [("Is cost-plus a good strategy?", "It guarantees margin coverage but can price you out of a market. Use it as a floor, then test upward against demand."),
       ("Which cost should I use?", "Fully loaded unit cost — materials, labour and allocated conversion cost.")],
      "#CostPlusPricing #PricingStrategy #Profitability #ManufacturingFinance #HarmonyAI"),

    E("working-capital-calculator.html",
      "Free Working Capital Calculator | Harmony AI",
      "Calculate net working capital and current ratio from current assets and current liabilities. Free working capital calculator.",
      "Free Working Capital Calculator",
      "The fuel in the tank: how much short-term cash the business actually has to run.",
      [{"id": "ca", "label": "Current assets", "default": 4000000},
       {"id": "cl", "label": "Current liabilities", "default": 2500000}],
      "const wc = ca - cl;\nconst ratio = cl > 0 ? ca / cl : 0;\nreturn [['Net working capital', fmt(wc)], ['Current ratio', fmt(ratio) + '×'], ['Surplus / (gap) at 1.5× target', fmt(ca - cl * 1.5)], ['Current assets needed for 1.5×', fmt(cl * 1.5)]];",
      """<section class="card"><h2>Liquidity in one subtraction</h2>
<p>Current assets minus current liabilities is net working capital; the current ratio divides them. Both describe the ability to pay near-term obligations while funding operations. In manufacturing most working capital is trapped in inventory and receivables — which makes the operating levers (turns, DSO, batch size) the real liquidity strategy.</p>
<p>Harmony AI traces which operating decisions are holding cash hostage and sizes the release from fixing them.</p></section>""",
      [("What is a healthy current ratio?", "Often 1.2–2.0 depending on industry; below 1.0 signals short-term pressure."),
       ("Can working capital be too high?", "Yes — excess inventory and slow receivables inflate it while cash sits idle.")],
      "#WorkingCapital #Liquidity #BusinessFinance #CashFlow #HarmonyAI"),

    E("dso-calculator.html",
      "Free Days Sales Outstanding (DSO) Calculator | Harmony AI",
      "Calculate DSO from accounts receivable and credit sales. Free days sales outstanding calculator for finance teams.",
      "Free DSO Calculator",
      "How many days your customers take to pay — and what speeding them up is worth in cash.",
      [{"id": "ar", "label": "Accounts receivable", "default": 3000000},
       {"id": "creditSales", "label": "Credit sales (period)", "default": 36000000}],
      "const dso = creditSales > 0 ? (ar / creditSales) * 365 : 0;\nconst daily = creditSales / 365;\nreturn [['DSO (days)', fmt(dso)], ['Daily credit sales', fmt(daily)], ['Cash if DSO cut by 5 days', fmt(daily * 5)], ['Annual financing cost saved @10% on that', fmt(daily * 5 * 0.10)]];",
      """<section class="card"><h2>Receivables are a loan to your customer</h2>
<p>DSO measures how long invoices outstanding sit before cash arrives. Every day cut frees working capital outright — the calculator shows the rupee value of a five-day improvement and the financing cost it removes. In B2B manufacturing, DSO often exceeds inventory days as a cash drain.</p>
<p>Harmony AI links DSO to its causes: dispute patterns, billing errors, customer segments — so collections effort targets the accounts that actually move the number.</p></section>""",
      [("Which sales figure do I use?", "Credit sales for the same period as the receivables balance."),
       ("Should I exclude disputed invoices?", "Track them separately — they distort DSO while remaining real cash risk.")],
      "#DSO #AccountsReceivable #WorkingCapital #CashFlow #BusinessFinance #HarmonyAI"),

    E("em-calculator.html",
      "Free Loan EMI Calculator for Business Loans | Harmony AI",
      "Calculate monthly EMI, total interest and total payable on a business loan. Free EMI calculator for equipment and working capital loans.",
      "Free Loan EMI Calculator",
      "Equipment loan or working capital line — see the monthly commitment before signing.",
      [{"id": "principal", "label": "Loan amount", "default": 5000000},
       {"id": "rate", "label": "Interest rate (% p.a.)", "default": 9},
       {"id": "years", "label": "Tenure (years)", "default": 10}],
      "const r = rate / 1200;\nconst n = years * 12;\nconst emi = (r > 0 && n > 0) ? principal * r * Math.pow(1 + r, n) / (Math.pow(1 + r, n) - 1) : (n > 0 ? principal / n : 0);\nconst total = emi * n;\nreturn [['Monthly EMI', fmt(emi)], ['Total interest', fmt(total - principal)], ['Total payable', fmt(total)], ['Annual outgo', fmt(emi * 12)]];",
      """<section class="card"><h2>The real cost of borrowing</h2>
<p>EMI converts principal, rate and tenure into one monthly number. The interest row is the eye-opener: at 9% over ten years, interest is a substantial share of total payable. Compare the annual outgo against the return the financed asset generates — if the equipment cannot cover its own EMI plus operating cost, the financing is the project's constraint.</p>
<p>Harmony AI models loan service against cash-flow scenarios so the leverage stays survivable in a bad quarter, not just a good one.</p></section>""",
      [("Is EMI fixed throughout?", "For fixed-rate loans yes; floating rates reprice — stress-test at a higher rate."),
       ("Should I include processing fees?", "Add them to the effective cost; they raise the real rate above the headline.")],
      "#EMI #BusinessLoan #EquipmentFinance #CashFlow #BusinessFinance #HarmonyAI"),

    E("gst-calculator.html",
      "Free GST Calculator for Indian Business | Harmony AI",
      "Calculate GST amount, total price and inclusive-of-GST price. Free GST calculator for intra-state and business pricing in India.",
      "Free GST Calculator",
      "Add GST to a price or extract it from a tax-inclusive one — both directions, instantly.",
      [{"id": "amount", "label": "Amount (₹)", "default": 10000},
       {"id": "gst", "label": "GST rate (%)", "default": 18}],
      "const tax = amount * gst / 100;\nconst total = amount + tax;\nconst incl = amount / (1 + gst / 100);\nreturn [['GST amount', '₹' + fmt(tax)], ['Total (GST added)', '₹' + fmt(total)], ['If price is GST-inclusive: base', '₹' + fmt(incl)], ['If price is GST-inclusive: tax', '₹' + fmt(amount - incl)]];",
      """<section class="card"><h2>Both directions of GST</h2>
<p>Forward: add the rate to a base price. Reverse: extract the tax from a tax-inclusive figure — the calculation sellers need when a quoted price already contains GST. The two answers differ, and mixing them up is a common pricing error in quotations.</p>
<p>Keep this beside your pricing calculators; Harmony AI handles GST-aware margin analysis for product and channel decisions.</p></section>""",
      [("Which GST rate applies?", "0/5/12/18/28 depending on goods and services — confirm with your tariff classification."),
       ("Does this handle CGST/SGST split?", "The total tax is the same; split equally for intra-state supply, or use IGST for inter-state.")],
      "#GST #IndiaBusiness #PricingStrategy #BusinessFinance #TaxCalculator #HarmonyAI"),

    E("compound-interest-calculator.html",
      "Free Compound Interest Calculator | Harmony AI",
      "Calculate compound interest and future value from principal, rate, years and compounding frequency. Free compound interest calculator.",
      "Free Compound Interest Calculator",
      "See what steady growth becomes — principal, rate, compounding, result.",
      [{"id": "principal", "label": "Principal", "default": 100000},
       {"id": "rate", "label": "Annual rate (%)", "default": 7},
       {"id": "years", "label": "Years", "default": 5},
       {"id": "freq", "label": "Compounds per year", "default": 4}],
      "const r = rate / 100;\nconst n = Math.max(1, freq);\nconst amount = principal * Math.pow(1 + r / n, n * years);\nconst interest = amount - principal;\nreturn [['Future value', fmt(amount)], ['Compound interest earned', fmt(interest)], ['Effective annual rate', fmt((Math.pow(1 + r/n, n) - 1) * 100) + '%'], ['Simple interest for comparison', fmt(principal * r * years)]];",
      """<section class="card"><h2>Compounding, quantified</h2>
<p>Compound interest earns interest on interest; the effective annual rate row shows what more frequent compounding adds over the nominal rate. The simple-interest comparison makes the gap visible — the difference is exactly why long-horizon decisions (capacity investment, IP leasing vs capex) must be modelled, not eyeballed.</p></section>""",
      [("What does 'compounds per year' mean?", "Quarterly is 4, monthly 12, continuous approximations use higher n."),
       ("How does this relate to NPV?", "Same mathematics run backwards — discounting divides instead of multiplies.")],
      "#CompoundInterest #BusinessFinance #FinancialLiteracy #InvestmentAnalysis #HarmonyAI"),

    E("discount-calculator.html",
      "Free Discount Calculator for Sales Teams | Harmony AI",
      "Calculate discounted price and savings from original price and discount percentage. Free discount calculator for business pricing.",
      "Free Discount Calculator",
      "Two prices, one decision: what the customer pays and what you give away.",
      [{"id": "original", "label": "Original price", "default": 2000},
       {"id": "discount", "label": "Discount (%)", "default": 25}],
      "const saved = original * discount / 100;\nconst price = original - saved;\nreturn [['Discounted price', fmt(price)], ['You give away', fmt(saved)], ['Profit if cost is 60% of original', fmt(price - original * 0.6)], ['Discount affordable at 20% margin', fmt(original * 0.8)]];",
      """<section class="card"><h2>Discounting has a floor</h2>
<p>The third row is the discipline: with cost at 60% of the original price, a 25% discount may still clear a 20% margin — or not. Discount decisions made on instinct routinely cross the margin floor; making the floor explicit keeps sales generous and the business solvent.</p>
<p>Harmony AI connects discounting to volume response and plant cost drivers, so the trade is priced like an engineering decision.</p></section>""",
      [("Is this off-list price the same as margin?", "No — check the margin after discount with the markup-margin calculator."),
       ("Should discounts be tiered?", "Volume tiers usually beat blanket discounts — model each tier separately.")],
      "#Discount #PricingStrategy #SalesEnablement #Profitability #BusinessFinance #HarmonyAI"),

    E("customer-lifetime-value-calculator.html",
      "Free Customer Lifetime Value (CLV) Calculator | Harmony AI",
      "Calculate customer lifetime value from purchase value, frequency, lifespan and margin. Free CLV calculator for B2B and B2C.",
      "Free Customer Lifetime Value Calculator",
      "What one customer is worth across their whole relationship — the number that sets acquisition budgets.",
      [{"id": "purchase", "label": "Average purchase value", "default": 2500},
       {"id": "freq", "label": "Purchases per year", "default": 4},
       {"id": "years", "label": "Relationship years", "default": 3},
       {"id": "margin", "label": "Gross margin (%)", "default": 30}],
      "const revenue = purchase * freq * years;\nconst clv = revenue * margin / 100;\nreturn [['Customer lifetime revenue', fmt(revenue)], ['Customer lifetime value (profit)', fmt(clv)], ['Max acquisition cost @ 33% of CLV', fmt(clv / 3)], ['CLV : CAC if CAC = ₹2,000', fmt(clv / 2000) + '×']];",
      """<section class="card"><h2>CLV sets the acquisition ceiling</h2>
<p>Lifetime revenue times margin gives lifetime profit. The acquisition-cost rows apply the practical rule: spend no more than about a third of CLV to win the customer, and keep CLV-to-acquisition-cost above 3×. When acquisition economics look impossible, the fix is often margin or retention — not a cheaper ad.</p>
<p>Harmony AI ties CLV to product mix and service cost, so segments are ranked by the profit they actually carry.</p></section>""",
      [("Why use margin not revenue?", "CLV must be comparable to acquisition cost, which is spent in cash — profit basis keeps the ratio honest."),
       ("What about churn?", "Relationship years already embeds churn expectation; refresh it as retention data arrives.")],
      "#CLV #CustomerLifetimeValue #MarketingFinance #BusinessStrategy #HarmonyAI"),

    # ---------------- AI / productivity ----------------
    E("ai-cost-savings-calculator.html",
      "Free AI Cost Savings Calculator for Business | Harmony AI",
      "Calculate monthly and annual savings from automating repetitive work with AI. Free AI savings calculator with payback period.",
      "Free AI Cost Savings Calculator",
      "Put a rupee figure on the hours AI could return to your team — then see the payback.",
      [{"id": "hours", "label": "Hours / week on repetitive tasks", "default": 10},
       {"id": "rate", "label": "Loaded hourly cost", "default": 500},
       {"id": "auto", "label": "Share automatable (%)", "default": 40},
       {"id": "toolCost", "label": "AI tool cost / month", "default": 5000}],
      "const weekly = hours * rate * auto / 100;\nconst monthly = weekly * 4.33;\nconst net = monthly - toolCost;\nreturn [['Gross savings / month', fmt(monthly)], ['Net savings / month', fmt(net)], ['Net savings / year', fmt(net * 12)], ['Tool cost as % of gross savings', monthly > 0 ? fmt(toolCost / monthly * 100) + '%' : '&mdash;']];",
      """<section class="card"><h2>Sizing AI honestly</h2>
<p>The conservative input is the automatable share — 30–50% of repetitive knowledge work is a defensible starting band, not 90%. Net savings subtract the tool cost, and the ratio row keeps vendor pricing in frame. If the tool costs more than a third of gross savings, renegotiate or narrow the scope.</p>
<p>Harmony AI applies the same discipline to manufacturing decisions: one grounded use case with measured hours beats a transformation deck with none.</p></section>""",
      [("What tasks count as repetitive?", "Reporting, data extraction, first-draft correspondence, reconciliation, status summarisation — anything with a repeatable pattern."),
       ("Should I count redeployed hours as savings?", "Only if they are freed for higher-value work or reduce overtime — otherwise it is capacity, not cash.")],
      "#AISavings #AIForBusiness #Automation #Productivity #ROI #HarmonyAI"),

    E("llm-token-cost-calculator.html",
      "Free LLM Token Cost Calculator (ChatGPT, Gemini, Claude APIs) | Harmony AI",
      "Calculate monthly LLM API cost from input and output token volumes and per-million pricing. Free token cost calculator for ChatGPT, Gemini and Claude.",
      "Free LLM Token Cost Calculator",
      "Model the API bill behind every AI feature: tokens in, tokens out, price per million, monthly total.",
      [{"id": "inM", "label": "Input tokens / month (millions)", "default": 5},
       {"id": "outM", "label": "Output tokens / month (millions)", "default": 1},
       {"id": "inPrice", "label": "Input price (₹ per 1M tokens)", "default": 13},
       {"id": "outPrice", "label": "Output price (₹ per 1M tokens)", "default": 52}],
      "const cost = inM * inPrice + outM * outPrice;\nreturn [['Monthly API cost', '₹' + fmt(cost)], ['Annual API cost', '₹' + fmt(cost * 12)], ['Input share', cost > 0 ? fmt(inM * inPrice / cost * 100) + '%' : '&mdash;'], ['Cost at 50% token reduction', '₹' + fmt(cost * 0.5)]];",
      """<section class="card"><h2>The token economy</h2>
<p>LLM APIs price per million tokens: input (your prompt and context) and output (the model's reply). Output is typically 3–4× the input price, which is why bloated prompts and unbounded generations dominate the bill. The last row shows the prize for prompt and caching discipline — halving tokens halves the cost.</p>
<p>Default prices approximate common frontier-model tiers in INR; enter your provider's actual rate for a contractual number.</p></section>""",
      [("What is a token?", "Roughly ¾ of an English word — or about 4 characters. Most token counters report both."),
       ("Why is output more expensive?", "Generation runs the full model per token; input is processed once into the context state.")],
      "#LLM #TokenCost #ChatGPT #Gemini #ClaudeAI #AICost #HarmonyAI"),

    E("ai-roi-calculator.html",
      "Free AI ROI Calculator for Enterprise Projects | Harmony AI",
      "Calculate AI project ROI, net benefit and payback from investment, annual savings and running cost. Free AI ROI calculator.",
      "Free AI ROI Calculator",
      "The business case every AI initiative must survive: investment in, benefits and running cost out.",
      [{"id": "invest", "label": "One-time investment", "default": 500000},
       {"id": "savings", "label": "Annual gross benefit", "default": 4000000},
       {"id": "run", "label": "Annual running cost", "default": 500000}],
      "const net = savings - run;\nconst roi = invest > 0 ? (net / invest) * 100 : 0;\nconst payback = net > 0 ? invest / net : Infinity;\nreturn [['Net annual benefit', fmt(net)], ['Year-1 ROI', fmt(roi) + '%'], ['Payback period', isFinite(payback) ? fmt(payback * 12) + ' months' : 'Never'], ['3-year net value', fmt(net * 3 - invest)]];",
      """<section class="card"><h2>AI projects are ordinary investments</h2>
<p>The same arithmetic as any capital project — investment, recurring benefit, recurring cost — plus the honest running line: licences, integration, model costs, governance. Year-1 ROI and payback answer the board; the three-year value answers the strategist. An AI project that only works on a slide deck fails this calculator first.</p>
<p>Harmony AI cases are built to clear this bar against measured baselines: downtime, scrap and margin moved, not activity metrics.</p></section>""",
      [("What belongs in investment?", "Integration, data preparation, change management and licences up-front — not just the model fee."),
       ("How do I estimate savings?", "Start from the sized loss (downtime, scrap, hours) using the dedicated calculators on this site.")],
      "#AIRoi #AIForBusiness #EnterpriseAI #BusinessCase #ROI #HarmonyAI"),

    E("automation-roi-calculator.html",
      "Free Automation ROI Calculator | Harmony AI",
      "Calculate automation payback and ROI from investment and monthly savings. Free manufacturing and office automation ROI calculator.",
      "Free Automation ROI Calculator",
      "Robot, workflow or AI agent — the payback question is the same. Answer it before you buy.",
      [{"id": "invest", "label": "Automation investment", "default": 800000},
       {"id": "monthly", "label": "Monthly savings", "default": 75000},
       {"id": "months", "label": "Evaluation horizon (months)", "default": 24}],
      "const payback = monthly > 0 ? invest / monthly : Infinity;\nconst savings = monthly * months;\nconst roi = invest > 0 ? (savings - invest) / invest * 100 : 0;\nreturn [['Payback period', isFinite(payback) ? fmt(payback) + ' months' : 'Never'], ['Savings in horizon', fmt(savings)], ['ROI over horizon', fmt(roi) + '%'], ['Monthly savings needed for 12-mo payback', fmt(invest / 12)]];",
      """<section class="card"><h2>Sizing automation before the vendor deck</h2>
<p>Payback divides investment by monthly savings; the last row reverse-engineers the savings a 12-month payback requires — a useful reality check against optimistic benefit claims. Automation that only pays at full labour elimination is fragile; automation that pays on downtime, error and throughput gains is robust.</p>
<p>Harmony AI prioritises automation candidates by contribution score, so the first project attacks the biggest interacting constraint, not the easiest one.</p></section>""",
      [("What counts as savings?", "Avoided cost plus freed capacity actually converted to value — overtime avoided, output added, errors prevented."),
       ("Should I include maintenance of the automation?", "Yes — fold it into the monthly savings net figure.")],
      "#Automation #ROI #ManufacturingAI #BusinessCase #CostReduction #HarmonyAI"),

    E("token-estimator.html",
      "Free AI Token Estimator (ChatGPT, Gemini, Claude) | Harmony AI",
      "Estimate token count from character count before calling an LLM API. Free token estimator for prompt engineering and AI cost planning.",
      "Free AI Token Estimator",
      "Paste a character count, get a token estimate — the first habit of cost-aware prompt engineering.",
      [{"id": "chars", "label": "Characters in your prompt / text", "default": 4000}],
      "const tokens = chars / 4;\nconst words = chars / 6;\nreturn [['Estimated tokens', fmt(tokens)], ['Estimated words', fmt(words)], ['Cost at ₹13 / 1M input tokens', '₹' + fmt(tokens / 1000000 * 13)], ['Context share of 128K window', fmt(tokens / 128000 * 100) + '%']];",
      """<section class="card"><h2>Why characters÷4 works</h2>
<p>English text averages roughly four characters per token — a reliable planning rule before exact counts matter. Long system prompts, pasted documents and few-shot examples dominate token volume, which is why context size is the first thing to audit when an AI bill surprises you.</p>
<p>For precision, most providers publish tokenizers; this estimator is for sizing, budgeting and trimming decisions.</p></section>""",
      [("Is the ratio exact?", "No — code, tables and non-English text tokenize less efficiently; treat ±20% as normal."),
       ("How do I cut tokens?", "Trim examples, dedupe context, send references instead of full documents — grounding beats bulk.")],
      "#TokenEstimator #PromptEngineering #ChatGPT #Gemini #ClaudeAI #AITools #HarmonyAI"),

    E("supplier-scorecard-calculator.html",
      "Free Supplier Scorecard Calculator | Harmony AI",
      "Score suppliers on quality, delivery, price and service with weighted criteria. Free supplier scorecard template calculator.",
      "Free Supplier Scorecard Calculator",
      "Score each supplier 1–5 on quality, delivery, price and service — weighted into one comparable number.",
      [{"id": "quality", "label": "Quality score (1-5)", "default": 4},
       {"id": "delivery", "label": "Delivery score (1-5)", "default": 3},
       {"id": "price", "label": "Price score (1-5)", "default": 4},
       {"id": "service", "label": "Service score (1-5)", "default": 4}],
      "const score = quality * 0.30 + delivery * 0.30 + price * 0.25 + service * 0.15;\nlet band = score >= 4.5 ? 'Preferred' : score >= 3.5 ? 'Approved' : score >= 2.5 ? 'Conditional' : 'At risk';\nreturn [['Weighted score', fmt(score) + ' / 5'], ['Rating band', band], ['Weakest dimension', (quality<=delivery&&quality<=price&&quality<=service)?'Quality':(delivery<=price&&delivery<=service)?'Delivery':(price<=service?'Price':'Service')], ['Score if all 4s', '4.00 / 5']];",
      """<section class="card"><h2>Weighting is the strategy</h2>
<p>The weights (30/30/25/15 quality-delivery-price-service) encode what you value; change them to match your risk profile — safety-critical parts deserve heavier quality weight, commodity inputs heavier price. The weakest-dimension row tells each supplier conversation where to start.</p>
<p>Harmony AI feeds these scores into multivariable risk analysis: how supplier performance interacts with downtime, yield and schedule adherence on your lines.</p></section>""",
      [("Who assigns the 1-5 scores?", "Incoming quality, on-time delivery records and buyer judgement — publish the rubric so scores are consistent."),
       ("How often to rescore?", "Monthly for critical suppliers, quarterly for the rest.")],
      "#SupplierScorecard #ProcurementAI #SupplyChainAI #QualityManagement #VendorManagement #HarmonyAI"),

    E("production-capacity-calculator.html",
      "Free Production Capacity Calculator | Harmony AI",
      "Calculate monthly production capacity from machines, hours, days and cycle time. Free manufacturing capacity calculator.",
      "Free Production Capacity Calculator",
      "Machines × hours × days ÷ cycle time — the capacity truth behind every delivery promise.",
      [{"id": "machines", "label": "Number of machines / lines", "default": 10},
       {"id": "hours", "label": "Hours per day", "default": 16},
       {"id": "days", "label": "Days per month", "default": 25},
       {"id": "cycleMin", "label": "Cycle time (minutes/unit)", "default": 4}],
      "const perMachineMonth = cycleMin > 0 ? (hours * 60 / cycleMin) * days : 0;\nconst total = perMachineMonth * machines;\nreturn [['Monthly capacity (units)', fmt(total)], ['Per machine / month', fmt(perMachineMonth)], ['Daily capacity', fmt(perMachineMonth * machines / days)], ['At 85% utilization', fmt(total * 0.85)]];",
      """<section class="card"><h2>Theoretical vs achievable</h2>
<p>The raw number is theoretical; the 85% row is the planning number for most discrete plants once changeovers, minor stops and yield losses are honest. Comparing this capacity to takt-based demand tells you immediately whether the constraint is sales or the floor.</p>
<p>Harmony AI then decomposes the gap between theoretical and actual into ranked losses — the multivariable diagnosis that tells you which one to fund fixing first.</p></section>""",
      [("Should I use 2-shift or 16-hour days?", "Use your real pattern; include weekend capacity only if you actually run it."),
       ("Where do changeovers go?", "Either lengthen effective cycle time or reduce available hours — pick one and be consistent.")],
      "#CapacityPlanning #ProductionPlanning #ManufacturingAI #OEE #SmartFactory #HarmonyAI"),

    E("control-limit-calculator.html",
      "Free Control Limit Calculator (UCL/LCL) | Harmony AI",
      "Calculate upper and lower control limits from process mean and standard deviation. Free control chart limits calculator.",
      "Free Control Limit Calculator",
      "Mean ± 3σ — the control limits that separate normal variation from a signal worth acting on.",
      [{"id": "mean", "label": "Process mean", "default": 10},
       {"id": "sigma", "label": "Standard deviation (σ)", "default": 0.1}],
      "const ucl = mean + 3 * sigma;\nconst lcl = mean - 3 * sigma;\nreturn [['Upper control limit (UCL)', fmt(ucl)], ['Lower control limit (LCL)', fmt(lcl)], ['Process span (6σ)', fmt(6 * sigma)], ['±1σ band', fmt(mean - sigma) + ' to ' + fmt(mean + sigma)]];",
      """<section class="card"><h2>Variation, bounded</h2>
<p>Control limits at mean ± 3σ capture 99.7% of natural variation. Points outside the limits — or non-random patterns inside them — signal a special cause worth investigating. The mistake most teams make is reacting to points inside the limits: that is the noise the process was always going to make.</p>
<p>Harmony AI reads control signals in context: when a point breaches, it retrieves the surrounding records and ranks what changed — the multivariable follow-up a chart cannot do alone.</p></section>""",
      [("Which sigma should I use?", "The within-subgroup sigma from your control chart, not the long-term overall sigma."),
       ("Do limits move?", "They should be recalculated after a proven process change — never adjusted to hide drift.")],
      "#ControlChart #SPC #QualityAnalytics #SixSigma #ManufacturingAI #HarmonyAI"),

    E("inventory-carrying-cost-calculator.html",
      "Free Inventory Carrying Cost Calculator | Harmony AI",
      "Calculate annual inventory carrying cost from average inventory and carrying cost percentage. Free carrying cost calculator.",
      "Free Inventory Carrying Cost Calculator",
      "What sitting on the rack actually costs per year — capital, storage, insurance and shrink combined.",
      [{"id": "avgInv", "label": "Average inventory value", "default": 2000000},
       {"id": "pct", "label": "Carrying cost (% per year)", "default": 22}],
      "const annual = avgInv * pct / 100;\nreturn [['Carrying cost / year', fmt(annual)], ['Carrying cost / month', fmt(annual / 12)], ['Daily carrying cost', fmt(annual / 365)], ['Cost of 30 extra days of stock', fmt(avgInv * (30/365) * pct / 100)]];",
      """<section class="card"><h2>The cost of holding</h2>
<p>Carrying cost typically runs 15–30% of inventory value per year: cost of capital, storage, insurance, obsolescence and shrink. It is invisible on the balance sheet line — which is why excess stock feels free until you price it. The last row shows what a month of extra cover costs: a direct input to batch-size and safety-stock decisions.</p>
<p>Harmony AI balances carrying cost against ordering cost, stockout risk and supplier economics — the full multivariable inventory problem.</p></section>""",
      [("What rate should I use?", "20–25% is a common default; finance should confirm the capital component at minimum."),
       ("Is this the same as holding cost in EOQ?", "Yes — the same annual per-unit cost, expressed here as a percentage of value.")],
      "#InventoryCost #WorkingCapital #SupplyChainAI #LeanManufacturing #BusinessFinance #HarmonyAI"),

    E("hours-saved-by-ai-calculator.html",
      "Free Hours Saved by AI Calculator | Harmony AI",
      "Calculate weekly and annual hours saved by AI-assisted work with cost equivalent. Free AI time savings calculator for teams.",
      "Free Hours Saved by AI Calculator",
      "Tasks × minutes × AI speed-up — the time case for AI, converted into hours and rupees.",
      [{"id": "tasks", "label": "Repetitive tasks / week", "default": 50},
       {"id": "minutes", "label": "Minutes per task (manual)", "default": 12},
       {"id": "cut", "label": "Time cut with AI (%)", "default": 50},
       {"id": "rate", "label": "Loaded hourly cost", "default": 500}],
      "const manualHrs = tasks * minutes / 60;\nconst savedHrs = manualHrs * cut / 100;\nreturn [['Manual hours / week', fmt(manualHrs)], ['Hours saved / week', fmt(savedHrs)], ['Hours saved / year', fmt(savedHrs * 52)], ['Cost equivalent / year', fmt(savedHrs * 52 * rate)]];",
      """<section class="card"><h2>Grounding the productivity claim</h2>
<p>AI time-savings claims fail when they assume 100% replacement of judgement work. This calculator forces the inputs: task frequency, realistic minutes and a defensible cut percentage. At 50% cut on 50 weekly tasks of 12 minutes, the team regains over five hours a week — enough to matter, modest enough to be believable.</p>
<p>Harmony AI goes further: it is not a writing assistant but a decision system, so the savings land on analysis cycles and incident response, not just typing.</p></section>""",
      [("What cut percentage is realistic?", "40–60% for drafting, extraction and summarisation; lower for judgement-heavy review."),
       ("What do we do with saved hours?", "The value only materialises if redeployed — name the higher-value work before you claim the saving.")],
      "#AITimeSavings #AIProductivity #ChatGPT #Automation #Productivity #HarmonyAI"),
]


def all_entries() -> list[tuple[str, str, str]]:
    entries = []
    for t in (BT.OEE, BT.PM, BT.COST, BT.AIQ):
        entries.append((t["file"], t["h1"], t["desc"]))
    for t in TOOLS:
        entries.append((t["file"], t["h1"], t["desc"]))
    return entries


def build_full_hub() -> int:
    """Rebuild ONLY /tools/index.html with every calculator linked.

    The daily pipeline must call this instead of ``build_tools.main()`` -
    build_tools only knows the original four calculators, so using it silently
    dropped 44 tools from the hub on every run.
    """
    entries = all_entries()
    BT.build_hub(entries)
    print(f"built tools hub with {len(entries)} calculators")
    return len(entries)


def main() -> None:
    built = [tool_page(t) for t in TOOLS]
    build_full_hub()
    built.append("index.html")
    print(f"built {len(built)} pages ({len(TOOLS)} new calculators + hub)")


if __name__ == "__main__":
    main()
