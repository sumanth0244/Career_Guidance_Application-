import { useEffect, useRef, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Sparkles, Send, Loader2, CheckCircle, SkipForward, AlertCircle, Info } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { Progress } from '@/components/ui/Progress'
import { Badge } from '@/components/ui/Badge'
import { useConversationStore } from '@/store/conversationStore'

const messageSchema = z.object({
  content: z.string().min(1, 'Please enter a response'),
})

type MessageForm = z.infer<typeof messageSchema>

export function ConversationPage() {
  const { profileId } = useParams<{ profileId: string }>()
  const navigate = useNavigate()
  const {
    sessionId,
    messages,
    isActive,
    currentField,
    progress,
    missingRemaining,
    startConversation,
    sendMessage,
    fetchHistory,
    isLoading,
  } = useConversationStore()

  const [showSkipConfirm, setShowSkipConfirm] = useState(false)
  const [pendingSkipField, setPendingSkipField] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<MessageForm>({
    resolver: zodResolver(messageSchema),
  })

  useEffect(() => {
    if (profileId && !sessionId) {
      startConversation(parseInt(profileId))
    } else if (sessionId && messages.length === 0) {
      fetchHistory(sessionId)
    }
  }, [profileId, sessionId, startConversation, fetchHistory])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const onSubmit = async (data: MessageForm) => {
    if (!sessionId) return

    await sendMessage(data.content, currentField || undefined, false)
    reset()
    inputRef.current?.focus()
  }

  const handleSkip = async () => {
    if (!sessionId || !currentField) return

    setShowSkipConfirm(true)
    setPendingSkipField(currentField)
  }

  const confirmSkip = async () => {
    if (!sessionId || !pendingSkipField) return

    await sendMessage('skip', pendingSkipField, true)
    setShowSkipConfirm(false)
    setPendingSkipField(null)
  }

  const getMessageIcon = (role: string) => {
    switch (role) {
      case 'ai': return <Sparkles className="h-5 w-5 text-primary-600" />
      case 'student': return <CheckCircle className="h-5 w-5 text-green-600" />
      default: return <Info className="h-5 w-5 text-navy-400" />
    }
  }

  const getMessageBg = (role: string) => {
    switch (role) {
      case 'ai': return 'bg-primary-50 border-primary-100'
      case 'student': return 'bg-green-50 border-green-100'
      default: return 'bg-navy-50 border-navy-100'
    }
  }

  if (!profileId) {
    return (
      <div className="min-h-screen bg-navy-50 flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="h-12 w-12 animate-spin text-primary-600 mx-auto mb-4" />
          <p className="text-navy-600">Loading conversation...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-navy-50">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-navy-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <div className="p-2 bg-primary-600 rounded-lg">
                <Sparkles className="h-5 w-5 text-white" />
              </div>
              <span className="text-xl font-bold text-navy-900">Student Intelligence</span>
            </div>
            <div className="flex items-center gap-4">
              <div className="hidden sm:block text-sm text-navy-600">
                Profile {progress}%
              </div>
              <Progress value={progress} size="sm" className="w-32" />
              <span className="text-sm text-navy-600">{missingRemaining} remaining</span>
            </div>
          </div>
        </div>
      </nav>

      <main className="pt-24 pb-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto">
          {/* Header */}
          <div className="mb-6">
            <div className="flex items-center justify-between mb-2">
              <h1 className="text-2xl font-bold text-navy-900">Complete Your Profile</h1>
              {isActive && (
                <Badge variant="success" className="flex items-center gap-1">
                  <CheckCircle className="h-3 w-3" />
                  Active
                </Badge>
              )}
            </div>
            <p className="text-navy-600">
              I'll ask a few questions to fill in the missing information. Answer naturally - I'll understand.
            </p>
          </div>

          {/* Progress Bar */}
          <Card className="mb-6">
            <CardContent className="p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-navy-700">Profile Completion</span>
                <span className="text-sm font-semibold text-primary-600">{progress}%</span>
              </div>
              <Progress value={progress} size="md" showLabel />
              <p className="text-xs text-navy-500 mt-2">{missingRemaining} questions remaining</p>
            </CardContent>
          </Card>

          {/* Chat Messages */}
          <Card className="mb-6 max-h-[60vh] overflow-y-auto">
            <CardContent className="p-4 space-y-4">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex gap-3 animate-fade-in ${message.role === 'student' ? 'flex-row-reverse' : ''}`}
                >
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${getMessageBg(message.role).replace('bg-', 'bg-').replace('border-', 'text-')}`}>
                    {getMessageIcon(message.role)}
                  </div>
                  <div
                    className={`
                      max-w-[80%] px-4 py-3 rounded-2xl
                      ${message.role === 'student' ? 'rounded-br-md' : 'rounded-bl-md'}
                      ${getMessageBg(message.role)}
                    `}
                  >
                    {message.validation_error && (
                      <div className="mb-2 p-2 bg-red-100 border border-red-200 rounded-lg text-red-700 text-sm flex items-center gap-1">
                        <AlertCircle className="h-4 w-4" />
                        <span>{message.validation_error}</span>
                      </div>
                    )}
                    <p className="text-navy-900 whitespace-pre-wrap">{message.content}</p>
                    {message.field_addressed && (
                      <span className="mt-1 inline-block text-xs text-navy-500 bg-navy-100 px-2 py-0.5 rounded">
                        Field: {message.field_addressed.replace(/_/g, ' ')}
                      </span>
                    )}
                    {message.is_skip && (
                      <span className="mt-1 inline-block text-xs text-yellow-700 bg-yellow-100 px-2 py-0.5 rounded">
                        Skipped
                      </span>
                    )}
                  </div>
                </div>
              ))}

              {/* Typing indicator */}
              {isLoading && (
                <div className="flex gap-3 animate-fade-in">
                  <div className="w-8 h-8 rounded-full bg-primary-100 text-primary-600 flex items-center justify-center flex-shrink-0">
                    <Sparkles className="h-5 w-5" />
                  </div>
                  <div className="bg-primary-50 border border-primary-100 px-4 py-3 rounded-2xl rounded-bl-md">
                    <div className="flex gap-1">
                      <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                      <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </CardContent>
          </Card>

          {/* Input Form */}
          {isActive ? (
            <Card>
              <CardContent className="p-4">
                <form onSubmit={handleSubmit(onSubmit)} className="flex gap-3">
                  <div className="flex-1 relative">
                    {(() => {
                      const { ref: registerRef, ...contentRegister } = register('content')
                      return (
                        <textarea
                          {...contentRegister}
                          ref={(e) => {
                            registerRef(e)
                            ;(inputRef as React.MutableRefObject<HTMLTextAreaElement | null>).current = e
                          }}
                          rows={1}
                          className="input min-h-[52px] max-h-[150px] resize-none pr-24"
                          placeholder={isLoading ? 'AI is thinking...' : 'Type your answer here...'}
                          disabled={isLoading}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' && !e.shiftKey) {
                              e.preventDefault()
                              handleSubmit(onSubmit)()
                            }
                          }}
                        />
                      )
                    })()}
                    {errors.content && (
                      <p className="absolute bottom-[-20px] left-0 text-xs text-red-600">
                        {errors.content.message}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={handleSkip}
                      disabled={isLoading}
                      className="hidden sm:flex"
                    >
                      <SkipForward className="h-4 w-4" />
                      <span className="hidden sm:inline">Skip</span>
                    </Button>
                    <Button
                      type="submit"
                      size="sm"
                      loading={isLoading}
                      disabled={isLoading}
                    >
                      <Send className="h-4 w-4" />
                    </Button>
                  </div>
                </form>
                <p className="text-xs text-navy-500 mt-2 text-center">
                  Press Enter to send, Shift+Enter for new line. Type "skip" to skip optional questions.
                </p>
              </CardContent>
            </Card>
          ) : (
            <Card className="bg-green-50 border-green-200">
              <CardContent className="p-6 text-center">
                <div className="w-16 h-16 mx-auto mb-4 bg-green-100 rounded-full flex items-center justify-center">
                  <CheckCircle className="h-8 w-8 text-green-600" />
                </div>
                <h3 className="text-xl font-semibold text-navy-900 mb-2">Profile Complete!</h3>
                <p className="text-navy-600 mb-6">
                  All questions have been answered. Your profile is now ready for review.
                </p>
                <div className="flex gap-3 justify-center">
                  <Button
                    onClick={() => navigate(`/profile/dashboard/${profileId}`)}
                    size="lg"
                  >
                    Review Profile
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => navigate(`/profile/verification/${profileId}`)}
                    size="lg"
                  >
                    Verify Details
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Skip Confirmation Modal */}
          {showSkipConfirm && (
            <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
              <div className="bg-white rounded-2xl p-6 max-w-md w-full animate-slide-up">
                <h3 className="text-lg font-semibold text-navy-900 mb-2">Skip this question?</h3>
                <p className="text-navy-600 mb-4">
                  This question is optional. You can skip it and come back later if needed.
                </p>
                <div className="flex gap-3 justify-end">
                  <Button variant="ghost" onClick={() => setShowSkipConfirm(false)}>
                    Continue Answering
                  </Button>
                  <Button variant="primary" onClick={confirmSkip}>
                    Skip Question
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}