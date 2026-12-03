/**
 * Attachments on a task: list, upload (with progress), download, delete.
 * Download goes through Axios so the auth header (and token refresh) apply,
 * then the browser saves the returned file.
 */
import { useRef, useState } from 'react'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useFetch'
import { attachmentsApi } from '../services/api'
import { getErrorMessage } from '../utils/errors'
import { timeAgo } from '../utils/format'
import { ConfirmDialog, Spinner } from './ui'

const MAX_MB = 5

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function Attachments({ taskId, canAttach, onChange }) {
  const toast = useToast()
  const input = useRef(null)
  const list = useFetch(() => attachmentsApi.list(taskId), [taskId])
  const [progress, setProgress] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [busy, setBusy] = useState(false)

  const handleFile = async (e) => {
    const file = e.target.files[0]
    e.target.value = ''                              // allow re-selecting the same file
    if (!file) return
    if (file.size > MAX_MB * 1024 * 1024) return toast.error(`File is larger than ${MAX_MB} MB`)
    setProgress(0)
    try {
      await attachmentsApi.upload(taskId, file, (p) => setProgress(p))
      toast.success(`Uploaded ${file.name}`)
      list.reload()
      onChange?.()
    } catch (err) {
      toast.error(getErrorMessage(err))
    } finally {
      setProgress(null)
    }
  }

  const handleDownload = async (a) => {
    try {
      const blob = await attachmentsApi.download(a.id)
      const url = URL.createObjectURL(blob)
      const link = Object.assign(document.createElement('a'), { href: url, download: a.filename })
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      toast.error(getErrorMessage(err))
    }
  }

  const handleDelete = async () => {
    setBusy(true)
    try {
      await attachmentsApi.remove(deleting.id)
      toast.success('Attachment deleted')
      setDeleting(null)
      list.reload()
      onChange?.()
    } catch (err) {
      toast.error(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold text-slate-900">
          Attachments {list.data?.length ? <span className="text-slate-400">({list.data.length})</span> : null}
        </h2>
        {canAttach && (
          <>
            <input ref={input} type="file" className="hidden" onChange={handleFile}
              accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.md,.csv,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip" />
            <button className="btn-secondary px-3 py-1.5" disabled={progress !== null} onClick={() => input.current.click()}>
              {progress !== null ? <><Spinner className="h-4 w-4" /> {progress}%</> : 'Upload file'}
            </button>
          </>
        )}
      </div>

      {list.loading && !list.data ? (
        <div className="flex justify-center py-3"><Spinner /></div>
      ) : list.error ? (
        <p className="text-sm text-rose-600">{list.error.message}</p>
      ) : list.data.length === 0 ? (
        <p className="text-sm text-slate-500">
          No files yet.{canAttach && ` Upload documents or images up to ${MAX_MB} MB.`}
        </p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {list.data.map((a) => (
            <li key={a.id} className="flex items-center gap-3 py-2">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-100 text-[10px] font-semibold uppercase text-slate-500">
                {a.filename.split('.').pop().slice(0, 4)}
              </span>
              <div className="min-w-0 flex-1">
                <button className="block max-w-full truncate text-left text-sm font-medium text-indigo-700 hover:underline"
                  onClick={() => handleDownload(a)} title="Download">
                  {a.filename}
                </button>
                <p className="text-xs text-slate-500">
                  {formatSize(a.size_bytes)} · {a.uploader?.name ?? 'Unknown'} · {timeAgo(a.created_at)}
                </p>
              </div>
              {a.can_delete && (
                <button className="btn-ghost text-xs text-rose-600" onClick={() => setDeleting(a)}>Delete</button>
              )}
            </li>
          ))}
        </ul>
      )}

      <ConfirmDialog open={Boolean(deleting)} title="Delete attachment" busy={busy}
        message={`Delete "${deleting?.filename}"? This cannot be undone.`}
        onConfirm={handleDelete} onClose={() => setDeleting(null)} />
    </div>
  )
}
