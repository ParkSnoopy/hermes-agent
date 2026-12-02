import { afterEach, describe, expect, it, vi } from 'vitest'

import { createGatewayEventHandler } from '../app/createGatewayEventHandler.js'
import { getUiState, patchUiState, resetUiState } from '../app/uiStore.js'

const ref = <T>(current: T) => ({ current })

const makeCtx = (request = vi.fn(async () => null)) =>
  ({
    composer: { dequeue: () => undefined, queueEditRef: ref<null | number>(null), sendQueued: vi.fn(), setInput: vi.fn() },
    gateway: { gw: { request }, rpc: vi.fn(async () => null) },
    session: { STARTUP_RESUME_ID: '', colsRef: ref(80), newSession: vi.fn(), resetSession: vi.fn(), resumeById: vi.fn(), setCatalog: vi.fn() },
    submission: { submitRef: { current: vi.fn() } },
    system: { bellOnComplete: false, sys: vi.fn() },
    transcript: { appendMessage: vi.fn(), panel: vi.fn(), setHistoryItems: vi.fn() },
    voice: { setProcessing: vi.fn(), setRecording: vi.fn(), setVoiceEnabled: vi.fn() }
  }) as any

describe('indicator bar context updates after compression', () => {
  afterEach(() => {
    resetUiState()
  })

  it('resets context usage on committed compacted status and keeps it on non-commit', () => {
    patchUiState({
      compacting: true,
      sid: 'sess-1',
      usage: {
        calls: 4,
        compressions: 1,
        context_max: 200_000,
        context_percent: 88,
        context_used: 176_000,
        input: 176_000,
        output: 4_000,
        total: 180_000
      }
    })
    const onEvent = createGatewayEventHandler(makeCtx())

    onEvent({
      payload: { kind: 'compacted', text: 'Context compression did not commit; the transcript is unchanged' },
      session_id: 'sess-1',
      type: 'status.update'
    } as any)

    expect(getUiState().compacting).toBe(false)
    expect(getUiState().usage.context_used).toBe(176_000)
    expect(getUiState().usage.compressions).toBe(1)

    patchUiState({ compacting: true })
    onEvent({
      payload: { kind: 'compacted', text: '✓ Context compression complete' },
      session_id: 'sess-1',
      type: 'status.update'
    } as any)

    expect(getUiState().compacting).toBe(false)
    expect(getUiState().usage.context_used).toBe(0)
    expect(getUiState().usage.context_percent).toBe(0)
    expect(getUiState().usage.context_max).toBe(200_000)
    expect(getUiState().usage.compressions).toBe(2)
  })

  it('applies a late session.updated compress commit once and updates context usage', async () => {
    patchUiState({
      compacting: true,
      info: { execution_epoch: 'e1', execution_generation: 4, model: 'test-model' } as any,
      sid: 'sess-1',
      usage: {
        calls: 3,
        compressions: 0,
        context_max: 200_000,
        context_percent: 90,
        context_used: 180_000,
        input: 180_000,
        output: 2_000,
        total: 182_000
      }
    })

    const request = vi.fn(async () => ({
      info: { execution_epoch: 'e1', execution_generation: 5, model: 'test-model' },
      messages: [{ role: 'assistant', text: 'summary' }]
    }))

    const ctx = makeCtx(request)
    const onEvent = createGatewayEventHandler(ctx)

    const ev = {
      payload: {
        execution_generation: 5,
        operation: 'compress',
        session_id: 'sess-1',
        summary: { headline: 'Compressed: 20 → 6 messages' }
      },
      session_id: 'sess-1',
      type: 'session.updated'
    } as any

    onEvent(ev)
    await vi.waitFor(() => expect(ctx.transcript.setHistoryItems).toHaveBeenCalledTimes(1))

    expect(getUiState().compacting).toBe(false)
    expect(getUiState().usage.context_used).toBe(0)
    expect(getUiState().usage.context_percent).toBe(0)
    expect(getUiState().usage.compressions).toBe(1)
    expect(ctx.system.sys).toHaveBeenCalledWith('✓ Compressed: 20 → 6 messages')

    onEvent(ev)
    await Promise.resolve()
    expect(request).toHaveBeenCalledTimes(1)
    expect(getUiState().usage.compressions).toBe(1)
  })
})
