import { useMemo, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { useApi } from './lib/api'
import { ThemeScope } from './components/broadcast'
import Emblem from './components/Emblem'
import { ClubCrest, TrophyImage } from './components/media'
import Shelf from './components/Shelf'
import { Async, EmptyState, Icon, Tabs } from './components/ui'

const TOP_LEAGUES = ['England Premier League', 'Spain Primera División', 'Italy Serie A', 'Germany 1. Bundesliga', 'France Ligue 1']
// Where the game parks players without a club, and its made-up teams
const NOT_A_LEAGUE = /generics|free agents|youth squad/i
const isWomens = (c) => c.name.endsWith('(W)') || /women|frauen|femenina|wsl|nwsl/i.test(c.league)

/** A club as a strap of its own shirt. */
function ClubStrap({ club, mine, showLeague }) {
  return (
    <ThemeScope club={club}>
      <Link to={`/clubs/${club.id}`} className="group relative isolate flex h-24 items-center gap-3 overflow-hidden rounded-xl pl-3 pr-4 sm:gap-4 sm:pl-4 sm:pr-5">
        <span aria-hidden="true" className="stripes absolute inset-0 -z-20" />
        <Emblem club={club} facing="left" className="absolute -top-1/4 right-[16%] -z-20 h-[150%] w-2/5 text-white/25" />
        <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(100deg,rgb(var(--night)/.95)_25%,rgb(var(--night)/calc(var(--shade,.15)+.35))_65%,rgb(var(--night)/var(--shade,.15)))] transition-opacity duration-300 group-hover:opacity-80" />
        <ClubCrest club={club} name="" className="h-16 w-16 shrink-0 transition duration-300 group-hover:scale-110" />
        <span className="min-w-0 flex-1 [text-shadow:0_2px_8px_rgb(var(--night))]">
          <span className="line-clamp-2 font-head text-2xl font-extrabold uppercase italic leading-none group-hover:underline">{club.name}</span>
          <span className="mt-1.5 block truncate">{mine && <strong className="hidden text-flood sm:inline">Your club. </strong>}{showLeague ? club.league : [['Att', 'ack', club.attack_rating], ['Mid', 'field', club.midfield_rating], ['Def', 'ence', club.defense_rating]].map(([a, b, v]) => <span key={a} className="mr-2 text-sm sm:mr-3 sm:text-base">{a}<span className="hidden sm:inline">{b}</span> {v ?? '–'}</span>)}</span>
        </span>
        <span className="skew-plate bg-night px-4 py-2"><span className="unskew num block text-3xl leading-none" title="Team rating"><span className="sr-only">Team rating </span>{club.overall_rating ?? '–'}</span></span>
        {mine && <span aria-hidden="true" className="absolute inset-0 rounded-xl border-4 border-flood" />}
      </Link>
    </ThemeScope>
  )
}

const Straps = ({ clubs, myId, showLeague }) => (
  <ul className="grid grid-cols-[minmax(0,1fr)] gap-3 lg:grid-cols-2">{clubs.map((c) => <li key={c.id}><ClubStrap club={c} mine={c.id === myId} showLeague={showLeague} /></li>)}</ul>
)

function Leagues({ clubs, icons, career }) {
  const mine = clubs.find((c) => c.game_id === career.team?.game_id)
  const [women, setWomen] = useState(Boolean(mine && isWomens(mine)))
  const [picked, setPicked] = useState(mine?.league)
  const [search, setSearch] = useState('')
  const term = search.trim().toLowerCase()

  const leagues = useMemo(() => {
    const by = {}
    for (const c of clubs) if (c.league && !NOT_A_LEAGUE.test(c.league) && isWomens(c) === women) (by[c.league] ||= []).push(c)
    const best = (l) => Math.max(...by[l].map((c) => c.overall_rating || 0))
    const rank = (l) => (TOP_LEAGUES.includes(l) ? TOP_LEAGUES.indexOf(l) : /^(rest of world|international)/i.test(l) ? 99 : 50)
    return Object.keys(by)
      .sort((a, b) => rank(a) - rank(b) || best(b) - best(a))
      .map((name) => ({ id: name, name, icon: icons[name], clubs: by[name].sort((a, b) => (b.overall_rating || 0) - (a.overall_rating || 0)) }))
  }, [clubs, icons, women])

  const league = leagues.find((l) => l.id === picked) || leagues[0]
  const found = term ? leagues.flatMap((l) => l.clubs).filter((c) => c.name.toLowerCase().includes(term)).sort((a, b) => (b.overall_rating || 0) - (a.overall_rating || 0)) : null
  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-display text-giant font-normal not-italic">Clubs</h1>
        <Tabs label="Men or women" value={women ? 'women' : 'men'} onChange={(v) => setWomen(v === 'women')} tabs={[{ id: 'men', label: 'Men' }, { id: 'women', label: 'Women' }]} />
      </header>
      <label className="relative mb-4 block">
        <span className="sr-only">Search clubs</span>
        <Icon name="search" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-2xl text-chalk-dim" />
        <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Find a club in any league" className="min-h-11 w-full rounded-lg bg-night py-2 pl-11 pr-3 ring-1 ring-white/15 placeholder:text-chalk-dim" />
      </label>
      {found ? (
        found.length ? <Straps clubs={found.slice(0, 60)} myId={mine?.id} showLeague /> : <EmptyState icon="shield" title={`No clubs match “${search.trim()}”`} />
      ) : league ? (
        <>
          <Shelf list={leagues} chosen={league.id} onPick={setPicked} />
          <section className="mt-8">
            <header className="mb-4 flex items-center gap-4">
              <TrophyImage key={league.id} src={league.icon} name="" className="h-20 w-20 shrink-0" />
              <div>
                <h2 className="text-balance font-display text-4xl font-normal not-italic sm:text-5xl">{league.name}</h2>
                <p className="mt-1 text-chalk-dim">{league.clubs.length} clubs, the strongest first</p>
              </div>
            </header>
            <Straps clubs={league.clubs} myId={mine?.id} />
          </section>
        </>
      ) : <EmptyState icon="shield" title="No clubs here">This save has none of these clubs in a league.</EmptyState>}
    </div>
  )
}

export default function Clubs() {
  const { career } = useOutletContext()
  const clubs = useApi(career ? `/careers/${career.id}/clubs?limit=3000` : null)
  const leagues = useApi(career ? `/careers/${career.id}/leagues` : null)
  const icons = useMemo(() => Object.fromEntries((leagues.data || []).map((l) => [l.name, l.icon])), [leagues.data])
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return <Async state={clubs} loadingLabel="Walking out the tunnel">{(list) => <Leagues key={career.id} clubs={list} icons={icons} career={career} />}</Async>
}
