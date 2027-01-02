import { Link } from 'react-router-dom'
import { formatFee } from '../lib/format'
import { ThemeScope } from './broadcast'
import { ClubCrest, PlayerFace } from './media'
import { ClubHalf } from './matches'
import { StarButton } from './players'
import { Icon, PositionChip, RatingBadge } from './ui'

/** What the deal cost, in words when the save doesn't say. */
const feeText = (d) => (d.fee ? formatFee(d.fee) : { loan: 'Loan', free: 'Free', youth: 'Academy', release: 'Released' }[d.type] || 'Undisclosed')

const nobody = (d, side) => (side === 'from' && d.type === 'youth' ? 'Youth academy' : (side === 'to' ? d.type === 'release' : d.type === 'free') ? 'Free agent' : 'Unknown club')
const when = (d) => (d.date ? new Date(`${d.date}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : d.season_label)

function Side({ d, side }) {
  const club = d[`${side}_club`]
  const name = club?.name || nobody(d, side)
  const body = (
    <>
      {club ? <ClubCrest club={club} name="" className="h-8 w-8 shrink-0" /> : <Icon name="person_off" className="flex h-8 w-8 shrink-0 items-center justify-center text-2xl text-chalk-dim" />}
      <span className={`line-clamp-2 min-w-0 font-head text-base font-bold uppercase leading-none lg:text-lg lg:leading-none ${side === 'to' ? '' : 'text-chalk-dim'}`}>{name}</span>
    </>
  )
  const style = 'flex min-w-0 flex-1 items-center gap-2'
  return club ? <Link to={`/clubs/${club.id}`} className={`${style} hover:underline`}>{body}</Link> : <span className={style}>{body}</span>
}

/** One transfer: who, from where to where, and for how much. */
export function DealRow({ deal: d, careerId, compact = false }) {
  const p = d.player
  return (
    <li className="overflow-hidden rounded-xl bg-night-800">
      <ThemeScope club={d.to_club || d.from_club} className={`grid grid-cols-[4rem_minmax(0,1fr)_auto] items-center gap-x-3 ${compact ? '' : 'lg:grid-cols-[4.5rem_minmax(0,1fr)_minmax(0,1.5fr)_auto]'}`}>
        <span className="stripes-small relative flex h-full min-h-16 items-end justify-center overflow-hidden">
          <PlayerFace gameId={p?.game_id} name="" className="h-16 w-16 !rounded-none" />
        </span>
        <div className="min-w-0 py-2">
          {p ? <Link to={`/players/${p.id}`} className="block truncate font-head text-xl font-extrabold uppercase italic leading-tight hover:underline">{d.name}</Link>
            : <span className="block truncate font-head text-xl font-extrabold uppercase italic leading-tight">{d.name}</span>}
          {p && (
            <span className="mt-1 flex items-center gap-2 text-sm text-chalk-dim">
              <PositionChip pos={p.position} /> {p.age && <span className="whitespace-nowrap">{p.age} yrs</span>}
              {!compact && <span className="hidden whitespace-nowrap sm:inline" title="Rating today">{p.overall} rated</span>}
            </span>
          )}
        </div>
        <div className={`col-span-3 row-start-2 flex items-center gap-2 border-t border-white/5 px-3 py-2 ${compact ? '' : 'lg:col-span-1 lg:col-start-3 lg:row-start-1 lg:border-0 lg:px-0'}`}>
          <Side d={d} side="from" />
          <Icon name="arrow_forward" className="shrink-0 text-2xl text-flood" />
          <Side d={d} side="to" />
        </div>
        <div className={`flex items-center justify-end gap-1 pr-2 ${compact ? '' : 'lg:w-48'}`}>
          <div className="text-right">
            <div className={`whitespace-nowrap ${d.fee ? 'num text-2xl text-flood lg:text-3xl' : 'font-head text-lg font-bold text-chalk-dim'}`}>{feeText(d)}</div>
            <div className="whitespace-nowrap text-sm text-chalk-dim">{when(d)}</div>
          </div>
          {p && careerId ? <StarButton key={`${p.id}${d.starred}`} careerId={careerId} player={p} name={d.name} starred={d.starred} /> : <span className={compact ? 'w-1' : 'w-1 lg:w-11'} />}
        </div>
      </ThemeScope>
    </li>
  )
}

/** The biggest deal as a match graphic: old club against new, the player in the middle. */
export function DealPoster({ deal: d, title }) {
  const p = d.player
  return (
    <section aria-label={`${title}: ${d.name}, ${feeText(d)}`} className="overflow-hidden rounded-2xl bg-night-800">
      <div className="relative grid grid-cols-2 bg-chalk [&>*]:min-h-60 sm:[&>*]:min-h-80">
        <ClubHalf club={d.from_club} empty={nobody(d, 'from')} link />
        <ClubHalf club={d.to_club} empty={nobody(d, 'to')} link right />
        {p && <PlayerFace gameId={p.game_id} name="" className="pointer-events-none absolute bottom-0 left-1/2 h-36 w-36 -translate-x-1/2 drop-shadow-[0_10px_20px_rgb(0_0_0/.6)] sm:h-64 sm:w-64" />}
      </div>
      <div className="relative flex flex-col items-center px-3 pb-4 text-center">
        <span className="skew-plate -mt-5 bg-flood px-4 py-1.5 text-night sm:-mt-7 sm:px-6">
          <span className="unskew num block text-3xl leading-none sm:text-5xl">{feeText(d)}</span>
        </span>
        <span className="mt-3 flex items-center gap-3">
          {p && <RatingBadge value={p.overall} size="sm" />}
          {p ? <Link to={`/players/${p.id}`} className="font-display text-2xl uppercase leading-none hover:underline sm:text-4xl">{d.name}</Link>
            : <span className="font-display text-2xl uppercase leading-none sm:text-4xl">{d.name}</span>}
        </span>
        <span className="mt-1.5 text-chalk-dim">{title}, {when(d)}</span>
      </div>
    </section>
  )
}
