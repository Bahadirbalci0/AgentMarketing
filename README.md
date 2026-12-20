# AgentMarketing

**Test your idea, campaign or website with a panel of AI customers, before you spend money on real ones.**

[Türkçe](README.tr.md)

AgentMarketing is a free, open-source app that runs on your computer. Describe what you want to launch and who it is for; a panel of AI personas, each with their own age, income, habits and attitude, tells you what they think. You get a report in Turkish or English.

- **Campaign and idea test.** Which of your product ideas would find more buyers? What stops people from buying? Which channels reach your audience? What do people think of your messages? Add your own questions too.
- **Site and landing page test.** Personas open your page in a real browser and try to complete a task (sign up, buy, find the price). You see who completed it, where they got stuck and what confused them.

> **Read the results as a first screen, not as the truth.** The answers come from AI personas, not real customers. Simulated panels tend to be more positive and less varied than real people. Use AgentMarketing to drop weak ideas early and cheaply and to decide what to test with real customers.

## What it looks like

Describe the product and the audience, choose the questions, and see the estimated cost before you start:

![The campaign test form, filled in for a coffee subscription](docs/app-en.png)

The report opens in your browser (this example is in Turkish; reports can also be in English):

![Part of a sample report in Turkish: four product ideas ranked by purchase likelihood, and how the personas see the price](docs/report-tr.png)

**[Open the full sample report (PDF, Turkish)](docs/sample-report-tr.pdf)**: a made-up coffee subscription, 20 personas, $0.07. (December 2026 run.)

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

The app opens in your browser at `http://127.0.0.1:8765`. Go to **Settings**, select **Anthropic (Claude)** or **OpenAI**, paste that provider's API key, and save.

**Getting a Claude API key:** create an account at [platform.claude.com](https://platform.claude.com), add a small amount of credit, and create a key under *API Keys*. A Claude Pro or Max subscription does not include API access; the API is billed separately, by usage.

**For site tests**, install the browser once:

```bash
uv run playwright install chromium
```

The first site test also downloads a small embedding model (about 220 MB) that runs locally.

## What it costs

You pay your API provider for the model calls; AgentMarketing itself is free. The app shows an estimate before every run, stops at the spending limit you set, and shows the actual cost in every report.

| Test | Estimated cost |
|---|---|
| Campaign test, 40 personas | about $0.04–0.15 |
| Campaign test, 200 personas | about $0.09–0.35 |
| Site test, 3 personas × 15 steps | about $0.65–3.30 |

These are estimates from token counts with the default Claude models, not yet measured on many real runs. With OpenAI, routine calls cost about 10 times more (GPT-6.1 Terra instead of Claude Haiku 5.5); the app adjusts its estimate to the selected provider. The real cost of each run is in its report and in `usage.json`. If the price of the model in use is unknown, a run with a spending limit stops instead of counting it as free.

What our own runs actually cost (Claude Haiku 5.5, plus Sonnet 5.5 for the campaign summary; December 2026):

| Run | Personas | Cost |
|---|---|---|
| Campaign test with four ideas, prices, three messages and one extra question | 20 | $0.07 |
| Survey benchmark, Turkey, five questions | 500 | $0.25 |
| Survey benchmark, four countries, five questions | 1,400 | $0.61 |

How cost is kept low:

- Routine work (creating personas, answering questions, reading a page) runs on Claude Haiku 5.5, mostly with low thinking effort. Claude Sonnet 5.5 is used for the final summary and, in site tests, for planning and reflection.
- Site tests cache the longer system prompts, so repeated instructions are billed at a fraction of the input price.
- Campaign tests ask each persona everything in one call, plus a short call each for candidate prices and for comparing ideas (so they do not influence the other answers).
- Site tests reflect once per step instead of continuously, score memories in batches, and can send pages in a compact, lossless format (`observation_format: "compact"` in `conf/base.yaml`, 30–45% fewer page tokens).
- Embeddings are computed locally, for free.

## What is in a campaign report

- Purchase interest and a yes / maybe / no split, overall and by adopter segment (innovators to laggards)
- Product idea comparison: 2–8 ideas ranked by purchase likelihood
- How personas see the price (Van Westendorp and your candidate prices); not a price recommendation
- Busiest sales months by type of shop, from official Eurostat data (Turkey only)
- Concept / message comparison: the panel's preference, not a predicted winner
- Channels, reasons not to buy, what would convince people, quotes, answers to your own questions
- Optional visual test: upload an ad, packaging, logo or poster and see how much it appeals and why
- A short summary with recommendations, written from the numbers above
- A "Save as PDF" button to share the report

The panel is built with a realistic mix of adopter segments (most people are not early adopters), which counters the tendency of AI personas to be enthusiastic. For studies in Turkey, each persona's age, gender and province are drawn from official population data (TÜİK, via Eurostat for age and sex) within the range you set or describe ("25-40 yaş arası, İstanbul'da yaşayan anneler"). The report states how the panel was built; national shares are an assumption, not your customers' distribution.

If you sell to businesses, answer "Who are your customers?" with *Businesses* (or *Both*, e.g. a logistics site whose senders are firms and recipients are people; the panel is then split half and half). Business personas are decision-makers in firms: for Turkey, sector and size class are drawn from the number of enterprises (Eurostat business demography, compiled by TÜİK), the province by population share, and the persona's role (owner, purchasing, day-to-day user) by firm size. Name the sector in the audience ("e-ticaret satıcıları, üreticiler") to restrict it. Outside Turkey the model only gets size and role hints.

Templates (new product idea, idea comparison, price perception, campaign timing, name or slogan test) pre-select the right questions. After a run you can chat with any persona to ask follow-up questions.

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

Site tests can also be run from the command line (`uv run -m src.simulated_web_agent.main --help`) or in batches (`conf/runConfig.yaml`, `uv run -m src.simulated_web_agent.main.run`). The provider (`anthropic`, `openai` or `aws`) and spending limit for these runs, and the page format for all site tests, are set in `conf/base.yaml`.

Run the tests (no API key needed):

```bash
uv run pytest
```

## How accurate is it?

**It knows Turkey well.** We asked 1,000 personas five questions from the official Eurostat survey, without showing them the figures. Four of the five results came within 5 points of the official ones:

| Share of people who… | Panel | Official | Source |
|---|---|---|---|
| used generative AI (3 months) | 34.7% | 34.3% | [Eurostat](https://doi.org/10.2908/ISOC_AI_IAIU) |
| used internet banking (3 months) | 68.0% | 69.2% | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |
| bought something online (12 months) | 59.9% | 56.0% | [Eurostat](https://doi.org/10.2908/ISOC_EC_IB20) |
| sold something online (3 months) | 15.3% | 10.5% | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |
| used social networks (3 months) | 72.9% | 82.8% | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |

**It ranks products well by how many people would buy them.** For 40 grocery products, the panel's order came close to what 2,058 real people in a US study said they would buy (rank correlation 0.74). Source: Twin-2K-500 [data](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500) and [paper](https://arxiv.org/abs/2505.17479).

**Repeat runs give similar results.** We ran the same campaign 5 times with new personas; the expected share of buyers stayed between 12.6% and 13.6% every time.

### Cheaper and more accurate than Microsoft TinyTroupe

In our survey test, with the same model and the same personas:

| | AgentMarketing | [Microsoft TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0 |
|---|---|---|
| Average error (lower is better) | **8.5 points** | 15.0 points |
| Cost of 1,000 personas | **about $0.44** | about $4.30 |

Our error was lower in all four countries. <sub>Our own test: 244 personas, five questions on internet use. AgentMarketing asked for a likelihood, TinyTroupe yes or no; most of the gap comes from that. TinyTroupe ran through our own adapter, without prompt caching.</sub>

[Test results and limits](docs/benchmarks.md)

## Sources and papers

Used in our tests and in the app:

- [Eurostat](https://ec.europa.eu/eurostat): surveys on internet use and [monthly retail sales](https://doi.org/10.2908/STS_TRTU_M)
- Toubia et al., 2025, [Twin-2K-500](https://arxiv.org/abs/2505.17479): answers of 2,058 US adults
- Matias et al., 2021, [The Upworthy Research Archive](https://doi.org/10.1038/s41597-021-00934-7): real headline tests
- Salem et al., 2025, [TinyTroupe](https://arxiv.org/abs/2507.09788): Microsoft's persona simulation
- Lu et al., 2025, [UXAgent](https://arxiv.org/abs/2504.09407): the basis of the site-testing engine

Related research:

- Maier et al., 2025, [LLMs Reproduce Human Purchase Intent](https://arxiv.org/abs/2510.08338)
- Brand, Israeli and Ngwe, 2023, [Using LLMs for Market Research](https://doi.org/10.2139/ssrn.4395751)

## Roadmap

- [x] Run on a Claude API key alone, with local embeddings
- [x] Spending limit and cost estimate before each run
- [x] Campaign and idea testing: product ideas, price perception, concepts, channels, custom questions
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
