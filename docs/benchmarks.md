# Benchmarks in detail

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

These questions are about general behaviour. Questions closer to buying are [below](#buying-prices-months-and-headlines). Predicting the real sales of a campaign **has not been tested yet**.

What we learned from the smaller runs:

- Mean absolute error over all groups (sex, age bands) and four countries (Turkey, Germany, France, Italy): about 9–11 points, also on the four questions we never tuned on.
- Country totals are close for Turkey and Italy; Germany and France come out too low on several questions.
- Age groups are the weak spot: the panel overstates online activity of Turkish 65–74 year olds (22–28% against 9.6%) and understates it for older Germans and French people. Read subgroup numbers as direction, not as exact figures.
- Asking for a likelihood instead of a direct yes/no cut the error on held-out questions from 13.5 to 9.5 points and fixed the sign of the gender gap. Adding code-drawn education, settlement type and employment to personas made results worse (every country came out lower), so it is not used.

Run it yourself: `uv run python -m benchmarks.eurostat --mode probability --n-tr 200 --n 100` (uses your API key).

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
- The code and raw results of this comparison are not in the repository yet, so others cannot repeat it for now.

## Buying, prices, months and headlines

December 2026, Claude Haiku 5.5 personas. Pass marks were set before looking at the real answers.

| Question | Compared with | Result |
|---|---|---|
| Which product would more people buy? | 2,058 US adults, 40 grocery products at random prices ([Twin-2K-500](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500)) | Rank correlation 0.74 (95% range 0.53–0.87). Ranking cheaper products first gives 0.62 |
| How many would buy? | same | 38% against 43%; 9 points average error per product. Guessing the same average for every product gives 10.8 |
| Which price? | same | Failed, see below |
| Why do people not buy online? | [Eurostat 2021](https://doi.org/10.2908/ISOC_EC_INB21), Turkey, 8 reasons | Rank correlation 0.64, just at the pass mark; 11 points average error. France 0.67, Germany 0.36 |
| Which month sells most? | [Eurostat monthly sales](https://doi.org/10.2908/STS_TRTU_M), Turkey, 8 types of shop | Top month in the official top three for 5 of 8. Always answering September gives 6 |
| Which headline gets more clicks? | 100 [Upworthy](https://upworthy.natematias.com/) A/B tests | 51 of 100, chance. Asking Claude Sonnet 5.5 directly, without personas: 70 |
| Which title gets more votes? | 150 pairs of Reddit posts with the same image | 73 of 150, chance. Claude Sonnet directly: 57%, below our pass mark of 59% |

**Prices.** Share who would buy, with the app's question at candidate prices:

| Price, as % of the normal price | 20 | 60 | 100 | 140 | 180 |
|---|---|---|---|---|---|
| People | 70% | 55% | 40% | 27% | 20% |
| Panel | 44% | 35% | 6% | 1% | 0% |

Choosing the panel's best price would have lost 33% of the possible revenue; keeping the normal price, 10%. That is why the report no longer recommends a price.

Limits: the buying answers are what people said, not real purchases, and cover well-known US products. For new products, Turkish products and slogans we have no such test. The code and raw results of these tests are not in the repository yet.
