/**
 * Holds the logged-in user for the whole app.
 *
 * On page load we check the stored token by calling /auth/me. If the access
 * token has expired, the API layer refreshes it automatically; only if that
 * also fails is the user treated as logged out.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authApi, tokenStorage } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(tokenStorage.get()))

  useEffect(() => {
    if (!tokenStorage.get()) return
    authApi.me()
      .then((res) => setUser(res.data))
      .catch(() => tokenStorage.clear())
      .finally(() => setLoading(false))
  }, [])

  // The Axios interceptor fires this event on any 401
  useEffect(() => {
    const onLogout = () => setUser(null)
    window.addEventListener('auth:logout', onLogout)
    return () => window.removeEventListener('auth:logout', onLogout)
  }, [])

  const login = useCallback(async (email, password) => {
    const res = await authApi.login({ email, password })
    tokenStorage.set(res.data.access_token, res.data.refresh_token)
    setUser(res.data.user)
    return res.data.user
  }, [])

  const register = useCallback((name, email, password) => authApi.register({ name, email, password }), [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout() // revoke the token on the server
    } catch {
      // even if the server call fails, log out locally
    }
    tokenStorage.clear()
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, login, register, logout }), [user, loading, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
