import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useOutletContext, useSearchParams } from 'react-router-dom'
import { apiGet, qs, useApi } from './lib/api'
import { formatGameDate, playerName } from './lib/format'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import { HonourChip, RoleChip, StarButton } from './components/players'
import SuggestBar from './components/SuggestBar'
import { EmptyState, ErrorState, Async, Flag, Icon, Loader, PageHeader, PillGroup, PositionChip, RatingBadge, Tabs } from './components/ui'

const PAGE = 30
const LISTS = ['nation', 'league', 'club', 'role', 'position', 'trophy']
const RANGES = [['age', 'Age', 15, 45, true], ['overall', 'Overall', 40, 99, true], ['potential', 'Potential', 40, 99, false]]
const NUMBERS = ['age_min', 'age_max', 'overall_min', 'overall_max', 'potential_min']
const SORTS = [['overall', 'Best now'], ['potential', 'Highest potential'], ['growth', 'Most room to grow'], ['youngest', 'Youngest']]

/** Button that opens a searchable list to tick several options in. */
function MultiPick({ label, icon, options, chosen, onToggle, render }) {
  const [open, setOpen] = useState(false)
  const [term, setTerm] = useState('')
  const box = useRef(null)
  useEffect(() => {
    if (!open) return
    const close = (e) => { if (e.type === 'keydown' ? e.key === 'Escape' : !box.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => { document.removeEventListener('pointerdown', close); document.removeEventListener('keydown', close) }
  }, [open])

  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  const shown = open ? options.filter((o) => plain(`${o.position || ''} ${o.label}`).includes(plain(term.trim()))).slice(0, 200) : []
  return (
    <div ref={box} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => { setOpen(!open); setTerm('') }}
        className={`flex min-h-11 items-center gap-2 rounded-lg px-3 font-head font-bold uppercase ring-1 transition hover:ring-white/40 ${chosen.length ? 'bg-flood/15 text-flood ring-flood/50' : 'bg-night ring-white/15'}`}
      >
        <Icon name={icon} className="text-xl" /> {label}
        {chosen.length > 0 && <span className="num rounded bg-flood px-1.5 text-night">{chosen.length}</span>}
        <Icon name={open ? 'expand_less' : 'expand_more'} className="text-chalk-dim" />
      </button>
      {open && (
        <div className="absolute left-0 z-30 mt-2 w-80 max-w-[calc(100vw-3.5rem)] overflow-hidden rounded-xl border-2 border-flood bg-night-800 shadow-2xl">
          <input
            autoFocus
            type="search"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            aria-label={`Find in ${label}`}
            placeholder={`Find in ${label.toLowerCase()}…`}
            className="w-full border-b border-white/10 bg-night px-4 py-3 placeholder:text-chalk-dim/60"
          />
          <ul className="max-h-72 overflow-y-auto py-1">
            {shown.map((o) => (
              <li key={o.id}>
                <label className="flex cursor-pointer items-center gap-3 px-4 py-2 hover:bg-white/5">
                  <input type="checkbox" checked={chosen.includes(String(o.id))} onChange={() => onToggle(String(o.id))} className="h-4 w-4 accent-[rgb(var(--flood))]" />
                  {render(o)}
                </label>
              </li>
            ))}
            {!shown.length && <li className="px-4 py-3 text-chalk-dim">No match.</li>}
          </ul>
        </div>
      )}
    </div>
  )
}

function NumberBox({ label, value, onCommit, min, max, placeholder }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const commit = () => { if (text !== value) onCommit(text === '' ? '' : String(Math.min(max, Math.max(min, Number(text))))) }
  return (
    <input
      type="number"
      inputMode="numeric"
      aria-label={label}
      value={text}
      min={min}
      max={max}
      placeholder={placeholder}
      onChange={(e) => setText(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === 'Enter' && commit()}
      className="num w-16 rounded-lg bg-night px-2 py-2 text-center text-lg ring-1 ring-white/15 placeholder:text-chalk-dim/50"
    />
  )
}

function FilterChip({ children, onRemove, name, action }) {
  return (
    <span className="inline-flex min-h-9 items-center gap-2 rounded-lg bg-night-700 pl-3 font-semibold ring-1 ring-white/15">
      {children}
      {action}
      <button type="button" onClick={onRemove} aria-label={`Remove ${name}`} className="flex h-9 w-9 items-center justify-center rounded-r-lg text-chalk-dim hover:bg-white/10 hover:text-chalk">
        <Icon name="close" className="text-lg" />
      </button>
    </span>
  )
}

function ScoutRow({ p, careerId, children }) {
  const move = p.on_loan ? `On loan from ${p.previous_club?.name}` : p.previous_club ? `From ${p.previous_club.name}` : null
  return (
    <li className="panel relative transition hover:border-white/30">
      <StarButton careerId={careerId} player={p} name={playerName(p)} starred={p.shortlisted} className="absolute right-2 top-2 md:top-1/2 md:-translate-y-1/2" />
      <Link to={`/players/${p.id}`} className="grid gap-x-5 gap-y-3 p-4 pr-14 md:grid-cols-[minmax(0,1fr)_minmax(0,15rem)] md:items-center md:pr-16">
        <div className="flex min-w-0 items-center gap-3">
          <PlayerFace gameId={p.game_id} name="" className="h-14 w-14 shrink-0" />
          <div className="min-w-0 flex-1">
            <div className="truncate font-head text-xl font-extrabold uppercase italic leading-tight">{playerName(p)}</div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-chalk-dim">
              <PositionChip pos={p.position} />
              <Flag code={p.nation_code} title={p.nationality} className="h-3.5 w-5" />
              <span>{p.age ? `${p.age} yrs` : 'Age unknown'}</span>
              {p.secondary_positions && <span>also {p.secondary_positions}</span>}
            </div>
          </div>
          <div className="flex shrink-0 gap-1.5 text-center">
            <div><RatingBadge value={p.overall} label="Overall" /><div className="label mt-1">OVR</div></div>
            <div><RatingBadge value={p.potential} label="Potential" /><div className="label mt-1">POT</div></div>
          </div>
        </div>
        <div className="flex min-w-0 items-center gap-3">
          <ClubCrest club={p.club} name={p.club?.name || 'Free agent'} className="h-9 w-9 shrink-0" />
          <div className="min-w-0">
            <div className="truncate font-semibold">{p.club?.name || 'Free agent'}</div>
            {move && <div className="truncate text-sm text-chalk-dim">{move}{p.joined_year && !p.on_loan ? `, ${p.joined_year}` : ''}</div>}
          </div>
        </div>
        <div className="min-w-0 space-y-2 md:col-span-2">
          {p.roles.length > 0 && <div className="flex flex-wrap gap-1.5">{p.roles.map((r) => <RoleChip key={r.id} role={r} />)}</div>}
          {p.honours.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              {p.honours.map((h) => <HonourChip key={h.title} honour={h} />)}
              {p.honours_total > 0 && <span className="text-sm text-chalk-dim">{p.honours_total} in all</span>}
            </div>
          )}
          {children}
        </div>
      </Link>
    </li>
  )
}

function Change({ label, by }) {
  if (!by) return null
  return <span className={`num text-lg ${by > 0 ? 'text-pitch' : 'text-derby'}`}>{by > 0 ? '+' : '−'}{Math.abs(by)} <span className="font-body text-sm text-chalk-dim">{label}</span></span>
}

/** What happened to a starred player: rating and club after each sync that changed them, and titles. */
function SinceStarred({ p }) {
  const from = p.since ? formatGameDate(p.since) : p.season_label
  if (p.history.length < 2 && !p.won_since.length) {
    return <p className="border-t border-white/10 pt-3 text-chalk-dim">No change since {from ? `you starred them (${from})` : 'you starred them'}.</p>
  }
  return (
    <div className="space-y-2 border-t border-white/10 pt-3">
      <p className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span className="text-chalk-dim">Since {from || 'you starred them'}</span>
        <Change label="overall" by={p.overall_change} /><Change label="potential" by={p.potential_change} />
      </p>
      {p.history.length > 1 && (
        <ol className="space-y-1">
          {p.history.map((h, i) => {
            const before = p.history[i - 1]
            const moved = before && before.club_id !== h.club_id
            return (
              <li key={i} className="grid grid-cols-[5.75rem_3.25rem_minmax(0,1fr)] items-center gap-2 text-sm sm:grid-cols-[7rem_4.5rem_minmax(0,1fr)]">
                <span className="text-chalk-dim">{h.date ? formatGameDate(h.date) : 'Starred'}</span>
                <span><strong className="num text-base">{h.overall}</strong> <span className="text-chalk-dim">/ {h.potential}</span></span>
                <span className={`flex min-w-0 items-center gap-2 ${moved ? 'font-semibold text-flood' : 'text-chalk-dim'}`}>
                  <ClubCrest club={h.club} name={h.club?.name || 'Free agent'} className="h-5 w-5 shrink-0" />
                  <span className="min-w-0">{moved && 'Moved to '}{h.club?.name || 'Free agent'}</span>
                </span>
              </li>
            )
          })}
        </ol>
      )}
      {p.won_since.length > 0 && <div className="flex flex-wrap items-center gap-1.5"><span className="text-sm text-chalk-dim">Won since:</span>{p.won_since.map((h) => <HonourChip key={h.title} honour={h} />)}</div>}
    </div>
  )
}

function Shortlist({ careerId }) {
  const state = useApi(`/careers/${careerId}/shortlist`)
  return (
    <Async state={state} loadingLabel="Opening your shortlist">
      {({ players }) => players.length ? (
        <>
          <p className="mb-3 text-chalk-dim">Ratings are overall / potential. Every sync adds a line for each player whose rating or club changed.</p>
          <ul className="space-y-3">{players.map((p) => <ScoutRow key={p.id} p={p} careerId={careerId}><SinceStarred p={p} /></ScoutRow>)}</ul>
        </>
      ) : <EmptyState icon="star" title="Nobody on your shortlist">Star a player in the search or on their page. After each sync you’ll see here how their rating, club and trophies changed.</EmptyState>}
    </Async>
  )
}

export default function Scouting() {
  const { career } = useOutletContext()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState('')
  const [pages, setPages] = useState(1)
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const options = useApi(career ? `/careers/${career.id}/scout/options` : null)

  const filters = useMemo(() => {
    const f = { q: params.get('q') || '', sort: params.get('sort') || 'overall', gender: params.get('gender') ?? '0' }
    LISTS.forEach((k) => { f[k] = params.getAll(k) })
    NUMBERS.forEach((k) => { f[k] = params.get(k) || '' })
    return f
  }, [params])
  const query = qs({ ...filters, gender: filters.gender === 'all' ? null : filters.gender })
  useEffect(() => { setPages(1) }, [query, career?.id])

  useEffect(() => {
    if (!career) return
    const ctrl = new AbortController()
    setState((s) => ({ ...s, loading: true, error: null }))
    apiGet(`/careers/${career.id}/scout${query}${query ? '&' : '?'}limit=${Math.min(PAGE * pages, 100)}`, { signal: ctrl.signal })
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((error) => { if (error.name !== 'AbortError') setState({ data: null, loading: false, error }) })
    return () => ctrl.abort()
  }, [career, query, pages])

  const view = params.get('view') === 'shortlist' ? 'shortlist' : 'search'

  if (!career) return <EmptyState icon="public" title="No universe selected">Import or pick a career first.</EmptyState>

  const change = (edit) => setParams((prev) => {
    const next = new URLSearchParams(prev)
    edit(next)
    return next
  }, { replace: true })
  const set = (key, value) => change((p) => (value === '' ? p.delete(key) : p.set(key, value)))
  const toggle = (key, id) => change((p) => {
    const kept = p.getAll(key).filter((v) => v !== id)
    if (kept.length === p.getAll(key).length) kept.push(id)
    p.delete(key)
    kept.forEach((v) => p.append(key, v))
  })
  const add = (key, id) => { if (!filters[key].includes(id)) toggle(key, id) }

  const onPick = (s) => {
    setText('')
    if (s.type === 'player') navigate(`/players/${s.id}`)
    else add(s.type, String(s.id))
  }
  const onSubmit = (typed) => { set('q', typed); setText('') }

  const o = options.data || { nations: [], leagues: [], clubs: [], roles: [], trophies: [], positions: [] }
  const find = (list, id) => list.find((x) => String(x.id) === id)
  const chips = [
    ...(filters.q ? [{ key: 'q', id: filters.q, name: filters.q, body: <><Icon name="search" className="text-lg text-chalk-dim" /> “{filters.q}”</>, remove: () => set('q', '') }] : []),
    ...filters.position.map((id) => ({ key: 'position', id, name: id, body: <PositionChip pos={id} /> })),
    ...filters.role.map((id) => {
      const best = Number(id) > 100
      const role = find(o.roles, String(Number(id) % 100))
      const other = String(best ? Number(id) - 100 : Number(id) + 100)
      return {
        key: 'role', id, name: role?.label || 'role',
        body: <><PositionChip pos={role?.position} /> {role?.label}</>,
        action: (
          <button
            type="button"
            title={best ? 'Only Role++ players. Click to allow Role+ too.' : 'Role+ and Role++ players. Click for Role++ only.'}
            onClick={() => change((p) => { const all = p.getAll('role'); p.delete('role'); [...new Set(all.map((v) => (v === id ? other : v)))].forEach((v) => p.append('role', v)) })}
            className={`rounded px-2 py-0.5 font-head font-extrabold ${best ? 'bg-pitch text-night' : 'bg-white/15'}`}
          >{best ? '++ only' : '+ or ++'}</button>
        ),
      }
    }),
    ...filters.nation.map((id) => ({ key: 'nation', id, name: id, body: <><Flag code={find(o.nations, id)?.nation_code} className="h-3.5 w-5" /> {id}</> })),
    ...filters.league.map((id) => ({ key: 'league', id, name: id, body: <><Icon name="emoji_events" className="text-lg text-chalk-dim" /> {id}</> })),
    ...filters.club.map((id) => {
      const club = find(o.clubs, id)
      return { key: 'club', id, name: club?.label || 'club', body: <><ClubCrest gameId={club?.game_id} name={club?.label} className="h-6 w-6" /> {club?.label}</> }
    }),
    ...filters.trophy.map((id) => ({ key: 'trophy', id, name: id, body: <><TrophyImage src={find(o.trophies, id)?.icon} name="" className="h-6 w-6 !text-xl" /> {id} winner</> })),
  ]
  const ranged = NUMBERS.some((k) => filters[k])
  const { data } = state

  return (
    <div>
      <PageHeader kicker="Find your next signing" title="Scouting" accent="cyan" />
      <Tabs label="Scouting views" value={view} onChange={(v) => set('view', v === 'search' ? '' : v)}
        tabs={[{ id: 'search', label: 'Search', icon: 'person_search' }, { id: 'shortlist', label: 'Shortlist', icon: 'star' }]} />
      <div className="mt-6">{view === 'shortlist' ? <Shortlist key={career.id} careerId={career.id} /> : <>

      <section aria-label="Filters" className="panel relative z-10 mb-6 space-y-4 p-4">
        <SuggestBar
          size="lg"
          careerId={career.id}
          value={text}
          onChange={setText}
          onPick={onPick}
          onSubmit={onSubmit}
          label="Scout by name, role, country, club, league or trophy"
          placeholder="Name, role, country, club, league or trophy"
        />

        <div className="flex flex-wrap items-center gap-2">
          <MultiPick label="Nationality" icon="flag" options={o.nations} chosen={filters.nation} onToggle={(id) => toggle('nation', id)}
            render={(x) => <><Flag code={x.nation_code} className="h-4 w-6" /><span className="flex-1">{x.label}</span><span className="text-sm text-chalk-dim">{x.count.toLocaleString()}</span></>} />
          <MultiPick label="League" icon="emoji_events" options={o.leagues} chosen={filters.league} onToggle={(id) => toggle('league', id)} render={(x) => <span>{x.label}</span>} />
          <MultiPick label="Club" icon="shield" options={o.clubs} chosen={filters.club} onToggle={(id) => toggle('club', id)}
            render={(x) => <><ClubCrest gameId={x.game_id} name={x.label} className="h-6 w-6" /><span>{x.label}</span></>} />
          <MultiPick label="Role" icon="strategy" options={o.roles} chosen={filters.role.map((id) => String(Number(id) % 100))}
            onToggle={(id) => { const best = String(Number(id) + 100); toggle('role', filters.role.includes(best) ? best : id) }}
            render={(x) => <><PositionChip pos={x.position} className="w-12 justify-center" /><span>{x.label}</span></>} />
          <MultiPick label="Trophies won" icon="trophy" options={o.trophies} chosen={filters.trophy} onToggle={(id) => toggle('trophy', id)}
            render={(x) => <><TrophyImage src={x.icon} name="" className="h-6 w-6 !text-xl" /><span className="flex-1">{x.label}</span><span className="text-sm text-chalk-dim">{x.count}</span></>} />
        </div>

        <div className="flex flex-wrap gap-1" role="group" aria-label="Positions">
          {o.positions.map((x) => {
            const on = filters.position.includes(x.id)
            return (
              <button key={x.id} type="button" aria-pressed={on} title={x.label} onClick={() => toggle('position', x.id)}
                className={`min-h-9 min-w-12 rounded-md px-2 font-head font-bold ring-1 transition ${on ? 'bg-flood text-night ring-flood' : 'bg-night text-chalk-dim ring-white/15 hover:text-chalk'}`}>{x.id}</button>
            )
          })}
        </div>

        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          {RANGES.map(([key, label, min, max, both]) => (
            <div key={key} className="flex items-center gap-2">
              <span className="label">{label}{both ? '' : ' from'}</span>
              <NumberBox label={`${label} from`} placeholder="min" min={min} max={max} value={filters[`${key}_min`]} onCommit={(v) => set(`${key}_min`, v)} />
              {both && <><span className="text-chalk-dim">to</span><NumberBox label={`${label} to`} placeholder="max" min={min} max={max} value={filters[`${key}_max`]} onCommit={(v) => set(`${key}_max`, v)} /></>}
            </div>
          ))}
          <PillGroup label="Gender" value={filters.gender} onChange={(v) => set('gender', v === '0' ? '' : v)}
            options={[{ value: '0', label: 'Men' }, { value: '1', label: 'Women' }, { value: 'all', label: 'Both' }]} />
        </div>

        {(chips.length > 0 || ranged) && (
          <div className="flex flex-wrap items-center gap-2 border-t border-white/10 pt-4">
            {chips.map((c) => <FilterChip key={`${c.key}-${c.id}`} name={c.name} action={c.action} onRemove={c.remove || (() => toggle(c.key, c.id))}>{c.body}</FilterChip>)}
            <button type="button" onClick={() => setParams({}, { replace: true })} className="min-h-9 px-2 font-head font-bold uppercase text-cyan hover:underline">Clear all</button>
          </div>
        )}
      </section>

      {options.error && <ErrorState error={options.error} />}
      {state.error ? <ErrorState error={state.error} /> : !data ? <Loader label="Scouting" /> : (
        <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <p role="status" className="text-lg">
              <strong className="num text-2xl text-cyan">{data.total.toLocaleString()}</strong> player{data.total === 1 ? '' : 's'}
              {data.corrected && <span className="text-chalk-dim"> for <strong className="text-chalk">{data.corrected}</strong></span>}
            </p>
            <label className="flex items-center gap-2">
              <span className="label">Sort</span>
              <select value={filters.sort} onChange={(e) => set('sort', e.target.value === 'overall' ? '' : e.target.value)} className="min-h-11 rounded-lg bg-night px-3 font-head font-bold uppercase ring-1 ring-white/15">
                {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </label>
          </div>
          {data.total === 0 ? (
            <EmptyState icon="person_search" title="No player fits all of that">Remove a filter, or widen the age or rating range.</EmptyState>
          ) : (
            <>
              <ul className={`space-y-3 transition-opacity ${state.loading ? 'opacity-60' : ''}`}>{data.players.map((p) => <ScoutRow key={p.id} p={p} careerId={career.id} />)}</ul>
              <p className="mt-4 text-sm text-chalk-dim">Filled honours were won in this career. Outlined ones were won in real life before it began (source: Wikipedia, CC BY-SA 4.0; smaller cups can be missing).</p>
              {data.players.length < Math.min(data.total, 100) && (
                <div className="mt-6 flex justify-center">
                  <button type="button" disabled={state.loading} onClick={() => setPages((n) => n + 1)} className="skew-plate bg-flood px-8 py-3 text-night disabled:opacity-60">
                    <span className="unskew block font-head text-xl font-black uppercase italic">{state.loading ? 'Loading…' : 'Load more'}</span>
                  </button>
                </div>
              )}
              {data.total > 100 && data.players.length >= 100 && <p className="mt-6 text-center text-chalk-dim">Showing the first 100. Add a filter to narrow it down.</p>}
            </>
          )}
        </>
      )}
      </>}</div>
    </div>
  )
}
