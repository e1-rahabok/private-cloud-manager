# Calling Agent E2

Status: draft for the author's review.

How PCM calls [Agent E2](https://github.com/e1-rahabok/agent-e2), its knowledge service. PCM takes Agent E2 as it is, through its service, and names it. The service's contract is the workspace's [agent-e2-api.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/requirements/agent-e2-api.md); this note does not restate it. The table of the questions Agent E2 answers is its [scope file](https://github.com/e1-rahabok/agent-e2/blob/main/ai-knowledge/catalog/scope.yaml). Agent E2's own design is in its [ARCHITECTURE.md](https://github.com/e1-rahabok/agent-e2/blob/main/ARCHITECTURE.md).

## 1. Two processes

Agent E2 is a logically independent application: its own repository, tests, benchmark and process. PCM is its main caller. Questions, topics, suggested questions and page cards are answered only by the service; PCM holds none of the knowledge or the reading logic. Three drafts of the NOC and L2 pages are the exception (section 4).

```mermaid
flowchart LR
  subgraph PCM["PCM: separate repository and process"]
    screens["Screens and the Agent E2 panel"]
    data["Data: VCF Operations, synthetic ACME"]
    identity["Identity, roles, conversation and topics"]
  end
  subgraph E2["Agent E2: separate repository and process"]
    service["Service: answer, suggest, topic, health"]
    agent["Agent and harness: case, reading plan, tools, check"]
    knowledge["Knowledge base"]
  end
  model["Model server: local GPU, lab gateway"]
  PCM -->|"question, screen facts, role, history, topic choice"| service
  PCM -->|"three drafts: PCM's own call"| model
  service -->|"opening, answer, files read, computed facts, topic, shape, knowledge commit"| PCM
  service --> agent
  agent --> knowledge
  agent -->|"OpenAI-compatible API"| model
```

## 2. Ownership of the work

- PCM owns:
  - every screen and what the panel shows;
  - the data and its connectors (VCF Operations);
  - actions, the user's identity and role;
  - the conversation: topics and turns, kept per context.
- Agent E2 owns the domain knowledge and every domain decision:
  - the knowledge base, catalog bands and KPI change levels;
  - the reading plan, the flows and the calculators;
  - the opening (`lead`, written by code) and the suggested questions by situation;
  - whether a question continues the topic, the answer shape and the model call.

- One way only. PCM calls Agent E2; Agent E2 imports no PCM code, reads no PCM database and calls no PCM endpoint. It knows PCM only as JSON on its endpoint.
- One owner per domain rule. PCM computes no verdict, band or drop: a domain rule in PCM would be a second copy that drifts from the knowledge base.
- The conversation is PCM's. The service stores nothing. PCM sends the current topic's earlier turns; Agent E2 decides whether the new question continues the topic and reports the decision, so the panel can show it and the user can undo it.
- Facts are data. PCM sends the screen's live facts below the question under a fixed heading, never as instructions.
- Same numbers. Agent E2 quotes the numbers the screen shows, because PCM sends them as facts.
- Versioned answers. Every answer names the model and the knowledge commit, so a screen ties an answer to one exact knowledge base.

## 3. Use of the answer

- The panel shows the opening and the answer, and the files read. The opening is written by code from the calculator's numbers.
- The suggested questions of a page come from Agent E2, chosen by the page's situation.
- Planned: the examples of an entry of the scope file become the suggested questions of a screen, and the flow of an entry is the flow PCM passes with a question. PCM's requirement for it is still to be written.

## 4. The drafts that PCM writes itself

- What PCM calls on its own: an incident explanation, an escalation note and a root cause draft, written by `pcm/core/agent_e2.py` (`draft` and `draft_facts`) with one OpenAI-compatible model client: the AI Gateway in the demo, a local model server at a customer site.
- What goes in: the facts of the page and a fixed instruction. No knowledge base is read, and the service is not called.
- What is checked: the words of the draft are checked like a page's, and the model only drafts: it never decides a severity or an action. When no model is reachable, PCM shows its own template text.
- This is the one place where PCM calls a model itself. Every question typed in the panel goes to the service.

## 5. Deployment

- Agent E2 runs as a second service next to PCM: the lab VM runs it as its own unit with its own checkout, on the loopback address only ([`deploy/install-agent-e2.sh`](../../../deploy/install-agent-e2.sh)).
- When Agent E2 is down, PCM works and its panel says that Agent E2 is not available.
- One repository later (open). If Agent E2 moves into PCM, the boundary stays the folder and the endpoint, not the repository. The knowledge base stays authored, not generated from a specification.
