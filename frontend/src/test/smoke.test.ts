import { describe, it, expect } from 'vitest'
import { cn } from '@/lib/utils'

describe('smoke test', () => {
  it('cn utility merges classes correctly', () => {
    expect(cn('px-2', 'py-1')).toBe('px-2 py-1')
  })

  it('cn utility handles conflicts', () => {
    expect(cn('px-2', 'px-4')).toBe('px-4')
  })

  it('cn utility handles conditional classes', () => {
    expect(cn('base', false && 'hidden', 'visible')).toBe('base visible')
  })
})
