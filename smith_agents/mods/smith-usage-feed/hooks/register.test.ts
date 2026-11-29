import { expect, mock, test } from 'claude-code/testing'

const NOW = 1_800_000_000_000
const CONTEXT = { window: 200_000 }

test('a measurement is written as the widget reads it', async ($, on) => {
  const written: { path: string; text: string }[] = []

  mock.clock(on, { now: NOW })
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_DATA: '/data/smith-usage-feed-x' } }))
  on('fs.write', (_, e) => {
    written.push({ path: e.path, text: e.text })

    return { value: undefined }
  })
  on('session.measure', (_, e) => ({ changed: e.changed }))

  await $.session.measure({
    context: CONTEXT,
    rateLimits: [
      { kind: 'five_hour', percentUsed: 23.5, resetsAt: '2027-01-15T10:00:00.000Z' },
      { kind: 'seven_day', percentUsed: 17 },
    ],
    changed: ['rateLimits'],
  })

  expect(written.length).toBe(1)
  expect(written[0]?.path).toBe('/data/smith-usage-feed-x/usage.json')
  expect(JSON.parse(written[0]?.text ?? '')).toEqual({
    version: 1,
    updated_at: NOW,
    rate_limits: [
      { kind: 'five_hour', percent_used: 23.5, resets_at: '2027-01-15T10:00:00.000Z' },
      { kind: 'seven_day', percent_used: 17 },
    ],
  })
})

test('a measurement with no windows leaves the last reading alone', async ($, on) => {
  let writes = 0

  mock.clock(on, { now: NOW })
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_DATA: '/data/smith-usage-feed-x' } }))
  on('fs.write', () => {
    writes += 1

    return { value: undefined }
  })
  on('session.measure', (_, e) => ({ changed: e.changed }))

  await $.session.measure({ context: CONTEXT, rateLimits: [], changed: ['context'] })

  expect(writes).toBe(0)
})

test('a write that fails does not disturb the session', async ($, on) => {
  mock.clock(on, { now: NOW })
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_DATA: '/data/smith-usage-feed-x' } }))
  on('fs.write', () => {
    throw new Error('disk full')
  })
  on('session.measure', (_, e) => ({ changed: e.changed }))

  const answer = await $.session.measure({
    context: CONTEXT,
    rateLimits: [{ kind: 'seven_day', percentUsed: 17 }],
    changed: ['rateLimits'],
  })

  expect(answer).toEqual({ changed: ['rateLimits'] })
})
