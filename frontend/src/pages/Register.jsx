import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Field, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { getErrorMessage, getFieldErrors } from '../utils/errors'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Client-side checks mirror the backend rules for instant feedback.
  // The backend still validates everything — the client can't be trusted.
  const validate = () => {
    const e = {}
    if (form.name.trim().length < 2) e.name = 'Name must be at least 2 characters'
    if (!/^\S+@\S+\.\S+$/.test(form.email)) e.email = 'Enter a valid email'
    if (form.password.length < 8) e.password = 'At least 8 characters'
    else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) e.password = 'Include a letter and a number'
    if (form.confirm !== form.password) e.confirm = 'Passwords do not match'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setServerError('')
    if (!validate()) return
    setSubmitting(true)
    try {
      await register(form.name.trim(), form.email, form.password)
      navigate('/login', { state: { registered: true } })
    } catch (err) {
      setErrors(getFieldErrors(err))
      setServerError(getErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const cls = (k) => `input ${errors[k] ? 'input-error' : ''}`

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Create your account</h1>
        <p className="text-sm text-slate-500">Start organising projects and tasks</p>
      </div>
      {serverError && <div className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{serverError}</div>}
      <Field label="Full name" error={errors.name}>
        <input className={cls('name')} autoComplete="name" value={form.name} onChange={set('name')} />
      </Field>
      <Field label="Email" error={errors.email}>
        <input type="email" className={cls('email')} autoComplete="email" value={form.email} onChange={set('email')} />
      </Field>
      <Field label="Password" error={errors.password} hint="8+ characters with a letter and a number">
        <input type="password" className={cls('password')} autoComplete="new-password" value={form.password} onChange={set('password')} />
      </Field>
      <Field label="Confirm password" error={errors.confirm}>
        <input type="password" className={cls('confirm')} autoComplete="new-password" value={form.confirm} onChange={set('confirm')} />
      </Field>
      <button type="submit" className="btn-primary w-full" disabled={submitting}>
        {submitting && <Spinner className="h-4 w-4 text-white" />} Create account
      </button>
      <p className="text-center text-sm text-slate-500">
        Already registered? <Link to="/login" className="font-medium text-indigo-600 hover:underline">Log in</Link>
      </p>
    </form>
  )
}
