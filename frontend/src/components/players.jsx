import { useState } from 'react'
import { apiDelete, apiPost } from '../lib/api'
import { Icon } from './ui'
import { TrophyImage } from './media'

/** A role the player is good at: Role++ stands out from Role+. */
export function RoleChip({ role, showPosition = true }) {
  const best = role.level === '++'
  return (
    <span className={`chip normal-case ${best ? 'bg-pitch text-night' : 'bg-white/10 text-chalk'}`} title={best ? 'Role++: best familiarity' : 'Role+: strong familiarity'}>
      {showPosition && <span className="opacity-70">{role.position}</span>} {role.name}{role.level}
    </span>
  )
}

/** "4× UEFA Champions League". Outlined when it was won in real life, filled when in the career. */
export function HonourChip({ honour }) {
  return (
    <span
      className={`chip normal-case ${honour.real ? 'text-flood ring-1 ring-inset ring-flood/50' : 'bg-flood text-night'}`}
      title={honour.real ? 'Won in real life, before this career' : 'Won in this career (at least once)'}
    >
      {honour.icon ? <TrophyImage src={honour.icon} name="" className="h-4 w-4" /> : <Icon name={honour.kind === 'individual' ? 'military_tech' : 'trophy'} fill className="text-base" />}
      {honour.count > 1 && `${honour.count}× `}{honour.title}
    </span>
  )
}

/** Star a player to follow them on the shortlist, or stop following. */
export function StarButton({ careerId, player, name, starred, withLabel = false, className = '' }) {
  const [on, setOn] = useState(Boolean(starred))
  const [failed, setFailed] = useState(false)
  const toggle = async () => {
    const next = !on
    setOn(next)
    setFailed(false)
    try {
      await (next ? apiPost : apiDelete)(`/careers/${careerId}/shortlist/${player.id}`)
    } catch {
      setOn(!next)
      setFailed(true)
    }
  }
  const text = failed ? 'Not saved, try again' : on ? 'On your shortlist' : 'Add to shortlist'
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={withLabel ? undefined : `Shortlist ${name}`}
      title={text}
      onClick={toggle}
      className={`inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-lg transition hover:bg-white/10 ${failed ? 'text-derby' : on ? 'text-flood' : 'text-chalk-dim hover:text-chalk'} ${className}`}
    >
      <Icon name="star" fill={on} className="text-2xl" />
      {withLabel && <span className="font-head font-bold uppercase">{text}</span>}
    </button>
  )
}
