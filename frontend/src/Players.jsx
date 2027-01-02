import { useEffect, useState } from 'react'
import { Link, useNavigate, useOutletContext } from 'react-router-dom'
import { apiGet, qs } from './lib/api'
import { POSITION_GROUP, playerName } from './lib/format'
import { ThemeScope } from './components/broadcast'
import Emblem from './components/Emblem'
import SuggestBar from './components/SuggestBar'
import { Loader } from './components/Loading'
import { ClubCrest, PlayerFace } from './components/media'
import { EmptyState, ErrorState, Flag, Icon, Pick, PillGroup, PositionChip, SectionBanner, Tabs } from './components/ui'

const PAGE = 60
const POSITIONS = ['', 'GK', 'CB', 'LB', 'RB', 'CDM', 'CM', 'CAM', 'LM', 'RM', 'LW', 'RW', 'ST']
const LINES = [['gk', 'Goalkeepers', 'tangerine'], ['def', 'Defenders', 'cyan'], ['mid', 'Midfielders', 'pitch'], ['att', 'Attackers', 'derby']]

/** A player as a football sticker: in front of the club's shirt, in a white frame. */
function Sticker({ p }) {
  const grows = (p.potential || 0) - (p.overall || 0)
  return (
    <ThemeScope club={p.club}>
      <Link to={`/players/${p.id}`} className="group block rounded-lg bg-chalk p-1.5 text-night shadow-[0_12px_24px_-10px_rgb(0_0_0/.8)] transition duration-200 hover:-translate-y-1 hover:-rotate-1">
        <span className="relative isolate flex aspect-[5/6] items-end justify-center overflow-hidden rounded">
          <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
          <Emblem club={p.club} facing="right" className="absolute -left-[12%] top-[4%] -z-10 h-[92%] w-3/5 text-white/25" />
          <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top,rgb(var(--night)/.6),rgb(var(--night)/var(--shade,.15))_55%)]" />
          <PlayerFace gameId={p.game_id} name="" className="h-[82%] w-[98%] !rounded-none object-bottom text-7xl transition duration-300 group-hover:scale-105" />
          <span className="skew-plate absolute -left-1 top-2 bg-night py-1 pl-3.5 pr-3 text-chalk"><span className="unskew num block text-3xl leading-none">{p.overall ?? '–'}</span></span>
          <ClubCrest club={p.club} name="" className="absolute right-2 top-2 h-9 w-9" />
          {p.player_type === 'youth' && <span className="absolute bottom-2 left-2 rounded bg-pitch px-1.5 font-head text-sm font-bold">Academy</span>}
        </span>
        <span className="block px-1 pb-0.5 pt-1.5">
          <span className="block truncate font-head text-xl font-extrabold uppercase leading-tight group-hover:underline">{playerName(p)}</span>
          <span className="flex items-center gap-2 text-sm">
            <PositionChip pos={p.position} className="!px-1.5" />
            <Flag code={p.nation_code} title={p.nationality} className="h-3.5 w-5" />
            {p.age && <span>{p.age}</span>}
            {grows > 0 && <span className="ml-auto flex items-center font-semibold" title={`Potential ${p.potential}`}><Icon name="arrow_upward" className="text-base" /><span className="sr-only">Potential </span>{p.potential}</span>}
          </span>
        </span>
      </Link>
    </ThemeScope>
  )
}

const Stickers = ({ players }) => (
  <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 md:grid-cols-4 xl:grid-cols-6">{players.map((p) => <li key={p.id}><Sticker p={p} /></li>)}</ul>
)

export default function Players() {
  const { career } = useOutletContext()
  const navigate = useNavigate()
  const [scope, setScope] = useState('mine')
  const [gender, setGender] = useState(0)
  const [position, setPosition] = useState('')
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [pages, setPages] = useState(1)
  const [state, setState] = useState({ items: [], loading: true, error: null, done: false })
  const mine = scope === 'mine'

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  // Any filter change starts again from page 1
  useEffect(() => { setPages(1) }, [career?.id, scope, gender, position, debounced])

  useEffect(() => {
    if (!career) return
    const ctrl = new AbortController()
    setState((s) => ({ ...s, loading: true, error: null }))
    // A squad comes whole: it is shown line by line
    const limit = mine ? 200 : PAGE * pages
    const query = qs({ my_club: mine || null, gender: mine ? null : gender, position, search: debounced, limit })
    apiGet(`/careers/${career.id}/players${query}`, { signal: ctrl.signal })
      .then((items) => setState({ items, mine, loading: false, error: null, done: items.length < limit }))
      .catch((error) => { if (error.name !== 'AbortError') setState({ items: [], loading: false, error, done: true }) })
    return () => ctrl.abort()
  }, [career, mine, gender, position, debounced, pages])

  if (!career) return <EmptyState icon="public" title="No universe selected">Import or pick a career first.</EmptyState>

  const lines = LINES.map(([id, title, color]) => ({ id, title, color, players: state.items.filter((p) => (POSITION_GROUP[p.position] || 'mid') === id) })).filter((l) => l.players.length)
  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-balance font-display text-giant font-normal not-italic">{mine ? `${career.team_name} squad` : 'Every player'}</h1>
        <Tabs label="Which players" value={scope} onChange={setScope} tabs={[{ id: 'mine', label: 'Your squad', icon: 'shield' }, { id: 'all', label: 'Everyone', icon: 'public' }]} />
      </header>

      <div className="mb-8 flex flex-wrap items-center gap-x-5 gap-y-3">
        <div className="min-w-64 flex-1">
          <SuggestBar
            careerId={career.id}
            value={search}
            onChange={setSearch}
            onPick={(s) => navigate(s.type === 'player' ? `/players/${s.id}` : s.type === 'club' ? `/clubs/${s.id}` : `/scouting${qs({ [s.type]: s.id })}`)}
            label="Search players"
            placeholder="Find a player"
          />
        </div>
        <Pick label="Position" value={position} onChange={setPosition} options={POSITIONS.map((p) => [p, p || 'All'])} />
        {!mine && <PillGroup label="Gender" value={gender} onChange={setGender} options={[{ value: 0, label: 'Men' }, { value: 1, label: 'Women' }]} />}
        <Link to="/compare" className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-night-700 px-4 font-head text-lg font-bold uppercase transition hover:bg-night-600"><Icon name="compare_arrows" className="text-2xl text-flood" /> Compare two</Link>
      </div>

      {state.error ? <ErrorState error={state.error} /> : state.loading && !state.items.length ? <Loader label="Calling up the squad" /> : state.items.length === 0 ? (
        <EmptyState icon="person_search" title="No players found">{mine ? 'Try another position or name, or look through everyone.' : 'Try another position or name.'}</EmptyState>
      ) : (
        <div className={`transition-opacity ${state.loading ? 'opacity-60' : ''}`}>
          {state.mine ? (
            <div className="space-y-10">
              {lines.map((l) => (
                <section key={l.id}>
                  <SectionBanner title={l.title} color={l.color} />
                  <Stickers players={l.players} />
                </section>
              ))}
            </div>
          ) : <Stickers players={state.items} />}
          {!state.mine && !state.done && (
            <div className="mt-8 flex justify-center">
              <button type="button" disabled={state.loading} onClick={() => setPages((n) => n + 1)} className="skew-plate bg-club-1 px-8 py-3 text-club-ink transition hover:brightness-110 disabled:opacity-60">
                <span className="unskew block font-head text-xl font-extrabold uppercase italic">Show more</span>
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
