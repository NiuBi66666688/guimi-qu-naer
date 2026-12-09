import { create } from 'zustand'
import type { User } from '@/types'

type AuthState = {
  token: string | null
  user: User | null
  setAuth: (token: string, user: User) => void
  setUser: (user: User) => void
  logout: () => void
}

function readUser(): User | null {
  try {
    return JSON.parse(localStorage.getItem('guimi_user') || 'null') as User | null
  } catch {
    return null
  }
}

export const useAuth = create<AuthState>((set) => ({
  token: localStorage.getItem('guimi_token'),
  user: readUser(),
  setAuth: (token, user) => {
    localStorage.setItem('guimi_token', token)
    localStorage.setItem('guimi_user', JSON.stringify(user))
    set({ token, user })
  },
  setUser: (user) => {
    localStorage.setItem('guimi_user', JSON.stringify(user))
    set({ user })
  },
  logout: () => {
    localStorage.removeItem('guimi_token')
    localStorage.removeItem('guimi_user')
    set({ token: null, user: null })
  },
}))

type UiState = { dataMode: string; setDataMode: (m: string) => void }

export const useUi = create<UiState>((set) => ({ dataMode: 'mock', setDataMode: (dataMode) => set({ dataMode }) }))
