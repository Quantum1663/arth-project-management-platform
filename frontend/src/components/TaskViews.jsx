/**
 * Two ways to show a project's tasks:
 *  - TaskTable: list with an inline status dropdown
 *  - TaskBoard: Kanban columns with drag-and-drop between statuses
 *
 * Both only enable controls when the backend says the user may do that
 * (task.permissions comes from the PBAC engine).
 */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { formatDate, STATUS_OPTIONS } from '../utils/format'
import { Avatar, PriorityBadge, StatusBadge } from './ui'

function StatusControl({ task, onStatusChange }) {
  if (!task.permissions.can_update) return <StatusBadge status={task.status} />
  return (
    <select
      aria-label="Change status"
      className="rounded-md border border-slate-200 bg-white py-1 pl-2 pr-7 text-xs font-medium text-slate-700"
      value={task.status}
      onChange={(e) => onStatusChange(task, e.target.value)}
    >
      {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  )
}

function DueDate({ task }) {
  return (
    <span className={`text-xs ${task.is_overdue ? 'font-medium text-rose-600' : 'text-slate-500'}`}>
      {task.is_overdue && 'Overdue · '}{formatDate(task.due_date)}
    </span>
  )
}

export function TaskTable({ tasks, onStatusChange, onDelete }) {
  return (
    <div className="card overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-4 py-2.5 font-medium">Task</th>
            <th className="px-4 py-2.5 font-medium">Assignee</th>
            <th className="px-4 py-2.5 font-medium">Priority</th>
            <th className="px-4 py-2.5 font-medium">Status</th>
            <th className="px-4 py-2.5 font-medium">Due</th>
            <th className="px-4 py-2.5" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {tasks.map((t) => (
            <tr key={t.id} className="hover:bg-slate-50">
              <td className="max-w-xs px-4 py-3">
                <Link to={`/tasks/${t.id}`} className="font-medium text-slate-800 hover:text-indigo-600">{t.title}</Link>
              </td>
              <td className="px-4 py-3">
                {t.assignee ? (
                  <span className="flex items-center gap-2"><Avatar name={t.assignee.name} size="h-6 w-6 text-[10px]" />
                    <span className="text-slate-700">{t.assignee.name}</span></span>
                ) : <span className="text-slate-400">Unassigned</span>}
              </td>
              <td className="px-4 py-3"><PriorityBadge priority={t.priority} /></td>
              <td className="px-4 py-3"><StatusControl task={t} onStatusChange={onStatusChange} /></td>
              <td className="px-4 py-3"><DueDate task={t} /></td>
              <td className="px-4 py-3 text-right">
                {t.permissions.can_delete && (
                  <button className="btn-ghost text-xs text-rose-600" onClick={() => onDelete(t)}>Delete</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function TaskBoard({ tasks, onStatusChange }) {
  const [dragOver, setDragOver] = useState(null)

  const handleDrop = (e, status) => {
    e.preventDefault()
    setDragOver(null)
    const task = tasks.find((t) => String(t.id) === e.dataTransfer.getData('text/plain'))
    if (task && task.status !== status) onStatusChange(task, status)
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {STATUS_OPTIONS.map((col) => {
        const items = tasks.filter((t) => t.status === col.value)
        return (
          <div
            key={col.value}
            onDragOver={(e) => { e.preventDefault(); setDragOver(col.value) }}
            onDragLeave={() => setDragOver(null)}
            onDrop={(e) => handleDrop(e, col.value)}
            className={`min-h-48 rounded-xl border-2 p-3 transition ${
              dragOver === col.value ? 'border-indigo-400 bg-indigo-50' : 'border-transparent bg-slate-100'
            }`}
          >
            <h3 className="mb-3 flex items-center justify-between text-sm font-semibold text-slate-700">
              {col.label}<span className="rounded-full bg-white px-2 text-xs text-slate-500">{items.length}</span>
            </h3>
            <div className="space-y-2">
              {items.map((t) => (
                <div
                  key={t.id}
                  draggable={t.permissions.can_update}
                  onDragStart={(e) => e.dataTransfer.setData('text/plain', String(t.id))}
                  className={`card p-3 ${t.permissions.can_update ? 'cursor-grab active:cursor-grabbing' : 'opacity-90'}`}
                  title={t.permissions.can_update ? 'Drag to change status' : 'Only the creator or assignee can move this task'}
                >
                  <Link to={`/tasks/${t.id}`} className="text-sm font-medium text-slate-800 hover:text-indigo-600">{t.title}</Link>
                  <div className="mt-2 flex items-center justify-between">
                    <PriorityBadge priority={t.priority} />
                    <div className="flex items-center gap-2">
                      <DueDate task={t} />
                      {t.assignee && <Avatar name={t.assignee.name} size="h-6 w-6 text-[10px]" />}
                    </div>
                  </div>
                </div>
              ))}
              {items.length === 0 && <p className="py-6 text-center text-xs text-slate-400">Drop tasks here</p>}
            </div>
          </div>
        )
      })}
    </div>
  )
}
