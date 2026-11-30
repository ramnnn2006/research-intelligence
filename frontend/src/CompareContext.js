import { createContext, useContext } from 'react'

// Papers picked from result lists. pick and the working set are null outside the app shell.
export const CompareContext = createContext({
  slots: { a: null, b: null, n: 0 }, pick: null,
  papers: [], togglePaper: null, replacePapers: null,
})
export const useCompareContext = () => useContext(CompareContext)

export const SET_CAP = 10

export function paperKey(paper) {
  return String(paper?.id || paper?.url || paper?.title || '').trim().toLowerCase()
}

export function togglePaper(list, paper) {
  const key = paperKey(paper)
  if (!key) return list
  if (list.some(item => paperKey(item) === key)) return list.filter(item => paperKey(item) !== key)
  if (list.length >= SET_CAP) return list
  return [...list, paper]
}

// first pick fills A, second fills B, a third starts over with A
export function nextSlots(prev, paper) {
  if (!prev.a || prev.b) return { a: paper, b: null, n: prev.n + 1 }
  return { a: prev.a, b: paper, n: prev.n + 1 }
}
