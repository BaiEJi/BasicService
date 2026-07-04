import { describe, it, expect, beforeEach } from 'vitest'
import { useAuthStore } from '@/stores/auth'
import type { User } from '@/types'

const fakeUser: User = {
  id: 1, username: 'u', api_token: 'tok_xxx', role: 'user', status: 'active',
  email: null, phone: null, avatar: null,
  created_at: '', updated_at: null,
}

describe('auth store', () => {
  beforeEach(() => {
    localStorage.clear()
    useAuthStore.setState({ token: null, user: null, isAuthenticated: false })
  })

  it('setToken persists to localStorage and sets authenticated', () => {
    useAuthStore.getState().setToken('abc')
    expect(localStorage.getItem('token')).toBe('abc')
    const s = useAuthStore.getState()
    expect(s.token).toBe('abc')
    expect(s.isAuthenticated).toBe(true)
  })

  it('setUser stores the user object', () => {
    useAuthStore.getState().setUser(fakeUser)
    expect(useAuthStore.getState().user).toEqual(fakeUser)
  })

  it('logout clears token, user, and localStorage', () => {
    useAuthStore.getState().setToken('abc')
    useAuthStore.getState().setUser(fakeUser)
    useAuthStore.getState().logout()
    expect(localStorage.getItem('token')).toBeNull()
    const s = useAuthStore.getState()
    expect(s.token).toBeNull()
    expect(s.user).toBeNull()
    expect(s.isAuthenticated).toBe(false)
  })
})
