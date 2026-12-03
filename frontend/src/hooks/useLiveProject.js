/**
 * Opens a WebSocket for one project and calls onEvent(event) for every change
 * someone makes. Reconnects automatically with backoff (1s, 2s, 4s ... max 30s).
 *
 * Close codes from the server:
 *   4401 -> token expired/invalid: refresh it via the API layer, then reconnect
 *   4403 -> not (or no longer) a member: stop trying
 */
import { useEffect, useRef, useState } from 'react'
import { authApi, tokenStorage } from '../services/api'

function socketUrl(projectId) {
  const base = import.meta.env.VITE_API_URL || '/api'
  const origin = base.startsWith('http') ? base.replace(/^http/, 'ws') : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${base}`
  return `${origin}/ws/projects/${projectId}?token=${encodeURIComponent(tokenStorage.get() || '')}`
}

export function useLiveProject(projectId, onEvent) {
  const [status, setStatus] = useState('connecting') // connecting | live | offline
  const handler = useRef(onEvent)
  handler.current = onEvent

  useEffect(() => {
    if (!projectId) return
    let ws, retryTimer, pingTimer
    let attempt = 0
    let stopped = false

    const connect = () => {
      setStatus('connecting')
      ws = new WebSocket(socketUrl(projectId))
      ws.onopen = () => {
        attempt = 0
        setStatus('live')
        pingTimer = setInterval(() => ws.readyState === 1 && ws.send('ping'), 25000)
      }
      ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data)
        if (data.type !== 'pong') handler.current(data)
      }
      ws.onclose = async (e) => {
        clearInterval(pingTimer)
        if (stopped) return
        setStatus('offline')
        if (e.code === 4403) return                       // not allowed: don't retry
        if (e.code === 4401) {
          try { await authApi.me() } catch { return }     // triggers a token refresh
        }
        const delay = Math.min(30000, 1000 * 2 ** attempt++)
        retryTimer = setTimeout(connect, delay)
      }
    }
    connect()

    return () => {
      stopped = true
      clearTimeout(retryTimer)
      clearInterval(pingTimer)
      ws?.close()
    }
  }, [projectId])

  return status
}
