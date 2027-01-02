import { Link } from 'react-router-dom'
import { ThemeScope } from './broadcast'
import { ClubCrest, PlayerFace } from './media'

/** A player in a list of records: face on the shirt it was done in, what for, and the number. */
export function RecordRow({ player, club, label, note, value, name }) {
  const row = (
    <>
      <span className="stripes-small flex h-14 w-14 shrink-0 items-end justify-center overflow-hidden rounded-full ring-2 ring-club-1"><PlayerFace gameId={player?.game_id} name="" className="h-14 w-14" /></span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-chalk-dim">{label}</span>
        <span className="block truncate font-head text-xl font-extrabold uppercase italic leading-tight group-hover:underline">{player?.name || name}</span>
        <span className="flex min-w-0 items-center gap-1.5 text-sm"><ClubCrest club={club} name="" className="h-4 w-4 shrink-0" /><span className="truncate">{note}</span></span>
      </span>
      <span className="num shrink-0 text-3xl text-flood sm:text-4xl">{value}</span>
    </>
  )
  const style = 'group flex items-center gap-3 px-4 py-2.5'
  return (
    <li className="border-t border-white/5 first:border-t-0">
      <ThemeScope club={club}>{player ? <Link to={`/players/${player.id}`} className={`${style} transition hover:bg-club-1/20`}>{row}</Link> : <div className={style}>{row}</div>}</ThemeScope>
    </li>
  )
}
