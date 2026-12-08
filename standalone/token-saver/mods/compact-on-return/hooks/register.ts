import type { EngineInterface, Register } from 'claude-code'

// Prompts the person did not type. These never trigger a compaction.
const AUTOMATED: readonly string[] = [
  'task-notification', 'scheduled-trigger', 'peer', 'peer-send-message', 'projects-relay',
  'channel', 'coordinator', 'observer', 'observer-activity', 'auto-continuation', 'slack-ping', 'plugin',
]

const KEEP =
  'Keep word for word the instructions, constraints and preferences the user gave. ' +
  'Keep decisions and their reasons, file paths, figures, what is verified and what is not, ' +
  'open questions and the next step. Do not add rules or approvals the user did not give.'

const TAIL_BYTES = 4_000_000 // $.fs.read answers at most 4 MiB at a time
const START_DELAY_MS = 300

// Time and size of the newest main-conversation request; null if the session
// has none, or was already compacted since.
function lastRequest(tail: string): { at: number; tokens: number } | null {
  const lines = tail.split('\n')

  for (let i = lines.length - 1; i >= 0; i--) {
    let row

    try {
      row = JSON.parse(lines[i] ?? '')
    } catch {
      continue
    }

    if (row?.type === 'system' && row.subtype === 'compact_boundary') return null
    if (row?.type !== 'assistant' || row.isSidechain) continue

    const usage = row.message?.usage ?? {}
    const tokens =
      (usage.input_tokens ?? 0) +
      (usage.cache_read_input_tokens ?? 0) +
      (usage.cache_creation_input_tokens ?? 0)

    if (tokens > 0) return { at: Date.parse(row.timestamp), tokens }
  }

  return null
}

// The end of the transcript, read by the app itself so no system command is needed.
// A range that starts mid-line leaves one broken line, which is skipped.
async function readTail($: EngineInterface, path: string): Promise<string> {
  // A session's first message comes before its transcript exists.
  if (!(await $.fs.exists(path))) return ''
  const { size } = await $.fs.stat(path)
  const offset = Math.max(0, size - TAIL_BYTES)

  return $.fs.read(path, { offset, length: size - offset })
}

// Messages taken out of the queue while a compaction runs, in the order typed.
let held: string[] = []

async function compactThenSend($: EngineInterface, key: string) {
  try {
    try {
      const result = await $.session.compact({ instructions: KEEP })
      if (result.skip !== undefined) $.ui.toast(`Not compacted (${result.skip}). Sending your message as it is.`)
    } catch {
      // Sessions hosted by an app refuse that call; there compaction is the /compact command.
      await $.command.run({ command: 'compact', args: KEEP })
    }
  } catch (error) {
    $.ui.toast(`Could not compact (${String(error)}). Sending your message as it is.`)
  }

  const text = held.join('\n\n')
  held = []

  try {
    await $.prompt.submit({ text, asUser: true })
    await $.store.delete(key)
  } catch (error) {
    $.ui.toast(`Your message was not re-sent (${String(error)}). Please send it again: ${text}`)
  }
}

export const register: Register = (on, options) => {
  const minTokens = Number(options.minTokens ?? 250000)
  const idleMs = Number(options.idleMinutes ?? 60) * 60_000
  held = []

  // A message held when the app closed mid-compaction is shown, never re-sent by itself.
  on('session.start', async ($, e, next) => {
    try {
      const { transcriptPath } = await $.session.info()
      const key = `held:${transcriptPath}`
      const lost = await $.store.get(key)

      if (typeof lost === 'string' && held.length === 0) {
        $.ui.toast(`This message was held and never sent. Send it again if you still want it: ${lost}`)
        await $.store.delete(key)
      }
    } catch {
      // Nothing to recover.
    }

    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    // Only a message the person typed that starts its own turn.
    if (e.command || e.isMeta || e.turnId || AUTOMATED.includes(e.origin?.kind)) return next(e)
    // A re-sent message loses attachments and @file mentions, so those go through untouched.
    if (e.attachments?.length || /(^|\s)@[\w./~"-]/.test(e.text)) return next(e)

    // Anything that goes wrong here must still let the message through.
    try {
      const { transcriptPath } = await $.session.info()
      if (!transcriptPath) return next(e)
      const key = `held:${transcriptPath}`

      if (held.length > 0) {
        held.push(e.text)
        await $.store.set(key, held.join('\n\n'))

        return { drop: 'Still compacting. This will be sent together with your earlier message.' }
      }

      const last = lastRequest(await readTail($, transcriptPath))
      if (!last) return next(e)

      const idle = (await $.clock.now()) - last.at
      if (!(idle >= idleMs) || last.tokens < minTokens) return next(e)

      await $.store.set(key, e.text)
      // Compaction cannot run while this hook holds the turn, so it starts just after.
      $.clock.after(START_DELAY_MS, () => compactThenSend($, key))
      held = [e.text]

      return {
        drop:
          `Back after ${Math.round(idle / 60_000)} min with ${Math.round(last.tokens / 1000)}k tokens. ` +
          'Compacting first; your message will be sent again by itself.',
      }
    } catch (error) {
      $.ui.toast(`Compact-on-return skipped (${String(error)}).`)

      return next(e)
    }
  })
}
