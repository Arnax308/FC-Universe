import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { apiGet, qs, unwrap, useApi } from './lib/api'
import { ClubBackdrop, ThemeScope, Ticker } from './components/broadcast'
import LiquidGlass from './components/LiquidGlass'
import { ClubCrest } from './components/media'
import { BootScreen } from './components/Loading'
import { Icon } from './components/ui'
import ErrorBoundary from './components/ErrorBoundary'
import { byGame, gamePath } from './lib/format'

const NAV = [
  { to: '/', label: 'Universes', icon: 'public' },
  { to: '/career', label: 'Career', icon: 'sports' },
  { to: '/legacy', label: 'Legacy', icon: 'military_tech' },
  { to: '/hall-of-fame', label: 'Hall of fame', icon: 'stars' },
  { to: '/stats', label: 'Stats', icon: 'leaderboard' },
  { to: '/competitions', label: 'Fixtures', icon: 'event' },
  { to: '/scouting', label: 'Scouting', icon: 'person_search' },
  { to: '/players', label: 'Players', icon: 'directions_run' },
  { to: '/clubs', label: 'Clubs', icon: 'shield' },
  { to: '/transfers', label: 'Transfers', icon: 'swap_horiz' },
  { to: '/timeline', label: 'Timeline', icon: 'history' },
]

/** The menu's links, with a drop of glass that slides to the page you're on. */
function Menu({ upright, className, linkClass, children }) {
  const { pathname } = useLocation()
  const nav = useRef(null)
  const [drop, setDrop] = useState(null)
  useEffect(() => {
    const place = () => {
      const link = nav.current?.querySelector('[aria-current="page"]')
      setDrop(link ? { width: link.offsetWidth, height: link.offsetHeight, transform: `translate(${link.offsetLeft}px, ${link.offsetTop}px)` } : null)
      return link
    }
    const link = place()
    if (!upright && link) nav.current.scrollTo({ left: link.offsetLeft - (nav.current.clientWidth - link.offsetWidth) / 2, behavior: 'smooth' })
    const watch = new ResizeObserver(place) // labels change width when their font arrives
    watch.observe(nav.current)
    return () => watch.disconnect()
  }, [pathname, upright])
  return (
    <nav ref={nav} aria-label="Main" className={`relative flex ${className}`}>
      {drop && <span aria-hidden="true" className="glass-drop absolute left-0 top-0 rounded-[1.15rem]" style={drop} />}
      {NAV.map((n) => {
        const on = n.to === '/' ? /^\/($|careers|fc\/)/.test(pathname) : pathname === n.to || pathname.startsWith(`${n.to}/`)
        return (
          <Link key={n.to} to={n.to} aria-current={on ? 'page' : undefined} className={`relative rounded-[1.15rem] font-head uppercase transition-colors duration-300 ${linkClass} ${on ? 'text-club-ink' : 'text-chalk hover:bg-white/10'}`}>
            {children(n)}
          </Link>
        )
      })}
    </nav>
  )
}

function readStoredCareerId() {
  try {
    return localStorage.getItem('active_career_id')
  } catch {
    return null
  }
}

function storeCareer(career) {
  try {
    localStorage.setItem('active_career_id', career.id)
    // What the loading screen wears next time
    localStorage.setItem('last_club', JSON.stringify(career.team ? { club: career.team, season: career.current_season } : null))
  } catch {
    // storage unavailable (private mode) — selection just won't persist
  }
}

function readLastClub() {
  try {
    return JSON.parse(localStorage.getItem('last_club'))
  } catch {
    return null
  }
}

function Scoreboard({ career, summary }) {
  const rec = summary?.record
  return (
    <div className="flex min-w-0 items-stretch overflow-hidden rounded-xl">
      <div className="flex items-center gap-2 bg-club-1 px-3 text-club-ink">
        <ClubCrest club={career.team} gameId={career.team_id} name={career.team_name} className="h-7 w-7" />
        <span className="hidden truncate font-head text-lg font-black uppercase italic sm:inline">{career.team_name}</span>
      </div>
      <div className="flex items-center gap-3 bg-black/70 px-3 font-display text-lg tabular-nums">
        <span className="text-chalk-dim">{career.current_season}</span>
        {rec && (
          <span className="hidden items-center gap-1 md:flex" title="Current season record (all competitions)">
            <span className="text-pitch">{rec.wins}W</span>
            <span className="text-flood">{rec.draws}D</span>
            <span className="text-derby">{rec.losses}L</span>
          </span>
        )}
      </div>
    </div>
  )
}

function CareerSwitcher({ careers, career, onSelect }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return
    const onDoc = (e) => { if (!ref.current?.contains(e.target)) setOpen(false) }
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-10 items-center gap-2 rounded-xl px-3 font-head text-sm font-bold uppercase hover:bg-white/10"
      >
        <Icon name="swap_vert" className="text-lg text-flood" />
        <span className="hidden sm:inline">Switch</span>
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-5 w-72 [--glass-tint:.72]">
        <LiquidGlass radius={24} blur={14} />
        <ul role="listbox" aria-label="Choose career" className="relative max-h-[70vh] overflow-y-auto rounded-3xl py-2">
          {byGame(careers).flatMap(([game, list]) => [
            <li key={game} role="presentation" className="px-4 py-1.5"><Link to={gamePath(game)} onClick={() => setOpen(false)} className="label text-flood hover:underline">{game}</Link></li>,
            ...list.map((c) => (
            <li key={c.id} role="option" aria-selected={c.id === career?.id}>
              <button
                type="button"
                onClick={() => { onSelect(c); setOpen(false) }}
                className={`flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-white/5 ${c.id === career?.id ? 'bg-white/10' : ''}`}
              >
                <ClubCrest club={c.team} gameId={c.team_id} name={c.team_name} className="h-8 w-8" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-head text-lg font-extrabold uppercase italic leading-tight">{c.name}</span>
                  <span className="block truncate text-xs text-chalk-dim">
                    {c.manager_name} · {c.team_name}{c.save_exists === false ? ' · save deleted' : ''}
                  </span>
                </span>
                {c.is_preserved && <Icon name="all_inclusive" className="text-flood" />}
                {c.id === career?.id && <Icon name="check_circle" fill className="text-pitch" />}
              </button>
            </li>
            )),
          ])}
        </ul>
        </div>
      )}
    </div>
  )
}

// The floodlights get to come on once, when the app opens, while the page behind them loads
const LIGHTS_ON = 900 // ms
let booted = false

export default function Layout() {
  const [careers, setCareers] = useState(null)
  const [career, setCareer] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [importing, setImporting] = useState(null)
  const [summaryVersion, setSummaryVersion] = useState(0)
  const [lightsOn, setLightsOn] = useState(booted)
  const location = useLocation()

  useEffect(() => {
    booted = true
    const wait = setTimeout(() => setLightsOn(true), LIGHTS_ON)
    return () => clearTimeout(wait)
  }, [])

  const refreshCareers = useCallback((selectId = null) => {
    return apiGet('/careers')
      .then((body) => {
        const list = body.data || []
        setCareers(list)
        const wanted = selectId ?? readStoredCareerId()
        const tracked = list.filter((c) => c.is_tracked)
        const active = tracked.find((c) => String(c.id) === String(wanted)) || tracked[0] || null
        setCareer(active)
        if (active) storeCareer(active)
        setSummaryVersion((v) => v + 1)
        setLoadError(null)
      })
      .catch(setLoadError)
  }, [])

  useEffect(() => { refreshCareers() }, [refreshCareers])

  const selectCareer = (c) => {
    setCareer(c)
    storeCareer(c)
  }

  const summary = useApi(career ? `/careers/${career.id}/summary?v=${summaryVersion}` : null, { select: unwrap })
  const headlines = useApi(career ? `/careers/${career.id}/timeline${qs({ limit: 12, event_type: ['trophy', 'transfer', 'award', 'season_review', 'manager_move'] })}&v=${summaryVersion}` : null)

  const boot = (!careers || !lightsOn) && !loadError && <BootScreen last={readLastClub()} />
  if (boot && !careers) return <>{boot}{null}</> // the same place as below, so the lights don't start over

  const tickerItems = (headlines.data || []).map((e) => e.description)

  return (
    <>
    {boot}
    <ThemeScope club={career?.team} className="relative isolate min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded focus:bg-flood focus:px-4 focus:py-2 focus:text-night">Skip to content</a>

      <ClubBackdrop club={career?.team} />

      <aside className="fixed bottom-3 left-3 top-3 z-30 hidden w-60 flex-col lg:flex">
        <LiquidGlass radius={32} />
        <NavLink to="/" className="relative flex items-center gap-3 px-5 pb-4 pt-5">
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-chalk text-night">
            <Icon name="sports_soccer" fill className="text-3xl" />
          </span>
          <span className="font-display text-2xl uppercase leading-none">FC<br />Universe</span>
        </NavLink>

        <Menu upright className="min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto px-3 scrollbar-none" linkClass="flex items-center gap-3 px-4 py-2.5 text-lg font-extrabold italic">
          {(n) => <><Icon name={n.icon} className="text-2xl" />{n.label}</>}
        </Menu>

        {career && (
          <NavLink to={career.team ? `/clubs/${career.team.id}` : '/clubs'} className="relative m-3 flex items-center gap-3 rounded-[1.4rem] bg-night/55 p-3 transition hover:bg-night/75">
            <ClubCrest club={career.team} gameId={career.team_id} name="" className="h-12 w-12 shrink-0" />
            <span className="min-w-0">
              <span className="block truncate font-head text-lg font-black uppercase italic leading-tight">{career.team_name}</span>
              <span className="block truncate text-sm text-chalk-dim">{career.manager_name}</span>
            </span>
          </NavLink>
        )}
      </aside>

      <div className="relative lg:pl-[15.75rem]">
        <header className="sticky top-3 z-20 mx-3 mt-3">
          <LiquidGlass radius={22} blur={7} />
          <div className="relative flex items-center gap-3 p-2">
            <NavLink to="/" className="ml-1 flex items-center gap-2 lg:hidden" aria-label="FC Universe home">
              <Icon name="sports_soccer" fill className="text-3xl" />
            </NavLink>
            {career ? <Scoreboard career={career} summary={summary.data} /> : <span className="px-2 font-head text-xl font-black uppercase italic">No universe yet</span>}
            <div className="hidden min-w-0 flex-1 md:block"><Ticker items={tickerItems} /></div>
            <div className="ml-auto flex items-center gap-2">
              {importing && (
                <span className="hidden items-center gap-2 rounded-xl bg-flood px-3 py-2 font-head text-sm font-black uppercase text-night md:flex" role="status">
                  <Icon name="sync" className="animate-spin text-lg" /> {importing}
                </span>
              )}
              {careers?.some((c) => c.is_tracked) && <CareerSwitcher careers={careers.filter((c) => c.is_tracked)} career={career} onSelect={selectCareer} />}
            </div>
          </div>
          {importing && <div className="relative mx-5 h-1 overflow-hidden rounded-full bg-night-700"><div className="h-full w-1/3 animate-sweep bg-flood" /></div>}
        </header>

        <main id="main" className="mx-auto max-w-[1440px] px-4 pb-28 pt-6 sm:px-6 lg:pb-12">
          {loadError && <div className="mb-6 rounded-lg bg-derby px-4 py-3 font-semibold">Couldn’t reach the backend: {loadError.message}</div>}
          {/* keyed by route so navigating away from a crashed screen recovers */}
          <ErrorBoundary key={location.pathname}>
            <Outlet context={{ career, careers: careers || [], refreshCareers, selectCareer, setImporting, importing }} />
          </ErrorBoundary>
        </main>
      </div>

      {/* Phones: the same menu as a bar floating over the page */}
      <div className="fixed inset-x-3 bottom-3 z-30 lg:hidden">
        <LiquidGlass radius={28} blur={6} />
        <Menu className="gap-0.5 overflow-x-auto p-1.5 scrollbar-none" linkClass="flex min-w-[4.1rem] flex-1 flex-col items-center gap-0.5 whitespace-nowrap px-1 py-1.5 text-xs font-bold">
          {(n) => <><Icon name={n.icon} className="text-2xl" />{n.label}</>}
        </Menu>
      </div>
    </ThemeScope>
    </>
  )
}
