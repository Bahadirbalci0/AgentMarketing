# AgentMarketing

**Test your website with AI personas before real users see it.**

AgentMarketing spawns a crowd of simulated users, each with their own background, budget and habits, and lets them use your site in a real browser. They try to complete a task, think out loud while they do it, and fill in a usability survey at the end. You find out where people get stuck before you spend money on real traffic.

> Status: early development. The core simulation works; the features under [Roadmap](#roadmap) are being built.

## How it works

1. **Personas.** You describe your audience (age, gender, shopping habits, or any field you like, each with weights). AgentMarketing generates diverse personas from it.
2. **Browsing.** Each persona opens your site in Chromium (Playwright) and works toward the goal you set, such as "find the cheapest jacket and go to checkout". Personas run in parallel.
3. **Human-like reasoning.** Every agent keeps a memory and loops through perceive → plan → act → reflect, so its behaviour follows its persona rather than a script.
4. **Survey.** When the session ends, each persona answers your questionnaire (for example, the System Usability Scale).
5. **Results.** Logs, action traces, screenshots and survey answers are written to `runs/<timestamp>`.

## Cost tracking

Every model call is counted by purpose (perceive, plan, act, reflect, memory importance, survey, ...). Each session writes `runs/<timestamp>/usage.json`, and batch runs also write `runs/usage_total.json`: calls, input, cached and output tokens, and cost in dollars where the model's price is known.

What has been done to cut cost per run:

- Background reflection runs once per step, not in a loop that keeps calling the model while the agent waits for pages to load. It also stops when the session ends.
- Memory importance is scored in batches of 20 memories per call instead of one call per memory.
- System prompts are marked for prompt caching on Anthropic and Bedrock, so repeated prompts are billed at the cached rate once they are long enough for the model's caching minimum.
- The action step no longer sends the clickable element list three times.
- Optional compact page format (`observation_format: "compact"` in `conf/base.yaml`): pages are sent as a lossless outline instead of HTML. Every element id, text and input value is kept; on the pages measured so far it uses 30-45% fewer tokens. It is off by default until it has been compared with HTML on real runs.

## Roadmap

- [ ] **Lower cost per run**: measure the changes above on real runs, send each page once per step instead of three times, compress repeated page sections, move to current, cheaper models
- [ ] **Budget limit**: a hard spending cap per run, and a cost estimate before you start
- [ ] **Personas from real data**: build personas from Google Analytics exports, survey or CRM CSVs, with personal data removed on your machine before anything reaches a model
- [ ] **A/B testing**: run the same personas on two versions of a page and compare completion rate, steps and survey scores
- [ ] **Local models**: run fully offline with Ollama or vLLM

## Installation

Requires Python and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/Bahadirbalci0/AgentMarketing.git
cd AgentMarketing
uv sync
uv run playwright install chromium
```

Set the key for the model provider you use (`llm_provider` in `conf/base.yaml`: `anthropic`, `openai` or `aws`):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
# or OPENAI_API_KEY, or AWS_ACCESS_KEY_ID + AWS_SECRET_ACCESS_KEY
```

To watch the browser instead of running headless:

```bash
export HEADLESS=false
```

## Quick start

### One agent

```bash
uv run -m src.simulated_web_agent.main --intent "Buy a jacket" --start-url "https://your-site.example" --max-steps 20
```

See `uv run -m src.simulated_web_agent.main --help` for all options.

### Many agents

Edit `conf/runConfig.yaml`, then:

```bash
uv run -m src.simulated_web_agent.main.run
```

| Field | What it does |
|---|---|
| `total_personas` | How many simulated users to create |
| `concurrency` | How many run at the same time |
| `demographics` | Weighted categories personas are sampled from |
| `general_intent` | The task every persona tries to complete |
| `example_persona` | A template that generated personas follow |
| `start_url` | Where each session starts |
| `max_steps` | Maximum actions per persona |
| `questionnaire` | The survey each persona answers at the end |

### Setup UI

A web wizard to configure runs without editing YAML:

```bash
uv run -m src.simulated_web_agent.main.app
cd experiment-ui
npm install
npm run dev
```

## Use it responsibly

Run agents against sites you own or have permission to test. Automated traffic against other people's sites can break their terms of service.

Simulated users are not real users. Use AgentMarketing to catch problems early and cheaply, then confirm with real people.

## Contributing

Issues and pull requests are welcome. If you plan a larger change, open an issue first so we can agree on the approach.

## License

[MIT](LICENSE)

---

Built on [UXAgent](https://github.com/neuhai/UXAgent) (Lu et al., 2025, [arXiv:2504.09407](https://arxiv.org/abs/2504.09407)).
