import { Link } from 'react-router-dom'
import { ClubCrest } from './media'

const day = (iso) => new Date(`${iso}T00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

function Side({ club, won, mine, right }) {
  return (
    <Link to={club ? `/clubs/${club.id}` : '#'} className={`flex min-w-0 flex-1 items-center gap-2 hover:underline ${right ? 'flex-row-reverse text-right' : ''}`}>
      <ClubCrest club={club} className="h-6 w-6 shrink-0" />
      <span className={`truncate ${won ? 'font-bold text-chalk' : 'text-chalk-dim'} ${mine ? 'text-flood' : ''}`}>{club?.name || '—'}</span>
    </Link>
  )
}

export function MatchRow({ f, clubId, competition }) {
  const pens = f.status === 'PEN' ? `${f.home_pens}–${f.away_pens} pens` : f.status === 'AET' ? 'aet' : null
  return (
    <li className="flex items-center gap-2 border-t border-white/5 px-3 py-2 text-sm first:border-t-0">
      <Side club={f.home} won={f.winner === 'home'} mine={f.home?.id === clubId} right />
      <span className="flex w-20 shrink-0 flex-col items-center">
        {f.status
          ? <span className="num rounded bg-black/60 px-2 py-0.5 text-lg">{f.home_goals}–{f.away_goals}</span>
          : <span className="num rounded bg-white/5 px-2 py-0.5 text-chalk-dim">{f.time || 'v'}</span>}
        {pens && <span className="text-xs text-flood">{pens}</span>}
      </span>
      <Side club={f.away} won={f.winner === 'away'} mine={f.away?.id === clubId} />
      {competition && <span className="label hidden w-44 shrink-0 truncate text-right md:block">{f.competition}</span>}
    </li>
  )
}

/** Matches under a heading per date. */
export function MatchList({ fixtures, clubId, competition = false }) {
  const days = []
  fixtures.forEach((f) => {
    if (days[days.length - 1]?.date !== f.date) days.push({ date: f.date, list: [] })
    days[days.length - 1].list.push(f)
  })
  return (
    <div className="space-y-3">
      {days.map((d) => (
        <section key={d.date} className="panel overflow-hidden">
          <h4 className="label bg-black/40 px-3 py-1.5">{day(d.date)}</h4>
          <ul>{d.list.map((f) => <MatchRow key={f.id} f={f} clubId={clubId} competition={competition} />)}</ul>
        </section>
      ))}
    </div>
  )
}

// League phases of the European cups: top places go straight through, the next ones play off
const ZONES = { 36: [8, 24], 18: [4, 12] }

export function LeagueTable({ rows, clubId, european }) {
  const [through, playoffs] = (european && ZONES[rows.length]) || [0, 0]
  const zone = (p) => (!through ? 'border-transparent' : p <= through ? 'border-pitch' : p <= playoffs ? 'border-flood' : 'border-derby')
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[30rem] text-left text-sm">
        <thead className="bg-black/40 font-head uppercase text-chalk-dim">
          <tr>
            <th scope="col" className="px-3 py-2">#</th>
            <th scope="col" className="px-2 py-2">Club</th>
            {['P', 'W', 'D', 'L', 'GF', 'GA', 'GD', 'Pts'].map((h) => <th key={h} scope="col" className="px-2 py-2 text-right">{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.club?.id} className={`border-t border-white/5 ${r.club?.id === clubId ? 'bg-club-1/25 font-bold' : ''}`}>
              <td className={`num border-l-4 px-3 py-1.5 text-lg ${zone(r.position)}`}>{r.position}</td>
              <td className="px-2 py-1.5"><Link to={`/clubs/${r.club?.id}`} className="flex items-center gap-2 hover:underline"><ClubCrest club={r.club} className="h-6 w-6" />{r.club?.name}</Link></td>
              {[r.played, r.wins, r.draws, r.losses, r.goals_for, r.goals_against, r.goals_for - r.goals_against].map((v, i) => <td key={i} className="num px-2 py-1.5 text-right">{v}</td>)}
              <td className="num px-2 py-1.5 text-right text-lg text-flood">{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {through > 0 && (
        <p className="flex flex-wrap gap-4 border-t border-white/5 px-3 py-2 text-xs text-chalk-dim">
          <span><b className="text-pitch">1–{through}</b> straight to the last {2 * through}</span>
          <span><b className="text-flood">{through + 1}–{playoffs}</b> play-offs</span>
          <span><b className="text-derby">{playoffs + 1}–{rows.length}</b> out</span>
        </p>
      )}
    </div>
  )
}
