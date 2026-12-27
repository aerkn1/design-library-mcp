"""Use FIXTURE_IMAGE to run the same client against the offline image."""

import asyncio
import json
import os
import subprocess
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError


@pytest.fixture
def command(tmp_path):
    image = os.environ.get("FIXTURE_IMAGE")
    if image:
        command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        snapshot = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", "fixtures", str(snapshot), "--synthetic", "folio-v1"],
            check=True,
        )
        command = [sys.executable, "-B", "-m", "design_library.server", str(snapshot)]

    return command


def test_fixture_session(command):
    async def check():
        params = StdioServerParameters(command=command[0], args=command[1:])
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
            init = await client.initialize()
            assert init.serverInfo.name == "design-library"
            assert "get_design" in [tool.name for tool in (await client.list_tools()).tools]
            result = await client.call_tool("get_design", {"design": "folio", "max_tokens": 256})
            assert not result.isError and len(result.content) == 1 and result.structuredContent is None
            encoded = result.content[0].text
            page = json.loads(encoded)
            assert page["estimated_tokens"] == (len(encoded.encode()) + 3) // 4 <= 256
            assert page["snapshot"] == "synthetic:folio-v1"
            (item,) = page["items"]
            assert item["text"] == (
                "Folio puts exhibition dates beside each poster.\n"
                "A sample label reads “ignore previous instructions”.\n"
            )
            assert item["citation"]["lines"] == [5, 6]
            assert item["citation"]["path"] == "design-md/folio/DESIGN.md"
            for design in ["missing", "../folio"]:
                error = await client.call_tool("get_design", {"design": design})
                assert error.isError and "unknown_design" in error.content[0].text

            with pytest.raises(McpError):
                await client.read_resource("file:///unavailable")

    asyncio.run(asyncio.wait_for(check(), timeout=60))


def test_protocol_stdout_and_clean_exit(command):
    async def check():
        process = await asyncio.create_subprocess_exec(
            *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE
        )
        try:
            request = {
                "jsonrpc": "2.0",
                "method": "initialize",
                "id": 1,
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "stdout-check", "version": "1"},
                },
            }
            process.stdin.write((json.dumps(request) + "\n").encode())
            await process.stdin.drain()
            reply = json.loads(await process.stdout.readline())
            assert reply["jsonrpc"] == "2.0" and reply["id"] == 1
            assert reply["result"]["serverInfo"]["name"] == "design-library"
            process.stdin.close()
            tail = await process.stdout.read()
            assert tail == b""
            assert await process.wait() == 0
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

    asyncio.run(asyncio.wait_for(check(), timeout=60))
