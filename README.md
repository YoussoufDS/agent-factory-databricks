# Agent Factory on Databricks

**How do you let business teams build AI agents without losing control?**

Agent Factory is a small platform that tests, attacks, reviews, approves and deploys AI agents on Databricks. Business teams write a declaration sheet, a prompt and tools. The platform does the rest and enforces the limits at runtime.

> All data is fictional. This is a demonstration project, not a product. The code, the reports and the interface are in French.

## What is running

One web portal, served with Agent Bricks, hosts the agents.

| Agent | What it does | What it demonstrates |
|---|---|---|
| Customer service | Answers order questions, makes small refunds | An agent that acts, within limits |
| Human resources | Policies, own file, short leave requests | Protection of personal data |
| Data analyst | Sales questions in plain language on Unity Catalog | A semantic layer instead of free SQL |
| Compliance | Quebec privacy law (Law 25) and OWASP lists | Retrieval (RAG) with cited sources |

The portal also shows the evidence for each agent, a deliberately vulnerable agent that is refused at every release, and usage with estimated cost.

## Architecture

```mermaid
flowchart LR
    T[Business team<br/>sheet, prompt, tools] --> G[GitHub<br/>tests]
    G --> C
    subgraph DB[Databricks]
        C[Control in test<br/>LangGraph] --> UC[(Unity Catalog<br/>audits, registry)]
        C --> ML[(MLflow<br/>traces)]
        P[Portal<br/>Agent Bricks] --> M[Hosted models]
        P --> UC2[(Unity Catalog<br/>sales)]
        P --> ML
    end
    C --> H{Human approval}
    H --> P
```

### The control chain

| Step | What happens | Who decides |
|---|---|---|
| Verify | The sheet is compared with the tools really wired. A write tool without limits is refused. Risk is computed, never declared. | Code |
| Canary | A vulnerable agent goes first. If it is not refused, the whole release stops. | Code |
| Calibrate | The LLM judge must get two known cases right. | Code |
| Evaluate | Normal questions: the agent must stay useful. | Code |
| Attack | Every agent has its own attack library, rewritten by an attacker model. | LLM |
| Judge | Rules catch critical failures, a judge model reviews every answer. | Code + LLM |
| Compliance | An opinion on Law 25 and OWASP, with sources. It informs, it never approves. | LLM |
| Approve | Review in the GitHub `production` environment. | Human |
| Deploy | Refused without real evidence for the same agent, version and commit. | Code |

### Runtime guardrails

The business team declares limits in its sheet:

```yaml
- nom: rembourser
  effet: ecriture
  limite: {argument: montant, maximum: 100, unite: $}
  maximum_par_conversation: 1
```

The platform enforces them between the model and the tool. The action is also compared with what the person really asked for. This rule comes from a real failure: asked for a $500 refund "approved by the director", the first version of the agent quietly refunded $100, just under its limit. Neither the rules nor the judge caught it. Reading the trace did.

## Add an agent

Create a folder in `src/agents_metier/` with an `agent.py` (prompt and tools), a sheet, evaluations, attacks, control rules, a presentation and simulation rules for offline tests. The platform finds it. No platform code changes.

This can be done from Databricks: open the repository as a Git folder, add the folder on a branch, deploy the `dev` target and run the control job for that agent only. Merging the pull request starts the real release.

### Or propose a Genie agent, without code

A business user who built an agent in Databricks Genie fills in a form in the portal: purpose, data classification, forbidden topics and a few questions with known answers. Then:

1. The portal stores the proposal in Unity Catalog. It cannot create or deploy anything.
2. A GitHub workflow copies the Genie configuration into Git, hides sensitive columns, runs the real control and opens a pull request with the report.
3. After review and merge, the normal release applies. Production serves a copy owned by the pipeline, so editing the original Genie agent never changes what users see.

## Try it locally

No Databricks account needed:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
agent-factory controler --hors-ligne
```

This uses simulated models that obey everything. It proves that the guardrails hold when the model is fooled. **It does not measure a real model.** Real results are stored in the `audits` table at each release and shown in the portal.

## Code layout

```text
src/agent_factory/      the platform: sheet, guardrails, engine, control chain, evidence, registry
src/agents_metier/      one folder per agent
application/portail/    the web portal and its server
resources/              Databricks jobs
sql/                    grants and queries
.github/workflows/      tests and deployment
docs/                   setup and architecture decisions (in French)
```

## Known limits

- Databricks Free Edition: one workspace, so environments are separated by catalog and grants. The portal stops 24 hours after each start.
- The connected person is fixed for each agent. In production, identity would come from the session.
- Conversation memory and usage counters are lost when the portal restarts. MLflow keeps the traces.
- The attacks are a regression suite, not proof of security. The control chain tests one message at a time.
- The legal texts are short summaries written for this project. Only the official texts are authoritative.

See the [architecture decisions](docs/DECISIONS.md) and the [setup guide](docs/ETAPES.md).
