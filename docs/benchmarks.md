# Test results

December 2026, Claude Haiku 5.5 personas. The personas never saw the real results.

## Compared with the official survey

We asked 1,000 Turkish personas five questions from the Eurostat survey (ages 16–74):

| Share of people who… | Panel | Official | Difference (points) |
|---|---|---|---|
| used generative AI (3 months) | 34.7% | 34.3% | +0.4 |
| used internet banking (3 months) | 68.0% | 69.2% | −1.2 |
| bought something online (12 months) | 59.9% | 56.0% | +3.9 |
| sold something online (3 months) | 15.3% | 10.5% | +4.8 |
| used social networks (3 months) | 72.9% | 82.8% | −9.9 |

Errors are larger within age and sex groups: 9–11 points on average over four countries (Turkey, Germany, France, Italy). The panel especially overstates internet use by Turkish people over 65. Read group numbers as direction, not as exact figures.

Run it yourself: `uv run python -m benchmarks.eurostat --mode probability --n-tr 200 --n 100` (uses your API key, about $0.23).

## Compared with TinyTroupe

Same model, same 244 personas, same five questions, four countries:

| | AgentMarketing | [TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0 |
|---|---|---|
| Average error (lower is better) | **8.5 points** | 15.0 points |
| Cost of 1,000 personas | **about $0.44** | about $4.30 |

- AgentMarketing asked for a likelihood, TinyTroupe for yes or no. Most of the gap comes from that: when AgentMarketing also asks yes or no, its error is 13.7 points.
- TinyTroupe does not officially support Claude; it ran through our own adapter, without prompt caching. This may have lowered its accuracy and raised its cost.

## Buying test

| Question | Compared with | Result |
|---|---|---|
| Which product would more people buy? | 2,058 US adults, 40 grocery products ([Twin-2K-500](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500)) | Rank correlation 0.74 |
| How many would buy? | same | Panel 38%, people 43% |

## Repeatability

We ran the same coffee subscription campaign 5 times, each time with 100 newly created personas:

| | Result over 5 runs |
|---|---|
| Expected buyers (average purchase likelihood) | 12.6–13.6% |
| Most preferred message | the same in all 5 (49–60%) |
| Two most chosen channels | the same in all 5 (friends and family, Instagram) |
| Share answering "yes, I would buy" | 5–14%, less stable |

Similar results show that the panel is consistent, not that it is right.

## Limits

- The buying answers are what people said, not real sales, and cover well-known US products.
- New products, Turkish products and real campaign sales have not been tested yet.
- Do not use it to set a price or to predict the winning headline; the panel did not pass those tests.
- For now, only the code of the Eurostat test is in the repository.
