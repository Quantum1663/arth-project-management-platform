import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import ActivityFeed from '../components/ActivityFeed'
import Attachments from '../components/Attachments'
import TaskForm, { toPayload, validateTask } from '../components/TaskForm'
import { Avatar, ConfirmDialog, EmptyState, ErrorState, PageLoader, PriorityBadge, Spinner, StatusBadge } from '../components/ui'
import { useToast } from '../context/ToastContext'
import { useFetch } from '../hooks/useFetch'
import { projectsApi, tasksApi } from '../services/api'
import { getErrorMessage, getFieldErrors } from '../utils/errors'
import { formatDate } from '../utils/format'

const toForm = (t) => ({
  title: t.title,
  description: t.description ?? '',
  assignee_id: t.assignee ? String(t.assignee.id) : '',
  priority: t.priority,
  status: t.status,
  due_date: t.due_date ?? '',
})

function Detail({ label, children }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-1 text-sm text-slate-800">{children}</dd>
    </div>
  )
}

export default function TaskDetail() {
  const { taskId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const task = useFetch(() => tasksApi.get(taskId), [taskId])
  const projectId = task.data?.project_id
  const members = useFetch(() => (projectId ? projectsApi.members(projectId) : Promise.resolve({ data: [] })), [projectId])
  const project = useFetch(() => (projectId ? projectsApi.get(projectId) : Promise.resolve({ data: null })), [projectId])

  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState(null)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [historyKey, setHistoryKey] = useState(0)

  useEffect(() => {
    if (task.data) setForm(toForm(task.data))
  }, [task.data])

  if (task.loading) return <PageLoader />
  if (task.error) {
    return task.error.status === 403 || task.error.status === 404
      ? <EmptyState title="Task not available" message={task.error.message}
          action={<Link to="/projects" className="btn-secondary">Back to projects</Link>} />
      : <ErrorState message={task.error.message} onRetry={task.reload} />
  }

  const t = task.data
  const perms = t.permissions

  const handleSave = async (e) => {
    e.preventDefault()
    const errs = validateTask(form, { isNew: false })
    setErrors(errs)
    if (Object.keys(errs).length) return
    setSaving(true)
    try {
      const res = await tasksApi.update(t.id, toPayload(form))
      task.setData(res.data)
      toast.success('Task updated')
      setEditing(false)
    } catch (err) {
      setErrors(getFieldErrors(err))
      toast.error(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async () => {
    setSaving(true)
    try {
      await tasksApi.remove(t.id)
      toast.success('Task deleted')
      navigate(`/projects/${t.project_id}`)
    } catch (err) {
      toast.error(getErrorMessage(err))
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to={`/projects/${t.project_id}`} className="text-sm text-slate-500 hover:text-slate-700">
        ← {project.data?.name ?? 'Project'}
      </Link>

      <div className="card">
        <div className="flex flex-wrap items-start gap-3 border-b border-slate-200 p-5">
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-semibold text-slate-900">{t.title}</h1>
            <div className="mt-2 flex flex-wrap gap-2">
              <StatusBadge status={t.status} />
              <PriorityBadge priority={t.priority} />
              {t.is_overdue && <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-medium text-rose-700">Overdue</span>}
            </div>
          </div>
          {!editing && (
            <div className="flex gap-2">
              {perms.can_update && <button className="btn-secondary" onClick={() => setEditing(true)}>Edit</button>}
              {perms.can_delete && <button className="btn-secondary text-rose-600" onClick={() => setConfirmDelete(true)}>Delete</button>}
            </div>
          )}
        </div>

        {editing ? (
          <div className="p-5">
            <TaskForm id="edit-task" form={form} setForm={setForm} errors={errors}
              members={members.data || []} onSubmit={handleSave} />
            <div className="mt-5 flex justify-end gap-2">
              <button className="btn-secondary" disabled={saving}
                onClick={() => { setEditing(false); setForm(toForm(t)); setErrors({}) }}>Cancel</button>
              <button className="btn-primary" type="submit" form="edit-task" disabled={saving}>
                {saving && <Spinner className="h-4 w-4 text-white" />} Save changes
              </button>
            </div>
          </div>
        ) : (
          <div className="p-5">
            <p className="whitespace-pre-line text-sm text-slate-700">
              {t.description || <span className="text-slate-400">No description</span>}
            </p>
            <dl className="mt-6 grid grid-cols-2 gap-5 sm:grid-cols-3">
              <Detail label="Assignee">
                {t.assignee ? <span className="flex items-center gap-2"><Avatar name={t.assignee.name} />{t.assignee.name}</span>
                  : <span className="text-slate-400">Unassigned</span>}
              </Detail>
              <Detail label="Created by">
                <span className="flex items-center gap-2"><Avatar name={t.creator.name} />{t.creator.name}</span>
              </Detail>
              <Detail label="Due date">{formatDate(t.due_date)}</Detail>
              <Detail label="Created">{formatDate(t.created_at)}</Detail>
              <Detail label="Last updated">{formatDate(t.updated_at)}</Detail>
            </dl>
          </div>
        )}
      </div>

      {!perms.can_update && (
        <p className="rounded-lg bg-slate-100 px-4 py-3 text-xs text-slate-600">
          Only this task's creator or assignee can edit it. {perms.can_delete ? '' : 'Only the project owner can delete Todo tasks.'}
        </p>
      )}
      {perms.can_update && !perms.can_complete && t.status !== 'completed' && (
        <p className="rounded-lg bg-amber-50 px-4 py-3 text-xs text-amber-800">
          To mark this task Completed it needs an assignee, a description and a due date.
        </p>
      )}

      <Attachments taskId={t.id} canAttach={perms.can_attach} onChange={() => setHistoryKey((k) => k + 1)} />

      <ActivityFeed taskId={t.id} refreshKey={`${t.updated_at}-${historyKey}`} title="History" />

      <ConfirmDialog open={confirmDelete} title="Delete task" busy={saving}
        message={`Delete "${t.title}"? This cannot be undone.`}
        onConfirm={handleDelete} onClose={() => setConfirmDelete(false)} />
    </div>
  )
}
