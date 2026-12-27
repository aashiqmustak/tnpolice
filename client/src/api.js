import { useEffect, useRef, useState, useCallback } from 'react'

export const BASE = import.meta.env.PROD ? '' : '/api'
export const getToken = () => localStorage.getItem('token')
export const getUser = () => { try { return JSON.parse(localStorage.getItem('user')) } catch { return null } }
export const setSession = (token, user) => { localStorage.setItem('token', token); localStorage.setItem('user', JSON.stringify(user)) }
export const clearSession = () => { localStorage.removeItem('token'); localStorage.removeItem('user') }

export async function api(path, { method = 'GET', body, raw } = {}) {
  const res = await fetch(BASE + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(getToken() ? { Authorization: 'Bearer ' + getToken() } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401 && !path.startsWith('/auth/login')) { clearSession(); location.href = import.meta.env.PROD ? '/dashboard/#/login' : '/login'; throw new Error('Session expired') }
  if (raw) return res
  const text = await res.text()
  let data = null
  try { data = text ? JSON.parse(text) : null } catch { data = text }
  if (!res.ok) throw new Error((data && (data.detail || data.message)) || res.statusText)
  return data
}

// ---- live events (WebSocket /live) ----
const listeners = new Set()
let ws, retry
function connectWs() {
  if (!getToken() || (ws && ws.readyState <= 1)) return
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}${BASE}/live?token=${getToken()}`)
  ws.onmessage = e => { try { const ev = JSON.parse(e.data); listeners.forEach(l => l(ev)) } catch {} }
  ws.onclose = () => { clearTimeout(retry); retry = setTimeout(connectWs, 2500) }
}
export function useLive(handler) {
  const ref = useRef(handler)
  ref.current = handler
  useEffect(() => {
    connectWs()
    const l = ev => ref.current(ev)
    listeners.add(l)
    return () => listeners.delete(l)
  }, [])
}

// fetch + auto-refresh when relevant live events arrive
export function useData(path, deps = [], { live = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    try { setData(await api(path)); setError(null) } catch (e) { setError(e.message) } finally { setLoading(false) }
  }, [path])
  useEffect(() => { setLoading(true); load() }, [load, ...deps])
  const t = useRef()
  useLive(() => { if (!live) return; clearTimeout(t.current); t.current = setTimeout(load, 250) })
  return { data, error, loading, reload: load, setData }
}

export const fmtTime = iso => iso ? new Date(iso).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', hour12: false, day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' }) : ''
