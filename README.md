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

**[Open the full sample report (PDF, Turkish)](docs/sample-report-tr.pdf)**: a made-up coffee subscription, 20 personas, $0.07. Nobody in the panel gave a clear yes; the report shows why (two packs a month is too much, and people want to taste it and see the price first). The answers come from a run on 18 December 2026, before purchase was asked as a likelihood. The price points were recalculated with the current code, and the written summary is left out because it quoted the old ones.

## How it compares

| | Hosted synthetic research tools | AgentMarketing |
|---|---|---|
| Price | Monthly or yearly plans, from about $10/month up to $12,500/year | Free; you pay for API usage |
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

We check the panel against official survey results that the personas never see. `benchmarks/eurostat.py` builds panels the way a study does and asks every persona five questions from the Eurostat ICT household survey (people aged 16–74, 2026). Personas get no survey figures: only who they are. Results below use probability answers (each persona gives a likelihood, the code draws yes or no), Claude Haiku 5.5, two runs (seeds 7 and 11), 200 personas for Turkey and 100 for each other country; one run costs about $0.23.

| Share of people who… | Turkey panel | Turkey official | Germany panel | Germany official |
|---|---|---|---|---|
| bought something online (12 months) | 58–61% | 56.0% | 69–71% | 81.5% |
| used internet banking (3 months) | 69–70% | 69.2% | 74–79% | 73.9% |
| used social networks (3 months) | 75–76% | 82.8% | 49–61% | 62.7% |
| sold something online (3 months) | 13–16% | 10.5% | 17–18% | 27.8% |
| used generative AI (3 months) | 34–36% | 34.3% | 31–33% | 41.9% |

A larger run for Turkey (19 December 2026, 1,000 personas: seeds 23 and 29, 500 each):

| Share of people who… | Panel | Official | Difference (points) |
|---|---|---|---|
| bought something online (12 months) | 59.9% | 56.0% | +3.9 |
| used internet banking (3 months) | 68.0% | 69.2% | −1.2 |
| used social networks (3 months) | 72.9% | 82.8% | −9.9 |
| sold something online (3 months) | 15.3% | 10.5% | +4.8 |
| used generative AI (3 months) | 34.7% | 34.3% | +0.4 |

More personas did not fix the differences between groups, so they are a bias of the panel and not chance. Online shopping is too low at ages 25–34 (75% against 83%) and too high at 65–74 (24% against 10%), and the gap between men and women in internet banking is too small (71% and 65% against 82% and 56%).

These questions are about general behaviour. Whether the panel predicts sales, prices or the winning message of a real campaign **has not been tested yet**.

What we learned from the smaller runs:

- Mean absolute error over all groups (sex, age bands) and four countries (Turkey, Germany, France, Italy): about 9–11 points, also on the four questions we never tuned on.
- Country totals are close for Turkey and Italy; Germany and France come out too low on several questions.
- Age groups are the weak spot: the panel overstates online activity of Turkish 65–74 year olds (22–28% against 9.6%) and understates it for older Germans and French people. Read subgroup numbers as direction, not as exact figures.
- Asking for a likelihood instead of a direct yes/no cut the error on held-out questions from 13.5 to 9.5 points and fixed the sign of the gender gap. Adding code-drawn education, settlement type and employment to personas made results worse (every country came out lower), so it is not used.

Run it yourself: `python -m benchmarks.eurostat --mode probability --n-tr 200 --n 100` (uses your API key).

### Compared with TinyTroupe

[TinyTroupe](https://github.com/microsoft/TinyTroupe) is Microsoft's open-source library for simulating people with language models. On 19 December 2026 we gave 300 personas built by AgentMarketing (150 for Turkey, 50 each for Germany, France and Italy) the same five survey questions in both tools, with the same model (Claude Haiku 5.5). TinyTroupe gave a usable answer for 244 of them; the errors below are for those 244. Lower is better.

| Average error (points) | Turkey | Germany | France | Italy | Mean |
|---|---|---|---|---|---|
| AgentMarketing, asked for a likelihood (how the app works) | 8.1 | 8.3 | 9.1 | 8.5 | **8.5** |
| AgentMarketing, asked yes or no | 8.7 | 15.2 | 14.8 | 16.1 | 13.7 |
| TinyTroupe 0.9.0, asked yes or no | 10.5 | 18.7 | 18.0 | 12.8 | 15.0 |

| Cost | Personas | Total | Per persona |
|---|---|---|---|
| AgentMarketing, including creating the personas | 1,400 | $0.61 | about $0.0004 |
| TinyTroupe, with personas already created | 300 | $1.30 | about $0.0043 |

How to read this:

- **The gain comes mostly from how we ask, not from a better engine.** When both tools ask yes or no, the difference (13.7 against 15.0) is too small to be sure of. Asking for a likelihood is what lowers the error.
- We also asked TinyTroupe for likelihoods, but only Turkey was finished before our API credit ran out. On the 113 of 150 personas it answered, its error was 15.2 points against 9.7 for AgentMarketing.
- TinyTroupe does not officially support Claude. We connected it through our own adapter, which may have cost it some answers and accuracy, and which did not use prompt caching, so TinyTroupe can probably be run for less than shown.
- TinyTroupe simulates people who think, act and talk to each other, which takes more and longer calls (about 35,000 input tokens per persona here). It can do things this survey does not measure.
- This is our own test, on five questions about internet use. It says nothing about predicting sales.

## Roadmap

- [x] Run on a Claude API key alone, with local embeddings
- [x] Spending limit and cost estimate before each run
- [x] Campaign and idea testing: price, timing, concepts, channels, custom questions
- [x] Local web app in Turkish and English
- [x] Panel demographics from TÜİK data, visual test, persona chat, templates, PDF export
- [x] Measure accuracy against official survey results (Eurostat, Turkey and three EU countries)
- [ ] Personas from real data: Google Analytics exports, survey or CRM files, with personal data removed on your machine
- [ ] A/B testing of two pages with the same personas
- [ ] Local models (Ollama, vLLM) for fully offline use

## Use it responsibly

Run site tests only on pages you own or have permission to test. Do not present simulated answers as real customer research.

## Contributing

Issues and pull requests are welcome. For larger changes, open an issue first so we can agree on the approach.

## License

[MIT](LICENSE). The site-testing engine is built on [UXAgent](https://github.com/neuhai/UXAgent) (Lu et al., 2025, [arXiv:2504.09407](https://arxiv.org/abs/2504.09407)).
