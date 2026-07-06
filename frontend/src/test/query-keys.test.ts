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

  it('qk.metrics.rules encodes params', () => {
    expect(qk.metrics.rules({ enabled: true })).toEqual(['metrics', 'rules', { enabled: true }])
  })

  it('qk.metrics.query encodes query string', () => {
    expect(qk.metrics.query('up')).toEqual(['metrics', 'query', 'up'])
  })

  it('qk.cryptoVault.records is a stable array', () => {
    expect(qk.cryptoVault.records).toEqual(['crypto', 'vault', 'records'])
  })

  it('qk.cryptoVault.record encodes id into key', () => {
    expect(qk.cryptoVault.record(7)).toEqual(['crypto', 'vault', 'record', 7])
  })
})
