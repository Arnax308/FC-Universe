import { Link } from 'react-router-dom'
import { formatFee, ordinal, surname } from '../lib/format'
import KitShirt from './KitShirt'
import { ClubHalf, MatchRow } from './matches'
import { PlayerFace } from './media'
import { SectionBanner } from './ui'

const RECORDS = [
  ['goals', 'Most goals'], ['assists', 'Most assists'], ['appearances', 'Most appearances'], ['clean_sheets', 'Most clean sheets'],
  ['trophies', 'Most trophies won here'], ['signing', 'Record signing'], ['sale', 'Record sale'],
]

/** The best player at the club, as the back of the shirt they wear. */
export function StarPlayer({ club }) {
  if (!club.top_player_id) return null
  return (
    <Link to={`/players/${club.top_player_id}`} className="group relative flex flex-col items-center overflow-hidden rounded-2xl bg-night-800 px-4 pb-4 pt-5">
      <span aria-hidden="true" className="absolute inset-0 bg-[radial-gradient(70%_60%_at_50%_38%,rgb(var(--club-1)/.75),transparent)]" />
      <KitShirt club={club} name={surname(club.top_player_name)} number={club.top_player_number} className="relative h-64 w-64 drop-shadow-[0_18px_20px_rgb(0_0_0/.55)] transition duration-300 group-hover:-translate-y-1" />
      <span className="relative mt-2 font-display text-3xl uppercase leading-none">{club.top_player_name}</span>
      <span className="relative mt-1 text-chalk-dim">Best player at the club</span>
    </Link>
  )
}

/** Who leads the club's books over the seasons this career has on file. */
export function RecordBook({ story }) {
  const rows = RECORDS.filter(([key]) => story.records[key])
  return (
    <section>
      <SectionBanner title="Club legends" color="club" />
      {rows.length ? (
        <div className="panel overflow-hidden">
          <ol>
            {rows.map(([key, label]) => {
              const { player, value, still_here: here } = story.records[key]
              return (
                <li key={key} className="border-t border-white/5 first:border-t-0">
                  <Link to={`/players/${player.id}`} className="flex items-center gap-3 px-4 py-2.5 transition hover:bg-club-1/20">
                    <PlayerFace gameId={player.game_id} name="" className="stripes-small h-12 w-12 shrink-0 rounded-full ring-2 ring-club-1" />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm text-chalk-dim">{label}</span>
                      <span className="block truncate font-head text-xl font-extrabold uppercase italic leading-tight">{player.name}</span>
                      {!here && key !== 'sale' && <span className="block text-xs text-chalk-dim">Has since left</span>}
                    </span>
                    <span className="num text-3xl text-club-text">{key === 'signing' || key === 'sale' ? formatFee(value) : value}</span>
                  </Link>
                </li>
              )
            })}
          </ol>
          {story.since && <p className="border-t border-white/5 px-4 py-2 text-sm text-chalk-dim">Player totals since {story.since}, the first season on file.</p>}
        </div>
      ) : <p className="panel p-5 text-chalk-dim">No records yet. They fill up as you sync the save through a season.</p>}
    </section>
  )
}

const day = (iso) => new Date(`${iso}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })

/** The club and its rival face to face. */
export function Rivalry({ club, rivalry: r }) {
  const { record, positions, trophies, meetings } = r
  const rows = [
    record.played > 0 && ['Goals in their meetings', record.goals_for, record.goals_against],
    positions && [`League position ${r.position_label}`, ordinal(positions[0]), ordinal(positions[1]), positions[1] - positions[0]],
    ['Trophies in this career', trophies[0], trophies[1]],
  ].filter(Boolean)
  return (
    <section>
      <SectionBanner title="Rivalry" color="club" />
      <div className="panel overflow-hidden">
        <div className="relative grid grid-cols-2 bg-chalk">
          <ClubHalf club={club} />
          <ClubHalf club={r.rival} right link />
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center" aria-hidden="true">
            <span className="skew-plate bg-chalk px-4 py-2 text-night shadow-xl"><span className="unskew block font-display text-3xl leading-none">V</span></span>
          </div>
        </div>

        {record.played > 0 ? (
          <dl className="grid grid-cols-3 divide-x divide-white/10 border-y border-white/10 bg-black/40 text-center">
            {[[`${club.name} won`, record.wins], ['Drawn', record.draws], [`${r.rival.name} won`, record.losses]].map(([k, v]) => (
              <div key={k} className="flex flex-col-reverse justify-end px-2 py-3">
                <dt className="text-sm text-chalk-dim">{k}</dt>
                <dd className="num text-4xl sm:text-5xl">{v}</dd>
              </div>
            ))}
          </dl>
        ) : <p className="border-y border-white/10 bg-black/40 px-4 py-4 text-center text-chalk-dim">No meeting on file yet.</p>}

        <table className="w-full">
          <tbody>
            {rows.map(([label, ours, theirs, lead = ours - theirs]) => (
              <tr key={label} className="border-b border-white/5">
                <td className={`num w-1/4 px-4 py-2 text-left text-2xl ${lead > 0 ? 'text-flood' : ''}`}>{ours}</td>
                <th scope="row" className="px-2 py-2 text-center text-sm font-normal text-chalk-dim">{label}</th>
                <td className={`num w-1/4 px-4 py-2 text-right text-2xl ${lead < 0 ? 'text-flood' : ''}`}>{theirs}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {r.next && <p className="border-b border-white/5 px-4 py-3 text-center"><span className="text-chalk-dim">Next: </span><strong>{day(r.next.date)}</strong><span className="text-chalk-dim">, {r.next.competition}, {r.next.home.id === club.id ? 'at home' : 'away'}</span></p>}
        {meetings.length > 0 && <ul aria-label="Latest meetings" className="grid gap-1.5 bg-black/40 p-3">{meetings.slice(0, 5).map((f) => <MatchRow key={f.id} f={f} clubId={club.id} competition />)}</ul>}
      </div>
    </section>
  )
}
