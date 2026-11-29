import type { EngineInterface, Register, SessionRateLimit } from 'claude-code'

// The Smith Agents widget reads this file (smith_agents/usage_feed.py). It
// holds the account's rate-limit windows as the last reply reported them: a
// window's name, the percentage used, and when it resets. Nothing else is
// read or written, and nothing leaves this computer.
const FILE = 'usage.json'
const VERSION = 1

async function publish($: EngineInterface, rateLimits: readonly SessionRateLimit[]): Promise<void> {
  // No windows means no reading yet, or no subscription: what an earlier
  // session wrote is still the newest reading there is.
  if (rateLimits.length === 0) {
    return
  }
  try {
    const { CLAUDE_PLUGIN_DATA: folder } = await $.process.hookEnv()

    if (folder === undefined || folder === '') {
      return
    }
    const reading = {
      version: VERSION,
      updated_at: await $.clock.now(),
      rate_limits: rateLimits.map(limit => ({
        kind: limit.kind,
        percent_used: limit.percentUsed,
        resets_at: limit.resetsAt,
      })),
    }

    await $.fs.write(`${folder}/${FILE}`, `${JSON.stringify(reading)}\n`)
  } catch {
    // A reading that could not be saved costs the widget one update. It must
    // never cost the session anything.
  }
}

export const register: Register = on => {
  // Raised after each turn and when a window moves a whole point, so the
  // figures are always those of a reply just received.
  on('session.measure', async ($, e, next) => {
    await publish($, e.rateLimits)

    return next(e)
  })
}
