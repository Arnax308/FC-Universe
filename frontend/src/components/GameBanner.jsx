import { Link } from 'react-router-dom'
import { ThemeScope } from './broadcast'
import { ClubCrest } from './media'
import { Icon } from './ui'
import { gamePath } from '../lib/format'

const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

/** An FC game as the shirts of every club you manage in it, side by side. */
export default function GameBanner({ label, careers, big = false }) {
  const clubs = careers.filter((c) => c.team).slice(0, 6)
  const trophies = careers.reduce((sum, c) => sum + (c.trophies_count || 0), 0)
  const Title = big ? 'h1' : 'h3'
  const body = (
    <>
      <div aria-hidden="true" className="absolute inset-y-0 -inset-x-16 flex -skew-x-12 gap-1.5 bg-night">
        {clubs.length ? clubs.map((c) => (
          <ThemeScope key={c.id} club={c.team} className="relative min-w-0 flex-1 overflow-hidden">
            <div className="stripes absolute inset-y-0 -inset-x-16 skew-x-12" />
          </ThemeScope>
        )) : <div className="grass flex-1" />}
      </div>
      <div aria-hidden="true" className="absolute inset-0 bg-[linear-gradient(to_top,rgb(var(--night)/.96)_12%,rgb(var(--night)/.72)_48%,rgb(var(--night)/.1))]" />
      <div aria-hidden="true" className="absolute inset-x-0 top-4 flex justify-around px-6 sm:top-6">
        {clubs.map((c) => <ClubCrest key={c.id} club={c.team} name="" className={`transition duration-300 group-hover:-translate-y-1 ${big ? 'h-14 w-14 sm:h-24 sm:w-24' : 'h-14 w-14 sm:h-16 sm:w-16'}`} />)}
      </div>
      <div className="relative flex items-end justify-between gap-4 p-5 sm:p-6">
        <div>
          <Title className={`font-display font-normal not-italic leading-none ${big ? 'text-mega' : 'text-giant'}`}>{label}</Title>
          <p className="mt-1 text-lg">
            {careers.length ? `${count(careers.length, 'universe')}, ${count(trophies, 'trophy', 'trophies')}` : 'No universes yet'}
          </p>
        </div>
        {!big && <Icon name="arrow_forward" className="text-4xl transition group-hover:translate-x-1" />}
      </div>
    </>
  )
  const shape = `group relative isolate flex flex-col justify-end overflow-hidden rounded-2xl ${big ? 'min-h-72 sm:min-h-96' : 'min-h-56'}`
  return big ? <header className={shape}>{body}</header> : <Link to={gamePath(label)} className={shape}>{body}</Link>
}
