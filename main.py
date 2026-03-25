"""Entry point for the personal dev assistant."""

import asyncio
from dotenv import load_dotenv

load_dotenv()

from agent.agent import run

if __name__ == "__main__":
    asyncio.run(run())
