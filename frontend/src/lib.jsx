import axios from 'axios'
import { useEffect, useState } from 'react'

export const token = { get: () => sessionStorage.token || localStorage.token,
  set: (t, keep) => ((keep ? localStorage : sessionStorage).token = t),
  clear: () => { sessionStorage.removeItem('token'); localStorage.removeItem('token') } }
export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api' })
api.interceptors.request.use(c => { if (token.get()) c.headers.Authorization = `Bearer ${token.get()}`; return c })
api.interceptors.response.use(r => r, e => {
  if (e.response?.status === 401 && token.get()) { token.clear(); location.href = '/login' }
  return Promise.reject(e)
})
export const message = e => { const d = e.response?.data?.detail
  return Array.isArray(d) ? d.map(x => `${x.loc.at(-1)}: ${x.msg}`).join('; ') : d || 'Cannot reach the server' }
export const toast = (text, bad) => dispatchEvent(new CustomEvent('toast', { detail: { text, bad } }))
export async function act(fn, done) {
  try { await fn(); if (done) toast(done); return true } catch (e) { toast(message(e), true); return false }
}
export const money = v => v == null ? 'Not set' : new Intl.NumberFormat('en-IN', { style: 'currency', currency: localStorage.currency || 'INR' }).format(v)
export const today = () => new Date().toLocaleDateString('en-CA')
export function useGet(url, params = {}) {
  const [state, set] = useState({ loading: true }), [n, setN] = useState(0)
  const key = JSON.stringify(params)
  useEffect(() => {
    let live = true; set({ loading: true })
    const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== ''))
    api.get(url, { params: clean }).then(r => live && set({ data: r.data }), e => live && set({ error: message(e) }))
    return () => { live = false }
  }, [url, key, n])
  return { ...state, reload: () => setN(n + 1) }
}
export function Load({ q, children }) {
  if (q.loading) return <div className="card h-32 animate-pulse" />
  if (q.error) return <div className="card text-red-500">{q.error} <button className="link" onClick={q.reload}>Retry</button></div>
  return children(q.data)
}
export function Field({ f: [name, label, type = 'text', options], value, onChange }) {
  const p = { className: 'input', name, value: value ?? '', onChange: e => onChange(name, e.target.value), 'aria-label': label }
  return <label className="grid gap-1 text-sm">{label}
    {options ? <select {...p}>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
      : <input {...p} type={type} step="0.01" required={!['notes', 'search', 'password'].includes(name) && !p.onFilter} />}</label>
}
export function Form({ fields, initial, submit, label = 'Save', children }) {
  const [v, set] = useState(initial), [busy, setBusy] = useState(false)
  return <form className="grid gap-3" onSubmit={async e => { e.preventDefault(); setBusy(true); await submit(v); setBusy(false) }}>
    {fields.map(f => <Field key={f[0]} f={f} value={v[f[0]]} onChange={(k, x) => set({ ...v, [k]: x })} />)}
    <button className="btn" disabled={busy}>{busy ? 'Please wait…' : label}</button>{children}</form>
}
export const Modal = ({ title, close, children }) => <div className="fixed inset-0 z-20 grid place-items-center bg-black/50 p-4">
  <div className="card max-h-full w-full max-w-md overflow-auto"><div className="mb-3 flex justify-between"><b>{title}</b><button onClick={close}>✕</button></div>{children}</div></div>
export function Table({ head, rows, edit, remove }) {
  if (!rows.length) return <div className="card text-center text-slate-500">📭<p>Nothing here yet.</p><p className="text-sm">Add a record or change your filters.</p></div>
  return <div className="card overflow-x-auto"><table className="w-full whitespace-nowrap text-left text-sm">
    <thead><tr>{head.map(h => <th key={h[0]} className="p-2">{h[1]}</th>)}<th /></tr></thead>
    <tbody>{rows.map(r => <tr key={r.id} className="border-t border-slate-200 dark:border-slate-800">
      {head.map(([k, , f]) => <td key={k} className="p-2">{f ? f(r[k]) : r[k]}</td>)}
      <td className="p-2 text-right">{edit && <button className="link mr-3" onClick={() => edit(r)}>Edit</button>}
        {remove && <button className="text-red-500" onClick={() => confirm('Delete this item?') && remove(r)}>Delete</button>}</td></tr>)}</tbody></table></div>
}
export function download(name, data, type = 'text/csv') {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], { type })); a.download = name; a.click(); URL.revokeObjectURL(a.href)
}
export const Logo = ({ className = "text-xl" }) => <span className={`flex items-center gap-2 font-bold tracking-tight ${className}`}><img src="/favicon.svg" alt="" className="h-8 w-8" />SpendWise</span>
