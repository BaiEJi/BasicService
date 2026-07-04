import { describe, it, expect } from 'vitest'
import { qk } from '@/hooks/queries'

describe('query keys', () => {
  it('qk.me is a stable array', () => {
    expect(qk.me).toEqual(['me'])
  })

  it('qk.space(id) encodes id into key', () => {
    expect(qk.space(5)).toEqual(['space', 5])
  })

  it('qk.keys encodes spaceId + search params', () => {
    const key = qk.keys(3, 'foo')
    expect(key).toEqual(['keys', 3, { search: 'foo' }])
  })

  it('different search produces different keys', () => {
    expect(qk.keys(1, 'a')).not.toEqual(qk.keys(1, 'b'))
  })
})
