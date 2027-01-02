import { Link, useOutletContext } from 'react-router-dom'
import { unwrap, useApi } from './lib/api'
import { formatFee, ordinal } from './lib/format'
import { ThemeScope } from './components/broadcast'
import CareerCard from './components/CareerCard'
import Emblem from './components/Emblem'
import { ClubCrest, TrophyImage } from './components/media'
import { Async, EmptyState, SectionBanner } from './components/ui'

const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

/** Wins, draws and losses as one bar, each part as long as its share. */
function WdlBar({ w, d, l, big }) {
  const parts = [[w, 'won', 'bg-pitch text-night'], [d, 'drawn', 'bg-flood text-night'], [l, 'lost', 'bg-derby']]
  return (
    <div className={`flex overflow-hidden ${big ? 'h-12' : 'h-8 rounded'}`} role="img" aria-label={`${w} won, ${d} drawn, ${l} lost`}>
      {parts.filter(([n]) => n > 0).map(([n, label, color]) => (
        <span key={label} className={`flex min-w-9 items-center justify-center gap-1.5 overflow-hidden ${color}`} style={{ flexGrow: n, flexBasis: 0 }}>
          <span className={`num ${big ? 'text-2xl sm:text-3xl' : 'text-lg'}`}>{n}</span>{big && <span className="hidden font-head text-lg font-bold uppercase sm:inline">{label}</span>}
        </span>
      ))}
    </div>
  )
}

/** League finish per season — lower is better, so the chart is drawn upside down. */
function FinishChart({ seasons }) {
  // Seasons with no matches carry a placeholder position in the save, so skip them
  const pts = seasons.filter((s) => s.table_position && s.matches > 0)
  if (pts.length < 1) return <p className="text-chalk-dim">League finishes appear once a season has been played.</p>
  const maxPos = Math.max(20, ...pts.map((s) => s.table_position))
  const w = 560, h = 360, pad = 34
  const x = (i) => pad + (pts.length === 1 ? (w - pad * 2) / 2 : (i * (w - pad * 2)) / (pts.length - 1))
  const y = (p) => pad + ((p - 1) * (h - pad * 2)) / (maxPos - 1)
  const color = (p) => (p === 1 ? 'rgb(var(--flood))' : p <= 4 ? 'rgb(var(--cyan))' : p >= maxPos - 2 ? 'rgb(var(--derby))' : 'rgb(var(--chalk))')
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label={pts.map((s) => `${s.season_label}: ${ordinal(s.table_position)}`).join(', ')}>
      <rect x={pad} y={y(1) - 10} width={w - pad * 2} height={y(4) - y(1) + 20} fill="rgb(var(--cyan) / .08)" />
      {[1, 5, 10, 15, 20].filter((p) => p <= maxPos).map((p) => (
        <g key={p}>
          <line x1={pad} x2={w - pad} y1={y(p)} y2={y(p)} stroke="rgb(255 255 255 / .08)" />
          <text x={pad - 8} y={y(p) + 4} textAnchor="end" fontFamily="Anton" fontSize="12" fill="rgb(var(--chalk-dim))">{p}</text>
        </g>
      ))}
      <polyline points={pts.map((s, i) => `${x(i)},${y(s.table_position)}`).join(' ')} fill="none" stroke="rgb(var(--club-1))" strokeWidth="4" strokeLinejoin="round" />
      {pts.map((s, i) => (
        <g key={`${s.year}-${i}`}>
          <circle cx={x(i)} cy={y(s.table_position)} r="11" fill={color(s.table_position)} stroke="rgb(var(--night))" strokeWidth="3" />
          <text x={x(i)} y={y(s.table_position) + 4} textAnchor="middle" fontFamily="Anton" fontSize="11" fill="rgb(var(--night))">{s.table_position}</text>
          <text x={x(i)} y={h - 6} textAnchor="middle" fontFamily="Barlow Condensed" fontWeight="800" fontSize="13" fill="rgb(var(--chalk-dim))">{s.season_label}</text>
        </g>
      ))}
    </svg>
  )
}

function Hero({ data, career }) {
  const clubs = new Set(data.club_journey.map((t) => t.club_game_id))
  const [won, drawn, lost] = ['total_wins', 'total_draws', 'total_losses'].map((k) => data.club_journey.reduce((n, t) => n + t[k], 0))
  return (
    <section className="mb-10 overflow-hidden rounded-2xl bg-night-800">
      <div className="relative isolate flex min-h-72 flex-wrap items-end justify-between gap-6 overflow-hidden p-5 sm:min-h-80 sm:p-8">
        <div aria-hidden="true" className="stripes absolute inset-0 -z-10" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top_right,rgb(var(--night)/.95),rgb(var(--night)/calc(var(--shade,.15)+.45))_60%,rgb(var(--night)/var(--shade,.15)))]" />
        <Emblem club={data.team} facing="left" className="absolute -top-[12%] right-[4%] -z-10 h-[124%] w-1/2 text-white/30" />
        <div className="min-w-0">
          <ClubCrest club={data.team} name="" className="mb-4 h-20 w-20 sm:h-24 sm:w-24" />
          <h1 className="text-balance font-display text-giant font-normal not-italic [text-shadow:0_3px_14px_rgb(var(--night)/.8)]">{data.manager_name}</h1>
          <p className="mt-2 max-w-xl text-lg">
            {clubs.size > 1 ? `Now at ${data.team_name}, the ${ordinal(clubs.size)} club of a career that began in ${data.career_start}` : `${data.team_name} manager since ${data.career_start}`}. {plural(data.total_seasons, 'season')}, {data.total_trophies ? plural(data.total_trophies, 'trophy', 'trophies') : 'no trophies yet'}.
          </p>
          <div className="mt-5 min-h-12"><CareerCard career={career} /></div>
        </div>
      </div>
      {data.career_matches > 0 && (
        <>
          <WdlBar big w={won} d={drawn} l={lost} />
          <p className="px-5 py-3 text-lg sm:px-8">{plural(data.career_matches, 'match', 'matches')} in charge, {data.career_win_pct}% of them won.</p>
        </>
      )}
    </section>
  )
}

/** Every trophy won, standing on shelves: one place per competition, a cup for each time. */
function Cabinet({ trophies }) {
  const kinds = new Map()
  for (const t of trophies) {
    if (!kinds.has(t.name)) kinds.set(t.name, { name: t.name, icon: t.icon, wins: [] })
    kinds.get(t.name).wins.push(t)
  }
  const list = [...kinds.values()].sort((a, b) => b.wins.length - a.wins.length)
  return (
    <ul className="flex flex-wrap overflow-hidden rounded-2xl bg-[linear-gradient(to_bottom,rgb(var(--night-700)),rgb(var(--night-800)))] pt-6">
      {list.map((k) => (
        <li key={k.name} className="flex min-w-0 flex-[1_1_11rem] flex-col items-center">
          <span className="flex h-36 w-full items-end justify-center px-3">
            {k.wins.slice(0, 4).map((w, i) => <TrophyImage key={i} src={k.icon} name="" className={`relative h-32 min-w-0 max-w-32 ${i ? '-ml-14' : ''}`} />)}
          </span>
          <span aria-hidden="true" className="h-3 w-full border-t-2 border-white/40 bg-night-600 shadow-[0_10px_18px_rgb(0_0_0/.5)]" />
          <span className="flex w-full flex-col items-center px-3 pb-7 pt-4 text-center">
            <span className="text-balance font-head text-xl font-extrabold uppercase italic leading-none">{k.wins.length > 1 && <span className="text-flood">{k.wins.length}× </span>}{k.name}</span>
            <span className="mt-2 flex flex-wrap justify-center gap-x-3 gap-y-1">
              {k.wins.map((w, i) => <span key={i} className="flex items-center gap-1.5"><ClubCrest club={w.club} className="h-5 w-5" />{w.season_label}</span>)}
            </span>
          </span>
        </li>
      ))}
    </ul>
  )
}

function Journey({ journey }) {
  return (
    <ol className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,18rem),1fr))] gap-4">
      {journey.map((t, i) => (
        <li key={`${t.club_game_id}-${i}`}>
          <ThemeScope club={t.club} className="h-full">
            <div className="relative isolate flex h-full flex-col overflow-hidden rounded-2xl p-5">
              <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
              <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top,rgb(var(--night)/.95)_30%,rgb(var(--night)/calc(var(--shade,.15)+.3)))]" />
              <Emblem club={t.club} facing="left" className="absolute -top-[8%] right-0 -z-10 h-full w-1/2 text-white/20" />
              <div className="mb-8 flex items-center gap-4">
                <ClubCrest club={t.club} name="" className="h-20 w-20 shrink-0" />
                <div className="min-w-0 [text-shadow:0_2px_10px_rgb(var(--night))]">
                  <h3 className="text-3xl leading-none">{t.club ? <Link to={`/clubs/${t.club.id}`} className="hover:underline">{t.club_name}</Link> : t.club_name}</h3>
                  <p className="mt-1.5 text-lg">{t.start_year} to {t.is_current ? 'now' : t.end_year + 1}</p>
                </div>
              </div>
              <div className="mt-auto">
                {t.trophies.length > 0 && <div className="mb-3 flex flex-wrap gap-1">{t.trophies.map((tr, j) => <TrophyImage key={j} src={tr.icon} name={`${tr.name} ${tr.season_label}`} className="h-12 w-12" />)}</div>}
                {t.total_matches > 0 ? <><p className="mb-1.5">{plural(t.total_matches, 'match', 'matches')}: won, drawn, lost</p><WdlBar w={t.total_wins} d={t.total_draws} l={t.total_losses} /></> : <p>No matches yet</p>}
              </div>
            </div>
          </ThemeScope>
        </li>
      ))}
    </ol>
  )
}

function SeasonTable({ seasons }) {
  return (
    <div className="overflow-x-auto rounded-2xl bg-night-800">
      <table className="w-full min-w-[34rem] text-left">
        <thead className="bg-black/40 font-head text-base uppercase text-chalk-dim">
          <tr>
            <th scope="col" className="py-2 pl-4 pr-2">Season</th>
            <th scope="col" className="px-2 py-2 text-right" title="Played">P</th>
            <th scope="col" className="px-2 py-2 text-right" title="Won">W</th>
            <th scope="col" className="px-2 py-2 text-right" title="Drawn">D</th>
            <th scope="col" className="px-2 py-2 text-right" title="Lost">L</th>
            <th scope="col" className="px-2 py-2 text-right" title="Goal difference">GD</th>
            <th scope="col" className="px-2 py-2 text-right">Finish</th>
            <th scope="col" className="py-2 pl-5 pr-4">Biggest signing</th>
          </tr>
        </thead>
        <tbody>
          {[...seasons].reverse().map((s, i) => {
            const gd = s.goals_for - s.goals_against
            return (
              <tr key={i} className="odd:bg-white/[.03]">
                <td className="py-2 pl-4 pr-2"><span className="flex items-center gap-2.5"><ClubCrest club={s.club} className="h-7 w-7" /><span className="num text-lg">{s.season_label}</span></span></td>
                {[s.matches, s.wins, s.draws, s.losses, gd > 0 ? `+${gd}` : gd].map((v, j) => <td key={j} className="num px-2 py-2 text-right text-lg">{v}</td>)}
                <td className={`num px-2 py-2 text-right text-xl ${s.table_position === 1 ? 'text-flood' : ''}`}>{s.matches > 0 ? ordinal(s.table_position) : '–'}</td>
                <td className="py-2 pl-5 pr-4 leading-tight">{s.big_buy_player ? <>{s.big_buy_player} <span className="whitespace-nowrap text-chalk-dim">{formatFee(s.big_buy_amount)}</span></> : '–'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Legacy({ data, career }) {
  const seasons = data.club_journey.flatMap((t) => t.seasons.map((s) => ({ ...s, club: t.club })))
  return (
    <ThemeScope club={data.team}>
      <Hero data={data} career={career} />
      <section className="mb-10">
        <SectionBanner title="Trophy cabinet" color="flood" />
        {data.trophies.length ? <Cabinet trophies={data.trophies} /> : <EmptyState icon="trophy" title="An empty cabinet, for now">Trophies go on the shelf as you win them.</EmptyState>}
      </section>
      {data.club_journey.length > 0 && (
        <section className="mb-10">
          <SectionBanner title={data.club_journey.length > 1 ? 'Clubs you’ve managed' : 'Your club'} color="club" />
          <Journey journey={data.club_journey} />
        </section>
      )}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <section>
          <SectionBanner title="League finishes" color="cyan" />
          <div className="rounded-2xl bg-night-800 p-4"><FinishChart seasons={seasons} /></div>
        </section>
        <section>
          <SectionBanner title="Season by season" color="pitch" />
          <SeasonTable seasons={seasons.filter((s, i) => s.matches > 0 || i === seasons.length - 1)} />
        </section>
      </div>
    </ThemeScope>
  )
}

export default function CareerProfile() {
  const { career } = useOutletContext()
  const state = useApi(career ? `/careers/${career.id}/profile` : null, { select: unwrap })
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return <Async state={state} loadingLabel="Polishing the silverware">{(data) => <Legacy data={data} career={career} />}</Async>
}
