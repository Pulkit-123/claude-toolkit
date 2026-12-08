import { expect, mock, test } from 'claude-code/testing'

const NOW = Date.parse('2026-12-05T12:00:00Z')
const ago = (minutes: number) => new Date(NOW - minutes * 60_000).toISOString()

const reply = (minutes: number, tokens: number, extra: object = {}) =>
  JSON.stringify({
    type: 'assistant',
    timestamp: ago(minutes),
    message: { usage: { cache_read_input_tokens: tokens } },
    ...extra,
  })

const boundary = JSON.stringify({ type: 'system', subtype: 'compact_boundary' })

// Stands in for the engine beneath the mod and records what it was asked to do.
function world(
  on: Parameters<typeof mock.clock>[0],
  lines: string[],
  failure?: 'call' | 'both',
  options: { size?: number; missing?: boolean } = {},
) {
  const seen = { reads: [] as { offset?: number; length?: number }[], compacted: 0, commands: [] as string[], entered: [] as string[], toasts: [] as string[], clock: mock.clock(on, { now: NOW }) }
  mock.store(on)
  on('session.info', () => ({ value: { transcriptPath: '/tmp/t.jsonl' } }) as never)
  const transcript = lines.join('\n')
  const size = options.size ?? transcript.length
  on('fs.exists', () => ({ value: !options.missing }) as never)
  on('fs.stat', () => ({ value: { kind: 'file', size, mtimeMs: NOW, isLink: false, version: 1 } }) as never)
  on('fs.read', (_, e) => {
    seen.reads.push(e as never)

    return { value: transcript } as never
  })
  on('ui.toast', (_, e) => {
    seen.toasts.push(String((e as { text?: string }).text))

    return { value: undefined } as never
  })
  on('session.compact', () => {
    if (failure) throw new Error('refused')
    seen.compacted += 1

    return { messages: [{ role: 'user', text: 'summary', toolUses: [] }] } as never
  })
  on('command.run', (_, e) => {
    if (failure === 'both') throw new Error('refused')
    seen.commands.push(e.command)

    return { text: '' } as never
  })
  on('prompt.submit', (_, e) => {
    seen.entered.push(e.text)

    return { text: e.text }
  })

  return seen
}

const typed = (text: string, extra: object = {}) =>
  ({ text, origin: { kind: 'composer' }, wait: false, ...extra }) as never

const cases: [string, string[], boolean][] = [
  ['large and back after two hours: compacts, then sends', [reply(120, 300_000)], true],
  ['large but only ten minutes: leaves it', [reply(10, 300_000)], false],
  ['long break but small: leaves it', [reply(120, 180_000)], false],
  ['already compacted since the last reply: leaves it', [reply(120, 300_000), boundary], false],
  ['a helper reply does not count as the session size', [reply(120, 90_000), reply(100, 400_000, { isSidechain: true })], false],
  ['no replies yet: leaves it', [], false],
]

for (const [name, lines, compacts] of cases) {
  test(name, async ($, on) => {
    const seen = world(on, lines)
    await $.prompt.submit(typed('carry on'))
    await seen.clock.advance(1000)
    expect(seen.compacted).toEqual(compacts ? 1 : 0)
    expect(seen.entered).toEqual(['carry on'])
  })
}

test('where the app refuses the call, runs /compact, then sends', async ($, on) => {
  const seen = world(on, [reply(120, 300_000)], 'call')
  await $.prompt.submit(typed('carry on'))
  await seen.clock.advance(1000)
  expect(seen.commands).toEqual(['compact'])
  expect(seen.entered).toEqual(['carry on'])
})

test('if both ways fail, still sends the message', async ($, on) => {
  const seen = world(on, [reply(120, 300_000)], 'both')
  await $.prompt.submit(typed('carry on'))
  await seen.clock.advance(1000)
  expect(seen.commands).toEqual([])
  expect(seen.entered).toEqual(['carry on'])
})

test('a second message typed meanwhile is sent after the first, once', async ($, on) => {
  const seen = world(on, [reply(120, 300_000)])
  await $.prompt.submit(typed('first'))
  await $.prompt.submit(typed('second'))
  await seen.clock.advance(1000)
  expect(seen.compacted).toEqual(1)
  expect(seen.entered).toEqual(['first\n\nsecond'])
})

test('a message with an @file mention is left alone', async ($, on) => {
  const seen = world(on, [reply(120, 300_000)])
  await $.prompt.submit(typed('read @notes.md'))
  await seen.clock.advance(1000)
  expect(seen.compacted).toEqual(0)
  expect(seen.entered).toEqual(['read @notes.md'])
})

test('a very large transcript is read from the end only', async ($, on) => {
  const seen = world(on, [reply(120, 300_000)], undefined, { size: 9_000_000 })
  await $.prompt.submit(typed('carry on'))
  await seen.clock.advance(1000)
  expect(JSON.stringify(seen.reads[0])).toContain('"offset":5000000')
  expect(JSON.stringify(seen.reads[0])).toContain('"length":4000000')
  expect(seen.compacted).toEqual(1)
})

test('before the transcript exists: sends, with no warning', async ($, on) => {
  const seen = world(on, [], undefined, { missing: true })
  await $.prompt.submit(typed('hello'))
  await seen.clock.advance(1000)
  expect(seen.toasts).toEqual([])
  expect(seen.compacted).toEqual(0)
  expect(seen.entered).toEqual(['hello'])
})
