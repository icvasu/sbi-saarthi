# SBI Saarthi — Autonomous Life-Event Banking Agent

**SBI Hackathon @ GFF 2026** | Built by [Vasu Gupta](https://github.com/icvasu)

> An autonomous multi-agent AI system that detects life events in SBI customer transaction patterns and initiates hyper-personalized product conversations — before the customer calls a competitor.

---

## The Problem

40 million+ Indians take a home loan, open an FD, or buy insurance every year — often from competitors — because their bank never reached out at the right moment. SBI already has the transaction data to detect these moments. **Saarthi acts on it.**

## How It Works

```
Transaction Stream ──▶ Signal Agent ──▶ Qualification Agent (Claude + tool_use)
                                      ──▶ Engagement Agent  (RAG + multilingual LLM)
                                      ──▶ Onboarding Agent  (conversational KYC)
                                      ──▶ Application Submitted ✓
```

**5 Life Events Detected:**
| Signal | Detected Pattern | Product Offered |
|--------|-----------------|-----------------|
| Salary Jump | Monthly credit up 3×+ sustained | Home Loan Pre-approval |
| Final EMI | Last EMI credited back | FD / SIP Reinvestment |
| Marriage | Large lump-sum outflow pattern | Joint Account + Insurance |
| SIP Start | Regular small investment credits | Wealth Management Plan |
| Retirement | Salary credits cease | Pension / Annuity Plan |

## Demo

🔗 **Live Demo:** [Coming August 2026]  
📹 **Video Walkthrough:** [3-min demo — Coming August 2026]  
📊 **LangSmith Traces:** [Agent reasoning — Coming August 2026]

**Key Demo Scenario — Priya's 6-Minute Home Loan:**
- 09:01 — Salary credited (₹1.18L, up from ₹42K)
- 09:02 — Saarthi detects signal at 91% confidence
- 09:03 — Personalized WhatsApp sent in Hindi
- 09:04 — Priya replies "YES"
- 09:07 — Application SBI-2026-HL-8841 submitted

Zero branch visit. Zero PDF forms. Zero missed windows.

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| LLM | Claude Sonnet (Anthropic) | Best tool-use reasoning + native multilingual |
| Agent Orchestration | LangGraph | Multi-agent state machine with memory |
| Vector DB | pgvector on PostgreSQL | RAG for SBI product KB, no extra infra |
| Event Stream | Redis Streams | Sub-second transaction consumption |
| Backend | FastAPI (Python 3.11) | Async, horizontally scalable |
| Frontend | Next.js 14 + Tailwind | Real-time dashboard + WhatsApp mock UI |
| Observability | LangSmith | Every LLM decision logged and auditable |
| Signal ML | Scikit-learn ONNX | Lightweight event classifier |
| Deployment | Docker + Railway | One-click cloud demo |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│ CHANNEL LAYER    WhatsApp Business API  │  YONO Push  │  Next.js │
├─────────────────────────────────────────────────────────────────┤
│ AI LAYER   Claude Sonnet + LangGraph + RAG + pgvector + LangSmith│
├─────────────────────────────────────────────────────────────────┤
│ DATA LAYER  PostgreSQL + pgvector  │  Redis Streams  │  Redis Cache│
└─────────────────────────────────────────────────────────────────┘
```

**Agent Pipeline:**
```
[SIGNAL AGENT] → Redis consumer, ML classifier, 85% confidence gate
      ↓
[QUALIFICATION AGENT] → Claude tool_use: credit score, eligibility, existing products
      ↓
[ENGAGEMENT AGENT] → pgvector RAG retrieval + multilingual message generation
      ↓ (customer replies YES)
[ONBOARDING AGENT] → Multi-turn KYC, PAN/Aadhaar validation, application submit
      ↓
[ANALYTICS] → Funnel metrics, LangSmith traces, banker dashboard
```

---

## Quick Start

```bash
# Prerequisites: Docker, Python 3.11+, Node 18+, ANTHROPIC_API_KEY

git clone https://github.com/icvasu/sbi-saarthi.git
cd sbi-saarthi

cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env

docker-compose up -d          # Start PostgreSQL + Redis
python scripts/seed_demo.py   # Seed synthetic data + embed product KB

# Two terminals:
cd backend  && pip install -r requirements.txt && uvicorn main:app --reload
cd frontend && npm install && npm run dev

# Open: http://localhost:3000

# Trigger a demo scenario:
python scripts/simulate_events.py --event salary_jump --customer demo_priya
```

---

## Project Structure

```
sbi-saarthi/
├── backend/
│   ├── agents/
│   │   ├── signal_agent.py          # Redis Streams + ML event classifier
│   │   ├── qualification_agent.py   # Claude tool_use for product selection
│   │   ├── engagement_agent.py      # RAG + multilingual message generation
│   │   └── onboarding_agent.py      # Conversational KYC manager
│   ├── rag/
│   │   ├── embedder.py              # Chunk + embed SBI product KB
│   │   ├── retriever.py             # pgvector similarity search
│   │   └── knowledge_base/          # SBI product docs (rates, eligibility)
│   ├── api/                         # FastAPI routes
│   ├── models/                      # SQLAlchemy ORM
│   └── core/                        # Config, DB, Redis clients
├── frontend/
│   ├── app/
│   │   ├── dashboard/               # Real-time event feed + analytics
│   │   ├── whatsapp/                # Mock WhatsApp conversation UI
│   │   └── banker/                  # Branch manager lead dashboard
│   └── components/
├── ml/signal_classifier/            # ONNX signal detection model
├── scripts/
│   ├── seed_demo.py                 # Generate synthetic demo data
│   ├── embed_kb.py                  # One-time KB embedding script
│   └── simulate_events.py           # Push test events for demo
├── tests/
├── deploy/
│   ├── docker-compose.yml
│   └── railway.toml
└── .env.example
```

---

## Business Impact

| Metric | Current (SBI) | With Saarthi | 
|--------|--------------|--------------|
| Inbound conversion rate | ~4% | ~25%+ (target) |
| Time-to-outreach after life event | 3–6 weeks | <60 seconds |
| Proactive pipeline per year | Minimal | ₹10,000+ Crore |
| AI cost at full SBI scale | — | <₹6.5L/month |

**The math:** 10M life-event signals/yr × 5% conversion × ₹20L avg product value = ₹10,000 Crore new business pipeline. ROI: 150× on platform fee within 90 days.

---

## Hackathon Pillars

| Pillar | How Saarthi Addresses It |
|--------|--------------------------|
| **Customer Acquisition** | AI-qualified outreach at peak intent windows — before competitors |
| **Digital Adoption** | Full onboarding via WhatsApp/YONO — no branch visit, no PDF forms |
| **Digital Engagement** | Life-event detection creates proactive, timely, relevant touchpoints |

---

## Compliance & Safety

- Opt-in consent built into YONO — RBI Customer Service Master Direction compliant
- 90-day suppression window per customer after any outreach
- 85% confidence threshold prevents false-positive embarrassment
- All LLM decisions logged in LangSmith — fully auditable for regulators
- Operates entirely within SBI's data perimeter — no data leaves SBI systems
- Prompt injection sanitization on all customer-supplied inputs
- AES-256 at rest, TLS 1.3 in transit

---

## Languages Supported

Hindi · English · Tamil · Telugu · Bengali · Marathi

---

## License

MIT — see [LICENSE](LICENSE)

---

*Built for SBI Hackathon @ Global Fintech Fest 2026*  
*Contact: icvasu77@gmail.com*
