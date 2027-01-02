import { Link } from 'react-router-dom'
import { ThemeScope } from './broadcast'
import Emblem from './Emblem'
import { ClubCrest } from './media'

const date = (iso, options) => new Date(`${iso}T00:00`).toLocaleDateString(undefined, options)
const day = (iso) => date(iso, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
const extra = (f) => (f.status === 'PEN' ? `${f.home_pens}–${f.away_pens} on penalties` : f.status === 'AET' ? 'After extra time' : null)

/** Half of a match graphic: the club's shirt, its emblem behind and its name in front. */
export function ClubHalf({ club, right, link, empty = 'To be decided', children }) {
  const body = (
    <div className={`relative flex h-full flex-col justify-end gap-3 p-4 sm:p-6 ${right ? 'items-end pl-10 text-right' : 'items-start pr-10'}`}>
      <ClubCrest club={club} name="" className="h-14 w-14 sm:h-24 sm:w-24" />
      <span className="max-w-full font-display text-xl uppercase leading-none [overflow-wrap:anywhere] [text-shadow:0_2px_10px_rgb(var(--night))] sm:text-4xl">{club?.name || empty}</span>
      {children}
    </div>
  )
  return (
    <ThemeScope club={club} className={`relative min-h-44 min-w-0 overflow-hidden sm:min-h-64 ${right ? 'match-half-right' : 'match-half-left'}`}>
      <div className="stripes absolute inset-0" aria-hidden="true" />
      <div className={`absolute inset-0 ${right ? 'bg-[linear-gradient(to_top_left,rgb(var(--night)/.9),rgb(var(--night)/calc(var(--shade,.15)+.25)),rgb(var(--night)/var(--shade,.15)))]' : 'bg-[linear-gradient(to_top_right,rgb(var(--night)/.9),rgb(var(--night)/calc(var(--shade,.15)+.25)),rgb(var(--night)/var(--shade,.15)))]'}`} aria-hidden="true" />
      <Emblem club={club} facing={right ? 'left' : 'right'} className={`absolute top-1/2 h-[125%] w-1/2 -translate-y-1/2 text-white/35 ${right ? 'left-[14%]' : 'right-[14%]'}`} />
      {link && club ? <Link to={`/clubs/${club.id}`} className="block h-full">{body}</Link> : body}
    </ThemeScope>
  )
}

/** The two clubs of a match face to face, with the score or the kick-off between them. */
export function MatchPoster({ f }) {
  return (
    <section aria-label={`${f.home?.name || 'To be decided'} against ${f.away?.name || 'To be decided'}`} className="relative grid grid-cols-2 overflow-hidden rounded-2xl bg-chalk">
      <ClubHalf club={f.home} link />
      <ClubHalf club={f.away} link right />
      <div className="pointer-events-none absolute inset-x-0 top-5 flex flex-col items-center gap-2 text-center sm:top-1/2 sm:-translate-y-1/2">
        <span className="skew-plate bg-night px-5 py-2 shadow-2xl sm:px-8 sm:py-3">
          <span className="unskew block font-display text-3xl leading-none tabular-nums sm:text-6xl">{f.status ? `${f.home_goals}–${f.away_goals}` : f.time || 'v'}</span>
        </span>
        <span className="skew-plate bg-flood px-3 py-1 text-night">
          <span className="unskew block font-head text-sm font-extrabold uppercase sm:text-lg">{(f.status && extra(f)) || date(f.date, { weekday: 'short', day: 'numeric', month: 'short' })}</span>
        </span>
      </div>
    </section>
  )
}

function Side({ club, lost, right }) {
  return (
    <ThemeScope club={club} className={`flex min-w-0 items-stretch ${right ? 'flex-row-reverse bg-gradient-to-l' : 'bg-gradient-to-r'} from-club-1/25 to-club-1/5 sm:from-club-1/35`}>
      <span aria-hidden="true" className="stripes-small w-2.5 shrink-0 sm:w-4" />
      <Link to={club ? `/clubs/${club.id}` : '#'} className={`flex min-w-0 flex-1 items-center gap-2 px-2 py-2 hover:underline sm:gap-2.5 sm:px-2.5 ${right ? '' : 'flex-row-reverse text-right'}`}>
        <ClubCrest club={club} name="" className="h-7 w-7 shrink-0" />
        <span className={`line-clamp-2 min-w-0 flex-1 font-head text-base font-bold uppercase leading-none sm:text-lg sm:leading-none ${lost ? 'text-chalk-dim' : ''}`}>{club?.name || '—'}</span>
      </Link>
    </ThemeScope>
  )
}

/** One match as the bar TV puts in the corner of the screen. */
export function MatchRow({ f, clubId, competition }) {
  const mine = clubId && (f.home?.id === clubId || f.away?.id === clubId)
  const note = extra(f)
  return (
    <li className={`overflow-hidden rounded-lg bg-night-800 ${mine && !competition ? 'ring-2 ring-flood' : ''}`}>
      <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        <Side club={f.home} lost={f.winner === 'away'} />
        <span className={`flex w-14 items-center sm:w-[4.75rem] justify-center font-display text-lg tabular-nums tracking-wide sm:text-xl ${f.status ? 'bg-chalk text-night' : 'bg-night-600 text-chalk'}`}>
          {f.status ? `${f.home_goals}–${f.away_goals}` : f.time || 'v'}
        </span>
        <Side club={f.away} lost={f.winner === 'home'} right />
      </div>
      {(competition || note) && (
        <p className="flex justify-center gap-3 bg-black/35 px-3 py-1 text-center text-sm text-chalk-dim">
          {competition && <span className="truncate">{f.competition}</span>}{note && <span className="text-flood">{note}</span>}
        </p>
      )}
    </li>
  )
}

/** Matches under a heading per date. */
export function MatchList({ fixtures, clubId, competition = false, wide = false }) {
  const days = []
  fixtures.forEach((f) => {
    if (days[days.length - 1]?.date !== f.date) days.push({ date: f.date, list: [] })
    days[days.length - 1].list.push(f)
  })
  return (
    <div className="space-y-6">
      {days.map((d) => (
        <section key={d.date}>
          <h4 className="mb-2 font-head text-lg font-bold">{day(d.date)}</h4>
          <ul className={`grid grid-cols-[minmax(0,1fr)] gap-1.5 ${wide ? 'xl:grid-cols-2 xl:gap-x-4' : ''}`}>{d.list.map((f) => <MatchRow key={f.id} f={f} clubId={clubId} competition={competition} />)}</ul>
        </section>
      ))}
    </div>
  )
}

// League phases of the European cups: top places go straight through, the next ones play off
const ZONES = { 36: [8, 24], 18: [4, 12] }
const RESULT = { W: 'bg-pitch text-night', D: 'bg-chalk-dim text-night', L: 'bg-derby text-chalk' }

/** {club id: ['W', 'D', 'L', ...]}: how each club's last five matches went, oldest first. */
function formOf(fixtures) {
  const form = {}
  fixtures.filter((f) => f.status && f.home && f.away).forEach((f) => {
    const add = (club, side) => { (form[club.id] ||= []).push(!f.winner || f.home_goals === f.away_goals ? 'D' : f.winner === side ? 'W' : 'L') }
    add(f.home, 'home')
    add(f.away, 'away')
  })
  Object.keys(form).forEach((id) => { form[id] = form[id].slice(-5) })
  return form
}

export function LeagueTable({ rows, clubId, european, fixtures = [] }) {
  const [through, playoffs] = (european && ZONES[rows.length]) || [0, 0]
  const zone = (p) => (!through ? 'bg-night-600 text-chalk' : p <= through ? 'bg-pitch text-night' : p <= playoffs ? 'bg-flood text-night' : 'bg-derby text-chalk')
  const form = formOf(fixtures)
  const started = rows.some((r) => r.played)
  const showForm = started && fixtures.length > 0
  return (
    <div className="overflow-hidden rounded-2xl bg-night-800">
      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <thead className="bg-black/40 font-head text-base uppercase text-chalk-dim">
            <tr>
              <th scope="col" className="w-12 py-2 pl-3"><span className="sr-only">Position</span></th>
              <th scope="col" className="px-2 py-2">Club</th>
              {[['P', 'Played'], ['W', 'Won', 1], ['D', 'Drawn', 1], ['L', 'Lost', 1], ['GD', 'Goal difference']].map(([h, title, wide]) => <th key={h} scope="col" title={title} className={`px-1.5 py-2 text-right ${wide ? 'hidden sm:table-cell' : ''}`}>{h}</th>)}
              {showForm && <th scope="col" className="hidden px-3 py-2 md:table-cell">Form</th>}
              <th scope="col" className="py-2 pl-1.5 pr-4 text-right">Pts</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const mine = r.club?.id === clubId
              const gd = r.goals_for - r.goals_against
              return (
                <tr key={r.club?.id} className={mine ? 'bg-club-1 text-club-ink' : 'odd:bg-white/[.03] hover:bg-white/10'}>
                  <td className="py-1 pl-3"><span className={`skew-plate flex h-7 w-8 items-center justify-center ${zone(r.position)}`}><span className="unskew num text-lg">{r.position}</span></span></td>
                  <td className="w-full max-w-0 px-2 py-1">
                    <Link to={`/clubs/${r.club?.id}`} className="flex items-center gap-2.5 hover:underline">
                      <ClubCrest club={r.club} name="" className="h-7 w-7 shrink-0" />
                      <span className="truncate font-head text-lg font-bold uppercase leading-none">{r.club?.name}</span>
                    </Link>
                  </td>
                  {[[r.played], [r.wins, 1], [r.draws, 1], [r.losses, 1], [gd > 0 ? `+${gd}` : gd]].map(([v, wide], i) => (
                    <td key={i} className={`num px-1.5 py-1 text-right text-lg ${mine ? '' : 'text-chalk-dim'} ${wide ? 'hidden sm:table-cell' : ''}`}>{started ? v : '–'}</td>
                  ))}
                  {showForm && (
                    <td className="hidden px-3 py-1 md:table-cell">
                      <span className="flex gap-1">{(form[r.club?.id] || []).map((x, i) => <span key={i} className={`flex h-5 w-5 items-center justify-center rounded-sm font-head text-sm font-extrabold ${RESULT[x]}`}>{x}</span>)}</span>
                    </td>
                  )}
                  <td className="num py-1 pl-1.5 pr-4 text-right text-2xl">{started ? r.points : '–'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {through > 0 && (
        <p className="flex flex-wrap gap-x-5 gap-y-1 bg-black/40 px-4 py-2.5 text-sm text-chalk-dim">
          <span><b className="text-pitch">1–{through}</b> straight to the last {2 * through}</span>
          <span><b className="text-flood">{through + 1}–{playoffs}</b> play-offs</span>
          <span><b className="text-derby">{playoffs + 1}–{rows.length}</b> out</span>
        </p>
      )}
    </div>
  )
}
