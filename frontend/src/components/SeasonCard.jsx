import { drawSeasonCard, finish } from '../lib/seasonCard'
import PictureCard from './PictureCard'

/** Button that turns a season at a club into a picture to save. */
export default function SeasonCard({ career, chapter }) {
  const name = `${chapter.club.name} ${chapter.season_label}`
  const won = chapter.trophies.map((t) => t.name).join(', ')
  return (
    <PictureCard
      title="Season review" icon="auto_awesome_motion" draw={() => drawSeasonCard({ career, chapter })} file={`${name} season review`}
      alt={`${name}: ${finish(chapter)}. ${chapter.wins} won, ${chapter.draws} drawn, ${chapter.losses} lost.${won ? ` Won: ${won}.` : ''}`}
    />
  )
}
