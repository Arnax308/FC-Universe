import { useEffect, useRef, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { competitionColors } from './lib/theme'
import { seasonLabel } from './lib/format'
import { ThemeScope } from './components/broadcast'
import { TrophyImage } from './components/media'
import { LeagueTable, MatchList, MatchPoster } from './components/matches'
import { Async, EmptyState, Icon, PillGroup, Tabs } from './components/ui'

const TYPES = [['mine', 'Yours'], ['continental', 'Europe'], ['cup', 'Cups'], ['league', 'Leagues']]
const short = (iso) => new Date(`${iso}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

/** The stage or matchday being played: the first with matches left, otherwise the last one. */
const current = (list) => list.find((s) => s.fixtures.some((f) => !f.status)) || list[list.length - 1]

function byMatchday(fixtures) {
  const days = new Map()
  fixtures.forEach((f) => {
    if (!days.has(f.matchday)) days.set(f.matchday, { id: f.matchday, fixtures: [] })
    days.get(f.matchday).fixtures.push(f)
  })
  return [...days.values()].sort((a, b) => a.id - b.id)
}

/** The match to put on the poster: your club's, otherwise the one between the best placed clubs. */
function headline(fixtures, clubId, tables) {
  const mine = fixtures.find((f) => f.home?.id === clubId || f.away?.id === clubId)
  if (mine || !tables.length) return mine || fixtures[0]
  const place = Object.fromEntries(tables.flatMap((t) => t.rows.map((r) => [r.club?.id, r.position])))
  const rank = (f) => (place[f.home?.id] || 99) + (place[f.away?.id] || 99)
  return [...fixtures].sort((a, b) => rank(a) - rank(b))[0]
}

function DaySwitch({ days, day, twoLegs, onPick }) {
  const at = days.indexOf(day)
  const from = day.fixtures[0].date, to = day.fixtures[day.fixtures.length - 1].date
  const step = (by, icon, label) => (
    <button type="button" aria-label={label} disabled={!days[at + by]} onClick={() => onPick(days[at + by].id)} className="flex h-12 w-12 items-center justify-center transition hover:bg-white/10 disabled:opacity-30">
      <Icon name={icon} className="text-3xl" />
    </button>
  )
  return (
    <div className="inline-flex items-center overflow-hidden rounded-xl bg-night-700">
      {step(-1, 'chevron_left', 'Earlier matches')}
      <div className="min-w-36 px-2 text-center" aria-live="polite">
        <span className="block font-head text-xl font-extrabold uppercase italic leading-none">{twoLegs ? (at ? 'Second leg' : 'First leg') : `Matchday ${day.id}`}</span>
        <span className="text-sm text-chalk-dim">{short(from)}{to !== from && ` – ${short(to)}`}</span>
      </div>
      {step(1, 'chevron_right', 'Later matches')}
    </div>
  )
}

function Stage({ stage, clubId, european }) {
  const [picked, setPicked] = useState(null)
  const days = byMatchday(stage.fixtures)
  const day = days.find((d) => d.id === picked) || current(days)
  const top = headline(day.fixtures, clubId, stage.tables)
  const others = day.fixtures.filter((f) => f !== top)
  return (
    <div className="space-y-6">
      {days.length > 1 && <DaySwitch days={days} day={day} twoLegs={!stage.tables.length && days.length === 2} onPick={setPicked} />}
      <MatchPoster f={top} />
      <div className={stage.tables.length ? 'grid grid-cols-[minmax(0,1fr)] gap-x-8 gap-y-6 2xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]' : ''}>
        {others.length > 0 && <div className="2xl:order-2"><MatchList fixtures={others} clubId={clubId} wide={!stage.tables.length} /></div>}
        {stage.tables.length > 0 && (
          <div className="space-y-6">
            {stage.tables.map((t) => (
              <div key={t.group}>
                {stage.tables.length > 1 && <h3 className="mb-2 text-xl">Group {t.group?.replace('G', '')}</h3>}
                <LeagueTable rows={t.rows} clubId={clubId} european={european} fixtures={stage.fixtures} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function Season({ careerId, competition, season, clubId, children }) {
  const state = useApi(`/careers/${careerId}/competitions/${competition.id}/fixtures${qs({ season })}`)
  const [picked, setPicked] = useState(null)
  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
        <div className="flex min-w-0 items-center gap-4 sm:gap-6">
          <TrophyImage src={competition.icon} name="" className="h-20 w-20 shrink-0 sm:h-28 sm:w-28" />
          <h1 className="min-w-0 text-balance font-display text-giant font-normal not-italic">{competition.name}</h1>
        </div>
        {children}
      </header>
      <Async state={state} loadingLabel="Making the draw">
        {(data) => {
          const stage = data.stages.find((s) => s.id === picked) || current(data.stages)
          return (
            <>
              {data.stages.length > 1 && <div className="mb-5"><Tabs label="Stage" value={stage.id} onChange={setPicked} tabs={data.stages.map((s) => ({ id: s.id, label: s.label }))} /></div>}
              <Stage key={stage.id} stage={stage} clubId={clubId} european={competition.type === 'continental'} />
            </>
          )
        }}
      </Async>
    </div>
  )
}

/** The trophy shelf: every competition of a kind, the one on screen lit up. */
function Shelf({ list, comp, onPick }) {
  const row = useRef(null)
  useEffect(() => {
    const on = row.current?.querySelector('[aria-pressed="true"]')
    if (on) row.current.scrollTo({ left: on.offsetLeft - (row.current.clientWidth - on.offsetWidth) / 2, behavior: 'smooth' })
  }, [comp.id, list.length])
  return (
    <div ref={row} className="relative flex gap-1 overflow-x-auto pb-1 pt-3">
      {list.map((c) => {
        const on = c.id === comp.id
        return (
          <button key={c.id} type="button" aria-pressed={on} onClick={() => onPick(c.id)} className={`group relative flex w-32 shrink-0 flex-col items-center gap-2 rounded-t-xl px-2 pt-2 text-center transition ${on ? 'bg-gradient-to-t from-club-1 to-club-1/0' : 'hover:bg-white/5'}`}>
            <TrophyImage src={c.icon} name="" className={`h-14 w-14 transition duration-300 group-hover:-translate-y-1 ${on ? '' : 'opacity-60 group-hover:opacity-100'}`} />
            <span className={`flex h-10 items-center font-head text-base font-bold uppercase leading-none ${on ? 'text-club-ink' : 'text-chalk-dim group-hover:text-chalk'}`}>{c.name}</span>
            <span aria-hidden="true" className={`absolute inset-x-0 bottom-0 h-0.5 ${on ? 'bg-chalk' : 'bg-white/15'}`} />
          </button>
        )
      })}
    </div>
  )
}

export default function Competitions() {
  const { career } = useOutletContext()
  const [season, setSeason] = useState(null)
  const [picked, setPicked] = useState(null)
  const [kind, setKind] = useState(null)
  const state = useApi(career ? `/careers/${career.id}/competitions${qs({ season })}` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <Async state={state} loadingLabel="Checking the calendar">
      {(data) => {
        if (!data.seasons.length) {
          return <EmptyState icon="calendar_month" title="No fixtures yet">Sync this universe’s save to bring in its fixtures, results and tables.</EmptyState>
        }
        const of = (type) => data.competitions.filter((c) => (type === 'mine' ? c.mine : c.type === type))
        const kinds = TYPES.filter(([type]) => of(type).length)
        const comp = data.competitions.find((c) => c.id === picked) || of('mine')[0] || data.competitions[0]
        const shown = kinds.some(([type]) => type === kind) ? kind : comp.mine ? 'mine' : comp.type
        return (
          <ThemeScope club={competitionColors(comp.name)}>
            <div className="mb-8">
              <Tabs label="Kind of competition" value={shown} onChange={(type) => { setKind(type); setPicked(of(type)[0].id) }} tabs={kinds.map(([id, label]) => ({ id, label }))} />
              <Shelf list={of(shown)} comp={comp} onPick={setPicked} />
            </div>
            <Season key={`${comp.id}-${data.season}`} careerId={career.id} competition={comp} season={data.season} clubId={data.my_club_id}>
              {data.seasons.length > 1
                ? <PillGroup label="Season" value={data.season} onChange={setSeason} options={data.seasons.map((y) => ({ value: y, label: seasonLabel(y) }))} />
                : <span className="num text-3xl text-chalk-dim">{data.season_label}</span>}
            </Season>
          </ThemeScope>
        )
      }}
    </Async>
  )
}
