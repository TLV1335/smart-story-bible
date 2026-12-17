import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type KeyboardEvent,
} from 'react'

export interface DropzoneFileEntry {
  id: string
  file: File
  name: string
  extension: string
  sizeBytes: number
  summary: string
  previewUrl?: string
}

export interface FileValidationError {
  id: string
  fileName: string
  reason: string
}

export type FileInspectResult =
  | { ok: true; summary: string; previewUrl?: string }
  | { ok: false; error: string }

interface FileDropzoneProps {
  ariaLabel: string
  accept: string
  allowedExtensions: string[]
  maxBytes: number
  multiple?: boolean
  helperText: string
  items: DropzoneFileEntry[]
  onItemsChange: (next: DropzoneFileEntry[]) => void
  inspectFile: (file: File) => Promise<FileInspectResult>
  disabled?: boolean
  compact?: boolean
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function getFileExtension(filename: string): string {
  const idx = filename.lastIndexOf('.')
  return idx >= 0 ? filename.slice(idx).toLowerCase() : ''
}

function hasZipSignature(head: Uint8Array): boolean {
  return (
    head.length >= 4 &&
    head[0] === 0x50 &&
    head[1] === 0x4b &&
    (head[2] === 0x03 || head[2] === 0x05 || head[2] === 0x07) &&
    (head[3] === 0x04 || head[3] === 0x06 || head[3] === 0x08)
  )
}

function hasSqliteSignature(head: Uint8Array): boolean {
  const magic = 'SQLite format 3\0'
  if (head.length < magic.length) return false
  for (let i = 0; i < magic.length; i += 1) {
    if (head[i] !== magic.charCodeAt(i)) return false
  }
  return true
}

export async function inspectChapterFile(file: File): Promise<FileInspectResult> {
  const ext = getFileExtension(file.name)
  if (ext === '.docx') {
    try {
      const buf = new Uint8Array(await file.slice(0, 8).arrayBuffer())
      if (!hasZipSignature(buf)) {
        return { ok: false, error: 'File Word (.docx) bị hỏng hoặc không đúng cấu trúc tài liệu.' }
      }
      return { ok: true, summary: 'Tài liệu Word (.docx) · sẵn sàng tách chương' }
    } catch {
      return { ok: false, error: 'Không đọc được nội dung file .docx.' }
    }
  }
  try {
    const raw = await file.arrayBuffer()
    const text = new TextDecoder('utf-8', { fatal: true }).decode(raw).replace(/^\uFEFF/, '')
    if (!text.trim()) {
      return { ok: false, error: 'File văn bản không có nội dung.' }
    }
    const lines = text.split(/\r?\n/).length
    const chars = text.length
    const chapterMatches = text.match(/^(?:#+\s*)?(?:chương|chapter)\s+\d+/gim)
    const chapterHint = chapterMatches && chapterMatches.length > 0 ? ` · ~${chapterMatches.length} chương` : ''
    return {
      ok: true,
      summary: `${lines.toLocaleString('vi-VN')} dòng · ${chars.toLocaleString('vi-VN')} ký tự${chapterHint}`,
    }
  } catch {
    return { ok: false, error: 'File văn bản bị hỏng hoặc không đúng bảng mã UTF-8.' }
  }
}

export async function inspectFactsJsonFile(file: File): Promise<FileInspectResult> {
  try {
    const raw = await file.arrayBuffer()
    const text = new TextDecoder('utf-8', { fatal: true }).decode(raw).replace(/^\uFEFF/, '')
    const parsed = JSON.parse(text) as { facts?: unknown }
    if (!parsed || typeof parsed !== 'object' || !Array.isArray(parsed.facts)) {
      return { ok: false, error: 'Tệp JSON thiếu mảng "facts" hợp lệ.' }
    }
    return {
      ok: true,
      summary: `JSON dữ kiện hợp lệ · ${parsed.facts.length.toLocaleString('vi-VN')} dữ kiện`,
    }
  } catch {
    return { ok: false, error: 'Tệp JSON bị hỏng hoặc sai cú pháp.' }
  }
}

export function inspectImageFile(file: File): Promise<FileInspectResult> {
  return new Promise((resolve) => {
    const ext = getFileExtension(file.name)
    const objectUrl = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => {
      resolve({
        ok: true,
        previewUrl: objectUrl,
        summary: `Ảnh ${ext.slice(1).toUpperCase()} · ${img.naturalWidth}×${img.naturalHeight} px`,
      })
    }
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      resolve({ ok: false, error: 'File ảnh bị hỏng hoặc trình duyệt không đọc được.' })
    }
    img.src = objectUrl
  })
}

export async function inspectBackupFile(file: File): Promise<FileInspectResult> {
  const ext = getFileExtension(file.name)
  try {
    const head = new Uint8Array(await file.slice(0, 16).arrayBuffer())
    if (ext === '.zip') {
      if (!hasZipSignature(head)) {
        return { ok: false, error: 'Tệp nén .zip bị hỏng hoặc không đúng định dạng.' }
      }
      return { ok: true, summary: 'Gói sao lưu ZIP hợp lệ · khôi phục vào thư mục thử nghiệm riêng' }
    }
    if (!hasSqliteSignature(head)) {
      return { ok: false, error: 'Tệp cơ sở dữ liệu SQLite bị hỏng hoặc sai chữ ký đầu tệp.' }
    }
    return { ok: true, summary: 'Cơ sở dữ liệu SQLite hợp lệ · khôi phục vào thư mục riêng' }
  } catch {
    return { ok: false, error: 'Không đọc được tệp sao lưu đã chọn.' }
  }
}

export function FileDropzone({
  ariaLabel,
  accept,
  allowedExtensions,
  maxBytes,
  multiple = false,
  helperText,
  items,
  onItemsChange,
  inspectFile,
  disabled = false,
  compact = false,
}: Readonly<FileDropzoneProps>) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const dragDepthRef = useRef(0)
  const activeBlobUrlsRef = useRef<Set<string>>(new Set())
  const [isDragOver, setIsDragOver] = useState(false)
  const [checking, setChecking] = useState(false)
  const [errors, setErrors] = useState<FileValidationError[]>([])

  useEffect(() => {
    const currentUrls = new Set(
      items.map((item) => item.previewUrl).filter((url): url is string => Boolean(url)),
    )
    for (const tracked of activeBlobUrlsRef.current) {
      if (!currentUrls.has(tracked)) {
        URL.revokeObjectURL(tracked)
        activeBlobUrlsRef.current.delete(tracked)
      }
    }
    for (const url of currentUrls) {
      activeBlobUrlsRef.current.add(url)
    }
  }, [items])

  useEffect(() => {
    const tracked = activeBlobUrlsRef.current
    return () => {
      for (const url of tracked) {
        URL.revokeObjectURL(url)
      }
      tracked.clear()
    }
  }, [])

  function openPicker() {
    if (disabled || checking) return
    inputRef.current?.click()
  }

  function handleZoneKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (disabled || checking) return
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      openPicker()
    }
  }

  async function processFiles(incomingList: File[]) {
    if (disabled || incomingList.length === 0) return
    setChecking(true)
    const nextErrors: FileValidationError[] = []
    let candidates = incomingList
    if (!multiple && incomingList.length > 1) {
      nextErrors.push({
        id: `multi-${Date.now()}`,
        fileName: `${incomingList.length} file`,
        reason: `Vùng này chỉ nhận 1 file; chỉ kiểm tra "${incomingList[0].name}" và bỏ qua ${incomingList.length - 1} file dư.`,
      })
      candidates = [incomingList[0]]
    }

    const baseItems = multiple ? [...items] : []
    const seenKeys = new Set(
      baseItems.map((entry) => `${entry.name.toLowerCase()}::${entry.sizeBytes}`),
    )
    const acceptedAdditions: DropzoneFileEntry[] = []

    for (let i = 0; i < candidates.length; i += 1) {
      const file = candidates[i]
      const ext = getFileExtension(file.name)
      const errId = `${file.name}-${file.size}-${i}-${Date.now()}`

      if (!allowedExtensions.includes(ext)) {
        nextErrors.push({
          id: errId,
          fileName: file.name,
          reason: `Sai định dạng (${ext || 'không rõ đuôi'}). Chỉ nhận ${allowedExtensions.join(', ')}.`,
        })
        continue
      }

      if (file.size === 0) {
        nextErrors.push({
          id: errId,
          fileName: file.name,
          reason: 'File rỗng (0 byte), không thể sử dụng.',
        })
        continue
      }

      if (file.size > maxBytes) {
        nextErrors.push({
          id: errId,
          fileName: file.name,
          reason: `Quá dung lượng (${formatFileSize(file.size)} > tối đa ${formatFileSize(maxBytes)}).`,
        })
        continue
      }

      const dupKey = `${file.name.toLowerCase()}::${file.size}`
      if (multiple && seenKeys.has(dupKey)) {
        nextErrors.push({
          id: errId,
          fileName: file.name,
          reason: 'File bị trùng với file đã có trong danh sách.',
        })
        continue
      }

      const inspected = await inspectFile(file)
      if (!inspected.ok) {
        nextErrors.push({
          id: errId,
          fileName: file.name,
          reason: inspected.error,
        })
        continue
      }

      seenKeys.add(dupKey)
      if (inspected.previewUrl) {
        activeBlobUrlsRef.current.add(inspected.previewUrl)
      }
      acceptedAdditions.push({
        id: `${file.name}-${file.size}-${file.lastModified}-${i}-${Math.random().toString(36).slice(2, 7)}`,
        file,
        name: file.name,
        extension: ext ? ext.slice(1).toUpperCase() : 'FILE',
        sizeBytes: file.size,
        summary: inspected.summary,
        previewUrl: inspected.previewUrl,
      })
    }

    if (acceptedAdditions.length > 0) {
      if (multiple) {
        onItemsChange([...baseItems, ...acceptedAdditions])
      } else {
        onItemsChange([acceptedAdditions[0]])
      }
    }

    setErrors(nextErrors)
    setChecking(false)
  }

  function handleInputChange(e: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files ?? [])
    e.target.value = ''
    void processFiles(picked)
  }

  function handleDragEnter(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    if (disabled) return
    dragDepthRef.current += 1
    setIsDragOver(true)
  }

  function handleDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    if (disabled) return
    e.dataTransfer.dropEffect = 'copy'
    if (!isDragOver) setIsDragOver(true)
  }

  function handleDragLeave(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1)
    if (dragDepthRef.current === 0) {
      setIsDragOver(false)
    }
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    e.stopPropagation()
    dragDepthRef.current = 0
    setIsDragOver(false)
    if (disabled) return
    const dropped = Array.from(e.dataTransfer.files ?? [])
    void processFiles(dropped)
  }

  function handleRemoveItem(id: string) {
    onItemsChange(items.filter((entry) => entry.id !== id))
  }

  function handleClearAll() {
    onItemsChange([])
    setErrors([])
  }

  return (
    <div className={compact ? 'file-dropzone-wrap compact' : 'file-dropzone-wrap'}>
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-label={ariaLabel}
        aria-disabled={disabled}
        className={[
          'file-dropzone',
          compact ? 'file-dropzone--compact' : '',
          isDragOver ? 'file-dropzone--dragover' : '',
          disabled ? 'file-dropzone--disabled' : '',
        ]
          .filter(Boolean)
          .join(' ')}
        onClick={openPicker}
        onKeyDown={handleZoneKeyDown}
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          multiple={multiple}
          disabled={disabled}
          aria-hidden="true"
          tabIndex={-1}
          className="file-dropzone-input"
          onClick={(e) => e.stopPropagation()}
          onChange={handleInputChange}
        />
        <span className="file-dropzone-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
        </span>
        <div className="file-dropzone-text">
          <strong className="file-dropzone-prompt">
            {checking
              ? 'Đang kiểm tra tệp...'
              : isDragOver
                ? 'Thả file vào đây để xem trước'
                : 'Kéo file vào đây hoặc bấm để chọn'}
          </strong>
          <span className="file-dropzone-hint">{helperText}</span>
        </div>
      </div>

      {items.length > 0 && (
        <div className="file-dropzone-preview" aria-live="polite">
          <div className="file-dropzone-preview-head">
            <strong>
              Đã chọn {items.length} file ({formatFileSize(items.reduce((acc, item) => acc + item.sizeBytes, 0))})
            </strong>
            <div className="file-dropzone-preview-actions">
              <button
                type="button"
                className="secondary-btn"
                disabled={disabled || checking}
                onClick={openPicker}
              >
                {multiple ? 'Thêm file' : 'Thay file'}
              </button>
              <button
                type="button"
                className="secondary-btn"
                disabled={disabled || checking}
                onClick={handleClearAll}
              >
                {multiple ? 'Xóa hết' : 'Gỡ file'}
              </button>
            </div>
          </div>

          <ul className="file-dropzone-list">
            {items.map((item) => (
              <li key={item.id} className="file-dropzone-item">
                {item.previewUrl && item.previewUrl.startsWith('blob:') && (
                  <img src={item.previewUrl} alt={`Xem trước ${item.name}`} className="file-dropzone-thumb" />
                )}
                <div className="file-dropzone-item-meta">
                  <div className="file-dropzone-item-name">
                    <strong>{item.name}</strong>
                    <span className="badge-tag">{item.extension} · {formatFileSize(item.sizeBytes)}</span>
                  </div>
                  <div className="file-dropzone-item-summary muted-text">{item.summary}</div>
                </div>
                <button
                  type="button"
                  className="secondary-btn"
                  aria-label={`Gỡ file ${item.name}`}
                  disabled={disabled || checking}
                  onClick={() => handleRemoveItem(item.id)}
                >
                  Gỡ
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {errors.length > 0 && (
        <div className="file-dropzone-errors" role="alert">
          <div className="file-dropzone-errors-head">
            <strong>Một số file không hợp lệ ({errors.length}):</strong>
            <button type="button" className="secondary-btn" onClick={() => setErrors([])}>
              Đóng
            </button>
          </div>
          <ul>
            {errors.map((err) => (
              <li key={err.id}>
                <strong>{err.fileName}:</strong> {err.reason}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
