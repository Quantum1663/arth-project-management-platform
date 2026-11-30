import { Link } from 'react-router-dom'
import { EmptyState, ErrorState, PageLoader, PriorityBadge, StatusBadge } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useFetch } from '../hooks/useFetch'
import { dashboardApi } from '../services/api'
import { formatDate } from '../utils/format'

function StatCard({ label, value, tone = 'text-slate-900', sub }) {
  return (
    <div className="card p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${tone}`}>{value}</p>
      {sub && <p className="mt-0.5 text-xs text-slate-400">{sub}</p>}
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const { data: s, loading, error, reload } = useFetch(() => dashboardApi.stats(), [])

  if (loading) return <PageLoader />
  if (error) return <ErrorState message={error.message} onRetry={reload} />

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Hi, {user.name.split(' ')[0]}</h1>
        <p className="text-sm text-slate-500">Here's what's happening across your projects.</p>
      </div>

      <section className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <StatCard label="Total projects" value={s.total_projects} sub={`${s.owned_projects} owned by you`} />
        <StatCard label="Active projects" value={s.active_projects} sub="with unfinished tasks" />
        <StatCard label="Total tasks" value={s.total_tasks} />
        <StatCard label="Completed" value={s.completed_tasks} tone="text-emerald-600" sub={`${s.completion_rate}% done`} />
        <StatCard label="Pending" value={s.pending_tasks} tone="text-amber-600"
          sub={`${s.in_progress_tasks} in progress · ${s.overdue_tasks} overdue`} />
      </section>

      {s.total_tasks > 0 && (
        <div className="card p-4">
          <div className="mb-2 flex justify-between text-sm">
            <span className="font-medium text-slate-700">Overall progress</span>
            <span className="text-slate-500">{s.completed_tasks}/{s.total_tasks} tasks</span>
          </div>
          <div className="flex h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div className="bg-emerald-500" style={{ width: `${(s.completed_tasks / s.total_tasks) * 100}%` }} />
            <div className="bg-amber-400" style={{ width: `${(s.in_progress_tasks / s.total_tasks) * 100}%` }} />
          </div>
          <div className="mt-2 flex gap-4 text-xs text-slate-500">
            <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-500" />Completed</span>
            <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-amber-400" />In progress</span>
            <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-slate-200" />Todo</span>
          </div>
        </div>
      )}

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">Assigned to you ({s.assigned_to_me})</h2>
          <Link to="/projects" className="text-sm font-medium text-indigo-600 hover:underline">All projects →</Link>
        </div>
        {s.my_open_tasks.length === 0 ? (
          <EmptyState
            title={s.total_projects ? 'Nothing assigned to you' : 'No projects yet'}
            message={s.total_projects ? 'Open tasks assigned to you will show up here.' : 'Create your first project to get started.'}
            action={!s.total_projects && <Link to="/projects?new=1" className="btn-primary">Create project</Link>}
          />
        ) : (
          <ul className="card divide-y divide-slate-100">
            {s.my_open_tasks.map((t) => (
              <li key={t.id}>
                <Link to={`/tasks/${t.id}`} className="flex flex-wrap items-center gap-3 px-4 py-3 hover:bg-slate-50">
                  <span className="min-w-0 flex-1 truncate font-medium text-slate-800">{t.title}</span>
                  <span className="text-xs text-slate-500">{t.project_name}</span>
                  <PriorityBadge priority={t.priority} />
                  <StatusBadge status={t.status} />
                  <span className="w-24 text-right text-xs text-slate-500">{formatDate(t.due_date)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
