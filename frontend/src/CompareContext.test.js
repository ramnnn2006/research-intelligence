import { describe, it, expect } from 'vitest'
import { nextSlots } from './CompareContext'

describe('nextSlots', () => {
  const empty = { a: null, b: null, n: 0 }
  it('fills A, then B, then starts over', () => {
    const s1 = nextSlots(empty, { title: 'one' })
    expect(s1.a.title).toBe('one'); expect(s1.b).toBeNull()
    const s2 = nextSlots(s1, { title: 'two' })
    expect(s2.a.title).toBe('one'); expect(s2.b.title).toBe('two')
    const s3 = nextSlots(s2, { title: 'three' })
    expect(s3.a.title).toBe('three'); expect(s3.b).toBeNull()
    expect(s3.n).toBe(3)
  })
})
