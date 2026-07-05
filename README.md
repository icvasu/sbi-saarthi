# SBI Saarthi — Autonomous Life-Event Banking Agent

**SBI Hackathon @ GFF 2026** | Built by [Vasu Gupta](https://github.com/icvasu)

> An AI agent pipeline that detects life events in SBI customer transaction patterns and initiates hyper-personalized product conversations — before the customer calls a competitor.

**Status:** Idea Submission round. The agent pipeline below (signal detection, qualification, engagement, onboarding) is implemented and runnable locally today — see [Quick Start](#quick-start). The always-on background worker that ties the pipeline together autonomously, the frontend dashboard, and the ONNX signal classifier are scoped for the Prototype Development round — see [Roadmap](#roadmap-for-prototype-round).

---

## The Problem

40 million+ Indians take a home loan, open an FD, or buy insurance every year — often from competitors — because their bank never reached out at the right moment. SBI already has the transaction data to detect these moments. **Saarthi acts on it.**

## How It Works

```
Transaction ──▶ Signal Agent ──▶ Qualification Agent (Claude + tool_use)
                              ──▶ Engagement Agent  (RAG + multilingual LLM)
                              ──▶ Onboarding Agent  (conversational KYC)
                              ──▶ Application Submitted ✓
```

**Life events the signal classifier detects today:**
| Signal | Detected Pattern | Product Offered | Status |
|--------|-----------------|-----------------|--------|
| Salary Jump | Monthly credit up 3×+ sustained | Home Loan Pre-approval | ✅ Implemented |
| Large Outflow (marriage/property) | Single debit 5×+ average monthly spend | Term Insurance / Joint Account | ✅ Implemented |
| Final EMI | Last EMI credited back | FD / SIP Reinvestment | 🔜 Prototype round |
| SIP Start | Regular small investment credits | Wealth Management Plan | 🔜 Prototype round |
| Retirement | Salary credits cease | Pension / Annuity Plan | 🔜 Prototype round |

## Demo

The full pipeline runs locally in about 5 minutes — see [Quick Start](#quick-start). A hosted demo + video walkthrough will follow once the team is shortlisted for the Prototype Development round.

**Target demo scenario — Priya's home loan (design walkthrough, not a captured run):**
- Salary credited (₹1.18L, up from ₹42K) → signal fires at ~91% confidence
- Qualification agent checks credit score + eligibility via Claude tool_use
- Engagement agent drafts a personalized WhatsApp message in Hindi, grounded in the SBI product KB
- Customer replies "YES" → onboarding agent collects KYC conversationally and submits the application

This is the flow the code implements end-to-end when triggered via the API today (see `scripts/simulate_events.py` and the `/conversations` endpoints); an autonomous background worker that triggers it without a manual call is the next milestone.

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| LLM | Claude Sonnet (Anthropic) | Tool-use reasoning + native multilingual generation |
| Agent Orchestration | Custom async pipeline (FastAPI + Redis Streams) | Sequential agent hand-off today; LangGraph migration planned for the prototype round for stateful multi-turn memory |
| Vector DB | pgvector on PostgreSQL | RAG for SBI product KB, no extra infra |
| Embeddings | OpenAI `text-embedding-3-small` | Chunk embedding for product KB similarity search |
| Event Stream | Redis Streams | Sub-second transaction consumption |
| Backend | FastAPI (Python 3.11) | Async, horizontally scalable |
| Frontend | Next.js 14 + Tailwind | 🔜 Planned — real-time dashboard + WhatsApp mock UI |
| Observability | LangSmith | 🔜 Planned — trace every LLM decision for audit |
| Signal ML | Scikit-learn ONNX | 🔜 Planned — today's classifier is rule-based (see `backend/agents/signal_agent.py`) |
| Deployment | Docker Compose | Local stack today; Railway one-click deploy planned |

---

## Architecture

![SBI Saarthi architecture diagram](docs/architecture.png)

Editable source: [`docs/architecture.excalidraw`](docs/architecture.excalidraw) (open at [excalidraw.com](https://excalidraw.com) via File → Open) · [`docs/architecture.mmd`](docs/architecture.mmd) (Mermaid source)

**Agent Pipeline:**
```
[SIGNAL AGENT] → Redis Streams consumer, rule-based classifier, 85% confidence gate
      ↓
[QUALIFICATION AGENT] → Claude tool_use: credit score, eligibility, existing products
      ↓
[ENGAGEMENT AGENT] → pgvector RAG retrieval + multilingual message generation
      ↓ (customer replies YES)
[ONBOARDING AGENT] → Multi-turn KYC (PAN today, Aadhaar planned), application submit
      ↓
[ANALYTICS] → Funnel metrics (planned), banker dashboard (planned)
```

---

## Quick Start

```bash
# Prerequisites: Docker, Python 3.11+, ANTHROPIC_API_KEY, OPENAI_API_KEY (for embeddings)

git clone https://github.com/icvasu/sbi-saarthi.git
cd sbi-saarthi

cp .env.example .env
# Add your ANTHROPIC_API_KEY and OPENAI_API_KEY to .env

docker-compose -f deploy/docker-compose.yml up -d   # Start PostgreSQL + Redis
python scripts/seed_demo.py                          # Seed synthetic data + embed product KB

cd backend && pip install -r requirements.txt && uvicorn main:app --reload
# API + interactive docs: http://localhost:8000/docs

# In another terminal, trigger a demo scenario:
python scripts/simulate_events.py --event salary_jump --customer demo_priya

# Watch it detected:
curl http://localhost:8000/events/

# Continue the conversation once a life event exists:
curl -X POST http://localhost:8000/conversations/ \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "demo_priya", "life_event_id": "<id from /events/>"}'
```

---

## Project Structure

```
sbi-saarthi/
├── backend/
│   ├── agents/
│   │   ├── signal_agent.py          # Redis Streams consumer + rule-based event classifier
│   │   ├── qualification_agent.py   # Claude tool_use for product selection
│   │   ├── engagement_agent.py      # RAG + multilingual message generation
│   │   └── onboarding_agent.py      # Conversational KYC manager
│   ├── rag/
│   │   ├── retriever.py             # pgvector similarity search
│   │   └── knowledge_base/          # SBI product docs (rates, eligibility)
│   ├── api/                         # FastAPI routes (events, conversations, analytics)
│   ├── models/                      # SQLAlchemy ORM
│   └── core/                        # Config, DB, Redis clients
├── docs/
│   └── architecture.{png,svg,mmd,excalidraw}
├── scripts/
│   ├── seed_demo.py                 # Generate synthetic demo data
│   └── simulate_events.py           # Push test events for demo
├── deploy/
│   └── docker-compose.yml
└── .env.example
```

## Roadmap for Prototype Round

- Background worker to run `run_signal_agent()` continuously and wire the qualification/engagement/onboarding stages as chained Redis Streams consumers, so the pipeline fires autonomously instead of needing an API call per stage
- Next.js dashboard: live event feed, WhatsApp mock UI, banker lead view
- LangGraph-based orchestration for stateful multi-turn agent memory
- ONNX signal classifier to replace the current rule-based thresholds
- Final EMI, SIP start, and retirement signal detectors
- Aadhaar eKYC alongside the current PAN validation
- LangSmith tracing on every agent decision

---

## Business Impact

| Metric | Current (SBI) | With Saarthi |
|--------|--------------|--------------|
| Inbound conversion rate | ~4% | ~25%+ (target) |
| Time-to-outreach after life event | 3–6 weeks | <60 seconds |
| Proactive pipeline per year | Minimal | ₹10,000+ Crore |
| AI cost at full SBI scale | — | <₹6.5L/month |

**The math:** 10M life-event signals/yr × 5% conversion × ₹20L avg product value = ₹10,000 Crore new business pipeline. ROI: 150× on platform fee within 90 days. These are illustrative projections for the idea round, to be validated against real SBI data in the prototype phase.

---

## Hackathon Pillars

| Pillar | How Saarthi Addresses It |
|--------|--------------------------|
| **Customer Acquisition** | AI-qualified outreach at peak intent windows — before competitors |
| **Digital Adoption** | Onboarding via conversational chat — no branch visit, no PDF forms |
| **Digital Engagement** | Life-event detection creates proactive, timely, relevant touchpoints |

---

## Compliance & Safety

- Opt-in consent and suppression window enforced in `signal_agent.py` (`customer.opted_out`, 90-day `suppression_days` check) — designed to align with RBI Customer Service Master Direction
- 85% confidence threshold prevents false-positive embarrassment
- Prompt-grounded RAG: engagement agent omits rates/amounts not present in the retrieved product KB, to avoid hallucinated figures
- Designed to operate within SBI's data perimeter — no data leaves SBI systems in production
- AES-256 at rest / TLS 1.3 in transit, and full LLM decision audit logging, are planned for the prototype round alongside LangSmith integration

---

## Languages Supported

Hindi · English · Tamil · Telugu · Bengali · Marathi (via the engagement agent's language parameter — see `backend/agents/engagement_agent.py`)

---

## License

MIT — see [LICENSE](LICENSE)

---

*Built for SBI Hackathon @ Global Fintech Fest 2026*
*Contact: icvasu77@gmail.com*
