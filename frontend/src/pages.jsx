import { useState } from 'react'
import { ResponsiveContainer, LineChart, Line, BarChart, Bar, PieChart, Pie, Cell, XAxis, YAxis, Tooltip, Legend } from 'recharts'
import { api, act, money, today, useGet, Load, Field, Form, Modal, Table, download, toast, token } from './lib'

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#06b6d4', '#a855f7', '#ec4899', '#84cc16', '#64748b']
const Cards = ({ items }) => <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{items.map(([t, v]) =>
  <div key={t} className="card"><p className="text-sm text-slate-500">{t}</p><p className="text-2xl font-bold">{v}</p></div>)}</div>
const Chart = ({ title, empty, children }) => <div className="card"><h2 className="mb-2 font-semibold">{title}</h2>
  {empty ? <p className="text-slate-500">No data yet.</p> : <ResponsiveContainer width="100%" height={240}>{children}</ResponsiveContainer>}</div>
const Donut = ({ cats }) => { const d = Object.entries(cats).map(([name, value]) => ({ name, value }))
  return <Chart title="Spending by category" empty={!d.length}><PieChart><Pie data={d} dataKey="value" innerRadius={50} outerRadius={80}>
    {d.map((x, i) => <Cell key={x.name} fill={COLORS[i % 9]} />)}</Pie><Tooltip formatter={money} /><Legend /></PieChart></Chart> }
const Usage = ({ list }) => <div className="card grid gap-3"><h2 className="font-semibold">Budget usage</h2>
  {!list.length && <p className="text-slate-500">No budgets for this month.</p>}
  {list.map(b => <div key={b.id} className="text-sm">{b.name}: {money(b.spent)} of {money(b.amount)} ({b.percent}%)
    <div className="h-2 rounded bg-slate-200 dark:bg-slate-800"><div className={`h-2 rounded ${{ ok: 'bg-emerald-500', warning: 'bg-amber-500', exceeded: 'bg-red-500' }[b.status]}`} style={{ width: `${Math.min(b.percent, 100)}%` }} /></div>
    {b.status !== 'ok' && <b className="text-red-500">{b.status === 'exceeded' ? 'Budget exceeded' : '80% of budget reached'}</b>}</div>)}</div>
const Filters = ({ fields, v, set }) => <div className="flex flex-wrap gap-3">{fields.map(f => <Field key={f[0]} f={f} value={v[f[0]]} onChange={(k, x) => set({ ...v, [k]: x, page: 1 })} />)}</div>
const ym = () => ({ year: +today().slice(0, 4), month: +today().slice(5, 7) })
const PERIODS = [['month', 'This month'], ['today', 'Today'], ['week', 'This week'], ['year', 'This year'], ['custom', 'Custom']]

export function Dashboard() {
  const [f, set] = useState({ period: 'month', start: today(), end: today() })
  const q = useGet('/dashboard', f.period === 'custom' ? f : { period: f.period })
  const now = ym(), b = useGet('/budgets', now), me = useGet('/me')
  return <><div><h2 className="text-xl font-semibold">Welcome{me.data ? `, ${me.data.name}` : ''}</h2><p className="text-slate-500">Take control of your money. Here is your spending at a glance.</p></div><Filters v={f} set={set} fields={[['period', 'Period', 'text', PERIODS], ...(f.period === 'custom' ? [['start', 'From', 'date'], ['end', 'To', 'date']] : [])]} />
    <Load q={q}>{d => { const months = [...new Set([...Object.keys(d.expense_trend), ...Object.keys(d.income_trend)])].sort().slice(-12)
      const t = months.map(m => ({ m, Expenses: d.expense_trend[m] || 0, Income: d.income_trend[m] || 0 }))
      return <><Cards items={[['Total income', money(d.total_income)], ['Total expenses', money(d.total_expenses)], ['Available balance', money(d.available_balance)],
        ['Monthly expenses', money(d.monthly_expenses)], ['Monthly budget', money(d.monthly_budget)], ['Remaining budget', money(d.remaining_budget)],
        ['Highest category', d.highest_category || 'None'], ['Average per day', money(d.average_daily)]]} />
        <div className="grid gap-4 lg:grid-cols-2">
          <Chart title="Monthly spending" empty={!t.length}><LineChart data={t}><XAxis dataKey="m" /><YAxis /><Tooltip formatter={money} /><Line dataKey="Expenses" stroke="#4f46e5" /></LineChart></Chart>
          <Donut cats={d.by_category} />
          <Chart title="Income vs expense" empty={!t.length}><BarChart data={t}><XAxis dataKey="m" /><YAxis /><Tooltip formatter={money} /><Legend /><Bar dataKey="Income" fill="#10b981" /><Bar dataKey="Expenses" fill="#ef4444" /></BarChart></Chart>
          <Load q={b}>{list => <Usage list={list} />}</Load></div>
        <h2 className="font-semibold">Recent transactions</h2><Table head={EXPENSE} rows={d.recent} /></> }}</Load></>
}
const EXPENSE = [['date', 'Date'], ['title', 'Title'], ['category', 'Category'], ['amount', 'Amount', money], ['payment_method', 'Payment'], ['notes', 'Notes']]
const useEditor = (path, q) => {
  const [item, set] = useState(null)
  return { item, set, save: async v => await act(() => v.id ? api.put(`${path}/${v.id}`, v) : api.post(path, v), 'Saved') && (set(null), q.reload()),
    remove: r => act(() => api.delete(`${path}/${r.id}`), 'Deleted').then(q.reload) }
}
export function Expenses() {
  const [f, set] = useState({ search: '', category_id: '', start: '', end: '', sort: 'date', order: 'desc', page: 1 })
  const q = useGet('/expenses', f), cats = useGet('/categories'), ed = useEditor('/expenses', q)
  const options = (cats.data || []).map(c => [c.id, c.name])
  return <><button className="btn justify-self-start" disabled={!options.length} onClick={() => ed.set({ date: today(), category_id: options[0][0], payment_method: 'Cash', notes: '' })}>Add expense</button>
    <Filters v={f} set={set} fields={[['search', 'Search'], ['category_id', 'Category', 'text', [['', 'All'], ...options]], ['start', 'From', 'date'], ['end', 'To', 'date'],
      ['sort', 'Sort by', 'text', [['date', 'Date'], ['amount', 'Amount']]], ['order', 'Order', 'text', [['desc', 'Descending'], ['asc', 'Ascending']]]]} />
    <Load q={q}>{d => <><Table head={EXPENSE} rows={d.items} edit={ed.set} remove={ed.remove} />
      <div className="flex items-center gap-3"><button className="btn" disabled={f.page < 2} onClick={() => set({ ...f, page: f.page - 1 })}>Previous</button>
        {d.total} records, page {f.page}<button className="btn" disabled={f.page * 20 >= d.total} onClick={() => set({ ...f, page: f.page + 1 })}>Next</button></div></>}</Load>
    {ed.item && <Modal title="Expense" close={() => ed.set(null)}><Form initial={ed.item} submit={ed.save} fields={[['title', 'Title'], ['date', 'Date', 'date'], ['category_id', 'Category', 'text', options], ['amount', 'Amount', 'number'],
      ['payment_method', 'Payment method', 'text', ['Cash', 'UPI', 'Card', 'Bank transfer'].map(x => [x, x])], ['notes', 'Notes']]} /></Modal>}</>
}
const SOURCES = ['Salary', 'Freelancing', 'Business', 'Investments', 'Other'].map(x => [x, x])
export function Income() {
  const [f, set] = useState({ source: '', start: '', end: '' })
  const q = useGet('/income', f), ed = useEditor('/income', q)
  return <><button className="btn justify-self-start" onClick={() => ed.set({ source: 'Salary', date: today(), notes: '' })}>Add income</button>
    <Filters v={f} set={set} fields={[['source', 'Source', 'text', [['', 'All'], ...SOURCES]], ['start', 'From', 'date'], ['end', 'To', 'date']]} />
    <Load q={q}>{d => <Table head={[['date', 'Date'], ['source', 'Source'], ['amount', 'Amount', money], ['notes', 'Notes']]} rows={d} edit={ed.set} remove={ed.remove} />}</Load>
    {ed.item && <Modal title="Income" close={() => ed.set(null)}><Form initial={ed.item} submit={ed.save} fields={[['source', 'Source', 'text', SOURCES], ['date', 'Date', 'date'], ['amount', 'Amount', 'number'], ['notes', 'Notes']]} /></Modal>}</>
}
const MONTH = [['year', 'Year', 'number'], ['month', 'Month', 'text', [...Array(12)].map((_, i) => [i + 1, i + 1])]]
export function Budgets() {
  const [f, set] = useState(ym()), q = useGet('/budgets', f), cats = useGet('/categories')
  const [edit, setEdit] = useState({ category_id: '', amount: '' })
  return <><Filters v={f} set={set} fields={MONTH} />
    <div className="card max-w-md"><Form key={JSON.stringify(edit)} initial={edit} label="Set budget" fields={[['category_id', 'Category', 'text', [['', 'Overall'], ...(cats.data || []).map(c => [c.id, c.name])]], ['amount', 'Amount', 'number']]}
      submit={async v => await act(() => api.put('/budgets', { year: +f.year, month: +f.month, category_id: v.category_id || null, amount: v.amount }), 'Budget saved') && q.reload()} /></div>
    <Load q={q}>{d => <><Usage list={d} /><Table head={[['name', 'Budget'], ['amount', 'Amount', money], ['remaining', 'Remaining', money]]} rows={d}
      edit={r => setEdit({ category_id: r.category_id || '', amount: r.amount })} remove={r => act(() => api.delete(`/budgets/${r.id}`), 'Deleted').then(q.reload)} /></>}</Load></>
}
export function Reports() {
  const [f, set] = useState({ type: 'monthly', date: today(), ...ym() })
  const q = useGet(`/reports/${f.type}`, f.type === 'weekly' ? { date: f.date } : f.type === 'yearly' ? { year: f.year } : { year: f.year, month: f.month })
  return <><Filters v={f} set={set} fields={[['type', 'Report', 'text', [['weekly', 'Weekly'], ['monthly', 'Monthly'], ['yearly', 'Yearly']]],
    ...(f.type === 'weekly' ? [['date', 'Week of', 'date']] : f.type === 'yearly' ? [MONTH[0]] : MONTH)]} />
    <Load q={q}>{d => { const items = [['Transactions', d.transactions], ['Total spent', money(d.total ?? d.total_expenses)], ['Highest category', d.highest_category || 'None'],
        ['Average per day', money(d.average_daily)], ...(f.type === 'monthly' ? [['Highest amount', money(d.highest_amount)], ['Change from last month', money(d.change)]] : [['Income', money(d.total_income)]])]
      return <><Cards items={items} /><Donut cats={d.by_category} />
        <button className="btn justify-self-start" onClick={() => act(async () => download(`spendwise-${f.type}-report.pdf`, (await api.get('/reports/pdf', { params: f, responseType: 'blob' })).data, 'application/pdf'), 'PDF downloaded')}>Download PDF</button>
        <button className="link justify-self-start" onClick={() => download(`spendwise-${f.type}-report.csv`, [...items, ...Object.entries(d.by_category)].map(r => r.map(x => `"${String(x).replace(/^[=+@]/, "'$&").replace(/"/g, '""')}"`).join(',')).join('\n'))}>Download CSV</button></> }}</Load></>
}
export function Csv() {
  const [f, set] = useState({ start: '', end: '' }), [result, setResult] = useState()
  const get = () => act(async () => download('expenses.csv', (await api.get('/csv/export', { params: Object.fromEntries(Object.entries(f).filter(([k, v]) => v && k !== 'page')), responseType: 'blob' })).data))
  const up = async e => { const file = e.target.files[0]; if (!file) return
    const body = new FormData(); body.append('file', file); e.target.value = ''
    await act(async () => { const r = (await api.post('/csv/import', body)).data; setResult(r); toast(`${r.imported} imported`) }) }
  return <><div className="card grid gap-3"><h2 className="font-semibold">Export (leave dates empty for all)</h2><Filters v={f} set={set} fields={[['start', 'From', 'date'], ['end', 'To', 'date']]} /><button className="btn justify-self-start" onClick={get}>Download CSV</button></div>
    <div className="card grid gap-3"><h2 className="font-semibold">Import</h2><input type="file" className="w-full min-w-0" accept=".csv" onChange={up} />
      {result && <div><p>{result.imported} imported, {result.duplicates_skipped} duplicates skipped, {result.errors.length} invalid</p>{result.errors.map(e => <p key={e.row} className="text-sm text-red-500">Row {e.row}: {e.error}</p>)}</div>}</div></>
}
export function Categories() {
  const q = useGet('/categories'), ed = useEditor('/categories', q)
  return <><button className="btn justify-self-start" onClick={() => ed.set({ name: '' })}>Add category</button>
    <Load q={q}>{d => <Table head={[['name', 'Name']]} rows={d} edit={ed.set} remove={ed.remove} />}</Load>
    {ed.item && <Modal title="Category" close={() => ed.set(null)}><Form initial={ed.item} submit={ed.save} fields={[['name', 'Category name']]} /></Modal>}</>
}
export function Profile() {
  const q = useGet('/me')
  const relogin = () => { token.clear(); location.href = '/login' }
  return <><Load q={q}>{d => <div className="card max-w-md"><Form initial={d} label="Save profile" fields={[['name', 'Name'], ['email', 'Email', 'email'],
      ['currency', 'Currency (amounts are not converted)', 'text', ['INR', 'USD', 'EUR', 'GBP'].map(c => [c, c])], ['password', 'Current password (only to change email)', 'password']]}
      submit={async v => await act(() => api.put('/me', v), 'Profile saved') && (v.email.toLowerCase() === d.email ? location.reload() : relogin())} /></div>}</Load>
    <div className="card max-w-md"><Form initial={{}} label="Change password" fields={[['old_password', 'Current password', 'password'], ['new_password', 'New password', 'password']]}
      submit={async v => await act(() => api.put('/me/password', v)) && relogin()} /></div></>
}
