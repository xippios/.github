"""The review's requests keep the rules that Claude Opus 5.6 adds (step 3 of .github 0.7.1, #211).

The model's migration guide names three requests that fail on it where Claude Opus 5.5 accepted
them (https://platform.claude.com/docs/en/models/opus-5-6/migration-guide):

- A conversation is append-only: a thinking block goes back only behind the system prompt, the
  tools and the messages that it was written after, and an edit of one of these is a 400. A
  `cache_control` marker is no content and counts as no edit.
- The schema of a strict tool holds the keywords of JSON Schema that the API supports, and another
  one, such as `nullable`, is a 400.
- A response that does not match its schema stops with `schema_enforcement_failed`. The review
  ends without a verdict there, as at every stop that the script does not know, and runs none of
  the response's tool calls.

The tests run the script's `review` with the SDK's own client, at the version that CI pins, on a
transport in the process, so they read the requests as the API would get them; none needs a key or
the network. The material of the review and the streams that the transport answers with are shaped
by hand, the streams on the event types of the API's documentation
(https://platform.claude.com/docs/en/build-with-claude/streaming)."""

import json
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path

import anthropic
import conventions as fr
import httpx2
import pytest
from test_conventions import call, run_review, verdict

REPO = "xippios/sdk-usda-psd"
BASE = "b" * 40
HEAD = "c" * 40
PULL_REQUEST = {
    "repo": REPO,
    "pr": 11,
    "base": BASE,
    "head": HEAD,
    "main": "origin/main",
    "release": False,
    "since": BASE,
    "tag": None,
}
RANGE = {"kind": "range", "repo": REPO, "commit": HEAD, "main": "main", "since": None, "tag": None}

# The keywords that a schema of the judge's tools may hold: those of JSON Schema that the API lists
# as supported (https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules),
# without `allOf` and `$ref`, whose limits no test here reads.
KEYWORDS = {
    "additionalProperties",
    "anyOf",
    "const",
    "default",
    "description",
    "enum",
    "items",
    "properties",
    "required",
    "title",
    "type",
}
# What may stand beside `anyOf` in one schema object.
ANNOTATIONS = {"title", "description"}


def thinking(signature: str) -> dict:
    """A thinking block as the API returns it by default: no text, and its signature."""
    return {"type": "thinking", "thinking": "", "signature": signature}


def text(value: str) -> dict:
    return {"type": "text", "text": value}


def deltas(block: dict) -> Iterator[dict]:
    """The deltas that stream one block."""
    if block["type"] == "thinking":
        yield {"type": "thinking_delta", "thinking": block["thinking"]}
        yield {"type": "signature_delta", "signature": block["signature"]}
    elif block["type"] == "text":
        yield {"type": "text_delta", "text": block["text"]}
    elif block["type"] == "tool_use":
        yield {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}


def events(content: list[dict], stop: str, unfinished: str = "") -> Iterator[dict]:
    """The events of one response. ``unfinished`` opens a last `submit_verdict` call with that
    part of its input, which no `content_block_stop` ends."""
    usage = {"input_tokens": 10, "output_tokens": 1}
    opening = {"id": "msg_test", "type": "message", "role": "assistant", "model": fr.MODEL}
    opening |= {"content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}
    yield {"type": "message_start", "message": opening}
    # What a block starts with, before its deltas; a redacted one arrives whole.
    empty = {"thinking": "", "signature": "", "text": "", "input": {}}
    for index, block in enumerate(content):
        start = {key: empty.get(key, value) for key, value in block.items()}
        yield {"type": "content_block_start", "index": index, "content_block": start}
        for delta in deltas(block):
            yield {"type": "content_block_delta", "index": index, "delta": delta}
        yield {"type": "content_block_stop", "index": index}
    if unfinished:
        index = len(content)
        start = call("toolu_open", "submit_verdict", {})
        yield {"type": "content_block_start", "index": index, "content_block": start}
        delta = {"type": "input_json_delta", "partial_json": unfinished}
        yield {"type": "content_block_delta", "index": index, "delta": delta}
    delta = {"stop_reason": stop, "stop_sequence": None}
    yield {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 5}}
    yield {"type": "message_stop"}


class Api:
    """The API behind the SDK's client: it keeps each request's body and answers by a script, an
    integer as an error of that status and anything else as a stream of its events."""

    def __init__(self, script: list) -> None:
        self.script = list(script)
        self.bodies: list[dict] = []

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        self.bodies.append(json.loads(request.content))
        item = self.script.pop(0)
        if isinstance(item, int):
            error = {"type": "overloaded_error", "message": "Overloaded"}
            return httpx2.Response(item, json={"type": "error", "error": error})
        stream = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in item)
        headers = {"content-type": "text/event-stream"}
        return httpx2.Response(200, headers=headers, content=stream.encode())

    def client(self, key: str) -> anthropic.Anthropic:
        transport = httpx2.MockTransport(self.answer)
        return anthropic.Anthropic(
            api_key=key, max_retries=0, http_client=httpx2.Client(transport=transport)
        )


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    """Install the API for a script of answers; the secret holds one dummy key."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-for-tests")

    def install(*script) -> Api:
        served = Api(list(script))
        monkeypatch.setattr(fr, "make_client", served.client)
        return served

    return install


@pytest.fixture(params=[PULL_REQUEST, RANGE], ids=["pull request", "range"])
def workspace(tmp_path: Path, request: pytest.FixtureRequest) -> Path:
    """The prepared material of a pull request and of a range: one document, one source file."""
    ws = tmp_path / "ws"
    review = ws / ".review"
    (review / "documents").mkdir(parents=True)
    (review / "documents" / "1-conventions.md").write_text("# conventions\n\nA rule.\n")
    listed = {"label": "sdk-usda-psd: docs/conventions.md", "source": "main"}
    listed["file"] = "documents/1-conventions.md"
    (review / "documents.json").write_text(json.dumps([listed]))
    (review / "meta.json").write_text(json.dumps(request.param))
    (review / "diff.patch").write_text("diff --git a/mod.py b/mod.py\n+VALUE = 2\n")
    (review / "log.txt").write_text(f"commit {HEAD}\n")
    (ws / "mod.py").write_text("VALUE = 2\n")
    return ws


# --- each turn appends (the prefix check) --------------------------------------------------


def test_each_turn_appends_and_edits_no_earlier_one(workspace: Path, tmp_path: Path, api) -> None:
    """Every kind of turn the loop knows: tool results, a refused tool call, the reminder after a
    turn without a call, an invalid verdict sent back, and a request sent again after an error."""
    turns = [
        [
            thinking("sig-1"),
            {"type": "redacted_thinking", "data": "opaque"},
            text("Reading."),
            call("toolu_1", "read_file", {"path": "mod.py", "start_line": 1}),
            call("toolu_2", "grep", {"pattern": "VALUE", "regex": False}),
        ],
        [thinking("sig-2"), thinking("sig-3"), call("toolu_3", "read_file", {"path": "gone.py"})],
        [thinking("sig-4"), text("Done reading.")],
        [thinking("sig-5"), call("toolu_4", "submit_verdict", {"verdict": "?", "findings": []})],
    ]
    stops = ["tool_use", "tool_use", "end_turn", "tool_use"]
    script = [events(content, stop) for content, stop in zip(turns, stops, strict=True)]
    served = api(*script[:3], 529, script[3], events([thinking("sig-6"), verdict()], "tool_use"))
    code, result = run_review(workspace, tmp_path)
    assert (code, result["verdict"], result["turns"]) == (0, "ready", 5)

    bodies = served.bodies
    assert len(bodies) == 6
    assert bodies[4] == bodies[3]
    for before, after in pairwise(bodies):
        assert after["system"] == before["system"]
        assert after["tools"] == before["tools"]
        assert after["messages"][: len(before["messages"])] == before["messages"]
    # Each assistant turn goes back as the API returned it, its empty thinking blocks included.
    messages = bodies[-1]["messages"]
    assert [m["content"] for m in messages if m["role"] == "assistant"] == turns
    # The marker that moves with the conversation is the API's own, set by the request's field.
    assert all(body["cache_control"] == {"type": "ephemeral"} for body in bodies)
    assert "cache_control" not in json.dumps(messages)


# --- the schemas of the strict tools ---------------------------------------------------------


def schemas(schema: dict) -> Iterator[dict]:
    """A schema and every schema inside it: a name under `properties` is no keyword."""
    yield schema
    inner = [*schema.get("properties", {}).values(), *schema.get("anyOf", [])]
    if "items" in schema:
        inner.append(schema["items"])
    for part in inner:
        yield from schemas(part)


@pytest.mark.parametrize(
    "tools",
    [fr.TOOLS, fr.RANGE_TOOLS, fr.DESCRIPTION_TOOLS],
    ids=["pull request", "range", "description"],
)
def test_a_strict_tools_schema_holds_supported_keywords_alone(tools: list[dict]) -> None:
    for tool in tools:
        assert tool["strict"] is True
        for schema in schemas(tool["input_schema"]):
            assert set(schema) <= KEYWORDS, tool["name"]
            if "anyOf" in schema:
                assert set(schema) <= {"anyOf", *ANNOTATIONS}, tool["name"]
            if schema.get("type") == "object":
                assert schema["additionalProperties"] is False, tool["name"]


# --- a stop the script does not know -----------------------------------------------------------


@pytest.mark.parametrize(
    "stop", ["schema_enforcement_failed", "model_context_window_exceeded", "a_later_models_stop"]
)
@pytest.mark.parametrize("unfinished", ["", '{"verdict": "ready", "find'], ids=["whole", "cut"])
def test_a_stop_the_script_does_not_know_is_no_verdict(
    workspace: Path, tmp_path: Path, api, stop: str, unfinished: str
) -> None:
    """The response is discarded: the verdict it holds counts for nothing, none of its calls runs
    and no request follows, whether its last call is whole or cut in the stream."""
    content = [thinking("sig-1"), call("toolu_1", "read_file", {"path": "mod.py"}), verdict()]
    served = api(events(content, stop, unfinished))
    code, result = run_review(workspace, tmp_path)
    assert code == 2
    assert result["verdict"] is None
    assert result["reason"] == f"the response stopped with stop_reason {stop}"
    assert result["tool_calls"] == {}
    assert len(served.bodies) == 1
