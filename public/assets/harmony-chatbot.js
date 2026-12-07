/**
 * Harmony Chatbot — site Q&A, page deep-links, visitor guidance, contact capture.
 * Loaded on every public page via /assets/harmony-chatbot.js
 */
(function () {
  if (window.__harmonyChatbotLoaded) return;
  window.__harmonyChatbotLoaded = true;

  var ORIGIN = "https://harmony-business-ai.xyz";
  var LS_KEY = "harmony_chat_visitor_v1";
  var LS_LEADS = "harmony_chat_leads_v1";
  var LS_HINT = "harmony_chat_contact_hint_v1";
  var LS_CONV = "harmony_chat_conversations_v1";
  var CONTACT_ASKED = 3;
  var CONTACT_AFTER_MS = 45000;
  var DEMO_FORM =
    "https://docs.google.com/forms/d/e/1FAIpQLScDPAnafbjqIb-4659NdFbC9OBV90hA-cdjxNyNRvmEryZTQg/viewform";
  var LIVE_FULL = "https://harmony-business-intelligence.streamlit.app/";
  var LIVE_BASIC = "https://harmony-business-intelligence-basic.streamlit.app/";

  function uid() {
    try {
      return (
        (crypto.randomUUID && crypto.randomUUID()) ||
        "v-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10)
      );
    } catch (e) {
      return "v-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
    }
  }

  function getVisitor() {
    var v = null;
    try {
      v = JSON.parse(localStorage.getItem(LS_KEY) || "null");
    } catch (e) {}
    if (!v) {
      v = {
        id: uid(),
        firstSeen: new Date().toISOString(),
        lastSeen: v && v.lastSeen ? v.lastSeen : new Date().toISOString(),
        page: location.pathname,
        contact: null,
        contactType: null,
        contactAt: null,
        exchanges: 0,
        guided: []
      };
      try {
        localStorage.setItem(LS_KEY, JSON.stringify(v));
      } catch (e) {}
    }
    v.lastSeen = new Date().toISOString();
    v.page = location.pathname;
    try {
      localStorage.setItem(LS_KEY, JSON.stringify(v));
    } catch (e) {}
    return v;
  }

  function saveVisitor(v) {
    try {
      localStorage.setItem(LS_KEY, JSON.stringify(v));
    } catch (e) {}
  }

  function addLead(payload) {
    try {
      var list = JSON.parse(localStorage.getItem(LS_LEADS) || "[]");
      list.push(payload);
      if (list.length > 50) list = list.slice(-50);
      localStorage.setItem(LS_LEADS, JSON.stringify(list));
    } catch (e) {}
    // Optional server hook — ignore failures on static hosting
    try {
      if (navigator.sendBeacon) {
        navigator.sendBeacon(
          ORIGIN + "/api/chat-lead",
          new Blob([JSON.stringify(payload)], { type: "application/json" })
        );
      }
    } catch (e) {}
  }

  function loadConv() {
    try {
      var c = JSON.parse(localStorage.getItem(LS_CONV) || "null");
      if (c && c.visitorId) return c;
    } catch (e) {}
    return { visitorId: null, messages: [], updatedAt: null };
  }

  function saveConv(conv) {
    try {
      conv.updatedAt = new Date().toISOString();
      localStorage.setItem(LS_CONV, JSON.stringify(conv));
    } catch (e) {}
  }

  function logExchange(role, text, meta) {
    var conv = loadConv();
    conv.visitorId = visitor.id;
    conv.messages.push({
      role: role,
      text: text,
      at: new Date().toISOString(),
      page: location.pathname,
      meta: meta || null
    });
    // keep last 200 messages locally
    if (conv.messages.length > 200) conv.messages = conv.messages.slice(-200);
    saveConv(conv);
  }

  var visitor = getVisitor();
  var conversation = loadConv();
  if (!conversation.visitorId) {
    conversation.visitorId = visitor.id;
    saveConv(conversation);
  }

  /* ---------- Knowledge base (site Q&A + deep links) ---------- */
  var PAGES = [
    { path: "/", title: "Home", desc: "Harmony Business AI for manufacturing", kw: "home homepage main" },
    { path: "/about", title: "About", desc: "Harmony Systems Worldwide, founder, IP", kw: "about company founder arjit who" },
    { path: "/blog/", title: "Blog", desc: "Insights on industrial AI and BI", kw: "blog articles insights news" },
    { path: "/tools/", title: "Free Tools", desc: "40+ free calculators", kw: "tools calculators free" },
    { path: "/try-live", title: "Try Live", desc: "Launch live demo", kw: "try demo live" },
    { path: "/support", title: "Support", desc: "Cloud URL, ZDR, contact", kw: "support help contact phone whatsapp" },
    { path: "/privacy", title: "Privacy", desc: "Privacy & security", kw: "privacy data gdpr security" },
    { path: "/terms", title: "Terms", desc: "Terms & pricing plans", kw: "terms conditions legal" },
    { path: "/refund", title: "Refund", desc: "Refund policy", kw: "refund money back cancellation" },
    { path: "/healwave", title: "HealWave", desc: "Environmental engagement", kw: "healwave environment sustainability" },
    { path: "/tools/glossary/", title: "Glossary", desc: "Manufacturing AI terms", kw: "glossary dictionary definitions" }
  ];

  var TOOLS = [
    { path: "/tools/oee-calculator", title: "OEE Calculator", kw: "oee overall equipment effectiveness availability performance quality" },
    { path: "/tools/predictive-maintenance-roi-calculator", title: "Predictive Maintenance ROI", kw: "predictive maintenance roi pm" },
    { path: "/tools/manufacturing-cost-savings-calculator", title: "Manufacturing Cost Savings", kw: "cost savings scrap energy inventory manufacturing" },
    { path: "/tools/ai-readiness-assessment", title: "AI Readiness Assessment", kw: "ai readiness assessment plant score" },
    { path: "/tools/downtime-cost-calculator", title: "Downtime Cost", kw: "downtime cost unplanned stoppage" },
    { path: "/tools/scrap-cost-calculator", title: "Scrap Cost", kw: "scrap cost waste yield" },
    { path: "/tools/cycle-time-calculator", title: "Cycle Time", kw: "cycle time production line" },
    { path: "/tools/takt-time-calculator", title: "Takt Time", kw: "takt lean planning" },
    { path: "/tools/capacity-utilization-calculator", title: "Capacity Utilization", kw: "capacity utilization" },
    { path: "/tools/first-pass-yield-calculator", title: "First Pass Yield", kw: "fpy first pass yield quality" },
    { path: "/tools/mtbf-mttr-calculator", title: "MTBF MTTR", kw: "mtbf mttr reliability maintenance" },
    { path: "/tools/roi-calculator", title: "ROI Calculator", kw: "roi return investment" },
    { path: "/tools/npv-calculator", title: "NPV Calculator", kw: "npv net present value" },
    { path: "/tools/payback-period-calculator", title: "Payback Period", kw: "payback period" },
    { path: "/tools/ai-roi-calculator", title: "AI ROI Calculator", kw: "ai roi enterprise project" },
    { path: "/tools/ai-cost-savings-calculator", title: "AI Cost Savings", kw: "ai cost savings automation hours" },
    { path: "/tools/automation-roi-calculator", title: "Automation ROI", kw: "automation roi" },
    { path: "/tools/inventory-turnover-calculator", title: "Inventory Turnover", kw: "inventory turnover" },
    { path: "/tools/safety-stock-calculator", title: "Safety Stock", kw: "safety stock inventory" },
    { path: "/tools/reorder-point-calculator", title: "Reorder Point", kw: "reorder point rop" },
    { path: "/tools/economic-order-quantity-calculator", title: "EOQ", kw: "eoq economic order quantity" },
    { path: "/tools/gst-calculator", title: "GST Calculator", kw: "gst tax india" },
    { path: "/tools/working-capital-calculator", title: "Working Capital", kw: "working capital current ratio" },
    { path: "/tools/profit-margin-calculator", title: "Profit Margin", kw: "profit margin percentage" },
    { path: "/tools/llm-token-cost-calculator", title: "LLM Token Cost", kw: "llm token cost chatgpt gemini claude api" },
    { path: "/tools/token-estimator", title: "Token Estimator", kw: "token estimator prompts" },
    { path: "/tools/index.html", title: "All Free Tools", kw: "all tools list calculators", pathAlt: "/tools/" }
  ];

  var BLOGS = [
    { path: "/blog/what-is-business-ai-2026", title: "What is Business AI?", kw: "what is business ai guide 2026" },
    { path: "/blog/ai-solutions-manufacturing", title: "Industrial AI Solutions", kw: "industrial ai solutions manufacturing" },
    { path: "/blog/ai-vs-traditional-bi", title: "AI vs Traditional BI", kw: "ai vs traditional bi business intelligence" },
    { path: "/blog/ai-business-analysis-platform-india", title: "AI Business Analysis Platform", kw: "product market financial analysis india" },
    { path: "/blog/ai-demand-forecasting-supply-chain", title: "AI Demand Forecasting", kw: "demand forecasting supply chain" },
    { path: "/blog/best-bi-platforms-india", title: "Best BI Platforms India", kw: "best bi platforms india comparison" },
    { path: "/blog/arjits-theory-multivariable-problem-solving", title: "Arjit's Theory", kw: "arjit theory multivariable problem solving matrix" },
    { path: "/blog/advanced-rag-vs-generic-gpt-enterprise", title: "Advanced-RAG vs GPT", kw: "rag gpt chatbot enterprise accuracy" },
    { path: "/blog/six-sigma-toc-fmea-vs-multivariable-ai", title: "Six Sigma TOC FMEA vs AI", kw: "six sigma toc fmea" },
    { path: "/blog/ai-manufacturing-cost-reduction", title: "AI Cost Reduction", kw: "manufacturing cost reduction" },
    { path: "/blog/predictive-maintenance-roi-manufacturing", title: "Predictive Maintenance ROI", kw: "predictive maintenance roi article" },
    { path: "/blog/ai-manufacturing-business-growth-2026", title: "AI Business Growth 2026", kw: "growth revenue manufacturing ai" },
    { path: "/blog/smart-factory-ai-india-guide", title: "Smart Factory AI India", kw: "smart factory industry 4.0 india" },
    { path: "/blog/ai-for-oee-improvement-in-manufacturing", title: "AI for OEE", kw: "oee improvement ai" },
    { path: "/blog/ai-for-manufacturing-business", title: "AI for Manufacturing", kw: "ai manufacturing plant leaders" },
    { path: "/blog/manufacturing-business-intelligence", title: "Manufacturing BI", kw: "manufacturing business intelligence" },
    { path: "/blog/ai-manufacturing-analytics", title: "AI Manufacturing Analytics", kw: "manufacturing analytics" },
    { path: "/blog/agentic-ai-manufacturing-use-cases", title: "Agentic AI Manufacturing", kw: "agentic ai agents manufacturing" },
    { path: "/blog/business-intelligence-ai-agent", title: "BI AI Agent", kw: "business intelligence ai agent" },
    { path: "/blog/industry-5-0-vs-industry-4-0", title: "Industry 5.0 vs 4.0", kw: "industry 5.0 4.0" },
    { path: "/blog/ai-quality-control-manufacturing", title: "AI Quality Control", kw: "quality control vision defect" },
    { path: "/blog/digital-twin-manufacturing-guide", title: "Digital Twin Guide", kw: "digital twin" },
    { path: "/blog/predictive-vs-preventive-maintenance", title: "Predictive vs Preventive", kw: "predictive vs preventive maintenance" },
    { path: "/blog/best-ai-tools-2026", title: "Best AI Tools 2026", kw: "chatgpt gemini claude tools list" },
    { path: "/blog/", title: "All Blog Posts", kw: "all blog articles list" }
  ];

  var GLOSSARY = [
    { path: "/tools/glossary/oee", title: "OEE", kw: "oee definition" },
    { path: "/tools/glossary/mtbf", title: "MTBF", kw: "mtbf definition" },
    { path: "/tools/glossary/mttr", title: "MTTR", kw: "mttr definition" },
    { path: "/tools/glossary/fmea", title: "FMEA", kw: "fmea definition" },
    { path: "/tools/glossary/mes", title: "MES", kw: "mes definition" },
    { path: "/tools/glossary/cmms", title: "CMMS", kw: "cmms definition" },
    { path: "/tools/glossary/scada", title: "SCADA", kw: "scada definition" },
    { path: "/tools/glossary/tpm", title: "TPM", kw: "tpm definition" },
    { path: "/tools/glossary/digital-twin", title: "Digital Twin", kw: "digital twin definition" },
    { path: "/tools/glossary/industry-4-0", title: "Industry 4.0", kw: "industry 4.0 definition" },
    { path: "/tools/glossary/", title: "Glossary Index", kw: "glossary index" }
  ];

  function abs(path) {
    if (!path) return ORIGIN + "/";
    if (/^https?:\/\//i.test(path)) return path;
    if (path.charAt(0) !== "/") path = "/" + path;
    return ORIGIN + path;
  }

  function hrefFor(path) {
    if (!path) return "/";
    if (/^https?:\/\//i.test(path)) return path;
    // Keep same-origin navigation when possible (works on preview/local too)
    if (path.charAt(0) !== "/") path = "/" + path;
    return path;
  }

  /* Rule-based answers */
  var RULES = [
    {
      id: "greet",
      test: /^(hi|hello|hey|namaste|good (morning|evening|afternoon))\b/i,
      answer: function () {
        return {
          text: "Hello! I'm **Harmony Assistant**. I can answer questions about Harmony Business AI, open the right page for you, and help you get started.\n\nWhat would you like to do?",
          chips: ["What is Harmony?", "Try live demo", "Free tools", "Contact sales"],
          links: [
            { label: "Home", href: "/" },
            { label: "About", href: "/about" }
          ]
        };
      }
    },
    {
      id: "what",
      test: /what (is|are)|tell me about|explain|harmony (ai|business)|business ai\b|about harmony/i,
      answer: function () {
        return {
          text:
            "**Harmony AI** (also called Harmony Business AI / Harmony Business Intelligence) is an AI-native business intelligence platform from **Harmony Systems Worldwide, Inc.** (Gurugram, India).\n\nIt connects machine, quality, ERP and market data, then diagnoses problems with a **multivariable matrix framework** (Arjit's Theory) and ranks causes by contribution to profit.",
          chips: ["Request free demo", "How does pricing work?", "Free tools", "Who founded Harmony?"],
          links: [
            { label: "About Harmony AI", href: "/about" },
            { label: "Request Free Demo", href: DEMO_FORM, external: true },
            { label: "Basic Live Demo", href: LIVE_BASIC, external: true },
            { label: "Try Live Now", href: "/try-live" },
            { label: "Home", href: "/" }
          ]
        };
      }
    },
    {
      id: "founder",
      test: /founder|who (made|built|owns|created)|arjit|harmony systems|company|located|address|gurugram|india hq/i,
      answer: function () {
        return {
          text:
            "**Harmony Systems Worldwide, Inc.** is based in **Gurugram, India**.\n\n- **Founder:** Arjit Chand\n- **Email:** info@harmony-business-ai.xyz\n- **Phone:** +91-9818368339 / +91-9560300666\n- **WhatsApp:** +91-9818368339\n\nIP is filed under IPI India for Arjit's Theory – The Art of Problem Solving™.",
          chips: ["Open support page", "Pricing plans", "Request demo"],
          links: [
            { label: "About", href: "/about" },
            { label: "Support", href: "/support" }
          ]
        };
      }
    },
    {
      id: "pricing",
      test: /price|pricing|cost (of|for)|subscription|plan|how much|charge|billing|silver|gold|platinum|euro|inr|gst/i,
      answer: function () {
        return {
          text:
            "**Harmony subscription plans** (taxes extra; INR follows euro rate on purchase date):\n\n- **Entry:** from ~€20 (₹2,073.66++) monthly/annual\n- **Annual:** €223.68 (₹24,883.94++) + GST\n- **Harmony-Gold:** €313 + GST (₹33,812++)\n- **Harmony-Platinum:** €385 + GST (₹41,525.42++)\n\nFree tools and the live demo need no payment. Enterprise analyses & IP leasing are via Support.",
          chips: ["Refund policy", "Try live demo", "Talk to sales"],
          links: [
            { label: "Terms & Pricing", href: "/terms" },
            { label: "Refund Policy", href: "/refund" },
            { label: "Support", href: "/support" }
          ]
        };
      }
    },
    {
      id: "refund",
      test: /refund|money back|cancel(lation)?|cancel my|chargeback/i,
      answer: function () {
        return {
          text:
            "**Refund policy:** requests accepted **within 5 days** of purchase on official sales channels only.\n\n- Renewals are non-refundable\n- Misuse/policy violations void eligibility\n- Approved refunds process in **5–10 business days**\n- Contact: contact@harmony-business-ai.xyz",
          chips: ["Pricing plans", "Contact support"],
          links: [
            { label: "Full Refund Policy", href: "/refund" },
            { label: "Support", href: "/support" }
          ]
        };
      }
    },
    {
      id: "privacy",
      test: /privacy|data (retention|security|training)|zdr|gdpr|confidential|my data|secure/i,
      answer: function () {
        return {
          text:
            "Harmony uses **Zero Data Retention (ZDR)**:\n\n- Files processed in encrypted session memory, purged after analysis\n- Customer data is **not** used to train external models\n- Built for CFO/COO/plant leadership data sovereignty\n\nRead the full Privacy & Security policy for details.",
          chips: ["Open support", "What is Harmony?"],
          links: [
            { label: "Privacy Policy", href: "/privacy" },
            { label: "Support / ZDR", href: "/support" }
          ]
        };
      }
    },
    {
      id: "demo_basic",
      test: /basic (live|demo|app)|lightweight demo|harmony-business-intelligence-basic|simple demo/i,
      answer: function () {
        return {
          text:
            "Open the **Basic Live Demo** (lightweight Streamlit app) or switch to the full live system.",
          chips: ["Full live system", "Request free demo", "Free tools"],
          links: [
            { label: "Open Basic Live Demo", href: LIVE_BASIC, external: true },
            { label: "Open Full Live System", href: LIVE_FULL, external: true },
            { label: "Try Live Page", href: "/try-live" },
            { label: "Request Free Demo", href: DEMO_FORM, external: true }
          ]
        };
      }
    },
    {
      id: "demo",
      test: /free demo|request demo|book demo|schedule demo|demo form|google form|try|demo|live|launch|start using|open (the )?(app|system)|streamlit/i,
      answer: function () {
        return {
          text:
            "Request a **free demo** via the form (best for follow-up), or open the live apps now:\n\n- **Basic Live Demo** — lighter Streamlit app\n- **Full Live System** — full Business Intelligence workspace\n\nI'll also keep your chat answers on this device if you share contact details below.",
          chips: ["Open basic demo", "Free tools", "Save my email", "What is Harmony?"],
          links: [
            { label: "Request Free Demo (Form)", href: DEMO_FORM, external: true },
            { label: "Open Basic Live Demo", href: LIVE_BASIC, external: true },
            { label: "Open Full Live System", href: LIVE_FULL, external: true },
            { label: "Try Live Page", href: "/try-live" },
            { label: "Support", href: "/support" }
          ],
          offerCapture: !visitor.contact
        };
      }
    },
    {
      id: "contact",
      test: /contact|phone|call|whatsapp|email|support|help|talk to|sales|number|reach you/i,
      answer: function () {
        return {
          text:
            "Reach the Harmony team:\n\n- **Email:** info@harmony-business-ai.xyz · contact@harmony-business-ai.xyz\n- **Call:** +91-9560300666 · +91-9818368339\n- **WhatsApp:** +91-9818368339\n\nI can also save your number or email so the team can follow up.",
          chips: ["Save my email", "Save my phone", "Request free demo"],
          links: [
            { label: "Support Center", href: "/support" },
            { label: "Request Free Demo", href: DEMO_FORM, external: true },
            { label: "WhatsApp", href: "https://wa.me/919818368339", external: true }
          ],
          offerCapture: true
        };
      }
    },
    {
      id: "tools",
      test: /tool|calculator|free (tool|calc)|oee|roi|npv|takt|cycle time|mtbf|readiness|forecast/i,
      answer: function () {
        return {
          text:
            "We have **40+ free calculators** — no signup:\n\n- **OEE**, downtime, scrap, takt, cycle time\n- **Predictive maintenance ROI**, AI ROI, payback\n- **Inventory**, safety stock, EOQ, GST\n- **AI readiness** & AI cost savings\n\nOpen the Tools hub or jump to a specific calculator.",
          chips: ["OEE calculator", "AI readiness", "All tools"],
          links: [
            { label: "All Free Tools", href: "/tools/" },
            { label: "OEE Calculator", href: "/tools/oee-calculator" },
            { label: "AI Readiness Assessment", href: "/tools/ai-readiness-assessment" },
            { label: "Predictive Maintenance ROI", href: "/tools/predictive-maintenance-roi-calculator" }
          ]
        };
      }
    },
    {
      id: "oee_tool",
      test: /oee calculator|calculate oee|overall equipment effectiveness calculator/i,
      answer: function () {
        return {
          text: "Open the free **OEE Calculator** — enter availability, performance and quality inputs to get OEE instantly.",
          chips: ["What is OEE?", "Predictive maintenance ROI"],
          links: [{ label: "Open OEE Calculator", href: "/tools/oee-calculator" }]
        };
      }
    },
    {
      id: "oee_def",
      test: /what is oee|oee meaning|oee definition/i,
      answer: function () {
        return {
          text:
            "**OEE (Overall Equipment Effectiveness)** = Availability × Performance × Quality.\n\nIt measures how well a machine or line uses planned time to produce good units at ideal rate.",
          chips: ["OEE calculator", "AI for OEE article"],
          links: [
            { label: "OEE Calculator", href: "/tools/oee-calculator" },
            { label: "OEE Glossary", href: "/tools/glossary/oee" },
            { label: "AI for OEE Guide", href: "/blog/ai-for-oee-improvement-in-manufacturing" }
          ]
        };
      }
    },
    {
      id: "blog",
      test: /blog|article|guide|read|post|insight|learn more about/i,
      answer: function () {
        return {
          text: "Browse the **Harmony blog** for industrial AI, manufacturing BI, and cost-reduction guides.",
          chips: ["What is Business AI?", "Arjit's Theory", "AI vs BI"],
          links: [
            { label: "All Blog Posts", href: "/blog/" },
            { label: "What is Business AI?", href: "/blog/what-is-business-ai-2026" },
            { label: "Arjit's Theory", href: "/blog/arjits-theory-multivariable-problem-solving" }
          ]
        };
      }
    },
    {
      id: "theory",
      test: /arjit|multivariable|problem solving|matrix framework|patent/i,
      answer: function () {
        return {
          text:
            "**Arjit's Theory – The Art of Problem Solving™** uses a patent-filed **multivariable matrix** to score which operating variables drive losses — not linear single-cause guesswork.\n\nHarmony ranks root causes by **contribution to profit** so teams fix what matters first.",
          chips: ["Six Sigma vs AI", "About founder", "Try live"],
          links: [
            { label: "Arjit's Theory article", href: "/blog/arjits-theory-multivariable-problem-solving" },
            { label: "About", href: "/about" },
            { label: "Try Live", href: "/try-live" }
          ]
        };
      }
    },
    {
      id: "manufacturing",
      test: /manufactur|factory|plant|oee|scrap|downtime|quality|supply chain|industry 4|smart factory/i,
      answer: function () {
        return {
          text:
            "Harmony is built for **manufacturing & industrial** teams:\n\n- OEE, unplanned downtime, first-pass yield\n- Energy, scrap, inventory & supply chain\n- Product margin & demand forecasting\n- Predictive maintenance & quality root-cause",
          chips: ["Free tools", "Manufacturing blog", "Try demo"],
          links: [
            { label: "Manufacturing Solutions", href: "/blog/ai-solutions-manufacturing" },
            { label: "Free Tools", href: "/tools/" },
            { label: "Try Live", href: "/try-live" }
          ]
        };
      }
    },
    {
      id: "glossary",
      test: /glossary|definition of|what does .* mean|mtbf|mttr|fmea|mes\b|cmms|scada|tpm\b/i,
      answer: function () {
        return {
          text: "Open the **Manufacturing AI Glossary** for plain definitions (OEE, MTBF, FMEA, MES, SCADA, and more).",
          chips: ["What is OEE?", "Digital twin"],
          links: [
            { label: "Glossary", href: "/tools/glossary/" },
            { label: "Digital Twin", href: "/tools/glossary/digital-twin" },
            { label: "FMEA", href: "/tools/glossary/fmea" }
          ]
        };
      }
    },
    {
      id: "healwave",
      test: /healwave|heal wave|environment|sustainab/i,
      answer: function () {
        return {
          text: "HealWave is Harmony's environmental engagement initiative. Open the HealWave page for contact details.",
          chips: ["Harmony home", "Contact"],
          links: [{ label: "HealWave", href: "/healwave" }]
        };
      }
    },
    {
      id: "how",
      test: /how (do|does|to|can)|works?|install|setup|start|get started/i,
      answer: function () {
        return {
          text:
            "**Getting started:**\n\n1. **Request a free demo** (Google Form) — we follow up with access\n2. Open **Try Live** for the cloud demo (no install)\n3. Explore **free tools** to size savings\n\nHarmony runs 100% from a secure URL — Chrome, Edge, Safari, or Firefox.",
          chips: ["Request free demo", "Open basic demo", "Free tools", "Save my email"],
          links: [
            { label: "Request Free Demo (Form)", href: DEMO_FORM, external: true },
            { label: "Open Basic Live Demo", href: LIVE_BASIC, external: true },
            { label: "Open Full Live System", href: LIVE_FULL, external: true },
            { label: "Try Live Now", href: "/try-live" },
            { label: "Free Tools", href: "/tools/" },
            { label: "Support", href: "/support" }
          ]
        };
      }
    },
    {
      id: "ip",
      test: /ip leas|licen[cs]e|patent|compliance|zdr audit|enterprise security/i,
      answer: function () {
        return {
          text: "For **IP leasing, ZDR compliance, and enterprise demos**, contact the advisory desk from the Support page.",
          chips: ["Privacy policy", "Save my email"],
          links: [
            { label: "Support Desk", href: "/support" },
            { label: "Privacy & ZDR", href: "/privacy" }
          ],
          offerCapture: true
        };
      }
    },
    {
      id: "thanks",
      test: /^(thanks|thank you|thanks a lot|ok|okay|great|perfect|nice)\b/i,
      answer: function () {
        return {
          text: "You're welcome! Anything else — tools, demo, pricing, or contact?",
          chips: ["Free tools", "Try demo", "Contact"],
          links: [{ label: "Home", href: "/" }]
        };
      }
    }
  ];

  function scoreEntry(q, entry) {
    var hay = (entry.title + " " + (entry.desc || "") + " " + entry.kw).toLowerCase();
    var words = q.toLowerCase().split(/[^a-z0-9]+/).filter(function (w) {
      return w.length > 2;
    });
    var score = 0;
    words.forEach(function (w) {
      if (hay.indexOf(w) !== -1) score += 2;
    });
    // exact path-ish
    if (entry.path && q.indexOf(entry.path.replace(/\//g, " ")) !== -1) score += 3;
    return score;
  }

  function bestCatalog(q, list) {
    var best = null;
    var bestScore = 0;
    list.forEach(function (item) {
      var s = scoreEntry(q, item);
      if (s > bestScore) {
        bestScore = s;
        best = item;
      }
    });
    return bestScore >= 2 ? best : null;
  }

  function detectContact(text) {
    var email = text.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i);
    var phone = text.match(/(?:\+?\d{1,3}[\s-]?)?(?:\d{10}|\d{5}[\s-]?\d{5})(?:\s*(?:ext|x|extension)?\s*\d{1,5})?/i);
    // stricter phone: at least 10 digits overall
    var phoneDigits = phone ? (phone[0].replace(/\D/g, "")) : "";
    if (phone && phoneDigits.length >= 10 && phoneDigits.length <= 15) {
      return { type: "phone", value: phone[0].trim(), raw: phone[0] };
    }
    if (email) {
      return { type: "email", value: email[0].trim().toLowerCase(), raw: email[0] };
    }
    return null;
  }

  function recordContact(type, value) {
    if (!value) return false;
    visitor.contact = value;
    visitor.contactType = type;
    visitor.contactAt = new Date().toISOString();
    visitor.exchanges = (visitor.exchanges || 0) + 1;
    saveVisitor(visitor);
    try {
      localStorage.setItem(LS_HINT, "1");
    } catch (e) {}
    addLead({
      visitorId: visitor.id,
      type: type,
      value: value,
      page: location.pathname,
      referrer: document.referrer || null,
      userAgent: navigator.userAgent,
      capturedAt: new Date().toISOString(),
      source: "harmony-chatbot"
    });
    // GA4 event if present
    try {
      if (window.gtag) {
        gtag("event", "harmony_chat_contact", { contact_type: type, page_location: location.href });
      }
    } catch (e) {}
    return true;
  }

  function answerFor(message) {
    var text = (message || "").trim();
    if (!text) {
      return {
        text: "Ask me anything about Harmony AI — pricing, tools, demos, or support.",
        chips: ["What is Harmony?", "Free tools", "Try live demo"],
        links: [{ label: "Home", href: "/" }]
      };
    }

    // Capture contact first if the message *is* (or contains) contact info
    var contact = detectContact(text);
    if (contact && (text.length < 80 || /email|phone|number|whatsapp|contact|reach|save|call me|my /i.test(text) || text.length <= 40)) {
      var already = visitor.contact === contact.value;
      recordContact(contact.type, contact.value);
      return {
        text: already
          ? "I already have **" + contact.value + "** saved for this visitor. Anything else I can help with?"
          : "Got it — I've saved your **" + (contact.type === "email" ? "email" : "phone number") + "**: **" + contact.value + "**\n\nThe Harmony team can follow up on this device session. You can also reach them anytime:",
        chips: ["Open support", "Try live demo", "Free tools"],
        links: [
          { label: "Support", href: "/support" },
          {
            label: contact.type === "email" ? "Email sales" : "WhatsApp now",
            href:
              contact.type === "email"
                ? "mailto:info@harmony-business-ai.xyz?subject=" +
                  encodeURIComponent("Follow-up from website chat (visitor " + visitor.id + ")")
                : "https://wa.me/919818368339?text=" +
                  encodeURIComponent("Hi Harmony, visitor " + visitor.id + " asked for a follow-up from your website chat."),
            external: contact.type !== "email"
          }
        ],
        offerCapture: false
      };
    }

    // Explicit save intents
    if (/save (my )?(email|mail|phone|number|contact)|i('ll| will) (give|share) (you )?(my )?(email|phone|number)|my (email|phone|number) is|contact (me )?(at|on)/i.test(text)) {
      if (contact) {
        recordContact(contact.type, contact.value);
        return {
          text: "Saved **" + contact.value + "** for visitor " + visitor.id + ".",
          chips: ["Open support", "Try demo"],
          links: [{ label: "Support", href: "/support" }]
        };
      }
      return {
        text: "Sure — please paste your **email address** or **phone number** (with country code) and I'll store it for follow-up.",
        chips: ["Skip", "Open support"],
        links: [{ label: "Support", href: "/support" }],
        wantContact: true
      };
    }

    if (/^(skip|no|nope|not now|later|cancel)\b/i.test(text) && visitor.exchanges > 0) {
      return {
        text: "No problem. I'm here if you need tools, a demo, or contact details.",
        chips: ["What is Harmony?", "Free tools", "Contact"],
        links: [{ label: "Home", href: "/" }]
      };
    }

    // Rule answers
    for (var i = 0; i < RULES.length; i++) {
      if (RULES[i].test.test(text)) {
        return RULES[i].answer(text);
      }
    }

    // Catalog deep-links
    var tool = bestCatalog(text, TOOLS);
    if (tool) {
      return {
        text: "I found **" + tool.title + "** for you. Opening the related page:",
        chips: ["All tools", "What is Harmony?", "Contact"],
        links: [{ label: "Open " + tool.title, href: tool.pathAlt || tool.path }]
      };
    }
    var blog = bestCatalog(text, BLOGS);
    if (blog) {
      return {
        text: "Here's a related article: **" + blog.title + "**.",
        chips: ["More articles", "Free tools", "Try demo"],
        links: [{ label: "Read " + blog.title, href: blog.path }]
      };
    }
    var page = bestCatalog(text, PAGES.concat(GLOSSARY));
    if (page) {
      return {
        text: "Opening **" + page.title + "** — " + (page.desc || "related page on this site") + ".",
        chips: ["What is Harmony?", "Free tools", "Contact"],
        links: [{ label: "Go to " + page.title, href: page.path }]
      };
    }

    // Soft keyword fallbacks
    var q = text.toLowerCase();
    if (/pricing|price|cost plan|how much/.test(q)) return RULES.find(function (r) { return r.id === "pricing"; }).answer();
    if (/demo|live|try/.test(q)) return RULES.find(function (r) { return r.id === "demo"; }).answer();
    if (/tool|calc/.test(q)) return RULES.find(function (r) { return r.id === "tools"; }).answer();
    if (/contact|phone|whatsapp|email|support/.test(q)) return RULES.find(function (r) { return r.id === "contact"; }).answer();

    // Unknown → guide + offer capture after enough exchanges
    visitor.exchanges = (visitor.exchanges || 0) + 1;
    saveVisitor(visitor);
    var guide =
      "I may not have a perfect match for that. I can still guide you:\n\n- **Product questions** → About / Try Live\n- **Calculators** → Free Tools\n- **Sales & support** → Support page\n\nYou can also leave your email or phone and the team will follow up.";
    var resp = {
      text: guide,
      chips: ["What is Harmony?", "Free tools", "Try live demo", "Save my email"],
      links: [
        { label: "About", href: "/about" },
        { label: "Try Live", href: "/try-live" },
        { label: "Support", href: "/support" },
        { label: "Tools", href: "/tools/" }
      ]
    };
    if (!visitor.contact && visitor.exchanges >= CONTACT_ASKED) {
      resp.offerCapture = true;
      resp.text +=
        "\n\n**Optional:** share your email or phone so we can guide you one-to-one.";
    }
    return resp;
  }

  /* ---------- UI ---------- */
  var style = document.createElement("style");
  style.id = "harmony-chatbot-style";
  style.textContent = [
    "#hc-root{position:fixed !important;right:20px !important;bottom:20px !important;left:auto !important;top:auto !important;z-index:2147483000 !important;font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;pointer-events:none;}",
    "#hc-root *{box-sizing:border-box;}",
    "#hc-panel{pointer-events:auto;}",
    "#hc-fab{pointer-events:auto !important;width:64px !important;height:64px !important;border-radius:50% !important;border:3px solid #5eead4 !important;cursor:pointer;background:linear-gradient(135deg,#0d9488 0%,#2563eb 55%,#38bdf8 100%) !important;color:#fff !important;box-shadow:0 0 0 4px rgba(14,116,144,.35),0 10px 30px rgba(37,99,235,.55) !important;display:flex !important;align-items:center;justify-content:center;transition:.2s;position:relative;visibility:visible !important;opacity:1 !important;}",
    "#hc-fab:hover{transform:translateY(-3px) scale(1.04);box-shadow:0 0 0 6px rgba(94,234,212,.4),0 14px 36px rgba(56,189,248,.6) !important;}",
    "#hc-fab svg{width:30px !important;height:30px !important;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35));}",
    "#hc-fab:after{content:'Chat';position:absolute;right:70px;top:50%;transform:translateY(-50%);background:#0b1220;color:#5eead4;border:1px solid #1e3a5f;border-radius:999px;padding:6px 12px;font-size:12px;font-weight:700;white-space:nowrap;box-shadow:0 6px 18px rgba(0,0,0,.4);letter-spacing:.3px;}",
    "#hc-fab.hc-open-fab:after{content:'Close';}",
    "#hc-panel{position:absolute;right:0;bottom:78px;width:min(380px,calc(100vw - 24px));height:min(560px,calc(100vh - 110px));background:#0b1220;border:1px solid #1e3a5f;border-radius:16px;box-shadow:0 24px 60px rgba(0,0,0,.55);display:none;flex-direction:column;overflow:hidden;}",
    "#hc-panel.hc-open{display:flex;}",
    "#hc-head{background:rgba(11,18,32,.98);border-bottom:1px solid #1e3a5f;padding:14px 16px;display:flex;align-items:center;gap:10px;}",
    "#hc-avatar{width:36px;height:36px;border-radius:50%;background:linear-gradient(135deg,#14b8a6,#2563eb);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;color:#fff;flex-shrink:0;}",
    "#hc-title{font-size:15px;font-weight:700;color:#f8fafc;}",
    "#hc-sub{font-size:12px;color:#5eead4;}",
    "#hc-close{margin-left:auto;background:transparent;border:0;color:#94a3b8;font-size:22px;cursor:pointer;line-height:1;padding:4px;}",
    "#hc-close:hover{color:#f8fafc;}",
    "#hc-msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:radial-gradient(circle at top right,rgba(20,184,166,.08),transparent 40%),#060b14;}",
    ".hc-msg{max-width:92%;padding:10px 12px;border-radius:12px;font-size:13.5px;line-height:1.55;animation:hcIn .18s ease;}",
    "@keyframes hcIn{from{opacity:0;transform:translateY(6px);}to{opacity:1;transform:none;}}",
    ".hc-bot{align-self:flex-start;background:#0f172a;border:1px solid #1e293b;color:#e2e8f0;border-bottom-left-radius:4px;}",
    ".hc-user{align-self:flex-end;background:linear-gradient(135deg,#0d9488,#2563eb);color:#fff;border-bottom-right-radius:4px;}",
    ".hc-msg strong{color:#5eead4;}",
    ".hc-user strong{color:#fff;}",
    ".hc-msg a.hc-link{display:inline-block;margin:6px 6px 0 0;padding:7px 10px;background:rgba(56,189,248,.12);border:1px solid rgba(56,189,248,.45);border-radius:8px;color:#7dd3fc;text-decoration:none;font-size:12.5px;font-weight:600;}",
    ".hc-msg a.hc-link:hover{background:rgba(56,189,248,.22);color:#e0f2fe;}",
    ".hc-msg .hc-links{margin-top:8px;display:flex;flex-wrap:wrap;gap:4px;}",
    ".hc-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;}",
    ".hc-chip{border:1px solid rgba(94,234,212,.4);background:rgba(20,184,166,.1);color:#5eead4;border-radius:999px;padding:5px 10px;font-size:12px;cursor:pointer;font-weight:600;}",
    ".hc-chip:hover{background:rgba(20,184,166,.22);}",
    "#hc-capture{display:none;margin-top:10px;padding:10px;border:1px dashed rgba(94,234,212,.55);border-radius:10px;background:rgba(20,184,166,.08);}",
    "#hc-capture.hc-show{display:block;}",
    "#hc-capture p{margin:0 0 8px;font-size:12.5px;color:#cbd5e1;}",
    "#hc-capture .hc-row{display:flex;gap:6px;}",
    "#hc-capture input{flex:1;min-width:0;background:#060b14;border:1px solid #1e3a5f;color:#e2e8f0;border-radius:8px;padding:8px 10px;font-size:13px;}",
    "#hc-capture input:focus{outline:none;border-color:#38bdf8;}",
    "#hc-capture .hc-save{background:linear-gradient(135deg,#0d9488,#2563eb);border:0;color:#fff;border-radius:8px;padding:8px 12px;font-size:12.5px;font-weight:700;cursor:pointer;}",
    "#hc-capture .hc-skip{background:transparent;border:1px solid #334155;color:#94a3b8;border-radius:8px;padding:8px 10px;font-size:12px;cursor:pointer;}",
    "#hc-form{display:flex;gap:8px;padding:12px;border-top:1px solid #1e293b;background:#0b1220;}",
    "#hc-input{flex:1;background:#060b14;border:1px solid #1e293b;color:#e2e8f0;border-radius:10px;padding:11px 12px;font-size:13.5px;}",
    "#hc-input:focus{outline:none;border-color:#38bdf8;box-shadow:0 0 0 3px rgba(56,189,248,.15);}",
    "#hc-send{background:linear-gradient(135deg,#0d9488,#2563eb);border:0;color:#fff;border-radius:10px;padding:0 14px;font-weight:700;cursor:pointer;font-size:13px;}",
    "#hc-send:hover{filter:brightness(1.08);}",
    "#hc-foot{font-size:10.5px;color:#64748b;text-align:center;padding:0 12px 8px;background:#0b1220;}",
    "@media (max-width:480px){#hc-root{right:12px !important;bottom:12px !important;}#hc-fab:after{display:none;}#hc-panel{height:min(70vh,520px);}}"
  ].join("");
  document.head.appendChild(style);

  var root = document.createElement("div");
  root.id = "hc-root";
  root.innerHTML =
    '<div id="hc-panel" role="dialog" aria-label="Harmony Assistant" aria-modal="false">' +
    '<div id="hc-head">' +
    '<div id="hc-avatar">H</div>' +
    '<div><div id="hc-title">Harmony Assistant</div><div id="hc-sub">Online · page-aware guide</div></div>' +
    '<button type="button" id="hc-close" aria-label="Close chat">×</button>' +
    "</div>" +
    '<div id="hc-msgs"></div>' +
    '<div id="hc-form">' +
    '<input id="hc-input" type="text" autocomplete="off" placeholder="Ask about tools, pricing, demo…" aria-label="Message">' +
    '<button type="button" id="hc-send">Send</button>' +
    "</div>" +
    '<div id="hc-foot">Visitor ' +
    visitor.id.slice(0, 8) +
    " · contacts stored on this device</div>" +
    "</div>" +
    '<button type="button" id="hc-fab" aria-label="Open Harmony chatbot" title="Chat with Harmony Assistant">' +
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M12 2C6.5 2 2 5.9 2 10.7c0 2.7 1.5 5.1 3.9 6.7-.1.7-.5 2.1-1.8 3.8 0 0 3.1-.5 5.5-2.1.8.2 1.6.3 2.4.3 5.5 0 10-3.9 10-8.7S17.5 2 12 2zm-1.2 11.4h-2.1v-2.1h2.1v2.1zm5.2 0h-2.1v-2.1h2.1v2.1zm-2.6-4.2c-1 0-1.8.4-2.3 1-.5-.6-1.3-1-2.3-1-1.7 0-3.1 1.4-3.1 3.1s1.4 3.1 3.1 3.1c1 0 1.8-.4 2.3-1 .5.6 1.3 1 2.3 1 1.7 0 3.1-1.4 3.1-3.1S16 9.2 14.3 9.2z"></path>' +
    "</svg>" +
    "</button>";
  document.body.appendChild(root);
  // Ensure FAB is not clipped by page stacking contexts
  try {
    root.style.setProperty("z-index", "2147483000", "important");
  } catch (e) {}

  var panel = document.getElementById("hc-panel");
  var msgs = document.getElementById("hc-msgs");
  var input = document.getElementById("hc-input");
  var fab = document.getElementById("hc-fab");
  var captureBox = null;
  var opened = false;

  function pageLabel() {
    var path = location.pathname.replace(/\/$/, "") || "/";
    for (var i = 0; i < PAGES.length; i++) {
      if (PAGES[i].path.replace(/\/$/, "") === path) return PAGES[i].title;
    }
    if (path.indexOf("/tools/") === 0) return "Tools";
    if (path.indexOf("/blog/") === 0) return "Blog";
    if (path.indexOf("/tools/glossary") === 0) return "Glossary";
    return "this page";
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderRich(text) {
    var html = escapeHtml(text);
    html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/\n/g, "<br>");
    return html;
  }

  function appendMsg(role, html, links, chips, offerCapture) {
    var div = document.createElement("div");
    div.className = "hc-msg " + (role === "user" ? "hc-user" : "hc-bot");
    div.innerHTML = html;
    if (links && links.length) {
      var wrap = document.createElement("div");
      wrap.className = "hc-links";
      links.forEach(function (l) {
        var a = document.createElement("a");
        a.className = "hc-link";
        a.textContent = l.label;
        a.href = hrefFor(l.href);
        if (l.external || /^https?:/i.test(l.href)) {
          a.target = "_blank";
          a.rel = "noopener noreferrer";
        } else {
          a.addEventListener("click", function (e) {
            // allow normal navigation
          });
        }
        wrap.appendChild(a);
      });
      div.appendChild(wrap);
    }
    if (chips && chips.length) {
      var chipWrap = document.createElement("div");
      chipWrap.className = "hc-chips";
      chips.forEach(function (c) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "hc-chip";
        b.textContent = c;
        b.addEventListener("click", function () {
          send(c);
        });
        chipWrap.appendChild(b);
      });
      div.appendChild(chipWrap);
    }
    if (offerCapture && !visitor.contact) {
      var cap = document.createElement("div");
      cap.id = "hc-capture";
      cap.className = "hc-show";
      cap.innerHTML =
        "<p><strong>Stay guided:</strong> leave your email or phone so the team can reach you.</p>" +
        '<div class="hc-row">' +
        '<input type="text" id="hc-cap-input" placeholder="you@company.com or +91…" aria-label="Email or phone">' +
        '<button type="button" class="hc-save" id="hc-cap-save">Save</button>' +
        '<button type="button" class="hc-skip" id="hc-cap-skip">Skip</button>' +
        "</div>";
      div.appendChild(cap);
      cap.querySelector("#hc-cap-save").addEventListener("click", function () {
        var v = cap.querySelector("#hc-cap-input").value.trim();
        if (!v) return;
        var c = detectContact(v);
        if (!c) {
          cap.querySelector("#hc-cap-input").style.borderColor = "#f87171";
          cap.querySelector("#hc-cap-input").placeholder = "Enter valid email or 10+ digit phone";
          return;
        }
        recordContact(c.type, c.value);
        appendMsg(
          "bot",
          "Saved <strong>" +
            escapeHtml(c.value) +
            "</strong>. Thanks! The Harmony team can follow up from here.",
          [
            { label: "Open Support", href: "/support" },
            {
              label: c.type === "email" ? "Email us now" : "WhatsApp now",
              href:
                c.type === "email"
                  ? "mailto:info@harmony-business-ai.xyz?subject=" +
                    encodeURIComponent("Website chat follow-up " + visitor.id)
                  : "https://wa.me/919818368339?text=" +
                    encodeURIComponent("Hi, visitor " + visitor.id + " from your website chat."),
              external: c.type !== "email"
            }
          ],
          ["Try live demo", "Free tools"]
        );
        cap.classList.remove("hc-show");
      });
      cap.querySelector("#hc-cap-skip").addEventListener("click", function () {
        cap.classList.remove("hc-show");
        appendMsg("bot", "No problem — ask me anything else.", ["Home", "Tools", "Support"].map(function (t, i) {
          return { label: t, href: ["/", "/tools/", "/support"][i] };
        }), ["What is Harmony?", "Try demo"]);
      });
    }
    msgs.appendChild(div);
    msgs.scrollTop = msgs.scrollHeight;
    return div;
  }

  function send(text) {
    text = (text || "").trim();
    if (!text) return;
    input.value = "";
    appendMsg("user", escapeHtml(text));
    logExchange("user", text, null);
    visitor.exchanges = (visitor.exchanges || 0) + 1;
    saveVisitor(visitor);

    var resp = answerFor(text);
    // track page guidance
    if (resp.links && resp.links.length) {
      visitor.guided = visitor.guided || [];
      resp.links.forEach(function (l) {
        visitor.guided.push({ to: l.href, at: new Date().toISOString() });
      });
      saveVisitor(visitor);
    }
    logExchange("bot", resp.text, {
      links: (resp.links || []).map(function (l) {
        return { label: l.label, href: l.href };
      }),
      chips: resp.chips || [],
      offerCapture: !!resp.offerCapture
    });
    appendMsg("bot", renderRich(resp.text), resp.links, resp.chips, resp.offerCapture);
  }

  function openChat() {
    panel.classList.add("hc-open");
    fab.setAttribute("aria-expanded", "true");
    fab.classList.add("hc-open-fab");
    opened = true;
    try {
      localStorage.setItem(LS_HINT, "1");
    } catch (e) {}
    if (!msgs.dataset.booted) {
      msgs.dataset.booted = "1";
      // Restore recent local conversation (responses stored on this device)
      var hist = (conversation && conversation.messages) || [];
      if (hist.length) {
        hist.slice(-12).forEach(function (m) {
          appendMsg(
            m.role === "user" ? "user" : "bot",
            renderRich(m.text),
            m.meta && m.meta.links ? m.meta.links : null,
            null,
            false
          );
        });
        appendMsg("bot", "*(Earlier answers restored from this device.)*", null, null, false);
      }
      var greet =
        "Hi — I'm **Harmony Assistant**. I answer questions about this site and open the right page for you." +
        (visitor.contact
          ? "\n\nI have your contact saved: **" + escapeHtml(visitor.contact) + "**"
          : "\n\nYou can also share your **email or phone** anytime for follow-up.");
      appendMsg(
        "bot",
        renderRich(greet + "\n\nYou're currently on **" + pageLabel() + "**."),
        [
          { label: "Request Free Demo", href: DEMO_FORM, external: true },
          { label: "Basic Live Demo", href: LIVE_BASIC, external: true },
          { label: "Home", href: "/" },
          { label: "About", href: "/about" },
          { label: "Free Tools", href: "/tools/" },
          { label: "Try Live", href: "/try-live" },
          { label: "Support", href: "/support" },
          { label: "Blog", href: "/blog/" }
        ],
        ["Request free demo", "What is Harmony?", "How does pricing work?", "Save my email"],
        !visitor.contact
      );
    }
    setTimeout(function () {
      input.focus();
    }, 50);
  }

  function closeChat() {
    panel.classList.remove("hc-open");
    fab.setAttribute("aria-expanded", "false");
    fab.classList.remove("hc-open-fab");
  }

  fab.addEventListener("click", function () {
    if (panel.classList.contains("hc-open")) closeChat();
    else openChat();
  });
  document.getElementById("hc-close").addEventListener("click", closeChat);
  document.getElementById("hc-send").addEventListener("click", function () {
    send(input.value);
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter") send(input.value);
  });

  // Auto-hint once per visitor after delay
  try {
    if (!localStorage.getItem(LS_HINT)) {
      setTimeout(function () {
        if (!opened && !visitor.contact) {
          fab.style.boxShadow = "0 0 0 4px rgba(94,234,212,.35), 0 8px 28px rgba(37,99,235,.45)";
          setTimeout(function () {
            fab.style.boxShadow = "";
          }, 4000);
        }
      }, CONTACT_AFTER_MS);
    }
  } catch (e) {}

  // Expose tiny API for debugging / CRM handoff
  window.HarmonyChatbot = {
    open: openChat,
    close: closeChat,
    getVisitor: function () {
      return visitor;
    },
    getLeads: function () {
      try {
        return JSON.parse(localStorage.getItem(LS_LEADS) || "[]");
      } catch (e) {
        return [];
      }
    },
    ask: send
  };
})();
