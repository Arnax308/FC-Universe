import { useState } from 'react'
import { apiPost, qs } from '../lib/api'
import { Icon } from './ui'

/** Lets the user name a competition the save only has a number for (small cups and mods). */
export default function RenameTrophy({ careerId, trophy, onRenamed }) {
  const [name, setName] = useState(null)
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  if (!trophy.can_rename) return null
  const unnamed = /^Competition \d+$/.test(trophy.name)

  if (name === null) {
    return (
      <button type="button" onClick={() => setName(unnamed ? '' : trophy.name)} className="mt-1 inline-flex min-h-8 items-center gap-1 text-sm font-semibold text-cyan underline-offset-2 hover:underline" aria-label={`${unnamed ? 'Name' : 'Rename'} the trophy ${trophy.name}`}>
        <Icon name="edit" className="text-base" /> {unnamed ? 'Name it' : 'Rename'}
      </button>
    )
  }
  const save = (e) => {
    e.preventDefault()
    setSaving(true)
    apiPost(`/careers/${careerId}/competitions/${trophy.competition_id}/rename${qs({ name: name.trim() })}`)
      .then(() => { setName(null); onRenamed() })
      .catch((err) => setError(err.message))
      .finally(() => setSaving(false))
  }
  return (
    <form onSubmit={save} className="mt-1 flex w-full flex-wrap items-center gap-1">
      <input
        autoFocus
        value={name}
        maxLength={80}
        aria-label={`Name for ${trophy.name}`}
        placeholder="Trophy name"
        onChange={(e) => { setName(e.target.value); setError(null) }}
        onKeyDown={(e) => { if (e.key === 'Escape') setName(null) }}
        className="min-w-0 flex-1 rounded bg-night px-2 py-1 text-sm ring-1 ring-white/20"
      />
      <button type="submit" disabled={saving || !name.trim()} className="rounded bg-flood px-2 py-1 font-head text-sm font-bold uppercase text-night disabled:opacity-50">Save</button>
      <button type="button" onClick={() => setName(null)} className="rounded px-2 py-1 font-head text-sm font-bold uppercase text-chalk-dim hover:text-chalk">Cancel</button>
      {error && <p role="alert" className="w-full text-sm text-derby">{error}</p>}
    </form>
  )
}
