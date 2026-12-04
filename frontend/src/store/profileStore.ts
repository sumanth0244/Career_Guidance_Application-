import { create } from 'zustand'
import { profileApi, type ProfileResponse, type ProcessingStatusResponse, type ProfileGenerateRequest } from '@/lib/api'

interface ProfileState {
  currentProfile: ProfileResponse | null
  generationStatus: ProcessingStatusResponse | null
  isGenerating: boolean
  isLoading: boolean
  error: string | null

  generateProfile: (data: ProfileGenerateRequest) => Promise<{ taskId: string; profileId: number }>
  fetchProfile: (profileId: number) => Promise<void>
  fetchGenerationStatus: (taskId: string) => Promise<void>
  updateProfile: (profileId: number, section: string, updates: Record<string, unknown>) => Promise<void>
  approveProfile: (profileId: number, approve: boolean, rejectedFields?: string[]) => Promise<void>
  uploadResume: (file: File) => Promise<{ file_base64: string; file_name: string }>
  clearError: () => void
  reset: () => void
}

export const useProfileStore = create<ProfileState>((set, get) => ({
  currentProfile: null,
  generationStatus: null,
  isGenerating: false,
  isLoading: false,
  error: null,

  generateProfile: async (data: ProfileGenerateRequest) => {
    set({ isGenerating: true, error: null })
    try {
      const response = await profileApi.generate(data)
      const { task_id, profile_id } = response.data

      // Start polling for status
      get().fetchGenerationStatus(task_id)

      return { taskId: task_id, profileId: profile_id }
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to start profile generation'
      set({ isGenerating: false, error: message })
      throw error
    }
  },

  fetchProfile: async (profileId: number) => {
    set({ isLoading: true, error: null })
    try {
      const response = await profileApi.getProfile(profileId)
      set({ currentProfile: response.data, isLoading: false })
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to fetch profile'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  fetchGenerationStatus: async (taskId: string) => {
    try {
      const response = await profileApi.getStatus(taskId)
      const status = response.data

      set({ generationStatus: status })

      // Continue polling if still processing
      if (status.overall_status === 'processing' || status.overall_status === 'pending') {
        setTimeout(() => get().fetchGenerationStatus(taskId), 2000)
      } else if (status.overall_status === 'waiting_for_conversation') {
        set({ isGenerating: false })
        // Fetch the profile
        await get().fetchProfile(status.profile_id)
      } else if (status.overall_status === 'failed') {
        set({ isGenerating: false, error: 'Profile generation failed' })
      }
    } catch (error) {
      console.error('Failed to fetch generation status:', error)
      // Retry after delay
      setTimeout(() => get().fetchGenerationStatus(taskId), 5000)
    }
  },

  updateProfile: async (profileId: number, section: string, updates: Record<string, unknown>) => {
    set({ isLoading: true, error: null })
    try {
      await profileApi.updateProfile(profileId, { section, field_updates: updates })
      // Refresh profile
      await get().fetchProfile(profileId)
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to update profile'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  approveProfile: async (profileId: number, approve: boolean, rejectedFields?: string[]) => {
    set({ isLoading: true, error: null })
    try {
      await profileApi.approveProfile(profileId, { approve, rejected_fields: rejectedFields })
      await get().fetchProfile(profileId)
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to approve profile'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  uploadResume: async (file: File) => {
    set({ isLoading: true, error: null })
    try {
      const response = await profileApi.uploadResume(file)
      set({ isLoading: false })
      return response.data
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to upload resume'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  clearError: () => set({ error: null }),

  reset: () => set({
    currentProfile: null,
    generationStatus: null,
    isGenerating: false,
    isLoading: false,
    error: null,
  }),
}))