import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Field, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { getErrorMessage } from '../utils/errors'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const validate = () => {
    const e = {}
    if (!/^\S+@\S+\.\S+$/.test(form.email)) e.email = 'Enter a valid email'
    if (!form.password) e.password = 'Password is required'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setServerError('')
    if (!validate()) return
    setSubmitting(true)
    try {
      await login(form.email, form.password)
      navigate(location.state?.from?.pathname || '/', { replace: true })
    } catch (err) {
      setServerError(getErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Welcome back</h1>
        <p className="text-sm text-slate-500">Log in to manage your projects</p>
      </div>
      {location.state?.registered && !serverError && (
        <div className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">Account created. Please log in.</div>
      )}
      {serverError && <div className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{serverError}</div>}
      <Field label="Email" error={errors.email}>
        <input type="email" autoComplete="email" className={`input ${errors.email ? 'input-error' : ''}`}
          value={form.email} onChange={set('email')} />
      </Field>
      <Field label="Password" error={errors.password}>
        <input type="password" autoComplete="current-password" className={`input ${errors.password ? 'input-error' : ''}`}
          value={form.password} onChange={set('password')} />
      </Field>
      <button type="submit" className="btn-primary w-full" disabled={submitting}>
        {submitting && <Spinner className="h-4 w-4 text-white" />} Log in
      </button>
      <p className="text-center text-sm text-slate-500">
        No account? <Link to="/register" className="font-medium text-indigo-600 hover:underline">Create one</Link>
      </p>
    </form>
  )
}
