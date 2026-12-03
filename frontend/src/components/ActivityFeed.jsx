/**
 * Activity timeline for a project or a task (newest first).
 * `refreshKey` changes whenever the parent knows something happened,
 * so the feed reloads without the user refreshing the page.
 */
import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { activityApi } from '../services/api'
import { timeAgo } from '../utils/format'
import { Avatar, Spinner } from './ui'

const ICONS = {
  'project.created': '✦', 'project.updated': '✎', 'member.added': '+', 'member.removed': '−',
  'task.created': '+', 'task.updated': '✎', 'task.status_changed': '→', 'task.assigned': '@',
  'task.deleted': '×',
}

export default function ActivityFeed({ projectId, taskId, refreshKey = 0, title = 'Activity' }) {
  const [pageSize, setPageSize] = useState(8)
  const { data, loading, error } = useFetch(
    () => (taskId ? activityApi.forTask(taskId, pageSize) : activityApi.forProject(projectId, pageSize)),
    [projectId, taskId, pageSize, refreshKey],
  )

  return (
    <div className="card p-4">
      <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-900">
        {title} {loading && data && <Spinner className="h-3.5 w-3.5" />}
      </h2>
      {!data && loading ? (
        <div className="flex justify-center py-4"><Spinner /></div>
      ) : error ? (
        <p className="text-sm text-rose-600">{error.message}</p>
      ) : data.items.length === 0 ? (
        <p className="text-sm text-slate-500">No activity yet.</p>
      ) : (
        <>
          <ol className="relative space-y-3 border-l border-slate-200 pl-4">
            {data.items.map((a) => (
              <li key={a.id} className="relative">
                <span className="absolute -left-[23px] top-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-white text-[9px] font-bold text-indigo-600 ring-2 ring-indigo-200">
                  {ICONS[a.action] ?? '•'}
                </span>
                <div className="flex items-start gap-2">
                  {a.actor_name && <Avatar name={a.actor_name} size="h-5 w-5 text-[9px]" />}
                  <p className="text-sm text-slate-700">
                    <span className="font-medium text-slate-900">{a.actor_name ?? 'Someone'}</span> {a.summary}
                    <span className="block text-xs text-slate-400" title={new Date(a.created_at).toLocaleString()}>
                      {timeAgo(a.created_at)}
                    </span>
                  </p>
                </div>
              </li>
            ))}
          </ol>
          {data.total > data.items.length && (
            <button className="btn-ghost mt-3 w-full text-xs" onClick={() => setPageSize((n) => n + 10)}>
              Show more ({data.total - data.items.length} older)
            </button>
          )}
        </>
      )}
    </div>
  )
}
