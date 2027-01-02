import { useEffect, useId, useRef, useState } from 'react'
import { apiGet, qs } from '../lib/api'
import { ClubCrest, PlayerFace, TrophyImage } from './media'
import { Flag, Icon, PositionChip, RatingBadge } from './ui'

const KIND_ICON = { league: 'emoji_events', role: 'strategy', position: 'my_location', nation: 'flag' }

function Picture({ s }) {
  if (s.type === 'player') return <PlayerFace gameId={s.game_id} name="" className="h-9 w-9" />
  if (s.type === 'club') return <ClubCrest gameId={s.game_id} name={s.label} className="h-8 w-8" />
  if (s.type === 'nation') return <Flag code={s.nation_code} title={s.label} className="h-5 w-7" />
  if (s.type === 'trophy') return <TrophyImage src={s.icon} name="" className="h-8 w-8 !text-2xl" />
  if (s.position) return <PositionChip pos={s.position} />
  return <Icon name={KIND_ICON[s.type] || 'search'} className="text-2xl text-chalk-dim" />
}

const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

/** The label with the typed part bright and the rest dimmed. */
function Matched({ text, typed }) {
  const at = typed && plain(text).length === text.length ? plain(text).indexOf(plain(typed.trim())) : -1
  if (at < 0) return text
  const end = at + typed.trim().length
  return <>{text.slice(0, at)}<mark className="bg-transparent text-flood">{text.slice(at, end)}</mark>{text.slice(end)}</>
}

/**
 * Search box that suggests players, clubs, leagues, nationalities, roles, positions and trophies
 * while typing, or with `only` just one of those kinds. `onPick` gets the chosen suggestion, `onSubmit` the plain text on Enter.
 */
export default function SuggestBar({ careerId, value, onChange, onPick, onSubmit, label, placeholder, size = 'md', only }) {
  const listId = useId()
  const box = useRef(null)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [found, setFound] = useState({ items: [], corrected: null, for: '' })
  const typed = value.trim()

  useEffect(() => {
    if (!typed || !careerId) return
    const ctrl = new AbortController()
    const t = setTimeout(() => {
      apiGet(`/careers/${careerId}/suggest${qs({ q: typed, only })}`, { signal: ctrl.signal })
        .then((body) => { setFound({ items: body.suggestions, corrected: body.corrected, for: typed }); setActive(-1) })
        .catch(() => {}) // suggestions are a bonus: the search itself reports errors
    }, 120)
    return () => { clearTimeout(t); ctrl.abort() }
  }, [typed, careerId, only])

  useEffect(() => {
    const close = (e) => { if (!box.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [])

  const items = typed ? found.items : []
  const nothing = typed && found.for === typed && !items.length
  const showing = open && Boolean(typed) && (items.length > 0 || nothing)

  const pick = (s) => { setOpen(false); setActive(-1); onPick(s) }
  const onKeyDown = (e) => {
    if (e.key === 'Escape') { setOpen(false); return }
    if (e.key === 'Enter') {
      e.preventDefault()
      if (showing && items[active]) pick(items[active])
      else { setOpen(false); onSubmit?.(typed) }
      return
    }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    setOpen(true)
    if (items.length) setActive((i) => (e.key === 'ArrowDown' ? (i + 1) % items.length : (i <= 0 ? items.length : i) - 1))
  }

  return (
    <div ref={box} className="relative w-full" onBlur={(e) => { if (e.relatedTarget && !box.current?.contains(e.relatedTarget)) setOpen(false) }}>
      <Icon name="search" className={`pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-chalk-dim ${size === 'lg' ? 'text-3xl' : ''}`} />
      <input
        type="search"
        role="combobox"
        aria-label={label}
        aria-expanded={showing}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showing && active >= 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        spellCheck="false"
        value={value}
        placeholder={placeholder}
        onChange={(e) => { onChange(e.target.value); setOpen(true) }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
        className={`w-full bg-night ring-1 ring-white/15 placeholder:text-chalk-dim/60 focus:ring-2 focus:ring-flood ${size === 'lg' ? 'rounded-xl py-4 pl-14 pr-4 text-lg' : 'min-h-11 rounded-lg py-2 pl-11 pr-3'}`}
      />
      {showing && (
        <div className="absolute right-0 top-full z-40 mt-2 w-[min(28rem,calc(100vw-3.5rem))] min-w-full overflow-hidden rounded-xl border-2 border-flood bg-night-800 shadow-2xl">
          {found.corrected && items.length > 0 && (
            <p className="border-b border-white/10 px-4 py-2 text-sm text-chalk-dim">Showing results for <strong className="text-chalk">{found.corrected}</strong></p>
          )}
          {nothing ? <p className="px-4 py-3 text-chalk-dim">Nothing in this universe matches “{typed}”.</p> : (
            <ul id={listId} role="listbox" aria-label="Suggestions" className="max-h-[60vh] overflow-y-auto">
              {items.map((s, i) => (
                <li
                  key={`${s.type}-${s.id}`}
                  id={`${listId}-${i}`}
                  role="option"
                  aria-selected={i === active}
                  onPointerMove={() => i !== active && setActive(i)}
                  onClick={() => pick(s)}
                  className={`flex cursor-pointer items-center gap-3 px-4 py-2 ${i === active ? 'bg-white/10' : ''}`}
                >
                  <span className="flex w-10 shrink-0 justify-center"><Picture s={s} /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold"><Matched text={s.label} typed={found.corrected || found.for} /></span>
                    <span className="flex items-center gap-1.5 truncate text-sm text-chalk-dim">
                      {s.type === 'player' && <Flag code={s.nation_code} className="h-3 w-4" />}{s.sub}
                    </span>
                  </span>
                  {s.type === 'player' ? <RatingBadge value={s.overall} size="sm" /> : <span className="label">{s.type === 'nation' ? 'Country' : s.type}</span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
