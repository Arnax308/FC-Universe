import { useEffect, useRef, useState } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router-dom'
import { useApi } from './lib/api'
import { finish } from './lib/seasonCard'
import { ThemeScope } from './components/broadcast'
import { AwardCard } from './components/awards'
import CareerCard from './components/CareerCard'
import { DealRow } from './components/deals'
import Emblem from './components/Emblem'
import SeasonCard from './components/SeasonCard'
import { MostImproved } from './components/growth'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import { LeagueTable } from './components/matches'
import { Async, EmptyState, Icon, PositionChip, SectionBanner } from './components/ui'

const VERDICT = { won: 'bg-flood text-night', in: 'bg-pitch text-night', out: 'bg-night-600 text-chalk' }

/** The whole career from left to right, a shirt for every season at every club. */
function Seasons({ chapters, chosen, onPick }) {
  const row = useRef(null)
  useEffect(() => {
    const on = row.current?.querySelector('[aria-pressed="true"]')
    if (on) row.current.scrollTo({ left: on.offsetLeft - (row.current.clientWidth - on.offsetWidth) / 2, behavior: 'smooth' })
  }, [chosen])
  return (
    <div ref={row} className="drag-bar relative flex gap-2 overflow-x-auto pt-1">
      {[...chapters].reverse().map((c) => {
        const on = c.id === chosen
        return (
          <ThemeScope key={c.id} club={c.club} className="shrink-0">
            <button type="button" aria-pressed={on} onClick={() => onPick(c.id)} className={`group relative flex h-44 w-36 flex-col items-center justify-end overflow-hidden rounded-xl pb-3 text-center transition duration-300 ${on ? '' : 'opacity-75 hover:opacity-100'}`}>
              <span aria-hidden="true" className="stripes absolute inset-0" />
              <span aria-hidden="true" className="absolute inset-0 bg-[linear-gradient(to_top,rgb(var(--night)/.95)_25%,rgb(var(--night)/.45)_65%,rgb(var(--night)/.1))]" />
              <ClubCrest club={c.club} name="" className="relative mb-2 h-16 w-16 transition duration-300 group-hover:-translate-y-1" />
              <span className="num relative text-xl leading-tight">{c.season_label}</span>
              <span className="relative line-clamp-1 px-2 font-head font-bold uppercase leading-tight">{c.club.name}</span>
              {c.trophies.length > 0 && (
                <span className="absolute right-1.5 top-1.5 flex items-center gap-1 rounded-md bg-flood px-1.5 py-0.5 text-night">
                  <Icon name="trophy" fill className="text-base" /><span className="num text-base leading-none">{c.trophies.length}</span>
                  <span className="sr-only">trophies</span>
                </span>
              )}
              {on && <span aria-hidden="true" className="absolute inset-0 rounded-xl border-4 border-chalk" />}
            </button>
          </ThemeScope>
        )
      })}
    </div>
  )
}

function Hero({ c, action }) {
  const numbers = [['Played', c.matches], ['Won', c.wins], ['Drawn', c.draws], ['Lost', c.losses], ['Scored', c.goals_for], ['Conceded', c.goals_against]]
  return (
    <section className="relative overflow-hidden rounded-2xl bg-night-800">
      <div className="relative isolate flex min-h-72 flex-wrap items-end justify-between gap-6 overflow-hidden p-5 sm:min-h-80 sm:p-8">
        <div aria-hidden="true" className="stripes absolute inset-0 -z-10" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top_right,rgb(var(--night)/.95),rgb(var(--night)/calc(var(--shade,.15)+.45))_60%,rgb(var(--night)/var(--shade,.15)))]" />
        <Emblem club={c.club} facing="left" className="absolute -top-[12%] right-[4%] -z-10 h-[124%] w-1/2 text-white/30" />
        <div className="min-w-0">
          <ClubCrest club={c.club} name="" className="mb-4 h-20 w-20 sm:h-24 sm:w-24" />
          <h2 className="text-balance font-display text-giant font-normal not-italic [text-shadow:0_3px_14px_rgb(var(--night)/.8)]">
            <Link to={`/clubs/${c.club.id}`} className="hover:underline">{c.club.name}</Link> <span className="text-flood">{c.season_label}</span>
          </h2>
          <p className="mt-2 text-lg">{finish(c)}{c.joined_midseason && '. You took over mid-season'}</p>
          <div className="mt-5 min-h-12">{action}</div>
        </div>
        {c.trophies.length > 0 && (
          <ul className="flex flex-wrap gap-5">
            {c.trophies.map((t) => (
              <li key={t.name} className="flex w-28 flex-col items-center text-center">
                <TrophyImage src={t.icon} name="" className="h-28 w-28" />
                <span className="mt-2 font-head text-lg font-extrabold uppercase italic leading-none [text-shadow:0_2px_8px_rgb(var(--night))]">{t.name}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <dl className="grid grid-cols-3 border-t border-white/10 bg-black/40 text-center sm:grid-cols-6">
        {numbers.map(([k, v]) => (
          <div key={k} className="flex flex-col-reverse px-2 py-3">
            <dt className="text-sm text-chalk-dim">{k}</dt>
            <dd className="num text-4xl">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

const COLUMNS = [['appearances', 'Apps', 'Appearances'], ['goals', 'Goals', 'Goals'], ['assists', 'Assists', 'Assists'], ['clean_sheets', 'CS', 'Clean sheets'], ['yellow_cards', 'Yel', 'Yellow cards'], ['red_cards', 'Red', 'Red cards'], ['avg_rating', 'Rating', 'Average rating']]
const show = (key, v) => (v === null || v === undefined ? '–' : key === 'avg_rating' ? v.toFixed(2) : v)

function Squad({ squad }) {
  const [by, setBy] = useState('appearances')
  const rows = [...squad].sort((a, b) => (b[by] ?? -1) - (a[by] ?? -1) || (b.appearances || 0) - (a.appearances || 0))
  return (
    <div className="overflow-hidden rounded-2xl bg-night-800">
      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <thead className="bg-black/40 font-head text-base uppercase text-chalk-dim">
            <tr>
              <th scope="col" className="px-3 py-2">Player</th>
              {COLUMNS.map(([key, label, title]) => (
                <th key={key} scope="col" aria-sort={by === key ? 'descending' : undefined} className={key.endsWith('cards') ? 'hidden md:table-cell' : ''}>
                  <button type="button" title={`Sort by ${title.toLowerCase()}`} onClick={() => setBy(key)} className={`w-full px-2 py-2 text-right uppercase hover:text-chalk ${by === key ? 'text-flood' : ''}`}>{label}</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.player?.id} className="odd:bg-white/[.03] hover:bg-club-1/20">
                <td className="w-full max-w-0 py-1 pl-3 pr-2">
                  <Link to={`/players/${r.player?.id}`} className="flex min-w-40 items-center gap-2.5 hover:underline">
                    <PlayerFace gameId={r.player?.game_id} name="" className="h-10 w-10 shrink-0" />
                    <span className="truncate font-head text-lg font-bold uppercase leading-none">{r.player?.name}</span>
                    <PositionChip pos={r.player?.position} className="hidden sm:inline-flex" />
                  </Link>
                </td>
                {COLUMNS.map(([key]) => <td key={key} className={`num px-2 py-1 text-right text-lg ${by === key ? 'text-flood' : ''} ${key.endsWith('cards') ? 'hidden md:table-cell' : ''}`}>{show(key, r[key])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

/** Top scorer, provider and best rated, in the shirt of the day. */
function Standouts({ squad }) {
  const regular = 0.4 * Math.max(...squad.map((r) => r.appearances || 0))
  const best = (key, pool = squad) => pool.filter((r) => r[key]).sort((a, b) => b[key] - a[key])[0]
  const picks = [['Top scorer', 'goals', best('goals'), 'goals'], ['Most assists', 'assists', best('assists'), 'assists'], ['Best rated', 'avg_rating', best('avg_rating', squad.filter((r) => r.appearances >= regular)), 'average']]
  return (
    <ul className="grid gap-3 sm:grid-cols-3">
      {picks.filter(([, , r]) => r).map(([label, key, r, unit]) => (
        <li key={label}>
          <Link to={`/players/${r.player.id}`} className="group relative isolate flex h-44 items-end overflow-hidden rounded-2xl p-4">
            <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
            <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(100deg,rgb(var(--night)/.94)_30%,rgb(var(--night)/calc(var(--shade,.15)+.05)))]" />
            <PlayerFace gameId={r.player.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-40 w-40 !rounded-none transition duration-300 group-hover:scale-105" />
            <span className="min-w-0 max-w-[62%]">
              <span className="block text-sm">{label}</span>
              <span className="num block text-4xl text-flood">{show(key, r[key])} <span className="font-head text-base font-bold">{unit}</span></span>
              <span className="block font-head text-2xl font-extrabold uppercase italic leading-none">{r.player.name}</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

function CupRuns({ runs }) {
  return (
    <ul className="overflow-hidden rounded-2xl bg-night-800">
      {runs.map((r) => (
        <li key={r.name} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-white/5 px-4 py-3 last:border-0">
          <TrophyImage src={r.icon} name="" className="h-12 w-12 shrink-0" />
          <span className="min-w-0 flex-1">
            <span className="block font-head text-xl font-extrabold uppercase italic leading-tight">{r.name}</span>
            {r.played > 0 && <span className="text-sm text-chalk-dim">{r.wins} won, {r.draws} drawn, {r.losses} lost</span>}
          </span>
          <span className={`chip normal-case ${VERDICT[r.state]}`}>{r.verdict}</span>
        </li>
      ))}
    </ul>
  )
}

function Deals({ title, deals, careerId, color }) {
  const [all, setAll] = useState(false)
  if (!deals.length) return null
  return (
    <section>
      <SectionBanner title={title} color={color} right={<span className="num text-2xl text-chalk-dim">{deals.length}</span>} />
      <ul className="grid gap-2">{(all ? deals : deals.slice(0, 5)).map((d) => <DealRow key={d.id} deal={d} careerId={careerId} compact />)}</ul>
      {deals.length > 5 && <button type="button" onClick={() => setAll(!all)} className="mt-3 min-h-11 rounded-lg bg-night-700 px-4 font-head font-bold uppercase hover:bg-night-600">{all ? 'Show fewer' : `Show all ${deals.length}`}</button>}
    </section>
  )
}

function Chapter({ career, chapter }) {
  const careerId = career.id
  const state = useApi(`/careers/${careerId}/chapters/${chapter.year}/${chapter.club.id}`)
  return (
    <ThemeScope club={chapter.club} className="space-y-10">
      <Hero c={chapter} action={state.data && chapter.matches > 0 && <SeasonCard career={career} chapter={state.data} />} />
      <Async state={state} loadingLabel="Opening the archive">
        {(c) => (
          <>
            {c.squad.length > 0 ? (
              <section className="space-y-4">
                <SectionBanner title="Your squad" color="club" />
                <Standouts squad={c.squad} />
                <Squad squad={c.squad} />
                <p className="max-w-3xl text-sm text-chalk-dim">
                  {(c.joined_midseason || c.left_midseason) && 'These numbers cover the club’s whole season, not just your half of it. '}
                  {!c.is_current && 'For a finished FC 26 season, the game only keeps players who made a competition’s top 20. Sync during the season to keep everyone.'}
                </p>
              </section>
            ) : c.squad_then.length > 0 && (
              <section>
                <SectionBanner title="Your squad" color="club" />
                <p className="mb-4 max-w-3xl text-chalk-dim">This season was over before its stats were synced, and the game doesn’t keep them. These are the players whose transfer dates put them at the club back then.</p>
                <ul className="grid grid-cols-3 gap-3 sm:grid-cols-5 lg:grid-cols-8">
                  {c.squad_then.map((p) => (
                    <li key={p.id}>
                      <Link to={`/players/${p.id}`} className="group flex flex-col items-center text-center">
                        <span className="stripes-small flex h-20 w-20 items-end justify-center overflow-hidden rounded-full ring-2 ring-club-1"><PlayerFace gameId={p.game_id} name="" className="h-20 w-20 transition group-hover:scale-110" /></span>
                        <span className="mt-1.5 font-head text-base font-bold uppercase leading-none group-hover:underline">{p.name}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {c.is_current && <MostImproved careerId={careerId} clubId={c.club.id} />}

            {(c.table || c.cup_runs.length > 0) && (
              <div className={`grid grid-cols-[minmax(0,1fr)] gap-8 ${c.table && c.cup_runs.length ? 'xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]' : ''}`}>
                {c.table && (
                  <section>
                    <SectionBanner title="League table" color="club" />
                    <LeagueTable rows={c.table.rows} clubId={c.club.id} />
                    {c.table.final_positions_only && <p className="mt-2 text-sm text-chalk-dim">Only final positions: the season was over when this save was synced, and relegated clubs had already left the table.</p>}
                  </section>
                )}
                {c.cup_runs.length > 0 && <section><SectionBanner title="Cup runs" color="club" /><CupRuns runs={c.cup_runs} /></section>}
              </div>
            )}

            {c.awards.length > 0 && (
              <section>
                <SectionBanner title="Awards" color="flood" />
                <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{c.awards.map((a) => <AwardCard key={a.key} a={a} />)}</ul>
              </section>
            )}

            <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-2">
              <Deals title="Signed" deals={c.signings} careerId={careerId} color="pitch" />
              <Deals title="Left" deals={c.departures} careerId={careerId} color="derby" />
            </div>
          </>
        )}
      </Async>
    </ThemeScope>
  )
}

export default function Career() {
  const { career } = useOutletContext()
  const [params] = useSearchParams()
  const [picked, setPicked] = useState(params.get('season')) // links from the hall of fame name one
  const state = useApi(career ? `/careers/${career.id}/chapters` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <Async state={state} loadingLabel="Turning back the clock">
      {({ chapters, manager_name: manager }) => {
        if (!chapters.length) return <EmptyState icon="sports" title="Your career starts here">Play some matches, save and sync, and each season gets its own page.</EmptyState>
        const chapter = chapters.find((c) => c.id === picked) || chapters[0]
        const clubs = new Set(chapters.map((c) => c.club.id)).size, seasons = new Set(chapters.map((c) => c.year)).size
        return (
          <div className="space-y-8">
            <header className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h1 className="font-display text-giant font-normal not-italic">Career</h1>
                <p className="mt-2 text-lg text-chalk-dim">{manager}: {seasons} {seasons === 1 ? 'season' : 'seasons'} at {clubs} {clubs === 1 ? 'club' : 'clubs'}</p>
              </div>
              <CareerCard career={career} />
            </header>
            <Seasons chapters={chapters} chosen={chapter.id} onPick={setPicked} />
            <Chapter key={chapter.id} career={career} chapter={chapter} />
          </div>
        )
      }}
    </Async>
  )
}
