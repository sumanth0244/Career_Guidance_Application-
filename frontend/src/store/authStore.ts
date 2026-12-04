import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { authApi, type Student } from '@/lib/api'

interface AuthState {
  student: Student | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null

  login: (email: string, password: string) => Promise<void>
  register: (data: { email: string; password: string; full_name: string }) => Promise<void>
  logout: () => void
  refreshAccessToken: () => Promise<void>
  fetchMe: () => Promise<void>
  clearError: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      student: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,

      login: async (email: string, password: string) => {
        set({ isLoading: true, error: null })
        try {
          const response = await authApi.login(email, password)
          const { access_token, refresh_token } = response.data

          localStorage.setItem('access_token', access_token)
          localStorage.setItem('refresh_token', refresh_token)

          set({
            accessToken: access_token,
            refreshToken: refresh_token,
            isAuthenticated: true,
            isLoading: false,
          })

          await get().fetchMe()
        } catch (error: unknown) {
          const message = error instanceof Error ? error.message : 'Login failed'
          set({ isLoading: false, error: message })
          throw error
        }
      },

      register: async (data: { email: string; password: string; full_name: string }) => {
        set({ isLoading: true, error: null })
        try {
          await authApi.register(data)
          await get().login(data.email, data.password)
        } catch (error: unknown) {
          const message = error instanceof Error ? error.message : 'Registration failed'
          set({ isLoading: false, error: message })
          throw error
        }
      },

      logout: () => {
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        localStorage.removeItem('student')
        set({
          student: null,
          accessToken: null,
      refreshToken: null,
          isAuthenticated: false,
        })
      },

      refreshAccessToken: async () => {
        const refreshToken = get().refreshToken || localStorage.getItem('refresh_token')
        if (!refreshToken) return

        try {
          const response = await authApi.refresh(refreshToken)
          const { access_token, refresh_token } = response.data

          localStorage.setItem('access_token', access_token)
          localStorage.setItem('refresh_token', refresh_token)

          set({ accessToken: access_token, refreshToken: refresh_token })
        } catch {
          get().logout()
        }
      },

      fetchMe: async () => {
        try {
          const response = await authApi.me()
          const student = response.data
          set({ student, isAuthenticated: true })
          localStorage.setItem('student', JSON.stringify(student))
        } catch {
          set({ student: null, isAuthenticated: false })
        }
      },

      clearError: () => set({ error: null }),
    }),
    {
      name: 'auth-storage',
      partialize: (state) => ({
        student: state.student,
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
)

// Initialize auth on app load
if (typeof window !== 'undefined') {
  const storedToken = localStorage.getItem('access_token')
  const storedRefresh = localStorage.getItem('refresh_token')
  const storedStudent = localStorage.getItem('student')

  if (storedToken && storedRefresh && storedStudent) {
    useAuthStore.setState({
      accessToken: storedToken,
      refreshToken: storedRefresh,
      student: JSON.parse(storedStudent),
      isAuthenticated: true,
    })
  }
}