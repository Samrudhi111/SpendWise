import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, NavLink, Navigate, useNavigate } from 'react-router-dom'
import { LayoutDashboard, Receipt, Wallet, Target, BarChart3, FileDown, Tags, User, Menu, Moon, LogOut } from 'lucide-react'
import { api, token, act, Form, Logo } from './lib'
import * as P from './pages'
import './index.css'

const NAV = [['/', 'Dashboard', LayoutDashboard, P.Dashboard], ['/expenses', 'Expenses', Receipt, P.Expenses], ['/income', 'Income', Wallet, P.Income], ['/budgets', 'Budgets', Target, P.Budgets],
  ['/reports', 'Reports', BarChart3, P.Reports], ['/csv', 'Import/Export', FileDown, P.Csv], ['/categories', 'Categories', Tags, P.Categories], ['/profile', 'Profile', User, P.Profile]]

function Auth() {
  const [reg, setReg] = useState(false), [keep, setKeep] = useState(false), go = useNavigate()
  const submit = v => act(async () => {
    if (reg) await api.post('/auth/register', v)
    const r = await api.post('/auth/login', new URLSearchParams({ username: v.email, password: v.password }))
    token.set(r.data.access_token, keep); go('/')
  })
  return <div className="grid min-h-screen place-items-center p-4"><div className="card w-full max-w-sm">
    <div className="mb-5 grid justify-items-center gap-1 text-center"><h1><Logo className="text-3xl text-indigo-600 dark:text-indigo-400" /></h1>
      <p className="font-medium">Take control of your money.</p><p className="text-sm text-slate-500">{reg ? 'Create your account to start tracking.' : 'Track expenses, manage income and budgets, and understand your spending.'}</p></div>
    <Form key={String(reg)} initial={{}} label={reg ? 'Create account' : 'Log in'} submit={submit} fields={[...(reg ? [['name', 'Name']] : []), ['email', 'Email', 'email'], ['password', 'Password', 'password']]}>
      <label className="text-sm"><input type="checkbox" checked={keep} onChange={e => setKeep(e.target.checked)} /> Remember me</label>
      <button type="button" className="link" onClick={() => setReg(!reg)}>{reg ? 'I already have an account' : 'Create an account'}</button></Form></div></div>
}
function Shell() {
  const [open, setOpen] = useState(innerWidth > 768), go = useNavigate()
  const [ready, setReady] = useState(false)
  useEffect(() => { if (token.get()) api.get('/me').then(r => (localStorage.currency = r.data.currency)).finally(() => setReady(true)) }, [])
  if (!token.get()) return <Navigate to="/login" />
  if (!ready) return <div className="m-4 h-32 animate-pulse card" />
  const theme = () => (localStorage.dark = document.documentElement.classList.toggle('dark') ? '1' : '')
  return <div className="flex min-h-screen">
    {open && <nav className="w-48 shrink-0 bg-indigo-950 p-3 text-indigo-100"><Logo className="mb-5 px-1 text-lg text-white" />{NAV.map(([to, name, Icon]) =>
      <NavLink key={to} to={to} end onClick={() => innerWidth < 768 && setOpen(false)} className={({ isActive }) => `flex gap-2 rounded-lg p-2 transition ${isActive ? 'bg-indigo-600' : 'hover:bg-indigo-900'}`}><Icon size={20} />{name}</NavLink>)}</nav>}
    <div className="min-w-0 flex-1"><header className="flex justify-between border-b border-slate-200 p-3 dark:border-slate-800">
      <button aria-label="Toggle sidebar" onClick={() => setOpen(!open)}><Menu /></button>{!open && <Logo className="mr-auto ml-3 text-lg" />}
      <div className="flex gap-4"><button aria-label="Toggle theme" onClick={theme}><Moon /></button><button aria-label="Log out" onClick={() => { token.clear(); go('/login') }}><LogOut /></button></div></header>
      <main className="p-4"><Routes>{NAV.map(([to, name, , Page]) => <Route key={to} path={to} element={<div className="grid grid-cols-1 gap-4"><h1 className="text-2xl font-bold">{name}</h1><Page /></div>} />)}<Route path="*" element={<Navigate to="/" />} /></Routes></main></div></div>
}
function App() {
  const [note, setNote] = useState()
  useEffect(() => { const on = e => { setNote(e.detail); setTimeout(() => setNote(), 4000) }; addEventListener('toast', on); return () => removeEventListener('toast', on) }, [])
  return <BrowserRouter><Routes><Route path="/login" element={<Auth />} /><Route path="/*" element={<Shell />} /></Routes>
    {note && <div role="status" className={`fixed bottom-4 right-4 z-30 max-w-xs rounded-lg p-3 text-white shadow-lg ${note.bad ? 'bg-red-600' : 'bg-emerald-600'}`}>{note.text}</div>}</BrowserRouter>
}
if (localStorage.dark) document.documentElement.classList.add('dark')
createRoot(document.getElementById('root')).render(<App />)
