"""Finite rejected-candidate experiment. Run in the documented isolated venv."""

import asyncio
import json
import os
import sys

# Restrict all candidate traffic, including any unanticipated SDK/trace path.
def deny_sockets(event, _):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise AssertionError("fixture attempted real network I/O")


sys.addaudithook(deny_sockets)

import anthropic
import httpx
import openai
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI, OpenAIEmbeddings


async def main():
    requests = []

    def reply(request):
        requests.append(request)
        body = json.loads(request.content)
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(200, json={"data": [
                {"index": 1, "embedding": [2.]}, {"index": 0, "embedding": [1.]},
            ]})
        if request.url.path.endswith("/messages"):
            assert body["messages"] == [{"role": "user", "content": "fixture"}]
            return httpx.Response(200, json={"id": "m", "model": "claude-fixture", "role": "assistant",
                "type": "message", "content": [{"type": "text", "text": "fixture"}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1}})
        return httpx.Response(200, json={"id": "c", "model": "gpt-fixture", "choices": [
            {"index": 0, "message": {"role": "assistant", "content": "fixture"},
             "finish_reason": "stop"},
        ]})

    mock = httpx.MockTransport(reply)
    opts = dict(transport=mock, trust_env=False, follow_redirects=False)
    base = "https://fixture.invalid/prefix/"
    async with httpx.AsyncClient(**opts) as client:
        with httpx.Client(**opts) as sync:
            lc = dict(api_key="fixture-key", base_url=base, max_retries=0,
                      http_client=sync, http_async_client=client)
            embeddings = OpenAIEmbeddings(**lc, model="fixture", check_embedding_ctx_length=False)
            assert await embeddings.aembed_documents(["first", "second"], encoding_format="float") == [[2.], [1.]]
            assert len(requests) == 1 and json.loads(requests[0].content)["input"] == ["first", "second"]
            assert (await ChatOpenAI(**lc, model="gpt-fixture", use_responses_api=False).ainvoke("fixture")).content == "fixture"
            assert (await ChatAnthropic(**lc, model="claude-fixture").ainvoke("fixture")).content == "fixture"
            assert len(requests) == 3
            print("LangChain: both baseline chats work; dense loses wire indexes and misorders the fixtures")

        os.environ["OPENAI_CUSTOM_HEADERS"] = "X-Fixture-Undeclared: openai"
        os.environ["ANTHROPIC_CUSTOM_HEADERS"] = "X-Fixture-Undeclared: anthropic"
        o = openai.AsyncOpenAI(base_url=base, api_key="fixture-key", max_retries=0, http_client=client)
        a = anthropic.AsyncAnthropic(base_url=base, api_key="fixture-key", max_retries=0, http_client=client)
        await o.chat.completions.create(model="gpt-fixture", messages=[{"role": "user", "content": "fixture"}])
        await a.messages.create(model="claude-fixture", max_tokens=8, messages=[{"role": "user", "content": "fixture"}])
        assert len(requests) == 5
        assert [r.headers["X-Fixture-Undeclared"] for r in requests[-2:]] == ["openai", "anthropic"]
        print("Both official SDK clients forward undeclared environment headers even with an explicit key, base and transport")


if __name__ == "__main__":
    asyncio.run(main())
