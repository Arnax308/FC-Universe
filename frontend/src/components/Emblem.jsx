import { emblemOf } from '../lib/emblems'

/**
 * The figure a club is known for (a lion, a cannon, a rooster), in the current text colour.
 * `facing` turns it left or right so a pair can look at each other. Clubs without one show their
 * crest bleached to a watermark, never turned: it often has writing on it.
 */
export default function Emblem({ club, facing = 'right', className = '' }) {
  const emblem = emblemOf(club)
  if (emblem) {
    const turn = emblem.looks && emblem.looks !== facing
    const mask = `url("${emblem.src}") center / contain no-repeat`
    return <span aria-hidden="true" className={`pointer-events-none bg-current ${className}`} style={{ WebkitMask: mask, mask, maskMode: 'luminance', scale: turn ? '-1 1' : undefined }} />
  }
  if (!club?.game_id) return null
  return (
    <img
      src={`/api/images/club/${club.game_id}`}
      alt=""
      className={`pointer-events-none object-contain ${className}`}
      style={{ filter: 'grayscale(1) brightness(1.6) opacity(.3)' }}
      onError={(e) => { e.currentTarget.style.display = 'none' }}
    />
  )
}
