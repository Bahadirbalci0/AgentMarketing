"""Campaign and idea testing with simulated customers.

Describe a product or campaign and a target audience; AgentMarketing builds
a panel of personas, asks each one about price, timing, messages and
channels, and turns the answers into a report.

Simulated answers are a quick, cheap first read, not a replacement for
asking real customers. LLM personas tend to be more positive and less
varied than people, so the panel is deliberately mixed (most people are not
early adopters) and the report says how to read it.
"""

from .runner import estimate_cost, run_study
from .study import Study

__all__ = ["Study", "run_study", "estimate_cost"]
