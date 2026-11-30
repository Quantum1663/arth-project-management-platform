import { useEffect, useState } from 'react'
import { useToast } from '../context/ToastContext'
import { projectsApi } from '../services/api'
import { getErrorMessage, getFieldErrors } from '../utils/errors'
import { Field, Modal, Spinner } from './ui'

/** Create a new project, or edit one when `project` is passed. */
export default function ProjectFormModal({ open, project, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({ name: '', description: '' })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setForm({ name: project?.name ?? '', description: project?.description ?? '' })
      setErrors({})
    }
  }, [open, project])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (form.name.trim().length < 3) return setErrors({ name: 'Name must be at least 3 characters' })
    setSaving(true)
    try {
      const body = { name: form.name.trim(), description: form.description.trim() || null }
      const res = project ? await projectsApi.update(project.id, body) : await projectsApi.create(body)
      toast.success(res.message)
      onSaved(res.data)
    } catch (err) {
      setErrors(getFieldErrors(err))
      toast.error(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      title={project ? 'Edit project' : 'New project'}
      onClose={onClose}
      footer={
        <>
          <button className="btn-secondary" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="btn-primary" form="project-form" type="submit" disabled={saving}>
            {saving && <Spinner className="h-4 w-4 text-white" />} {project ? 'Save changes' : 'Create project'}
          </button>
        </>
      }
    >
      <form id="project-form" onSubmit={handleSubmit} className="space-y-4" noValidate>
        <Field label="Name" error={errors.name}>
          <input autoFocus className={`input ${errors.name ? 'input-error' : ''}`} maxLength={150}
            value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label="Description" error={errors.description}>
          <textarea rows={4} className="input" maxLength={2000}
            value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
      </form>
    </Modal>
  )
}
