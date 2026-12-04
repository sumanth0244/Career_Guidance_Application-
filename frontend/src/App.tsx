import React from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { RegisterPage } from '@/pages/RegisterPage'
import { ProfileInputPage } from '@/pages/ProfileInputPage'
import { ProcessingPage } from '@/pages/ProcessingPage'
import { ConversationPage } from '@/pages/ConversationPage'
import { ProfileDashboardPage } from '@/pages/ProfileDashboardPage'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, fetchMe } = useAuthStore()

  // Initialize auth on first load
  React.useEffect(() => {
    if (isAuthenticated === undefined) {
      fetchMe()
    }
  }, [fetchMe, isAuthenticated])

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuthStore()

  if (isAuthenticated) {
    return <Navigate to="/profile/input" replace />
  }

  return <>{children}</>
}

class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error.message || 'An unexpected error occurred' }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-navy-50 flex items-center justify-center p-4">
          <div className="max-w-md w-full bg-white rounded-xl border border-navy-200 p-6 text-center space-y-4">
            <h2 className="text-xl font-bold text-navy-900">Something went wrong</h2>
            <p className="text-sm text-navy-600">{this.state.message}</p>
            <button
              onClick={() => window.location.reload()}
              className="px-4 py-2 bg-primary-600 text-white rounded-lg text-sm font-medium hover:bg-primary-700"
            >
              Reload Page
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}

export function App() {
  const { fetchMe } = useAuthStore()

  // Initialize auth on app load when a token exists
  React.useEffect(() => {
    if (localStorage.getItem('access_token')) {
      fetchMe()
    }
  }, [fetchMe])

  // Reset stores on logout (handled by auth store)

  return (
    <ErrorBoundary>
      <Routes>
      <Route path="/" element={<LandingPage />} />

      <Route
        path="/login"
        element={
          <PublicRoute>
            <LoginPage />
          </PublicRoute>
        }
      />

      <Route
        path="/register"
        element={
          <PublicRoute>
            <RegisterPage />
          </PublicRoute>
        }
      />

      <Route
        path="/profile/*"
        element={
          <ProtectedRoute>
            <Routes>
              <Route path="input" element={<ProfileInputPage />} />
              <Route path="processing/:taskId" element={<ProcessingPage />} />
              <Route path="conversation/:profileId" element={<ConversationPage />} />
              <Route path="dashboard/:profileId" element={<ProfileDashboardPage />} />
              <Route path="verification/:profileId" element={<ProfileDashboardPage />} />
              <Route path="*" element={<Navigate to="/profile/input" replace />} />
            </Routes>
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  )
}

export default App