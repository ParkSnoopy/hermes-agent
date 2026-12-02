import asyncio
import importlib
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from gateway.config import Platform
from gateway.session import SessionEntry, SessionSource


def _local_source(chat_id="local-sess"):
    return SessionSource(platform=Platform.LOCAL, chat_id=chat_id, chat_type="dm", user_id="owner")


def _local_runner(gateway_run, source, *, last_prompt_tokens=175_000):
    runner = object.__new__(gateway_run.GatewayRunner)
    entry = SessionEntry(
        session_key="agent:main:local:dm:local-sess",
        session_id="sess-local",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        platform=Platform.LOCAL,
        chat_type="dm",
        last_prompt_tokens=last_prompt_tokens,
    )
    runner.session_store = SimpleNamespace(_entries={entry.session_key: entry})
    runner._evict_cached_agent = MagicMock()
    runner._hmwa_hygiene_defer_cleanup = MagicMock()
    runner._hmwa_hygiene_stamp = MagicMock()
    runner._hmwa_hygiene_notify = AsyncMock()
    return runner, entry


@pytest.mark.asyncio
async def test_detached_hygiene_commit_resets_tokens_evicts_agent_and_counts_compression(monkeypatch):
    gateway_run = importlib.import_module("gateway.run")
    from gateway import session_authorities

    source = _local_source()
    runner, entry = _local_runner(gateway_run, source)
    published = []
    live = SimpleNamespace(
        compression_count=1,
        event_stream=SimpleNamespace(publish=lambda sid, payload, event_type=None: published.append((sid, event_type, payload))),
    )
    authority = SimpleNamespace(profile_id="default", sessions={source.chat_id: live}, agent=lambda ref: None)
    monkeypatch.setattr(session_authorities, "active_authority", lambda _gw: authority)
    monkeypatch.setattr(gateway_run, "_reset_hygiene_failure_streak", lambda _gw, _skey: None)

    fut = asyncio.get_running_loop().create_future()
    agent = SimpleNamespace(session_id=entry.session_id, _last_compaction_in_place=False)
    fence = SimpleNamespace(commit_watermark_fenced=True, is_cancelled=False)
    attempt = SimpleNamespace(agent=agent, commit_fence=fence, future=fut, wait_started=0.0, meta={})

    with pytest.raises(RuntimeError):
        try:
            raise RuntimeError("turn-hold")
        except RuntimeError:
            await runner._hmwa_hygiene_on_turn_hold(attempt, SimpleNamespace(), entry, entry.session_key, source)

    assert published == [(source.chat_id, "status.update", {"kind": "compressing", "text": published[0][2]["text"]})]

    agent._last_compaction_in_place = True
    fut.set_result(([], None))
    await asyncio.sleep(0)

    assert entry.last_prompt_tokens == 0
    assert live.compression_count == 2
    runner._evict_cached_agent.assert_called_once_with(entry.session_key, release_after_turn=True)
    assert published[-2:] == [
        (source.chat_id, "session.usage", {"prompt_cache_warm_until": 0.0}),
        (source.chat_id, "status.update", {"kind": "compacted", "text": "✓ Context compression complete"}),
    ]


@pytest.mark.asyncio
async def test_detached_hygiene_non_commit_keeps_tokens_and_reports_unchanged(monkeypatch):
    gateway_run = importlib.import_module("gateway.run")
    from gateway import session_authorities

    source = _local_source()
    runner, entry = _local_runner(gateway_run, source, last_prompt_tokens=160_000)
    published = []
    live = SimpleNamespace(
        compression_count=1,
        event_stream=SimpleNamespace(publish=lambda sid, payload, event_type=None: published.append((sid, event_type, payload))),
    )
    authority = SimpleNamespace(profile_id="default", sessions={source.chat_id: live}, agent=lambda ref: None)
    monkeypatch.setattr(session_authorities, "active_authority", lambda _gw: authority)
    monkeypatch.setattr(gateway_run, "_record_hygiene_cooldown", lambda *_a, **_kw: None)

    fut = asyncio.get_running_loop().create_future()
    agent = SimpleNamespace(session_id=entry.session_id, _last_compaction_in_place=False)
    fence = SimpleNamespace(commit_watermark_fenced=True, is_cancelled=False)
    attempt = SimpleNamespace(agent=agent, commit_fence=fence, future=fut, wait_started=0.0, meta={})

    with pytest.raises(RuntimeError):
        try:
            raise RuntimeError("turn-hold")
        except RuntimeError:
            await runner._hmwa_hygiene_on_turn_hold(attempt, SimpleNamespace(), entry, entry.session_key, source)

    fut.set_result(([], None))
    await asyncio.sleep(0)

    assert entry.last_prompt_tokens == 160_000
    assert live.compression_count == 1
    runner._evict_cached_agent.assert_not_called()
    assert published[-1] == (
        source.chat_id,
        "status.update",
        {"kind": "compacted", "text": "Context compression did not commit; the transcript is unchanged"},
    )


@pytest.mark.asyncio
async def test_hygiene_notify_publishes_local_warning_and_skips_turnhold_override(monkeypatch):
    gateway_run = importlib.import_module("gateway.run")
    from gateway import session_authorities

    source = _local_source()
    runner = object.__new__(gateway_run.GatewayRunner)
    published = []
    live = SimpleNamespace(
        event_stream=SimpleNamespace(publish=lambda sid, payload, event_type=None: published.append((sid, event_type, payload))),
    )
    authority = SimpleNamespace(profile_id="default", sessions={source.chat_id: live})
    monkeypatch.setattr(session_authorities, "active_authority", lambda _gw: authority)

    await runner._hmwa_hygiene_notify(source, {}, "compression failed", "compression-failure warning")
    await runner._hmwa_hygiene_notify(source, {}, "deferred", "compression-turnhold notice")

    assert published == [(source.chat_id, "status.update", {"kind": "warn", "text": "compression failed"})]


@pytest.mark.asyncio
async def test_local_status_failure_does_not_skip_turnhold_done_callback(monkeypatch):
    gateway_run = importlib.import_module("gateway.run")
    from gateway import session_authorities

    source = _local_source()
    runner, entry = _local_runner(gateway_run, source)

    def broken_publish(*_a, **_kw):
        raise RuntimeError("stream closed")

    live = SimpleNamespace(compression_count=0, event_stream=SimpleNamespace(publish=broken_publish))
    authority = SimpleNamespace(profile_id="default", sessions={source.chat_id: live}, agent=lambda ref: None)
    monkeypatch.setattr(session_authorities, "active_authority", lambda _gw: authority)
    monkeypatch.setattr(gateway_run, "_reset_hygiene_failure_streak", lambda _gw, _skey: None)

    fut = asyncio.get_running_loop().create_future()
    agent = SimpleNamespace(session_id=entry.session_id, _last_compaction_in_place=False)
    fence = SimpleNamespace(commit_watermark_fenced=True, is_cancelled=False)
    attempt = SimpleNamespace(agent=agent, commit_fence=fence, future=fut, wait_started=0.0, meta={})

    with pytest.raises(RuntimeError, match="turn-hold"):
        try:
            raise RuntimeError("turn-hold")
        except RuntimeError:
            await runner._hmwa_hygiene_on_turn_hold(attempt, SimpleNamespace(), entry, entry.session_key, source)

    agent._last_compaction_in_place = True
    fut.set_result(([], None))
    await asyncio.sleep(0)

    assert entry.last_prompt_tokens == 0
    assert live.compression_count == 1
    runner._evict_cached_agent.assert_called_once_with(entry.session_key, release_after_turn=True)


@pytest.mark.asyncio
async def test_background_manual_compression_publishes_local_compacted_status(monkeypatch):
    gateway_run = importlib.import_module("gateway.run")
    from agent import conversation_compression_manual
    from gateway import session_authorities

    source = _local_source()
    runner, entry = _local_runner(gateway_run, source)
    published = []
    live = SimpleNamespace(
        compression_count=1,
        event_stream=SimpleNamespace(publish=lambda sid, payload, event_type=None: published.append((sid, event_type, payload))),
    )
    authority = SimpleNamespace(profile_id="default", sessions={source.chat_id: live}, agent=lambda ref: None)
    monkeypatch.setattr(session_authorities, "active_authority", lambda _gw: authority)

    tmp_agent = SimpleNamespace(
        session_id=entry.session_id,
        _last_compaction_in_place=True,
        context_compressor=SimpleNamespace(compression_count=1),
    )
    runner._session_key_for_source = lambda _s: entry.session_key
    runner._resolve_session_agent_runtime = lambda **_kw: ("m", {"api_key": "k"})
    runner._resolve_session_reasoning_config = lambda **_kw: None
    runner._build_manual_compression_agent = AsyncMock(return_value=tmp_agent)
    runner._run_in_executor_with_context = AsyncMock(
        return_value=SimpleNamespace(
            status="compressed",
            after_messages=[],
            summary={"headline": "Compressed", "token_line": "Approx: ~100 → ~20", "note": None},
        )
    )
    runner._persist_manual_compression = AsyncMock()
    runner._cleanup_agent_resources_off_loop = AsyncMock()

    await runner._run_manual_compression(source, entry, [{"role": "user", "content": "hi"}], conversation_compression_manual.CompressRequest(), trigger="idle")

    assert live.compression_count == 2
    assert published == [
        (source.chat_id, "session.usage", {"prompt_cache_warm_until": 0.0}),
        (source.chat_id, "status.update", {"kind": "compacted", "text": "✓ Context compression complete"}),
    ]
