import { useState } from 'react'
import { useToast } from '../context/ToastContext'
import { projectsApi } from '../services/api'
import { getErrorMessage } from '../utils/errors'
import { Avatar, ConfirmDialog, Spinner } from './ui'

export default function MembersPanel({ project, members, onChange }) {
  const toast = useToast()
  const canManage = project.permissions.can_manage_members
  const [email, setEmail] = useState('')
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState('')
  const [removing, setRemoving] = useState(null)
  const [busy, setBusy] = useState(false)

  const handleAdd = async (e) => {
    e.preventDefault()
    setError('')
    if (!/^\S+@\S+\.\S+$/.test(email)) return setError('Enter a valid email')
    setAdding(true)
    try {
      const res = await projectsApi.addMember(project.id, { email: email.trim() })
      toast.success(`${res.data.user.name} added to the project`)
      setEmail('')
      onChange()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setAdding(false)
    }
  }

  const handleRemove = async () => {
    setBusy(true)
    try {
      await projectsApi.removeMember(project.id, removing.user.id)
      toast.success(`${removing.user.name} removed. Their tasks here are now unassigned.`)
      setRemoving(null)
      onChange()
    } catch (err) {
      toast.error(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card p-4">
      <h2 className="mb-3 font-semibold text-slate-900">Members ({members.length})</h2>
      <ul className="space-y-2">
        {members.map((m) => (
          <li key={m.user.id} className="flex items-center gap-2">
            <Avatar name={m.user.name} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-slate-800">{m.user.name}</p>
              <p className="truncate text-xs text-slate-500">{m.user.email}</p>
            </div>
            {m.is_owner ? (
              <span className="text-xs font-medium text-indigo-600">Owner</span>
            ) : (
              canManage && (
                <button className="btn-ghost text-xs text-rose-600" onClick={() => setRemoving(m)} aria-label={`Remove ${m.user.name}`}>
                  Remove
                </button>
              )
            )}
          </li>
        ))}
      </ul>

      {canManage && (
        <form onSubmit={handleAdd} className="mt-4 border-t border-slate-100 pt-4" noValidate>
          <label className="label">Add member by email</label>
          <div className="flex gap-2">
            <input className={`input ${error ? 'input-error' : ''}`} placeholder="teammate@company.com"
              value={email} onChange={(e) => setEmail(e.target.value)} />
            <button className="btn-primary shrink-0" disabled={adding}>
              {adding ? <Spinner className="h-4 w-4 text-white" /> : 'Add'}
            </button>
          </div>
          {error ? <p className="mt-1 text-xs text-rose-600">{error}</p>
            : <p className="mt-1 text-xs text-slate-500">They must already have an account.</p>}
        </form>
      )}

      <ConfirmDialog
        open={Boolean(removing)}
        title="Remove member"
        message={`Remove ${removing?.user.name} from this project? Tasks assigned to them here will become unassigned.`}
        confirmLabel="Remove"
        busy={busy}
        onConfirm={handleRemove}
        onClose={() => setRemoving(null)}
      />
    </div>
  )
}
