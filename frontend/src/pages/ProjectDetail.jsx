import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import ActivityFeed from '../components/ActivityFeed'
import MembersPanel from '../components/MembersPanel'
import ProjectFormModal from '../components/ProjectFormModal'
import TaskForm, { emptyTask, toPayload, validateTask } from '../components/TaskForm'
import { TaskBoard, TaskTable } from '../components/TaskViews'
import { ConfirmDialog, EmptyState, ErrorState, Modal, PageLoader, Pagination, Spinner } from '../components/ui'
import { useToast } from '../context/ToastContext'
import { useDebounce } from '../hooks/useDebounce'
import { useFetch } from '../hooks/useFetch'
import { useLiveProject } from '../hooks/useLiveProject'
import { useAuth } from '../context/AuthContext'
import { projectsApi, tasksApi } from '../services/api'
import { getErrorMessage, getFieldErrors } from '../utils/errors'
import { PRIORITY_OPTIONS, STATUS_OPTIONS } from '../utils/format'

export default function ProjectDetail() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()

  const project = useFetch(() => projectsApi.get(projectId), [projectId])
  const members = useFetch(() => projectsApi.members(projectId), [projectId])

  // ---- task list state (filters, search, paging, view) ----
  const [view, setView] = useState('list')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [page, setPage] = useState(1)
  const debouncedSearch = useDebounce(search)
  const isBoard = view === 'board'

  const tasks = useFetch(
    () => tasksApi.list(projectId, {
      search: debouncedSearch || undefined,
      status: isBoard ? undefined : status || undefined, // the board shows every status as a column
      priority: priority || undefined,
      page: isBoard ? 1 : page,
      page_size: isBoard ? 100 : 10,
    }),
    [projectId, debouncedSearch, status, priority, page, isBoard],
  )

  // ---- modals ----
  const [editingProject, setEditingProject] = useState(false)
  const [deletingProject, setDeletingProject] = useState(false)
  const [creatingTask, setCreatingTask] = useState(false)
  const [taskForm, setTaskForm] = useState(emptyTask)
  const [taskErrors, setTaskErrors] = useState({})
  const [deletingTask, setDeletingTask] = useState(null)
  const [busy, setBusy] = useState(false)

  const [activityKey, setActivityKey] = useState(0)
  const refreshAll = () => { project.reload(); tasks.reload(); setActivityKey((k) => k + 1) }

  // ---- live updates from other people ----
  const { user } = useAuth()
  const liveStatus = useLiveProject(projectId, (e) => {
    if (e.type === 'project.deleted') {
      toast.error(`${e.actor.name} deleted this project`)
      navigate('/projects')
      return
    }
    if (e.type === 'member.removed' && e.user_id === user.id) {
      toast.error('You were removed from this project')
      navigate('/projects')
      return
    }
    if (e.type.startsWith('member.')) members.reload()
    refreshAll()
    if (e.actor.id !== user.id) toast.success(`${e.actor.name} ${e.summary}`)   // don't echo my own actions
  })
  const resetPage = (setter) => (e) => { setter(e.target.value); setPage(1) }

  if (project.loading) return <PageLoader />
  if (project.error) {
    return project.error.status === 403 || project.error.status === 404
      ? <EmptyState title="Project not available" message={project.error.message}
          action={<Link to="/projects" className="btn-secondary">Back to projects</Link>} />
      : <ErrorState message={project.error.message} onRetry={project.reload} />
  }

  const p = project.data
  const hasFilters = debouncedSearch || status || priority

  // ---- actions ----
  const handleStatusChange = async (task, newStatus) => {
    // Optimistic update: move it in the UI immediately, roll back if the API refuses
    const previous = tasks.data
    tasks.setData({ ...previous, items: previous.items.map((t) => (t.id === task.id ? { ...t, status: newStatus } : t)) })
    try {
      await tasksApi.update(task.id, { status: newStatus })
      toast.success('Status updated')
      refreshAll()
    } catch (err) {
      tasks.setData(previous)
      toast.error(getErrorMessage(err))
    }
  }

  const handleCreateTask = async (e) => {
    e.preventDefault()
    const errs = validateTask(taskForm, { isNew: true })
    setTaskErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    try {
      await tasksApi.create(p.id, toPayload(taskForm))
      toast.success('Task created')
      setCreatingTask(false)
      refreshAll()
    } catch (err) {
      setTaskErrors(getFieldErrors(err))
      toast.error(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteTask = async () => {
    setBusy(true)
    try {
      await tasksApi.remove(deletingTask.id)
      toast.success('Task deleted')
      setDeletingTask(null)
      refreshAll()
    } catch (err) {
      toast.error(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteProject = async () => {
    setBusy(true)
    try {
      await projectsApi.remove(p.id)
      toast.success('Project deleted')
      navigate('/projects')
    } catch (err) {
      toast.error(getErrorMessage(err))
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div>
        <Link to="/projects" className="text-sm text-slate-500 hover:text-slate-700">← Projects</Link>
        <div className="mt-1 flex flex-wrap items-start gap-3">
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-semibold text-slate-900">{p.name}</h1>
            <p className="mt-1 max-w-2xl whitespace-pre-line text-sm text-slate-500">{p.description || 'No description'}</p>
            <p className="mt-2 flex items-center gap-1.5 text-xs text-slate-400">
              <span
                title={liveStatus === 'live' ? 'Live: changes by others appear instantly' : 'Reconnecting…'}
                className={`inline-block h-2 w-2 rounded-full ${liveStatus === 'live' ? 'bg-emerald-500' : 'bg-slate-300'}`}
              />
              {liveStatus === 'live' ? 'Live · ' : ''}Owned by {p.owner.name} · {p.task_counts.total} tasks · {p.task_counts.completed} completed
            </p>
          </div>
          <div className="flex gap-2">
            {p.permissions.can_update && <button className="btn-secondary" onClick={() => setEditingProject(true)}>Edit</button>}
            {p.permissions.can_delete && <button className="btn-secondary text-rose-600" onClick={() => setDeletingProject(true)}>Delete</button>}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_280px]">
        {/* Tasks */}
        <section className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <input className="input w-full sm:w-56" placeholder="Search tasks…" value={search} onChange={resetPage(setSearch)} />
            {!isBoard && (
              <select className="input w-auto" value={status} onChange={resetPage(setStatus)} aria-label="Filter by status">
                <option value="">All statuses</option>
                {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            )}
            <select className="input w-auto" value={priority} onChange={resetPage(setPriority)} aria-label="Filter by priority">
              <option value="">All priorities</option>
              {PRIORITY_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
            <div className="ml-auto flex rounded-lg border border-slate-300 bg-white p-0.5 text-sm">
              {['list', 'board'].map((v) => (
                <button key={v} onClick={() => setView(v)}
                  className={`rounded-md px-3 py-1 capitalize ${view === v ? 'bg-slate-900 text-white' : 'text-slate-600'}`}>
                  {v}
                </button>
              ))}
            </div>
            {p.permissions.can_create_task && (
              <button className="btn-primary" onClick={() => { setTaskForm(emptyTask); setTaskErrors({}); setCreatingTask(true) }}>
                + New task
              </button>
            )}
          </div>

          {tasks.loading && !tasks.data ? (
            <PageLoader />
          ) : tasks.error ? (
            <ErrorState message={tasks.error.message} onRetry={tasks.reload} />
          ) : tasks.data.items.length === 0 && !isBoard ? (
            <EmptyState
              title={hasFilters ? 'No tasks match your filters' : 'No tasks yet'}
              message={hasFilters ? 'Try clearing the search or filters.' : 'Break the project into tasks and assign them to members.'}
            />
          ) : (
            <div className={tasks.loading ? 'opacity-60 transition' : 'transition'}>
              {isBoard ? (
                <TaskBoard tasks={tasks.data.items} onStatusChange={handleStatusChange} />
              ) : (
                <>
                  <TaskTable tasks={tasks.data.items} onStatusChange={handleStatusChange} onDelete={setDeletingTask} />
                  <Pagination page={tasks.data.page} totalPages={tasks.data.total_pages} total={tasks.data.total} onChange={setPage} />
                </>
              )}
            </div>
          )}
        </section>

        {/* Members */}
        <aside className="space-y-5">
          {members.loading ? <PageLoader /> : members.error ? <ErrorState message={members.error.message} onRetry={members.reload} />
            : <MembersPanel project={p} members={members.data} onChange={() => { members.reload(); refreshAll() }} />}
          <ActivityFeed projectId={p.id} refreshKey={activityKey} />
        </aside>
      </div>

      {/* Modals */}
      <ProjectFormModal open={editingProject} project={p} onClose={() => setEditingProject(false)}
        onSaved={() => { setEditingProject(false); project.reload() }} />

      <ConfirmDialog open={deletingProject} title="Delete project" busy={busy}
        message={`Delete "${p.name}" and all of its tasks? This cannot be undone.`}
        onConfirm={handleDeleteProject} onClose={() => setDeletingProject(false)} />

      <ConfirmDialog open={Boolean(deletingTask)} title="Delete task" busy={busy}
        message={`Delete "${deletingTask?.title}"? This cannot be undone.`}
        onConfirm={handleDeleteTask} onClose={() => setDeletingTask(null)} />

      <Modal open={creatingTask} title="New task" onClose={() => setCreatingTask(false)}
        footer={<>
          <button className="btn-secondary" onClick={() => setCreatingTask(false)} disabled={busy}>Cancel</button>
          <button className="btn-primary" type="submit" form="create-task" disabled={busy}>
            {busy && <Spinner className="h-4 w-4 text-white" />} Create task
          </button>
        </>}>
        <TaskForm id="create-task" isNew form={taskForm} setForm={setTaskForm} errors={taskErrors}
          members={members.data || []} onSubmit={handleCreateTask} />
      </Modal>
    </div>
  )
}
