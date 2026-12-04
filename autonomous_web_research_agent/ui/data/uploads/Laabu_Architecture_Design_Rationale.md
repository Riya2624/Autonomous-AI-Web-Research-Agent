# Laabu.ai — Architecture & Design Rationale ("Why This Approach")

**Purpose of this document.** The other three documents (`Laabu_Interview_Prep_Document.md`, `Laabu_Technology_Stack_Explained.md`, `Laabu_Project_Description.md`) answer *what* the project is and *how* it works. This one answers a harder, different question — the one a sharp interviewer actually pushes on after you've explained the architecture: **"why did you build it this way, and not some simpler way?"** Every section below states the decision, the obvious/simpler alternative that was passed over, and the concrete reason it was rejected — not generic praise like "for scalability," but the actual trade-off.

---

## Part 1 — Whole Project Flow & Architecture, Grounded in the Real Folder Structure

### 1.1 What the repo layout itself proves

```
laabu-ai-agents-develop/
├── agents/
│   ├── admin-iq/    finance-iq/    hr-iq/    ...      ← one folder per business function,
│   │                                                      each shaped identically:
│   │                                                      subagents/ + orchestrator/,
│   │                                                      each with prompt.md + config/tools_config.json
│   ├── common/adk/
│   │   ├── generic_agent.py                            ← the ONE function that builds every agent
│   │   ├── orchestrator/agent.py, subagent/agent.py     ← the two generic role-builders
│   │   └── core/  (agent_registry.py, tool_registry.py, ← shared machinery every agent depends on
│   │              config_loader.py, config_schema.py,
│   │              prompt_loader.py, memory_bank.py)
│   └── common/deploy/  (deploy_agents.py, engine.py)    ← the one deploy pipeline every agent uses
├── tools/
│   ├── analytics/, offer/, assessment/, hris/, hrm/     ← real capabilities, shared, not duplicated
│   ├── google/, microsoft/, atlassian/, github/, notion/
│   ├── firestore/, rag/, a2a/, planners/, prompts/, pubsub/
├── deployment/          ← CI/CD shell scripts (deploy, HITL infra, secrets)
└── docs/                ← master document + a real architecture diagram
```

This structure is itself evidence of the core design principle: **nothing is duplicated per business function.** There is exactly one framework (`agents/common/`), exactly one shared tool library (`tools/`), and exactly one deploy pipeline — every one of the six IQ folders is just *configuration and prompts* sitting on top of that shared machinery, not independent codebases.

### 1.2 Two valid architecture views

**The design/pitch view** — Google's "Gemini Enterprise Agent Platform" reference architecture: three zones (Channels, the Agentic AI Solution zone, Data Connectors) and four pillars inside the center zone — Build (ADK, Model Garden), Scale (Agent Runtime, Sessions, Memory Bank), Govern (Gateway, Registry, Model Armor), Optimize (Trace, Logging, Eval).

**The real deployed view** — confirmed against the repo's own architecture diagram (`docs/architecture_daigram.png`): a single `stratova-gemini` entry point fronts **43 deployed agents** on Vertex AI Agent Engine, grouped into functional suites (Commerce & Content, Enterprise Knowledge, Business Intelligence, HR & People, Sales), all calling out to 7 shared MCP tool servers on Cloud Run (`laabu-agent-gateway`, `rag-mcp`, `session-mcp`, `email-mcp`, `calendar-mcp`, `gemini-ds-mcp`, `web-scraper-mcp`), backed by Firestore, 18 Cloud Storage buckets, and governed by IAM/Audit Logs/Cloud Armor/Secret Manager.

Both are true — one is how it's pitched, the other is how it's actually deployed.

### 1.3 The full request flow, layer by layer, with each layer's *purpose* stated

```
1. CHANNEL LAYER        — a message arrives (Gemini Enterprise chat, or an external AG-UI front end).
                           Purpose: get a message in and an answer out. Knows nothing about business logic.
        ▼
2. GATEWAY LAYER        — Apigee + Model Armor screen the request (rate limits, prompt-injection defense).
                           Purpose: enforce policy once, centrally, instead of every agent doing its own checks.
        ▼
3. ORCHESTRATOR LAYER   — a top-level IQ router (e.g. hr_iq_orchestrator) on Vertex AI Agent Engine.
                           Purpose: understand intent and decide WHICH specialist should handle it —
                           nothing more. It never does the actual work itself.
        ▼  (A2A call — direct agent-to-agent, since the orchestrator already knows its
        ▼   sub-agents by name/description; no discovery protocol needed)
4. SUB-AGENT LAYER      — a specialist (e.g. the recruitment coordinator) with its own reasoning loop.
                           Purpose: hold a multi-step conversation, remember state across steps,
                           decide which of ITS OWN tools/sub-agents to use.
        ▼  (tool call, resolved through the central tool registry)
5. TOOL & DATA LAYER    — an MCP server, a direct API (Calendar/Gmail), or a data operation
                           (Firestore/GCS/RAG). Purpose: execute ONE well-defined operation and
                           return a result. No memory, no judgment, no conversation.
        ▼
   (steps 3-5 repeat as needed — a sub-agent may call several tools, or delegate further)
        ▼
6. GUARDRAIL CHECK      — an after_model_callback (e.g. the HITL escalation guard) verifies the
                           final response against what actually happened, before it's shown to anyone.
        ▼
7. RESPONSE STREAMS BACK — token-by-token (SSE), through the gateway, to the channel.
```

The whole rest of this document is explaining *why* each of these layer boundaries exists exactly where it does, instead of being merged or skipped.

---

## Part 2 — Design Rationale: Nine "Why This, Not That" Decisions

### 2.1 How is a tool actually defined?

**The decision:** a tool is a plain Python function (type-annotated, docstring-driven so the model knows when to call it), registered once in a central `TOOL_BUILDERS` dictionary (`agents/common/adk/core/tool_registry.py`), and turned on per-agent purely through a `tools_config.json` config flag — never through code specific to that agent.

**The alternative considered:** let each agent's own code directly import and wire up whatever tool modules it needs.

**Why that alternative was rejected:** with dozens of agents across seven business functions, direct imports mean every agent has its own copy of "how do I call Gmail," duplicated dozens of times, each one a separately maintained (and separately buggy) integration. Centralizing means: write the tool once, register it once, and any agent can turn it on with a one-line config change — no code change, no redeploy. Concretely: `_bare()` wraps a single module's `get_tools()`, `_bare_many()` bundles several modules under one config key (this is how one `"analytics": {"enabled": true}` line expands into six real tool modules), and `_by_agent()` lets the same config key resolve to different code depending on which agent is asking. `resolve_tools()` fails loudly (`ValueError`) on an unregistered key, so a typo in config breaks the build immediately instead of silently doing nothing at runtime.

### 2.2 Why sub-agents instead of just calling everything as a tool directly?

**The decision:** work that needs its own multi-step reasoning and memory across turns is built as a separate agent (callable via A2A); work that's a single, well-defined operation is built as a plain tool.

**The alternative considered:** one agent per business function holding every capability as a flat list of tools — no further delegation, no A2A calls, just a bigger tool list.

**Why that alternative was rejected — this is the core distinguishing principle, stated generally, not HR-specific:** a tool is a single deterministic function call with no memory between calls — input in, output out, done. It cannot decide "this is actually a two-stage request, do step A before step B," it cannot remember an ID it discovered three turns ago, and it cannot decide on its own, later in the conversation, to trigger a follow-up action nobody explicitly asked for. Those are genuinely agent-shaped problems — they require an ongoing reasoning process, not a fixed function. So the platform draws the line exactly there: **if a unit of work requires judgment and memory across multiple steps, it has to be an agent, because a tool structurally cannot do that; if it's one fixed operation, it stays a tool**, because wrapping a simple deterministic action in another full LLM reasoning loop would only add latency and cost for zero benefit. This is a real trade-off, not "more agents are always better" — every extra agent hop is an extra network call and an extra model invocation, so the platform only pays that cost where the work genuinely needs it.

### 2.3 Why an orchestrator + sub-agent hierarchy, instead of one flat mega-agent with every department's tools?

**The decision:** a lightweight orchestrator per business function whose only job is understanding intent and routing, with all the actual domain logic living in separate sub-agents underneath it.

**The alternative considered:** skip the orchestrator layer entirely — one agent per business function holding every tool for every workflow in that department directly.

**Why that alternative was rejected:** even within one department (say, HR), the combined rule set across recruitment, workforce analytics, onboarding, leave, learning, and compliance is large and, in places, contradictory in emphasis (bias-audited screening rules vs. numeric-accuracy rules for analytics vs. GDPR-sensitive handling for compliance). Cramming all of that into one prompt dilutes the model's attention and measurably hurts tool-selection accuracy as the tool list grows. Splitting into an orchestrator (small prompt, one job: route) plus separate sub-agents (each with only the tools and rules relevant to its own narrow domain) keeps every individual prompt focused, and — just as important operationally — lets each sub-agent be deployed, redeployed, and cost-tracked independently, without touching the others.

### 2.4 Why two different delegation mechanisms — A2A for orchestrator→sub-agent, but a tool registry/MCP for sub-agent→capability — instead of one uniform mechanism?

**The decision:** an orchestrator calls a sub-agent it already knows by name and description directly (A2A, no discovery step); a sub-agent reaches an external capability through the tool registry, which for many integrations resolves to an MCP server with its own discovery protocol.

**The alternative considered:** use one single mechanism everywhere — either make every capability (including other agents) go through MCP-style discovery, or make every external tool a hardcoded direct call like A2A.

**Why that alternative was rejected:** these are genuinely different relationships. An orchestrator's sub-agents are a small, fixed, known set — the orchestrator's own prompt already states which six sub-agents exist and what each does, so paying for a discovery round-trip on every call would be pure overhead. External tool surfaces (calendar APIs, RAG corpora, sourcing services), by contrast, are much larger and change independently of any one agent's code — a new Cloud Run tool server can be registered without touching every agent that might want it, which is exactly what a registry/discovery-based approach buys you. Using the heavier mechanism (discovery) where it isn't needed (fixed, small, known relationships) would slow every orchestrator call down for no benefit; using the lighter mechanism (hardcoded calls) where the tool surface actually changes independently would mean editing every sub-agent's code every time a new tool server is added.

### 2.5 Why does agent config live in Firestore + GCS, instead of being baked into the deployed container image?

**The decision:** an agent's prompt and tool configuration are stored as GCS text files, referenced from a Firestore document, and re-fetched on a 60-second TTL cache — not compiled into the deployed code.

**The alternative considered:** put `prompt.md` and `tools_config.json` inside the container image at build time, like normal application config.

**Why that alternative was rejected:** prompt and routing-rule tuning is the single highest-frequency change on a platform like this — adjusting a guardrail, fixing a trigger phrase, changing a threshold. If every one of those tiny edits required a full rebuild and redeploy through all five CI/CD gates (design doc, security scan, budget report, eval, budget-alert check), iteration would be extremely slow and every prompt typo-fix would carry the same process weight as a real feature change. Externalizing config to GCS + Firestore means an edit takes effect on the very next request, within the cache TTL, with zero redeploy — while the actual *code* (the generic builders, which rarely change) still goes through the full gated pipeline when it does change.

### 2.6 Why Vertex AI Agent Engine, instead of hosting agents on plain Cloud Run (which the platform already uses for tool servers)?

**The decision:** agents run on Vertex AI Agent Engine; tool servers run on Cloud Run.

**The alternative considered:** run everything, agents included, on Cloud Run — one consistent hosting model for the whole platform.

**Why that alternative was rejected:** agents and tools have fundamentally different runtime needs. A tool server is stateless — request in, response out, no memory of the last call — which is exactly what Cloud Run's autoscale-to-zero, request-scoped model is built for. An agent is the opposite: it's a stateful, multi-turn conversation that needs session tracking and, for some agents, long-term cross-session memory. Building that state layer yourself on top of Cloud Run (a session store, a memory service, conversation lifecycle management) would mean re-implementing what Agent Engine already provides natively — Sessions and Memory Bank are first-class features of Agent Engine specifically, not something bolted onto generic compute. Using the specialized runtime for the workload that actually needs its features, and generic compute for the workload that doesn't, avoids both over-engineering the simple case and under-building the complex one.

### 2.7 Why does every agent stream its response, instead of returning one complete answer at the end?

**The decision:** every deployed agent is wrapped in `StreamingAdkApp`, which forces Server-Sent-Events streaming, token by token.

**The alternative considered:** let each agent return its answer as one complete block once fully generated (simpler request/response model).

**Why that alternative was rejected:** these agents are consumed through a live chat surface (Agentspace, or an external AG-UI front end). A multi-step agent call — one that has to route, then delegate to a sub-agent, then call several tools — can genuinely take several seconds. A non-streamed agent sits silent that whole time, which reads to a user as "broken" or "frozen," not "thinking." Streaming means the user sees tokens arriving immediately once generation starts, and (per the platform's UI conventions) even tool-call-in-progress events can be surfaced as visible status. Forcing this centrally, in one shared wrapper, also means no individual agent's developer has to remember to configure it correctly — it's simply true of every deployed agent by construction, not an opt-in each team might forget.

### 2.8 Why does a dedicated HITL escalation guard exist, instead of trusting the model to accurately report whether it escalated something?

**The decision:** an `after_model_callback` scans the model's own response text for escalation-outcome language, then independently checks the real event history for that turn for a genuine `escalate_to_human` tool call — and overwrites the response with an honest fallback if the claim doesn't match reality.

**The alternative considered:** trust the model's own natural-language claim about what it did (if it says "I've escalated this," take that at face value).

**Why that alternative was rejected:** this is a real, observed failure mode of LLM agents, not a hypothetical — a model can *describe* calling a tool, complete with a plausible-looking fabricated ticket ID, without ever actually invoking it. Human-in-the-loop escalation exists specifically to catch high-risk situations a human needs to review; if the model can silently fabricate having done that, the entire safety mechanism is defeated without anyone noticing, because the failure is invisible unless someone specifically checks the real event log against the claimed outcome. Building an automated check that does exactly that comparison, on every single response, closes that gap without relying on the same untrustworthy channel (the model's own text) to self-report honestly.

### 2.9 Why one leader agent (LAABU) owning every external integration, instead of letting each of the six IQs integrate with external systems directly?

**The decision:** no specialist IQ queries enterprise data or an external system directly — every integration is owned by LAABU (Knowledge IQ), and other IQs consume knowledge only through it.

**The alternative considered:** let each IQ (Sales, HR, Finance, etc.) maintain its own direct integrations to whatever systems it needs (its own Google Drive connector, its own Slack connector, and so on).

**Why that alternative was rejected:** with seven independent integration points to, say, Google Drive, you get seven separately secured, separately audited, separately maintained connections to the same system — more attack surface, more inconsistency in how permissions are enforced, and a real risk of two IQs answering the same factual question differently because they're reading through different connectors with different caching or access scope. Centralizing every integration under one leader means there's exactly one place that owns "how do we talk to Google Drive," one consistent permission model, and one source of truth every other agent is guaranteed to be reading from — the cost is that every specialist IQ has an extra hop (ask LAABU) instead of going direct, which is deliberately accepted in exchange for consistency and auditability across the whole platform.

### 2.10 What "state" is in Laabu, and how it's actually used, before the two rationale sections below

Before the "why," it's worth pinning down the "what," since it's the load-bearing concept behind both decisions that follow.

**What state is.** A raw LLM call is stateless — text in, text out, no memory of the previous call. "State" is the piece of the system, sitting *outside* the model, that remembers what already happened and feeds it back in on the next call. In Laabu, concretely, that's a key-value dict attached to the ADK `Session` object (`session.state`); any tool function gets a `tool_context`/`callback_context` handed to it by the runtime and reads or writes `tool_context.state["key"]` directly. The ADK runtime persists that dict across every turn of the same session automatically — nothing in the codebase has to save it to a database after each turn and reload it before the next.

**How Laabu actually uses it, end to end:**
- **Within one agent, across turns:** while `talent_sourcing_agent` works through "find candidates for JD-4021," it writes the resolved JD ID and shortlisted candidate IDs into state as it goes, so three tool calls later it can hand `interview_coordination_agent` a real candidate ID instead of asking the model to re-derive it from the transcript.
- **Across agents (the handoff keys, 2.11 below):** `new_hire`, `approval_required` / `approved_by`, `contract_status` — one agent writes a named key, another agent watches for it and reacts. CRIZ (Admin IQ) writing `new_hire` is the entire trigger for `hr_onboarding_agent` to start onboarding.
- **As a safety gate:** the HITL pattern (`approval_required` set by an agent, `approved_by` set by a human) pauses a risky action and resumes it purely by both sides checking the same state, no separate queueing system.
- **Long-term, via Memory Bank (2.12 below):** facts meant to survive past the current conversation — an employee's manager, a signed contract's terms — get promoted out of session state into Memory Bank, so a later, unrelated conversation can recall them without replaying the original one.

The two sections below are the "why built this way" for each half of that.

### 2.11 Why cross-agent handoff through small, named session-state keys, instead of shared database access or keeping agents fully memoryless?

**The decision:** coordination between agents runs entirely through small, named key-value entries in shared session state — e.g. `new_hire`, `approval_required` / `approved_by`, `contract_status` — that one agent writes and another agent watches for and reads. Mechanically, this is a plain dict on the ADK `Session` object (`session.state`); every tool function receives a `tool_context` (or `callback_context`) handed to it by the runtime, and reads/writes `tool_context.state["key"]` directly. The framework persists that dict across turns of the same session automatically, so nothing in the codebase has to hand-roll "save state to a DB after every turn, reload it before the next."

**The alternatives considered:** two, rejected for different reasons —
(a) give every agent direct read/write access to a shared database, so any agent could query any other agent's data directly; or
(b) keep agents fully memoryless between turns and have the model re-derive whatever it needs from the raw conversation transcript every time.

**Why those alternatives were rejected:**
- **(a) Shared DB access** breaks the same modularity Part 1.1 and Part 2.9 depend on. Every IQ would need to know the internal schema of every other IQ's data — an HR IQ change to how it stores candidate records could silently break Admin IQ if Admin IQ queries that table directly — and it multiplies the audit/permission surface the exact way 2.9 rejected letting each IQ integrate with external systems directly: now every pair of IQs needs carefully scoped cross-DB permissions instead of one narrow, named contract.
- **(b) No state at all** doesn't just make coordination slower, it makes it structurally impossible. A raw LLM call is stateless — text in, text out — with no memory of a previous call unless that context is explicitly resent. Even within a single agent's own multi-step tool-calling loop (route → call tool → get result → call another tool), without something to persist the result of step one, step three would have no way to reference it except by asking the model to re-read and re-extract it from the transcript on every step — slower, more tokens, and non-deterministic, since the model can misremember or fabricate a value (a candidate ID, a JD ID) it already correctly resolved several turns earlier. This is the same structural gap Part 2.2 identifies for tools ("a tool is a single deterministic call with no memory between calls"); an agent without state hits the identical wall, just one level up.
- The chosen design — named keys in shared state — keeps the interface between any two agents to the absolute minimum. CRIZ (Admin IQ) finishing onboarding setup writes `new_hire`; `hr_onboarding_agent` is watching for exactly that key and triggers onboarding when it appears. Neither side needs to know anything about how the other is built internally — the key *is* the entire integration surface, the same "own a narrow, well-defined contract instead of a wide direct connection" principle 2.9 applies to external integrations, applied here to agent-to-agent handoff.
- The HITL pause/resume mechanism from 2.8 falls directly out of this same state design rather than needing separate infrastructure: an agent about to take a risky action sets `approval_required = True` and halts that branch; nothing needs to poll in real time — the next time that state is checked, if `approved_by` is still empty the gate is still shut, and once a human approves and `approved_by` gets set, the agent's own logic sees it's clear to continue. "Pause until a human approves" is nothing more than one flag one side sets and the other side checks — no dedicated queueing service, no separate approvals database — which is also exactly why the escalation guard in 2.8 has something concrete to verify against (the real event history plus this state), rather than only the model's own self-reported claim.

### 2.12 Why split state into two tiers — short-lived Session state and long-lived Memory Bank — instead of one flat memory store?

**The decision:** session state (the handoff keys above, "which candidate did we just discuss," HITL flags) lives only for the duration of one conversation/workflow instance; separately, Memory Bank holds facts meant to be recalled in a completely different, later conversation (e.g. "this employee's manager is X"). These are deliberately two different stores with two different lifespans, both provided natively by Vertex AI Agent Engine (2.6) rather than one undifferentiated memory API.

**The alternative considered:** a single unified memory store — every fact the platform ever produces, whether it matters for the next five minutes of one workflow or is meant to be true indefinitely, written to the same place.

**Why that alternative was rejected:** the two kinds of fact have opposite correct lifetimes, and conflating them breaks both directions. A handoff key like `approval_required` or "which candidate this exact conversation is discussing" is workflow noise the moment that conversation ends — if it lived in the same durable store as long-term facts, every future retrieval would have to sift expired, conversation-specific context out of genuinely durable knowledge, and cleanup logic would have to be invented to age it out. Conversely, a fact that should outlive the conversation that established it (an employee's manager, a contract's finalized terms) would be lost the instant that session ended if it were only ever session-scoped, forcing every later, unrelated conversation to re-derive it from scratch — which is precisely the redundant re-derivation problem state exists to avoid in the first place (2.11). Keeping the two tiers separate lets session state expire naturally with no cleanup code, while Memory Bank stays the one place anything durable is deliberately promoted to — a conscious decision each time, not an accident of everything landing in the same undifferentiated pile.

---

## Closing Note

This document is deliberately reasoning-first — for the underlying facts, technology details, and step-by-step traces these decisions are built on, see `Laabu_Technology_Stack_Explained.md` (every technology, what/why/how) and `Laabu_Interview_Prep_Document.md` (full narrative, workflow traces, and general Q&A). Use this one specifically when the question in the room is "why," not "what."
