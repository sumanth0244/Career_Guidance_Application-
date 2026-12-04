import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Sparkles, Loader2, CheckCircle, XCircle, AlertCircle, Clock, Github, Linkedin, FileText, MessageSquare, CheckCircle2 } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/Card'
import { Progress } from '@/components/ui/Progress'
import { Badge } from '@/components/ui/Badge'
import { useProfileStore } from '@/store/profileStore'
import { useAuthStore } from '@/store/authStore'
import { agentsApi, type AgentTaskStatus } from '@/lib/api'
import toast from 'react-hot-toast'

const agentConfig = [
  { id: 'planner', name: 'Planner Agent', icon: Sparkles, description: 'Planning extraction tasks', color: 'primary' },
  { id: 'linkedin', name: 'LinkedIn Research', icon: Linkedin, description: 'Extracting LinkedIn profile data', color: 'primary' },
  { id: 'github', name: 'GitHub Research', icon: Github, description: 'Analyzing repositories & code', color: 'purple' },
  { id: 'resume', name: 'Resume Analysis', icon: FileText, description: 'Parsing PDF resume content', color: 'green' },
  { id: 'verification', name: 'Verification Agent', icon: CheckCircle2, description: 'Merging data, detecting conflicts', color: 'orange' },
  { id: 'conversation', name: 'Conversational Agent', icon: MessageSquare, description: 'Preparing questions for you', color: 'blue' },
]

const statusIcons = {
  pending: <Clock className="h-5 w-5 text-navy-400" />,
  running: <Loader2 className="h-5 w-5 text-primary-600 animate-spin" />,
  completed: <CheckCircle className="h-5 w-5 text-green-600" />,
  failed: <XCircle className="h-5 w-5 text-red-600" />,
  skipped: <AlertCircle className="h-5 w-5 text-yellow-600" />,
}

const statusLabels = {
  pending: 'Pending',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
  skipped: 'Skipped',
}

export function ProcessingPage() {
  const { taskId } = useParams<{ taskId: string }>()
  const navigate = useNavigate()
  const { fetchGenerationStatus, fetchProfile } = useProfileStore()
  const { student } = useAuthStore()

  const [agentStatuses, setAgentStatuses] = useState<Record<string, AgentTaskStatus>>({})
  const [overallProgress, setOverallProgress] = useState(0)
  const [currentStep, setCurrentStep] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!taskId) return

    const pollStatus = async () => {
      try {
        const response = await agentsApi.getStatus(taskId!)
        const status = response.data

        setOverallProgress(status.overall_progress)
        setCurrentStep(status.current_step || '')

        // Update agent statuses
        const newStatuses: Record<string, AgentTaskStatus> = {}
        status.agents.forEach((agent: AgentTaskStatus) => {
          newStatuses[agent.agent_name] = agent
        })
        setAgentStatuses(newStatuses)

        if (status.overall_status === 'waiting_for_conversation') {
          await fetchProfile(status.profile_id)
          navigate(`/profile/conversation/${status.profile_id}`)
        } else if (status.overall_status === 'failed') {
          setError('Profile generation failed. Please try again.')
          toast.error('Profile generation failed')
        } else if (status.overall_status === 'completed') {
          await fetchProfile(status.profile_id)
          navigate(`/profile/dashboard/${status.profile_id}`)
        }
      } catch (err) {
        console.error('Failed to fetch status:', err)
      }
    }

    pollStatus()
    const interval = setInterval(pollStatus, 2000)

    return () => clearInterval(interval)
  }, [taskId, navigate, fetchGenerationStatus, fetchProfile])

  const getAgentStatus = (agentId: string) => {
    const mappedId = agentId.replace('_research', '').replace('_analysis', '')
    return agentStatuses[mappedId] || { status: 'pending' as const, progress: 0, message: '' }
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
              <span className="text-sm text-navy-600">{student?.full_name}</span>
              <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-700 font-medium text-sm">
                {student?.full_name?.charAt(0).toUpperCase()}
              </div>
            </div>
          </div>
        </div>
      </nav>

      <main className="pt-24 pb-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-4xl mx-auto">
          {/* Header */}
          <div className="text-center mb-10">
            <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary-50 text-primary-700 text-sm font-medium mb-4">
              <Loader2 className="h-4 w-4 animate-spin" />
              Processing Your Profile
            </div>
            <h1 className="text-3xl font-bold text-navy-900 mb-3">AI Agents at Work</h1>
            <p className="text-navy-600">Our multi-agent system is analyzing your data sources and building your comprehensive profile.</p>
          </div>

          {/* Overall Progress */}
          <Card className="mb-8">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="font-semibold text-navy-900">Overall Progress</h3>
                  <p className="text-sm text-navy-500">{currentStep || 'Initializing agents...'}</p>
                </div>
                <CircularProgress value={overallProgress} size={60} strokeWidth={5} showLabel />
              </div>
              <Progress value={overallProgress} size="lg" showLabel />
            </CardContent>
          </Card>

          {error && (
            <Card className="mb-8 border-red-200 bg-red-50">
              <CardContent className="p-4 flex items-center gap-3 text-red-700">
                <AlertCircle className="h-5 w-5 flex-shrink-0" />
                <p>{error}</p>
              </CardContent>
            </Card>
          )}

          {/* Agent Status Grid */}
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {agentConfig.map((agent) => {
              const status = getAgentStatus(agent.id)
              const Icon = agent.icon
              const isActive = status.status === 'running'
              const isDone = status.status === 'completed'

              return (
                <Card
                  key={agent.id}
                  className={`
                    transition-all duration-300
                    ${isActive ? 'ring-2 ring-primary-500 bg-primary-50' : ''}
                    ${isDone ? 'bg-green-50' : ''}
                  `}
                >
                  <CardContent className="p-5">
                    <div className="flex items-start gap-4">
                      <div className={`
                        p-3 rounded-xl flex-shrink-0
                        ${agent.color === 'primary' ? 'bg-primary-100 text-primary-600' : ''}
                        ${agent.color === 'purple' ? 'bg-purple-100 text-purple-600' : ''}
                        ${agent.color === 'green' ? 'bg-green-100 text-green-600' : ''}
                        ${agent.color === 'orange' ? 'bg-orange-100 text-orange-600' : ''}
                        ${agent.color === 'blue' ? 'bg-blue-100 text-blue-600' : ''}
                      `}>
                        {status.status === 'running' ? (
                          <Loader2 className="h-5 w-5 animate-spin" />
                        ) : status.status === 'completed' ? (
                          <CheckCircle className="h-5 w-5" />
                        ) : status.status === 'failed' ? (
                          <XCircle className="h-5 w-5" />
                        ) : (
                          <Icon className="h-5 w-5" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between">
                          <h4 className="font-medium text-navy-900 truncate">{agent.name}</h4>
                          <Badge variant={
                            status.status === 'completed' ? 'success' :
                            status.status === 'running' ? 'primary' :
                            status.status === 'failed' ? 'danger' :
                            status.status === 'skipped' ? 'warning' : 'navy'
                          }>
                            {statusIcons[status.status]}
                            {statusLabels[status.status]}
                          </Badge>
                        </div>
                        <p className="text-sm text-navy-500 mt-1">{agent.description}</p>
                        {status.message && (
                          <p className="text-xs text-navy-400 mt-2 truncate">{status.message}</p>
                        )}
                        {(status.status === 'running' || status.status === 'completed') && (
                          <Progress value={status.progress} size="sm" className="mt-3" />
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>

          {/* Info */}
          <Card className="mt-8 bg-primary-50 border-primary-200">
            <CardContent className="p-6">
              <div className="flex items-start gap-3">
                <Sparkles className="h-5 w-5 text-primary-600 flex-shrink-0 mt-0.5" />
                <div>
                  <h4 className="font-semibold text-navy-900">What's Happening</h4>
                  <ul className="text-sm text-navy-700 mt-2 space-y-1">
                    <li>• Agents run in parallel for maximum speed</li>
                    <li>• Real-time status updates every 2 seconds</li>
                    <li>• You'll be redirected to chat when analysis completes</li>
                    <li>• No data is fabricated - only extracted and verified</li>
                  </ul>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}

// Need to import CircularProgress
import { CircularProgress } from '@/components/ui/Progress'