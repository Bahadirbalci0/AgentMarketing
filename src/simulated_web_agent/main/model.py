import asyncio
import json
import logging

from ..agent import Agent

logger = logging.getLogger(__name__)


class AgentPolicy:
    def __init__(self, persona, intent):
        logger.info(f"Creating AgentPolicy with persona: {persona}, intent: {intent}")
        self.agent = Agent(persona, intent)
        self.slow_loop_task = None
        # Set once per step after new observations land. The slow loop used to
        # run reflect/wonder back to back without waiting, so it kept calling the
        # large model while the agent was idle (page loads, sleeps). Now it runs
        # at most once per step; steps that finish faster are coalesced.
        self.new_step = asyncio.Event()

    async def slow_loop(self):
        while True:
            await self.new_step.wait()
            self.new_step.clear()
            await self.agent.reflect()
            await self.agent.wonder()
            await self.agent.memory.update()

    async def forward(self, playwright_env):
        observation = await playwright_env.observation()
        if self.agent.memory.timestamp != 0:  # make parallel
            await asyncio.gather(
                self.agent.feedback(observation["html"]),
                self.agent.perceive(observation["html"]),
            )
        else:
            await self.agent.perceive(observation["html"])
        self.new_step.set()
        if self.slow_loop_task is None:
            self.slow_loop_task = asyncio.create_task(self.slow_loop())
        await self.agent.plan()
        action = await self.agent.act(observation)
        self.agent.memory.timestamp += 1
        return json.dumps(action)

    def get_formatted_memories(self) -> str:
        """
        Return all memories of the agent as a single formatted string.

        Returns:
            str: Formatted memory trace.
        """
        if not self.agent.memory.memories:
            return ""
        return "\n".join(self.agent.format_memories(self.agent.memory.memories))

    async def close(self):
        if self.slow_loop_task is not None:
            self.slow_loop_task.cancel()
            self.slow_loop_task = None
