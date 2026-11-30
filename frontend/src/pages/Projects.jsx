import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import ProjectFormModal from '../components/ProjectFormModal'
import { Avatar, EmptyState, ErrorState, PageLoader, Pagination } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useDebounce } from '../hooks/useDebounce'
import { useFetch } from '../hooks/useFetch'
import { projectsApi } from '../services/api'
import { formatDate } from '../utils/format'

function ProjectCard({ project, isOwner }) {
  const c = project.task_counts
  const pct = c.total ? Math.round((c.completed / c.total) * 100) : 0
  return (
    <Link to={`/projects/${project.id}`} className="card flex flex-col p-4 transition hover:border-indigo-300 hover:shadow">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-semibold text-slate-900">{project.name}</h3>
        {isOwner && <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">Owner</span>}
      </div>
      <p className="mt-1 line-clamp-2 min-h-10 text-sm text-slate-500">{project.description || 'No description'}</p>
      <div className="mt-4">
        <div className="mb-1 flex justify-between text-xs text-slate-500">
          <span>{c.completed}/{c.total} tasks done</span>
          <span>{pct}%</span>
        </div>
        <div className="h-1.5 rounded-full bg-slate-100">
          <div className="h-1.5 rounded-full bg-emerald-500" style={{ width: `${pct}%` }} />
        </div>
      </div>
      <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
        <span className="flex items-center gap-2">
          <Avatar name={project.owner.name} size="h-6 w-6 text-[10px]" />
          {project.member_count} member{project.member_count !== 1 && 's'}
        </span>
        <span>Updated {formatDate(project.updated_at)}</span>
      </div>
    </Link>
  )
}

export default function Projects() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const debouncedSearch = useDebounce(search)

  const { data, loading, error, reload } = useFetch(
    () => projectsApi.list({ page, page_size: 9, search: debouncedSearch || undefined }),
    [page, debouncedSearch],
  )

  const showCreate = params.get('new') === '1'
  const closeCreate = () => setParams({})

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1">
          <h1 className="text-2xl font-semibold text-slate-900">Projects</h1>
          <p className="text-sm text-slate-500">Projects you own or are a member of</p>
        </div>
        <input
          className="input w-full sm:w-64"
          placeholder="Search projects…"
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1) }}
        />
        <button className="btn-primary" onClick={() => setParams({ new: '1' })}>+ New project</button>
      </div>

      {loading ? (
        <PageLoader />
      ) : error ? (
        <ErrorState message={error.message} onRetry={reload} />
      ) : data.items.length === 0 ? (
        <EmptyState
          title={debouncedSearch ? 'No matching projects' : 'No projects yet'}
          message={debouncedSearch ? 'Try a different search.' : 'Create a project, then invite your team.'}
          action={!debouncedSearch && <button className="btn-primary" onClick={() => setParams({ new: '1' })}>Create project</button>}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((p) => <ProjectCard key={p.id} project={p} isOwner={p.owner.id === user.id} />)}
          </div>
          <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />
        </>
      )}

      <ProjectFormModal open={showCreate} onClose={closeCreate} onSaved={(p) => navigate(`/projects/${p.id}`)} />
    </div>
  )
}
