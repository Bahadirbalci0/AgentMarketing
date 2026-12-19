# AgentMarketing

**Test your idea, campaign or website with a panel of AI customers, before you spend money on real ones.**

[Türkçe](README.tr.md)

AgentMarketing is a free, open-source app that runs on your computer. Describe what you want to launch and who it is for; a panel of AI personas, each with their own age, income, habits and attitude, tells you what they think. You get a report in Turkish or English.

- **Campaign and idea test.** Which price range is acceptable? Which month should you launch? Which slogan or offer works best? Which channels reach your audience? What stops people from buying? Add your own questions too.
- **Site and landing page test.** Personas open your page in a real browser and try to complete a task (sign up, buy, find the price). You see who completed it, where they got stuck and what confused them.

> **Read the results as a first screen, not as the truth.** The answers come from AI personas, not real customers. Simulated panels tend to be more positive and less varied than real people. Use AgentMarketing to drop weak ideas early and cheaply and to decide what to test with real customers.

## What it looks like

Describe the product and the audience, choose the questions, and see the estimated cost before you start:

![The campaign test form, filled in for a coffee subscription](docs/app-en.png)

The report opens in your browser (this example is in Turkish; reports can also be in English):

![First part of a sample report in Turkish: purchase interest, price sensitivity chart and purchase intent at three prices](docs/report-tr.png)

**[Open the full sample report (PDF, Turkish)](docs/sample-report-tr.pdf)**: a made-up coffee subscription, 20 personas, $0.07. (December 2026 run, without the written summary.)

> **Reading the prices in this example:** the panel has only 20 personas. The Van Westendorp optimal price (374 TRY) measures how people perceive prices, not whether they intend to buy. That is why purchase intent can be 0% at 349 TRY. Read the two results together.

## How it compares

| | Hosted synthetic research tools | AgentMarketing |
|---|---|---|
| Price | Paid plans, for example [PersonaHive Starter](https://personahive.ai/pricing) at $79/month or [Synthetic Users](https://www.syntheticusers.com/pricing) from $12,500/year (checked 19 December 2026) | Free; you pay for API usage |
| Where data goes | The vendor's servers | Stays on your computer; prompts go to the selected API provider |
| Language | Mostly English | Turkish and English |
| Source | Closed | Open (MIT) |

## Get started

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and an Anthropic or OpenAI API key.

```bash
git clone https://github.com/Bahadirbalci0/AgentMarketing.git
cd AgentMarketing
uv run agentmarketing
```

The app opens in your browser at `http://127.0.0.1:8765`. Go to **Settings**, select **Anthropic (Claude)** or **OpenAI**, paste that provider’s API key, and save.

**Getting a Claude API key:** create an account at [platform.claude.com](https://platform.claude.com), add a small amount of credit, and create a key under *API Keys*. A Claude Pro or Max subscription does not include API access; the API is billed separately, by usage.

**For site tests**, install the browser once:

```bash
uv run playwright install chromium
```

The first run also downloads a small embedding model (about 220 MB) that runs locally.

## What it costs

You pay Anthropic for the model calls; AgentMarketing itself is free. The app shows an estimate before every run, stops at the spending limit you set, and prints the actual cost in every report.

| Test | Estimated cost |
|---|---|
| Campaign test, 40 personas | about $0.04–0.15 |
| Campaign test, 200 personas | about $0.09–0.35 |
| Site test, 3 personas × 15 steps | about $0.65–3.30 |

These are estimates from token counts with the default Claude models, not yet measured on many real runs. With OpenAI, routine calls cost about 10 times more (GPT-6.1 Terra instead of Claude Haiku 5.5); the app adjusts its estimate to the selected provider. The real cost of each run is in its report and in `usage.json`. If the price of the model in use is unknown, a run with a spending limit stops instead of counting it as free.

What our own runs actually cost (Claude Haiku 5.5, plus Sonnet 5.5 for the campaign summary; December 2026):

| Run | Personas | Cost |
|---|---|---|
| Campaign test with prices, three messages and one extra question | 20 | $0.07 |
| Survey benchmark, Turkey, five questions | 500 | $0.25 |
| Survey benchmark, four countries, five questions | 1,400 | $0.61 |

How cost is kept low:

- Routine work (describing a page, answering a survey) runs on Claude Haiku 5.5 with low thinking effort; only planning and the final summary use Claude Sonnet 5.5.
- System prompts are cached, so repeated instructions are billed at a fraction of the input price.
- Campaign tests ask each persona everything in one call, plus a second short call if you enter candidate prices (so those prices do not influence the open price questions).
- Site tests reflect once per step instead of continuously, score memories in batches, and can send pages in a compact, lossless format (`observation_format: "compact"` in `conf/base.yaml`, 30–45% fewer page tokens).
- Embeddings are computed locally, for free.

## What is in a campaign report

- Purchase interest and a yes / maybe / no split, overall and by adopter segment (innovators to laggards)
- Van Westendorp price sensitivity: acceptable price range, optimal and indifference points
- Purchase intent and a revenue index at your candidate prices
- Best months to launch or run the campaign
- Concept / message comparison (shown to each persona in random order)
- Channels, reasons not to buy, what would convince people, quotes, answers to your own questions
- Optional visual test: upload an ad, packaging, logo or poster and see how much it appeals and why
- A short summary with recommendations, written from the numbers above
- A "Save as PDF" button to share the report

The panel is built with a realistic mix of adopter segments (most people are not early adopters), which counters the tendency of AI personas to be enthusiastic. For studies in Turkey, each persona's age, gender and province are drawn from official population data (TÜİK, via Eurostat for age and sex) within the range you set or describe ("25-40 yaş arası, İstanbul'da yaşayan anneler"). The report states how the panel was built; national shares are an assumption, not your customers' distribution.

If you sell to businesses, answer "Who are your customers?" with *Businesses* (or *Both*, e.g. a logistics site whose senders are firms and recipients are people; the panel is then split half and half). Business personas are decision-makers in firms: for Turkey, sector and size class are drawn from the number of enterprises (Eurostat business demography, compiled by TÜİK), the province by population share, and the persona's role (owner, purchasing, day-to-day user) by firm size. Name the sector in the audience ("e-ticaret satıcıları, üreticiler") to restrict it. Outside Turkey the model only gets size and role hints.

Templates (new product idea, pricing, campaign timing, name or slogan test) pre-select the right questions. After a run you can chat with any persona to ask follow-up questions.

## For developers

Everything the app does is also available from Python:

```python
import asyncio
from simulated_web_agent.campaign import Study, run_study

study = Study(
    product_name="Coffee subscription",
    product_description="Freshly roasted local coffee delivered monthly.",
    audience="Remote office workers aged 25-40 in Istanbul",
    language="en",
    personas=40,
    candidate_prices=[149, 199, 249],
)
result = asyncio.run(run_study(study))
print(result["report"])
```

Site tests can also be run from the command line (`uv run -m src.simulated_web_agent.main --help`) or in batches (`conf/runConfig.yaml`, `uv run -m src.simulated_web_agent.main.run`). Settings such as provider (`anthropic`, `openai` or `aws`), spending limit and page format are in `conf/base.yaml`.

Run the tests (no API key needed):

```bash
uv run pytest
```

## How accurate is it?

We asked 1,000 personas for Turkey five questions from the official Eurostat survey on internet use, without showing them any survey figures:

| Share of people who… | Panel | Official |
|---|---|---|
| bought something online (12 months) | 59.9% | 56.0% |
| used internet banking (3 months) | 68.0% | 69.2% |
| used social networks (3 months) | 72.9% | 82.8% |
| sold something online (3 months) | 15.3% | 10.5% |
| used generative AI (3 months) | 34.7% | 34.3% |

Most country totals are close (social networks is 10 points too low); age and gender groups are less reliable. Predicting real sales has not been tested yet. [All results and method](docs/benchmarks.md).

### Compared with TinyTroupe

Same 244 personas in four countries, same five questions, same model (Claude Haiku 5.5). Average error in points, lower is better:

| | Turkey | Germany | France | Italy | Mean |
|---|---|---|---|---|---|
| AgentMarketing, asked for a likelihood (how the app works) | 8.1 | 8.3 | 9.1 | 8.5 | **8.5** |
| AgentMarketing, asked yes or no | 8.7 | 15.2 | 14.8 | 16.1 | 13.7 |
| [TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0, asked yes or no | 10.5 | 18.7 | 18.0 | 12.8 | 15.0 |

The gain comes mostly from how the question is asked. When both tools ask yes or no, the difference is too small to be sure of. TinyTroupe ran through our own Claude adapter, without prompt caching. This is our own test. [Method, costs and limits](docs/benchmarks.md#compared-with-tinytroupe).

## Roadmap

- [x] Run on a Claude API key alone, with local embeddings
- [x] Spending limit and cost estimate before each run
- [x] Campaign and idea testing: price, timing, concepts, channels, custom questions
- [x] Local web app in Turkish and English
- [x] Panel demographics from TÜİK data, visual test, persona chat, templates, PDF export
- [x] Measure accuracy against official survey results (Eurostat, Turkey and three EU countries)
- [ ] Check predictions against real campaign results
- [ ] Personas from real data: Google Analytics exports, survey or CRM files, with personal data removed on your machine
- [ ] A/B testing of two pages with the same personas
- [ ] Local models (Ollama, vLLM) for fully offline use

## Use it responsibly

Run site tests only on pages you own or have permission to test. Do not present simulated answers as real customer research.

## Contributing

Issues and pull requests are welcome. For larger changes, open an issue first so we can agree on the approach.

## License

[MIT](LICENSE). The site-testing engine is built on [UXAgent](https://github.com/neuhai/UXAgent) (Lu et al., 2025, [arXiv:2504.09407](https://arxiv.org/abs/2504.09407)).
