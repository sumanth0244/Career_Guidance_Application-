import { useCallback, useState, DragEvent, ChangeEvent } from 'react'
import { Upload, X, FileText, AlertCircle } from 'lucide-react'
import { cn, validateFile, fileToBase64 } from '@/lib/utils'
import { Button } from './Button'

interface FileUploadProps {
  onFileSelect: (file: File, base64: string) => void
  onFileRemove: () => void
  acceptedTypes?: string[]
  maxSizeMB?: number
  multiple?: boolean
  disabled?: boolean
  currentFile?: { name: string; base64: string } | null
  label?: string
  helperText?: string
}

export function FileUpload({
  onFileSelect,
  onFileRemove,
  acceptedTypes = ['application/pdf'],
  maxSizeMB = 10,
  multiple = false,
  disabled = false,
  currentFile,
  label = 'Upload File',
  helperText,
}: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [previewFile, setPreviewFile] = useState<File | null>(null)

  const handleDragOver = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    if (!disabled) setIsDragging(true)
  }, [disabled])

  const handleDragLeave = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback(async (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)

    if (disabled) return

    const files = Array.from(e.dataTransfer.files)
    if (files.length > 0) {
      await processFile(files[0])
    }
  }, [disabled])

  const handleFileChange = useCallback(async (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || [])
    if (files.length > 0) {
      await processFile(files[0])
    }
    e.target.value = ''
  }, [])

  const processFile = async (file: File) => {
    const validationError = validateFile(file, maxSizeMB, acceptedTypes)
    if (validationError) {
      setError(validationError)
      return
    }

    setError(null)
    setIsUploading(true)
    setPreviewFile(file)

    try {
      const base64 = await fileToBase64(file)
      onFileSelect(file, base64)
    } catch (err) {
      setError('Failed to process file')
    } finally {
      setIsUploading(false)
    }
  }

  const handleRemove = () => {
    setPreviewFile(null)
    setError(null)
    onFileRemove()
  }

  const displayFile = currentFile || previewFile

  return (
    <div className="w-full">
      {label && <label className="label">{label}</label>}

      <div
        className={cn(
          'relative border-2 border-dashed rounded-xl p-6 transition-all duration-200',
          isDragging ? 'border-primary-500 bg-primary-50' : 'border-navy-300 hover:border-primary-400',
          displayFile && 'border-navy-300 bg-navy-50',
          disabled && 'opacity-50 cursor-not-allowed',
          'flex flex-col items-center justify-center text-center min-h-[150px]'
        )}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <input
          type="file"
          accept={acceptedTypes.join(',')}
          multiple={multiple}
          disabled={disabled || !!displayFile}
          onChange={handleFileChange}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          aria-label={label}
        />

        {displayFile ? (
          <div className="w-full max-w-md animate-slide-up">
            <div className="flex items-center justify-between p-4 bg-white rounded-lg border border-navy-200">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-primary-100 rounded-lg">
                  <FileText className="h-6 w-6 text-primary-600" />
                </div>
                <div>
                  <p className="font-medium text-navy-900 truncate">{displayFile.name}</p>
                  <p className="text-sm text-navy-500">
                    {isUploading ? 'Uploading...' : 'Ready to process'}
                  </p>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleRemove}
                disabled={isUploading}
                aria-label="Remove file"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>

            {isUploading && (
              <div className="mt-3 h-1.5 bg-navy-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-primary-600 animate-pulse"
                  style={{ width: '100%' }}
                />
              </div>
            )}
          </div>
        ) : (
          <div className="flex flex-col items-center gap-4">
            <div className={cn('p-4 rounded-full', isDragging ? 'bg-primary-100' : 'bg-navy-100')}>
              <Upload className={cn('h-8 w-8', isDragging ? 'text-primary-600' : 'text-navy-400')} />
            </div>
            <div>
              <p className="text-navy-900 font-medium">
                {isDragging ? 'Drop your file here' : 'Drag & drop a file, or click to browse'}
              </p>
              <p className="text-sm text-navy-500 mt-1">
                {helperText || `Supported: ${acceptedTypes.map(t => (t.includes('/') ? t.split('/')[1] : t.replace(/^\./, '')).toUpperCase()).join(', ')} · Max ${maxSizeMB}MB`}
              </p>
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 w-full max-w-md p-3 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-red-700 animate-slide-down">
            <AlertCircle className="h-5 w-5 flex-shrink-0" />
            <p className="text-sm">{error}</p>
          </div>
        )}
      </div>
    </div>
  )
}