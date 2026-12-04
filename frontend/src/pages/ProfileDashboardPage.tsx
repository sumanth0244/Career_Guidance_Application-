import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Sparkles, Edit, CheckCircle, AlertCircle, Loader2, ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { Card, CardHeader, CardContent } from '@/components/ui/Card'
import { CircularProgress } from '@/components/ui/Progress'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Modal } from '@/components/ui/Modal'
import { useProfileStore } from '@/store/profileStore'
import { useAuthStore } from '@/store/authStore'
import { useConversationStore } from '@/store/conversationStore'
import toast from 'react-hot-toast'

const sectionConfig = [
  { key: 'personal_info', apiKey: 'personal', title: 'Personal Information', icon: 'User', fields: ['name', 'email', 'phone', 'location', 'address', 'headline', 'about'] },
  { key: 'academic_info', apiKey: 'academic', title: 'Academic Information', icon: 'GraduationCap', fields: ['college', 'degree', 'branch', 'graduation_year', 'cgpa', 'education'] },
  { key: 'technical_skills', apiKey: 'technical_skills', title: 'Technical & Soft Skills', icon: 'Code', fields: ['programming_languages', 'frameworks', 'tools', 'databases', 'cloud', 'soft_skills', 'linkedin_technical_skills', 'linkedin_soft_skills'] },
  { key: 'projects', apiKey: 'projects', title: 'Projects', icon: 'FolderGit', fields: ['projects'] },
  { key: 'experience', apiKey: 'experience', title: 'Experience', icon: 'Briefcase', fields: ['experience'] },
  { key: 'certifications', apiKey: 'certifications', title: 'Certifications', icon: 'Award', fields: ['certifications'] },
  { key: 'achievements', apiKey: 'achievements', title: 'Achievements', icon: 'Trophy', fields: ['achievements'] },
  { key: 'career_preferences', apiKey: 'career_preferences', title: 'Career Preferences', icon: 'Target', fields: ['preferred_roles', 'interested_domains', 'preferred_locations'] },
  { key: 'additional_info', apiKey: 'additional', title: 'Additional Information', icon: 'Plus', fields: ['volunteer_experience', 'positions_of_responsibility', 'extracurricular_activities'] },
]

const LIST_SECTIONS = new Set(['projects', 'experience', 'certifications', 'achievements'])
const ARRAY_DICT_FIELDS = new Set([
  'programming_languages', 'frameworks', 'tools', 'databases', 'cloud',
  'soft_skills', 'linkedin_technical_skills', 'linkedin_soft_skills',
  'preferred_roles', 'interested_domains', 'preferred_locations',
  'positions_of_responsibility', 'extracurricular_activities',
])

const sourceColors = {
  linkedin: 'bg-blue-100 text-blue-800',
  github: 'bg-purple-100 text-purple-800',
  resume: 'bg-green-100 text-green-800',
  student: 'bg-primary-100 text-primary-800',
}

export function ProfileDashboardPage() {
  const { profileId } = useParams<{ profileId: string }>()
  const { currentProfile, fetchProfile, updateProfile, approveProfile } = useProfileStore()
  const { student } = useAuthStore()
  const { reset: resetConversation } = useConversationStore()

  const [editingSection, setEditingSection] = useState<string | null>(null)
  const [editData, setEditData] = useState<Record<string, unknown>>({})
  const [editList, setEditList] = useState<unknown[]>([])
  const [showApproveModal, setShowApproveModal] = useState(false)
  const [isApproving, setIsApproving] = useState(false)

  useEffect(() => {
    if (profileId && (!currentProfile || currentProfile.id !== parseInt(profileId))) {
      fetchProfile(parseInt(profileId))
    }
  }, [profileId, currentProfile, fetchProfile])

  useEffect(() => {
    resetConversation()
  }, [resetConversation])

  if (!currentProfile) {
    return (
      <div className="min-h-screen bg-navy-50 flex items-center justify-center">
        <Loader2 className="h-12 w-12 animate-spin text-primary-600" />
      </div>
    )
  }

  const getFieldValue = (section: string, field: string) => {
    const data = currentProfile[section as keyof typeof currentProfile] as Record<string, unknown> | unknown[]
    if (Array.isArray(data)) return data
    return data?.[field]
  }

  const getFieldMeta = (fieldPath: string) => {
    const field = currentProfile.sections?.flatMap(s => s.fields).find(f => f.field_path === fieldPath)
    return field
  }

  const handleEdit = (section: string) => {
    const data = currentProfile[section as keyof typeof currentProfile]
    if (LIST_SECTIONS.has(section)) {
      setEditList(Array.isArray(data) ? [...data] : [])
    } else {
      setEditData({ ...(data as Record<string, unknown>) })
    }
    setEditingSection(section)
  }

  const handleSaveEdit = async (section: string) => {
    const cfg = sectionConfig.find(s => s.key === section)
    const apiSection = cfg?.apiKey || section
    try {
      if (LIST_SECTIONS.has(section)) {
        await updateProfile(currentProfile.id, apiSection, { items: editList })
      } else {
        await updateProfile(currentProfile.id, apiSection, editData)
      }
      toast.success(`${cfg?.title || section} updated`)
      setEditingSection(null)
    } catch {
      toast.error('Failed to update')
    }
  }

  const handleApprove = async () => {
    setIsApproving(true)
    try {
      await approveProfile(currentProfile.id, true)
      toast.success('Profile approved and saved!')
      setShowApproveModal(false)
    } catch {
      toast.error('Failed to approve profile')
    } finally {
      setIsApproving(false)
    }
  }

  const renderField = (section: string, field: string) => {
    const value = getFieldValue(section, field)
    const meta = getFieldMeta(`${section}.${field}`)

    if (!value || (Array.isArray(value) && value.length === 0)) {
      return (
        <div className="text-navy-400 italic text-sm">Not provided</div>
      )
    }

    if (Array.isArray(value)) {
      return (
        <div className="space-y-2">
          {value.map((item, idx) => (
            <div key={idx} className="p-3 bg-navy-50 rounded-lg border border-navy-100">
              {typeof item === 'object' ? (
                <div className="space-y-1">
                  {Object.entries(item).map(([k, v]) => (
                    <div key={k} className="flex gap-2">
                      <span className="text-xs font-medium text-navy-500 w-32">{k}:</span>
                      <span className="text-sm text-navy-900">{String(v)}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <span className="text-sm text-navy-900">{String(item)}</span>
              )}
            </div>
          ))}
        </div>
      )
    }

    return (
      <div className="flex items-center gap-2">
        <span className="text-navy-900">{String(value)}</span>
        {meta && (
          <Badge variant={meta.source_type as any} className={sourceColors[meta.source_type as keyof typeof sourceColors] || ''}>
            {meta.source_type}
          </Badge>
        )}
        {meta?.verification_status === 'conflict' && (
          <span title="Conflict detected">
            <AlertCircle className="h-4 w-4 text-yellow-600" />
          </span>
        )}
      </div>
    )
  }

  const renderSection = (section: typeof sectionConfig[0]) => {
    const isEditing = editingSection === section.key
    const completedFields = section.fields.filter(f => getFieldValue(section.key, f))
    const backendSec = currentProfile.sections?.find(s => s.section === section.apiKey)
    const completion = backendSec ? backendSec.completion_percentage : Math.round((completedFields.length / section.fields.length) * 100)

    return (
      <Card key={section.key} className="overflow-hidden">
        <CardHeader className="flex flex-row items-center justify-between py-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-primary-100 rounded-lg">
              <Sparkles className="h-5 w-5 text-primary-600" />
            </div>
            <div>
              <h3 className="font-semibold text-navy-900">{section.title}</h3>
              <p className="text-sm text-navy-500">{completedFields.length}/{section.fields.length} fields</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <CircularProgress value={completion} size={40} strokeWidth={4} showLabel />
            {isEditing ? (
              <>
                <Button variant="ghost" size="sm" onClick={() => setEditingSection(null)}>Cancel</Button>
                <Button size="sm" onClick={() => handleSaveEdit(section.key)}>Save</Button>
              </>
            ) : (
              <Button variant="ghost" size="sm" onClick={() => handleEdit(section.key)}>
                <Edit className="h-4 w-4" />
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent className={isEditing ? 'p-6' : 'p-6 pt-0'}>
          {isEditing ? (
            LIST_SECTIONS.has(section.key) ? (
              <div className="space-y-3">
                {editList.map((item, idx) => (
                  <div key={idx} className="p-3 bg-navy-50 rounded-lg border border-navy-200 space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="text-xs font-semibold text-navy-600">Item #{idx + 1}</span>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setEditList(prev => prev.filter((_, i) => i !== idx))}
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </Button>
                    </div>
                    {typeof item === 'string' ? (
                      <Input
                        value={item}
                        onChange={(e) => setEditList(prev => prev.map((v, i) => (i === idx ? e.target.value : v)))}
                      />
                    ) : (
                      Object.entries(item as Record<string, unknown>).map(([k, v]) => (
                        <Input
                          key={k}
                          label={k.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
                          value={Array.isArray(v) ? v.join(', ') : String(v ?? '')}
                          onChange={(e) => {
                            const newVal = k === 'technologies'
                              ? e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                              : e.target.value
                            setEditList(prev => prev.map((row, i) => (i === idx ? { ...(row as Record<string, unknown>), [k]: newVal } : row)))
                          }}
                        />
                      ))
                    )}
                  </div>
                ))}
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const template =
                      section.key === 'achievements'
                        ? ''
                        : section.key === 'projects'
                        ? { title: '', description: '', technologies: [], github_url: '' }
                        : section.key === 'certifications'
                        ? { name: '', issuing_organization: '', issue_date: '' }
                        : { company: '', role: '', description: '', start_date: '', end_date: '' }
                    setEditList(prev => [...prev, template])
                  }}
                >
                  <Plus className="h-4 w-4 mr-1" />
                  Add {section.title.replace(/s$/, '')}
                </Button>
              </div>
            ) : (
              <div className="space-y-4">
                {section.fields.map((field) => {
                  const rawVal = editData[field]
                  const displayVal = Array.isArray(rawVal)
                    ? rawVal.join(', ')
                    : typeof rawVal === 'object' && rawVal !== null
                    ? JSON.stringify(rawVal)
                    : String(rawVal ?? '')
                  return (
                    <Input
                      key={field}
                      label={field.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
                      value={displayVal}
                      onChange={(e) => {
                        const val = ARRAY_DICT_FIELDS.has(field)
                          ? e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                          : e.target.value
                        setEditData(prev => ({ ...prev, [field]: val }))
                      }}
                    />
                  )
                })}
              </div>
            )
          ) : (
            <dl className="space-y-4">
              {section.fields.map((field) => (
                <div key={field} className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 p-3 bg-navy-50 rounded-lg">
                  <dt className="text-sm font-medium text-navy-700 w-40 sm:w-auto flex-shrink-0">
                    {field.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
                  </dt>
                  <dd className="flex-1">{renderField(section.key, field)}</dd>
                </div>
              ))}
            </dl>
          )}
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="min-h-screen bg-navy-50">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-navy-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <Link to="/profile/input" className="flex items-center gap-2">
                <ArrowLeft className="h-5 w-5 text-navy-400" />
              </Link>
              <div className="p-2 bg-primary-600 rounded-lg">
                <Sparkles className="h-5 w-5 text-white" />
              </div>
              <span className="text-xl font-bold text-navy-900">Student Intelligence</span>
            </div>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <CircularProgress value={currentProfile.completion_percentage} size={36} strokeWidth={3} showLabel />
                <span className="text-sm font-medium text-navy-700">{currentProfile.completion_percentage}% Complete</span>
              </div>
              {currentProfile.is_approved && (
                <Badge variant="success" className="flex items-center gap-1">
                  <CheckCircle className="h-3 w-3" />
                  Approved
                </Badge>
              )}
              <span className="text-sm text-navy-600">{student?.full_name}</span>
              <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-700 font-medium text-sm">
                {student?.full_name?.charAt(0).toUpperCase()}
              </div>
            </div>
          </div>
        </div>
      </nav>

      <main className="pt-24 pb-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-6xl mx-auto">
          {/* Header */}
          <div className="mb-8">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h1 className="text-3xl font-bold text-navy-900">Your Student Profile</h1>
                <p className="text-navy-600 mt-1">Review and edit your information. All data is sourced and verified.</p>
              </div>
              {!currentProfile.is_approved && (
                <Button onClick={() => setShowApproveModal(true)} size="lg" className="gap-2">
                  <CheckCircle className="h-5 w-5" />
                  Approve Profile
                </Button>
              )}
            </div>

            {/* Sources */}
            <Card className="mb-6">
              <CardContent className="p-4">
                <h4 className="font-medium text-navy-900 mb-3">Data Sources</h4>
                <div className="flex flex-wrap gap-2">
                  {currentProfile.sources?.map((source) => (
                    <div key={source.id} className="flex flex-col gap-1">
                      <Badge
                        variant={source.source_type as any}
                        className={sourceColors[source.source_type as keyof typeof sourceColors] || ''}
                      >
                        {source.source_type}
                        {source.source_file_name && ` (${source.source_file_name})`}
                        <span className="ml-1">·</span>
                        {source.extraction_status}
                      </Badge>
                      {source.extraction_error && (
                        <span className="text-xs text-yellow-700">{source.extraction_error}</span>
                      )}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Sections Grid */}
          <div className="grid lg:grid-cols-2 gap-6">
            {sectionConfig.map(renderSection)}
          </div>

          {/* Actions */}
          <div className="mt-8 flex items-center justify-between">
            <Link to="/profile/input">
              <Button variant="outline">
                <ArrowLeft className="h-4 w-4" />
                Back to Input
              </Button>
            </Link>
            {!currentProfile.is_approved && (
              <Button onClick={() => setShowApproveModal(true)} size="lg" className="gap-2">
                <CheckCircle className="h-5 w-5" />
                Approve & Save Profile
              </Button>
            )}
          </div>
        </div>
      </main>

      {/* Approve Modal */}
      <Modal
        isOpen={showApproveModal}
        onClose={() => setShowApproveModal(false)}
        title="Approve Your Profile"
        description="By approving, you confirm all information is accurate and complete."
        size="lg"
      >
        <div className="space-y-4">
          <div className="p-4 bg-primary-50 border border-primary-200 rounded-lg">
            <h4 className="font-medium text-primary-900 mb-2">What happens when you approve:</h4>
            <ul className="text-sm text-primary-800 space-y-1">
              <li>• Your profile is saved as the verified version</li>
              <li>• It becomes available for career recommendations (future modules)</li>
              <li>• You can still edit later if needed</li>
              <li>• All source attributions are preserved</li>
            </ul>
          </div>
          <div className="flex justify-end gap-3">
            <Button variant="ghost" onClick={() => setShowApproveModal(false)}>
              Cancel
            </Button>
            <Button onClick={handleApprove} loading={isApproving}>
              <CheckCircle className="h-4 w-4" />
              Approve Profile
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}

// Need to import Link
import { Link } from 'react-router-dom'