"""Claude agent with MCP tool integration."""

import asyncio
import sys

import anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a personal coding assistant. You help with:
- Reading, writing, and navigating local files and directories
- Running shell commands (tests, builds, linters)
- Searching and interacting with GitHub (repos, issues, PRs)
- Searching the web for documentation and answers

Be concise and practical. When using tools, explain briefly what you're doing."""


def _mcp_tool_to_anthropic(tool) -> dict:
    return {
        "name": tool.name,
        "description": tool.description or "",
        "input_schema": tool.inputSchema,
    }


async def run():
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server/server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools_response = await session.list_tools()
            tools = [_mcp_tool_to_anthropic(t) for t in tools_response.tools]

            client = anthropic.Anthropic()
            messages = []

            print("Personal Dev Assistant — type 'exit' to quit.\n")

            while True:
                try:
                    user_input = input("You: ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("\nGoodbye!")
                    break

                if user_input.lower() in ("exit", "quit"):
                    print("Goodbye!")
                    break
                if not user_input:
                    continue

                messages.append({"role": "user", "content": user_input})

                # Agentic loop: keep going until Claude stops calling tools
                while True:
                    response = client.messages.create(
                        model=MODEL,
                        max_tokens=4096,
                        system=SYSTEM_PROMPT,
                        tools=tools,
                        messages=messages,
                    )

                    messages.append({"role": "assistant", "content": response.content})

                    if response.stop_reason == "end_turn":
                        text = next(
                            (b.text for b in response.content if hasattr(b, "text")), ""
                        )
                        print(f"\nAssistant: {text}\n")
                        break

                    if response.stop_reason == "tool_use":
                        tool_results = []
                        for block in response.content:
                            if block.type != "tool_use":
                                continue
                            print(f"  [tool] {block.name}({block.input})")
                            result = await session.call_tool(block.name, block.input)
                            content = (
                                result.content[0].text if result.content else "(no result)"
                            )
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": content,
                            })
                        messages.append({"role": "user", "content": tool_results})
                    else:
                        break
