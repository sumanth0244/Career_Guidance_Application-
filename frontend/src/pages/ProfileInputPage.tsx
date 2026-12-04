import { useState, useCallback, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Linkedin, Github, FileText, Sparkles, ArrowRight, CheckCircle, AlertCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { FileUpload } from '@/components/ui/FileUpload'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { profileApi } from '@/lib/api'
import { useProfileStore } from '@/store/profileStore'
import { useAuthStore } from '@/store/authStore'
import toast from 'react-hot-toast'

const profileInputSchema = z.object({
  linkedin_url: z.string().url('Please enter a valid URL').optional().or(z.literal('')),
  linkedin_data: z.string().optional(),
  github_username: z.string().optional(),
  github_url: z.string().url('Please enter a valid URL').optional().or(z.literal('')),
})

type ProfileInputForm = z.infer<typeof profileInputSchema>

export function ProfileInputPage() {
  const navigate = useNavigate()
  const { generateProfile, isGenerating } = useProfileStore()
  const { student } = useAuthStore()

  const [resumeFile, setResumeFile] = useState<{ file: File; base64: string } | null>(null)
  const [linkedinFile, setLinkedinFile] = useState<{ file: File; base64: string } | null>(null)
  const [linkedinValid, setLinkedinValid] = useState(false)
  const [githubValid, setGithubValid] = useState(false)
  const [resumeValid, setResumeValid] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [existingProfileId, setExistingProfileId] = useState<number | null>(null)

  useEffect(() => {
    let active = true
    profileApi.getMyProfile()
      .then((res) => {
        if (active && res.data?.id) {
          setExistingProfileId(res.data.id)
        }
      })
      .catch(() => {
        // Ignore if student has no profile yet
      })
    return () => { active = false }
  }, [])

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<ProfileInputForm>({
    resolver: zodResolver(profileInputSchema),
    defaultValues: {
      linkedin_url: '',
      linkedin_data: '',
      github_username: '',
      github_url: '',
    },
  })

  const linkedinUrl = watch('linkedin_url')
  const linkedinDataText = watch('linkedin_data')
  const githubUsername = watch('github_username')
  const githubUrl = watch('github_url')

  // Validate URLs on change
  const validateLinkedIn = useCallback((url: string) => {
    if (!url) {
      setLinkedinValid(false)
      return
    }
    try {
      const u = new URL(url)
      setLinkedinValid(u.hostname.includes('linkedin.com'))
    } catch {
      setLinkedinValid(false)
    }
  }, [])

  const validateGitHub = useCallback((username: string, url: string) => {
    if (!username && !url) {
      setGithubValid(false)
      return
    }
    if (url) {
      try {
        const u = new URL(url)
        setGithubValid(u.hostname.includes('github.com'))
      } catch {
        setGithubValid(false)
      }
    } else {
      setGithubValid(!!username)
    }
  }, [])

  const handleLinkedInChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setValue('linkedin_url', e.target.value)
    validateLinkedIn(e.target.value)
  }

  const handleGitHubUsernameChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setValue('github_username', e.target.value)
    validateGitHub(e.target.value, githubUrl || '')
  }

  const handleGitHubUrlChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setValue('github_url', e.target.value)
    validateGitHub(githubUsername || '', e.target.value)
  }

  const handleResumeSelect = useCallback(async (file: File, base64: string) => {
    setResumeFile({ file, base64 })
    setResumeValid(true)
  }, [])

  const handleResumeRemove = useCallback(() => {
    setResumeFile(null)
    setResumeValid(false)
  }, [])

  const handleLinkedInFileSelect = useCallback(async (file: File, base64: string) => {
    setLinkedinFile({ file, base64 })
    setLinkedinValid(true)
  }, [])

  const handleLinkedInFileRemove = useCallback(() => {
    setLinkedinFile(null)
    if (!linkedinUrl && !linkedinDataText) {
      setLinkedinValid(false)
    }
  }, [linkedinUrl, linkedinDataText])

  const hasAnyInput = linkedinValid || !!linkedinFile || !!linkedinDataText || githubValid || resumeValid

  const onSubmit = async (data: ProfileInputForm) => {
    if (!hasAnyInput) {
      toast.error('Please provide at least one data source')
      return
    }

    setIsSubmitting(true)
    try {
      const result = await generateProfile({
        linkedin_url: data.linkedin_url || undefined,
        linkedin_data: data.linkedin_data || undefined,
        linkedin_file_base64: linkedinFile?.base64,
        linkedin_file_name: linkedinFile?.file.name,
        github_username: data.github_username || undefined,
        github_url: data.github_url || undefined,
        resume_file_base64: resumeFile?.base64,
        resume_file_name: resumeFile?.file.name,
      })

      toast.success('Profile generation started!')
      navigate(`/profile/processing/${result.taskId}`)
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to start profile generation'
      toast.error(message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-navy-50">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-navy-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <Link to="/" className="flex items-center gap-2">
                <div className="p-2 bg-primary-600 rounded-lg">
                  <Sparkles className="h-5 w-5 text-white" />
                </div>
                <span className="text-xl font-bold text-navy-900">Student Intelligence</span>
              </Link>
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
            <h1 className="text-3xl sm:text-4xl font-bold text-navy-900 mb-3">Build Your Profile</h1>
            <p className="text-navy-600 text-lg">
              Connect your professional profiles and resume. Our AI agents will analyze and merge the data to create your comprehensive student profile.
            </p>
          </div>

          {existingProfileId && (
            <div className="mb-6 p-4 bg-primary-50 border border-primary-200 rounded-xl flex flex-col sm:flex-row items-center justify-between gap-3">
              <div className="text-sm text-primary-900">
                You already have a generated profile. You can continue to your dashboard or generate an updated profile below.
              </div>
              <Link to={`/profile/dashboard/${existingProfileId}`}>
                <Button variant="outline" size="sm">
                  Go to Profile Dashboard
                  <ArrowRight className="h-4 w-4 ml-1" />
                </Button>
              </Link>
            </div>
          )}

          {/* Progress Indicator */}
          <div className="mb-8">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-full bg-primary-600 text-white flex items-center justify-center text-sm font-medium">1</div>
                <span className="text-sm font-medium text-navy-900 hidden sm:block">Input Sources</span>
              </div>
              <div className="hidden md:flex items-center gap-2">
                <div className="w-24 h-1 bg-primary-200 rounded" />
                <div className="w-8 h-8 rounded-full border-2 border-navy-300 bg-white flex items-center justify-center text-sm font-medium text-navy-400">2</div>
                <div className="w-24 h-1 bg-navy-200 rounded" />
                <div className="w-8 h-8 rounded-full border-2 border-navy-300 bg-white flex items-center justify-center text-sm font-medium text-navy-400">3</div>
                <div className="w-24 h-1 bg-navy-200 rounded" />
                <div className="w-8 h-8 rounded-full border-2 border-navy-300 bg-white flex items-center justify-center text-sm font-medium text-navy-400">4</div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-navy-400 hidden sm:block">Processing</span>
                <div className="w-8 h-8 rounded-full border-2 border-navy-300 bg-white flex items-center justify-center text-sm font-medium text-navy-400">3</div>
              </div>
            </div>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
            {/* LinkedIn Section */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-primary-100 rounded-lg">
                      <Linkedin className="h-5 w-5 text-primary-600" />
                    </div>
                    <div>
                      <CardTitle className="text-lg">LinkedIn Profile</CardTitle>
                      <p className="text-sm text-navy-500">Provide your LinkedIn profile URL or export data</p>
                    </div>
                  </div>
                  {linkedinValid && (
                    <Badge variant="success">
                      <CheckCircle className="h-3 w-3 mr-1" /> Valid
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <Input
                  label="LinkedIn Profile URL"
                  placeholder="https://linkedin.com/in/yourprofile"
                  error={errors.linkedin_url?.message}
                  {...register('linkedin_url')}
                  onChange={handleLinkedInChange}
                />

                <div className="relative">
                  <label className="label">Or Upload LinkedIn Data Export (JSON, CSV, or ZIP)</label>
                  <FileUpload
                    onFileSelect={handleLinkedInFileSelect}
                    onFileRemove={handleLinkedInFileRemove}
                    acceptedTypes={['.json', '.csv', '.zip']}
                    maxSizeMB={10}
                    currentFile={linkedinFile ? { name: linkedinFile.file.name, base64: linkedinFile.base64 } : null}
                    helperText="Maximum 10MB. JSON, CSV, or ZIP format."
                    disabled={isGenerating}
                  />
                </div>

                <div className="relative">
                  <label className="label">Or Paste LinkedIn Export Data (JSON or CSV)</label>
                  <textarea
                    {...register('linkedin_data')}
                    rows={6}
                    className="input min-h-[120px] font-mono text-xs"
                    placeholder='{"firstName": "John", "lastName": "Doe", "headline": "Student at University", ...}'
                  />
                </div>

                {linkedinUrl && !linkedinFile && !linkedinDataText && (
                  <div className="p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-xs text-yellow-800">
                    A LinkedIn URL alone does not grant unrestricted profile access. Upload your LinkedIn export (JSON, CSV, or ZIP) above for full extraction.
                  </div>
                )}

                <p className="text-sm text-navy-500 flex items-center gap-1">
                  <span className="text-primary-600">Tip:</span> Export your data from LinkedIn Settings &gt; Data Privacy &gt; Get a copy of your data.
                </p>
              </CardContent>
            </Card>

            {/* GitHub Section */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-purple-100 rounded-lg">
                      <Github className="h-5 w-5 text-purple-600" />
                    </div>
                    <div>
                      <CardTitle className="text-lg">GitHub Profile</CardTitle>
                      <p className="text-sm text-navy-500">Enter your GitHub username or profile URL</p>
                    </div>
                  </div>
                  {githubValid && (
                    <Badge variant="success">
                      <CheckCircle className="h-3 w-3 mr-1" /> Valid
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid sm:grid-cols-2 gap-4">
                  <Input
                    label="GitHub Username"
                    placeholder="johndoe"
                    error={errors.github_username?.message}
                    {...register('github_username')}
                    onChange={handleGitHubUsernameChange}
                  />
                  <Input
                    label="Or GitHub Profile URL"
                    placeholder="https://github.com/johndoe"
                    error={errors.github_url?.message}
                    {...register('github_url')}
                    onChange={handleGitHubUrlChange}
                  />
                </div>

                <p className="text-sm text-navy-500 flex items-center gap-1">
                  <span className="text-primary-600">Note:</span> We analyze public repositories only. For private repos, provide a GitHub Personal Access Token in settings.
                </p>
              </CardContent>
            </Card>

            {/* Resume Section */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="p-2 bg-green-100 rounded-lg">
                      <FileText className="h-5 w-5 text-green-600" />
                    </div>
                    <div>
                      <CardTitle className="text-lg">Resume (PDF)</CardTitle>
                      <p className="text-sm text-navy-500">Upload your resume for detailed extraction</p>
                    </div>
                  </div>
                  {resumeValid && (
                    <Badge variant="success">
                      <CheckCircle className="h-3 w-3 mr-1" /> Ready
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                <FileUpload
                  onFileSelect={handleResumeSelect}
                  onFileRemove={handleResumeRemove}
                  acceptedTypes={['application/pdf']}
                  maxSizeMB={10}
                  currentFile={resumeFile ? { name: resumeFile.file.name, base64: resumeFile.base64 } : null}
                  label="Upload Resume PDF"
                  helperText="Maximum 10MB. PDF format only."
                  disabled={isGenerating}
                />
              </CardContent>
            </Card>

            {/* Submit Button */}
            <div className="flex items-center justify-between pt-4 border-t border-navy-200">
              <div className="flex items-center gap-2 text-sm text-navy-500">
                <AlertCircle className="h-4 w-4" />
                <span>We never scrape without permission. All data is processed securely and you approve the final profile.</span>
              </div>
              <Button
                type="submit"
                size="lg"
                className="w-full sm:w-auto min-w-[200px]"
                loading={isSubmitting || isGenerating}
                disabled={!hasAnyInput || isGenerating}
              >
                <ArrowRight className="h-5 w-5" />
                Start Profile Analysis
              </Button>
            </div>
          </form>

          {/* Requirements */}
          <Card className="mt-8 bg-primary-50 border-primary-200">
            <CardContent className="pt-6">
              <h3 className="font-semibold text-navy-900 mb-3 flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-primary-600" />
                What Happens Next
              </h3>
              <ul className="space-y-2 text-sm text-navy-700">
                <li className="flex items-start gap-2"><span className="text-primary-600">•</span> Our 7 agents will analyze your LinkedIn, GitHub, and resume in parallel</li>
                <li className="flex items-start gap-2"><span className="text-primary-600">•</span> The Verification Agent merges data, detects conflicts, and identifies gaps</li>
                <li className="flex items-start gap-2"><span className="text-primary-600">•</span> You'll chat with our Conversational Agent to fill in missing information</li>
                <li className="flex items-start gap-2"><span className="text-primary-600">•</span> Review and approve your complete profile before saving</li>
              </ul>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}