import threading
from types import SimpleNamespace

from app.sandbox import DockerSandbox, Output


class FakeStream:
    """Yields chunks, then either ends or stays open until closed."""

    def __init__(self, chunks, hang=False):
        self._chunks = chunks
        self._hang = hang
        self._closed = threading.Event()

    def __iter__(self):
        yield from self._chunks
        if self._hang:
            assert self._closed.wait(5), "the stream was never closed"

    def close(self):
        self._closed.set()


def make_sandbox(stream, exit_code=0, **options):
    sandbox = DockerSandbox("box", **options)
    api = SimpleNamespace(
        exec_create=lambda *args, **kwargs: {"Id": "1"},
        exec_start=lambda *args, **kwargs: stream,
        exec_inspect=lambda exec_id: {"ExitCode": exit_code},
    )
    sandbox._client = SimpleNamespace(api=api)
    return sandbox


async def test_returns_both_streams_and_the_exit_code():
    result = await make_sandbox(FakeStream([(b"a", None), (None, b"e"), (b"b", None)]), exit_code=3).run("bash", "x")
    assert (result.exit_code, result.stdout, result.stderr, result.timed_out) == (3, "ab", "e", False)


async def test_exit_code_124_is_a_timeout():
    result = await make_sandbox(FakeStream([]), exit_code=124).run("bash", "x")
    assert result.timed_out


async def test_stops_waiting_when_a_detached_process_keeps_the_stream_open():
    stream = FakeStream([(b"before", None)], hang=True)
    result = await make_sandbox(stream, timeout=0, grace=0.05).run("bash", "x")
    assert result.timed_out
    assert result.exit_code == 124
    assert result.stdout == "before"


def test_output_keeps_a_bounded_amount():
    output = Output(limit=10)
    for _ in range(1000):
        output.add(b"x" * 1000)
    assert len(output._kept) == 40
    assert output.text() == "x" * 10 + "\n... [output cut, 1000000 bytes in total]"


def test_output_at_the_limit_is_not_cut():
    output = Output(limit=3)
    text = "\U0001f600" * 3
    for byte in text.encode():
        output.add(bytes([byte]))
    assert output.text() == text
