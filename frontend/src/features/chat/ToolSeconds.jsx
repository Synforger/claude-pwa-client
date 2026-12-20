// The seconds on a tool's line in a reply: a finished call shows what it took, a running one counts up each second.
// Used by MessageItem.
import { useEffect, useState } from 'react'
import { formatToolSeconds, toolElapsedMs } from './toolSeconds.js'

const TICK_MS = 1000

// The clock, ticking only while `active`.
function useNow(active) {
  const [nowMs, setNowMs] = useState(() => Date.now())
  useEffect(() => {
    if (!active) return undefined
    setNowMs(Date.now())
    const timer = setInterval(() => setNowMs(Date.now()), TICK_MS)
    return () => clearInterval(timer)
  }, [active])
  return nowMs
}

export default function ToolSeconds({ tool, running }) {
  const counting = running && !tool.result
  const nowMs = useNow(counting)
  const text = formatToolSeconds(toolElapsedMs(tool, nowMs, running))
  return text ? <span className="tool-seconds" data-testid="tool-seconds"> · {text}</span> : null
}
