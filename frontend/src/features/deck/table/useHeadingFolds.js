// The folds of the headings of one table. Used by the task table and by "your turn".

import { useCallback, useMemo, useState } from 'react'

export function useHeadingFolds() {
  const [shut, setShut] = useState(() => new Set())
  const toggle = useCallback((id) => setShut((was) => { const next = new Set(was); if (next.has(id)) next.delete(id); else next.add(id); return next }), [])
  return useMemo(() => ({ shut, toggle }), [shut, toggle])
}
