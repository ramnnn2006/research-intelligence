import { createContext, useContext } from 'react'

// Papers picked from result lists for the Compare tab. pick is null outside the app shell.
export const CompareContext = createContext({ slots: { a: null, b: null, n: 0 }, pick: null })
export const useCompareContext = () => useContext(CompareContext)

// first pick fills A, second fills B, a third starts over with A
export function nextSlots(prev, paper) {
  if (!prev.a || prev.b) return { a: paper, b: null, n: prev.n + 1 }
  return { a: prev.a, b: paper, n: prev.n + 1 }
}
