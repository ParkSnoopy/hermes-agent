"""A subagent batch completion that is still queued when a turn adopts its agent (it landed before
the turn had one, or the previous turn handed it back after its last model call) is steered into
that turn, not left queued to run as its own turn behind the rows the turn drains."""
import asyncio

import pytest

from persistence_assembly import close_stores_under
from tests.gateway.test_completion_admission import pending
from tests.gateway.test_prompt_queued_transfer import BufferedAgent
from tests.gateway.test_session_end_delegations import _admissions, _local
from tests.gateway.test_unviewed_completion_notes import _human, _target
from tests.waiting import async_wait_until
from agent.subagents import background as delegation


@pytest.fixture(autouse=True)
def _no_delegations():
    delegation._reset_for_tests()
    yield
    delegation._reset_for_tests()


@pytest.mark.asyncio
async def test_a_completion_queued_before_adoption_is_steered_into_the_turn(tmp_path, monkeypatch):
    from gateway.session_authority import SessionAuthority
    original = SessionAuthority._schedule
    runner, authority, ref, _actor = await _local(tmp_path, monkeypatch)
    monkeypatch.setattr(SessionAuthority, '_schedule', original)
    agent, claimed, adopt, release, ran = BufferedAgent(), asyncio.Event(), asyncio.Event(), asyncio.Event(), []

    async def handle(event):
        ran.append(event.text)
        if len(ran) == 1:
            claimed.set()
            await asyncio.wait_for(adopt.wait(), 30)
            authority.adopt_agent(ref.session_id, authority._handle(ref).execution_generation, agent)
            await asyncio.wait_for(release.wait(), 30)
            ran.append(agent._drain_pending_steer())  # the turn's next drain takes it
        return 'ok'
    runner._handle_message = handle
    try:
        route, target = authority.sessions[ref.session_id].route, _target(runner, authority, ref)
        _human(authority, ref, 'human', 'FIRST')
        authority._schedule(ref)
        await asyncio.wait_for(claimed.wait(), 30)
        evt = dict(pending(route, 'deleg_a'), parent_session_id=target, goals=['g1', 'g2'], results=[
            {'task_index': 0, 'status': 'completed', 'summary': 's1'},
            {'task_index': 1, 'status': 'completed', 'summary': 's2'}])
        await runner._deliver_async_delegation_group([evt])
        assert [r['status'] for r in _admissions(authority, ref)] == ['queued'], 'no agent yet: it waits'
        adopt.set()
        await async_wait_until(lambda: agent._pending_steer, timeout=30, what='the completion was steered')
        release.set()
        task = authority.sessions[ref.session_id].task
        if task is not None:
            await asyncio.wait_for(task, 30)
        assert len(ran) == 2 and 'ASYNC DELEGATION BATCH COMPLETE' in ran[1], ran
        assert [(r['status'], r['outcome']) for r in _admissions(authority, ref)] == [('terminal', 'steered')]
    finally:
        adopt.set()
        release.set()
        close_stores_under(authority.persistence.scope.profile_dir)
