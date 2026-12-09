import { post } from './api'

type EventPayload = {
  session_id: string
  event_type: string
  attraction_id?: number
  algorithm?: string
  experiment_id?: string
  experiment_group?: string
  position?: number
}

const sessionId = Math.random().toString(36).slice(2, 10)
let queue: EventPayload[] = []
let timer: number | null = null

/** 每 5 秒或每 20 条批量上报一次。 */
export function track(event_type: string, extra: Omit<EventPayload, 'session_id' | 'event_type'> = {}) {
  queue.push({ session_id: sessionId, event_type, ...extra })
  if (queue.length >= 20) void flush()
  else if (timer === null) timer = window.setTimeout(() => void flush(), 5000)
}

async function flush() {
  const events = queue
  queue = []
  if (timer !== null) {
    window.clearTimeout(timer)
    timer = null
  }
  if (!events.length) return
  try {
    await post('/events/batch', { events })
  } catch {
    /* 埋点失败不影响页面 */
  }
}
