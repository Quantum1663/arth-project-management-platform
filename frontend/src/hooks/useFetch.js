import { useCallback, useEffect, useRef, useState } from 'react'
import { getErrorMessage } from '../utils/errors'

/**
 * Loads data and tracks loading / error state.
 *   const { data, loading, error, reload } = useFetch(() => projectsApi.get(id), [id])
 */
export function useFetch(fetcher, deps = []) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [reloadKey, setReloadKey] = useState(0)

  // Keep the latest fetcher in a ref; refetch only when the values in `deps` change
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher
  const depsKey = JSON.stringify(deps)

  useEffect(() => {
    let cancelled = false // ignore responses that arrive after the component changed
    setLoading(true)
    setError(null)
    fetcherRef.current()
      .then((res) => !cancelled && setData(res.data))
      .catch((err) => !cancelled && setError({ message: getErrorMessage(err), status: err.response?.status }))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [depsKey, reloadKey])

  const reload = useCallback(() => setReloadKey((k) => k + 1), [])
  return { data, setData, loading, error, reload }
}
