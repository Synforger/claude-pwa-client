import React, { useContext, useEffect, useState } from 'react'
import { ReplyTabContext, resolveWrittenPath } from './writtenPath.js'

// A path written without its start: a link to the file when the tab's folders hold it, the words as written when not.
export default function RelativeFileLink({ written, onOpenFile, children }) {
  const sessionId = useContext(ReplyTabContext)
  const [full, setFull] = useState(null)

  useEffect(() => {
    if (!sessionId) return undefined
    let current = true
    resolveWrittenPath(sessionId, written).then((path) => { if (current) setFull(path) })
    return () => { current = false }
  }, [sessionId, written])

  if (!full) return <>{children}</>
  return <span className="file-link" onClick={() => onOpenFile(full)}>{children}</span>
}
