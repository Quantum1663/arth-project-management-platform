import { PRIORITY_OPTIONS, STATUS_OPTIONS, todayISO } from '../utils/format'
import { Field } from './ui'

export const emptyTask = { title: '', description: '', assignee_id: '', priority: 'medium', status: 'todo', due_date: '' }

/** Convert form strings into the shape the API expects. */
export function toPayload(form) {
  return {
    title: form.title.trim(),
    description: form.description.trim() || null,
    assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
    priority: form.priority,
    status: form.status,
    due_date: form.due_date || null,
  }
}

export function validateTask(form, { isNew }) {
  const e = {}
  if (!form.title.trim()) e.title = 'Title is required'
  if (isNew && form.due_date && form.due_date < todayISO()) e.due_date = 'Due date cannot be in the past'
  if (form.status === 'completed') {
    if (!form.assignee_id) e.assignee_id = 'Assign someone before completing'
    if (!form.description.trim()) e.description = 'Add a description before completing'
    if (!form.due_date) e.due_date = 'Set a due date before completing'
  }
  return e
}

/** Shared fields for creating and editing a task. */
export default function TaskForm({ id, form, setForm, errors, members, onSubmit, isNew }) {
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const cls = (k) => `input ${errors[k] ? 'input-error' : ''}`

  return (
    <form id={id} onSubmit={onSubmit} noValidate className="space-y-4">
      <Field label="Title" error={errors.title}>
        <input className={cls('title')} maxLength={200} value={form.title} onChange={set('title')} autoFocus={isNew} />
      </Field>
      <Field label="Description" error={errors.description}>
        <textarea rows={4} className={cls('description')} maxLength={5000} value={form.description} onChange={set('description')} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Assignee" error={errors.assignee_id}>
          <select className={cls('assignee_id')} value={form.assignee_id} onChange={set('assignee_id')}>
            <option value="">Unassigned</option>
            {members.map((m) => (
              <option key={m.user.id} value={m.user.id}>{m.user.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Due date" error={errors.due_date}>
          <input type="date" className={cls('due_date')} min={isNew ? todayISO() : undefined}
            value={form.due_date} onChange={set('due_date')} />
        </Field>
        <Field label="Priority">
          <select className="input" value={form.priority} onChange={set('priority')}>
            {PRIORITY_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </Field>
        <Field label="Status">
          <select className="input" value={form.status} onChange={set('status')}>
            {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </Field>
      </div>
    </form>
  )
}
