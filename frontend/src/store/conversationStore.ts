import { create } from 'zustand'
import { conversationApi, type ConversationMessageHistory } from '@/lib/api'

interface ConversationState {
  sessionId: number | null
  profileId: number | null
  messages: ConversationMessageHistory[]
  isActive: boolean
  isLoading: boolean
  currentQuestion: string | null
  currentField: string | null
  progress: number
  missingRemaining: number
  error: string | null

  startConversation: (profileId: number) => Promise<void>
  sendMessage: (content: string, fieldAddressed?: string, isSkip?: boolean) => Promise<void>
  fetchHistory: (sessionId: number) => Promise<void>
  resumeConversation: (sessionId: number) => Promise<void>
  clearError: () => void
  reset: () => void
}

export const useConversationStore = create<ConversationState>((set, get) => ({
  sessionId: null,
  profileId: null,
  messages: [],
  isActive: false,
  isLoading: false,
  currentQuestion: null,
  currentField: null,
  progress: 0,
  missingRemaining: 0,
  error: null,

  startConversation: async (profileId: number) => {
    set({ isLoading: true, error: null })
    try {
      const response = await conversationApi.start(profileId)
      const data = response.data

      set({
        sessionId: data.session_id,
        profileId: data.profile_id,
        messages: [
          {
            id: 0,
            role: 'ai',
            content: data.first_question || 'Welcome! Your profile looks complete.',
            field_addressed: data.missing_fields?.[0],
            is_skip: false,
            created_at: new Date().toISOString(),
          },
        ],
        isActive: true,
        currentQuestion: data.first_question ?? null,
        currentField: data.missing_fields?.[0] ?? null,
        progress: 0,
        missingRemaining: data.total_missing,
        isLoading: false,
      })
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to start conversation'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  sendMessage: async (content: string, fieldAddressed?: string, isSkip?: boolean) => {
    const { sessionId } = get()
    if (!sessionId) return

    set({ isLoading: true, error: null })

    // Add student message immediately
    const studentMessage: ConversationMessageHistory = {
      id: Date.now(),
      role: 'student',
      content,
      field_addressed: fieldAddressed,
      is_skip: isSkip || false,
      created_at: new Date().toISOString(),
    }

    set((state) => ({ messages: [...state.messages, studentMessage] }))

    try {
      const response = await conversationApi.sendMessage({
        session_id: sessionId,
        content,
        field_addressed: fieldAddressed,
        is_skip: isSkip,
      })

      const data = response.data

      // Add AI response
      const aiMessage: ConversationMessageHistory = {
        id: Date.now() + 1,
        role: 'ai',
        content: data.message,
        field_addressed: data.field_addressed,
        is_skip: false,
        validation_error: data.validation_error,
        created_at: new Date().toISOString(),
      }

      set({
        messages: [...get().messages, aiMessage],
        isLoading: false,
        currentQuestion: data.next_question ?? null,
        currentField: data.next_field ?? null,
        progress: data.progress,
        missingRemaining: data.missing_remaining,
        isActive: !data.is_complete,
      })
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to send message'
      set({ isLoading: false, error: message })

      // Add error message
      const errorMessage: ConversationMessageHistory = {
        id: Date.now() + 1,
        role: 'ai',
        content: `Error: ${message}. Please try again.`,
        is_skip: false,
        created_at: new Date().toISOString(),
      }
      set((state) => ({ messages: [...state.messages, errorMessage] }))
    }
  },

  fetchHistory: async (sessionId: number) => {
    set({ isLoading: true, error: null })
    try {
      const response = await conversationApi.getHistory(sessionId)
      const data = response.data

      set({
        sessionId: data.session_id,
        profileId: data.profile_id,
        messages: data.messages,
        isActive: data.status === 'active',
        currentField: data.missing_fields?.[0] ?? null,
        progress: Math.round((data.turn_count / Math.max(data.missing_fields.length + data.turn_count, 1)) * 100),
        missingRemaining: data.missing_fields.length,
        isLoading: false,
      })
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to fetch history'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  resumeConversation: async (sessionId: number) => {
    set({ isLoading: true, error: null })
    try {
      const response = await conversationApi.resume(sessionId)
      const data = response.data

      set({
        sessionId: data.session_id,
        profileId: data.profile_id,
        isActive: true,
        currentQuestion: data.first_question ?? null,
        currentField: data.missing_fields?.[0] ?? null,
        missingRemaining: data.total_missing,
        isLoading: false,
      })
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to resume conversation'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  clearError: () => set({ error: null }),

  reset: () => set({
    sessionId: null,
    profileId: null,
    messages: [],
    isActive: false,
    isLoading: false,
    currentQuestion: null,
    progress: 0,
    missingRemaining: 0,
    error: null,
  }),
}))