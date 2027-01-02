import { useEffect, useRef } from 'react'
import { TrophyImage } from './media'

/** The trophy shelf: every competition of a kind, the one on screen lit up. */
export default function Shelf({ list, chosen, onPick }) {
  const row = useRef(null)
  useEffect(() => {
    const on = row.current?.querySelector('[aria-pressed="true"]')
    if (on) row.current.scrollTo({ left: on.offsetLeft - (row.current.clientWidth - on.offsetWidth) / 2, behavior: 'smooth' })
  }, [chosen, list.length])
  return (
    <div ref={row} className="drag-bar relative flex gap-1 overflow-x-auto pt-3">
      {list.map((c) => {
        const on = c.id === chosen
        return (
          <button key={c.id} type="button" aria-pressed={on} onClick={() => onPick(c.id)} className={`group relative flex w-32 shrink-0 flex-col items-center gap-2 rounded-t-xl px-2 pt-2 text-center transition ${on ? 'bg-gradient-to-t from-club-1 to-club-1/0' : 'hover:bg-white/5'}`}>
            <TrophyImage src={c.icon} name="" className={`h-14 w-14 transition duration-300 group-hover:-translate-y-1 ${on ? '' : 'opacity-60 group-hover:opacity-100'}`} />
            <span className={`flex h-10 items-center font-head text-base font-bold uppercase leading-none ${on ? 'text-club-ink' : 'text-chalk-dim group-hover:text-chalk'}`}>{c.name}</span>
            <span aria-hidden="true" className={`absolute inset-x-0 bottom-0 h-0.5 ${on ? 'bg-chalk' : 'bg-white/15'}`} />
          </button>
        )
      })}
    </div>
  )
}
