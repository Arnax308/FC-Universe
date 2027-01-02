import { Link } from 'react-router-dom'
import { ClubCrest, TrophyImage } from './media'
import { PositionChip } from './ui'

export function AwardCard({ a }) {
  const unit = a.name === 'Player of the Season' ? 'avg' : a.name === 'Golden Boot' ? 'goals' : a.name === 'Playmaker of the Season' ? 'assists' : a.name === 'Golden Glove' ? 'clean sheets' : 'pts'
  return (
    <li className="panel flex items-center gap-3 p-3">
      <TrophyImage src={a.icon} name={a.name} className="h-12 w-12 shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="label truncate">{a.name}</div>
        <Link to={`/players/${a.player?.id}`} className="block truncate font-head text-lg font-black uppercase italic hover:underline">{a.player?.name}</Link>
        <span className="flex items-center gap-1 truncate text-xs text-chalk-dim">
          <ClubCrest club={a.club} className="h-4 w-4" /> {a.club?.name}
          {a.player?.position && <PositionChip pos={a.player.position} className="ml-1 scale-90" />}
        </span>
      </div>
      {unit !== 'pts' && (
        <div className="text-right">
          <div className="num text-2xl text-flood">{typeof a.value === 'number' && !Number.isInteger(a.value) ? a.value.toFixed(2) : a.value}</div>
          <div className="label">{unit}</div>
        </div>
      )}
    </li>
  )
}
