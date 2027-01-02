import { useRef, useState } from 'react'
import { apiSend } from '../lib/api'
import { formatGameDate } from '../lib/format'
import { ThemeScope } from './broadcast'
import { ClubCrest } from './media'
import { Icon, SectionBanner } from './ui'

const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`
const day = (iso) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })

function lastBackup() {
  try {
    return localStorage.getItem('last_backup')
  } catch {
    return null
  }
}

/** How a career in the backup compares with the one in the app. */
function compared(c) {
  if (c.state === 'missing') return 'Not in the app right now'
  if (c.state === 'same') return 'The same as in the app'
  if (c.state === 'newer') return 'Further than the one in the app'
  return c.live_game_date && c.live_game_date !== c.game_date ? `The app is further, at ${formatGameDate(c.live_game_date)}` : 'The app has a newer sync'
}

function Plate({ icon, busy, children, className, ...button }) {
  return (
    <button type="button" className={`skew-plate min-h-12 px-6 transition disabled:opacity-50 ${className}`} {...button}>
      <span className="unskew flex items-center justify-center gap-2 font-head text-lg font-extrabold uppercase italic"><Icon name={busy ? 'sync' : icon} className={`text-2xl ${busy ? 'animate-spin' : ''}`} />{children}</span>
    </button>
  )
}

/** Every career saved to one file, and careers brought back from such a file. */
export default function Backup({ careers, career, refreshCareers }) {
  const file = useRef(null)
  const [busy, setBusy] = useState(null) // 'save' | 'open' | 'restore'
  const [note, setNote] = useState(null)
  const [last, setLast] = useState(lastBackup)
  const [opened, setOpened] = useState(null)
  const [chosen, setChosen] = useState([])

  const run = (what, work) => {
    setBusy(what)
    setNote(null)
    work().catch((e) => setNote({ bad: true, text: e.message })).finally(() => setBusy(null))
  }

  const save = () => run('save', async () => {
    const res = await fetch('/api/backup')
    if (!res.ok) throw new Error('The backup could not be made. Is there enough space on the disk?')
    const url = URL.createObjectURL(await res.blob())
    const name = /filename\*?=(?:utf-8'')?"?([^"]+)/i.exec(res.headers.get('content-disposition') || '')?.[1]
    const link = Object.assign(document.createElement('a'), { href: url, download: decodeURIComponent(name || 'FC Universe.fcuniverse') })
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
    const now = new Date().toISOString()
    try { localStorage.setItem('last_backup', now) } catch { /* only the reminder is lost */ }
    setLast(now)
    setNote({ text: 'Backup saved to your downloads. Keep a copy on another drive or in the cloud.' })
  })

  const open = (picked) => picked && run('open', async () => {
    setOpened(null)
    const got = await apiSend('/backup/open', picked)
    setOpened(got)
    setChosen(got.careers.filter((c) => c.state === 'missing' || c.state === 'newer').map((c) => c.id))
  })

  const restore = () => {
    const older = opened.careers.filter((c) => chosen.includes(c.id) && c.state === 'older')
    if (older.length && !window.confirm(`The app is further than the backup for ${older.map((c) => c.name).join(', ')}. Go back to the older version and lose what came after it?`)) return
    run('restore', async () => {
      const { restored } = await apiSend('/backup/restore', { token: opened.token, careers: chosen })
      const current = restored.find((r) => r.replaced === career?.id)
      await refreshCareers(current ? current.id : career?.id ?? restored[0].id)
      setOpened(null)
      setNote({ text: `Brought back ${restored.map((r) => r.name).join(', ')}.` })
    })
  }

  return (
    <section className="mt-12">
      <SectionBanner title="Backup" color="violet" />
      <div className="overflow-hidden rounded-2xl bg-night-800">
        <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-5 p-5 sm:p-6">
          <div className="max-w-xl">
            <p className="text-lg">Put every career, with its whole history, into one file. If this PC ever lets you down, open the file here and carry on.</p>
            <p className="mt-1 text-chalk-dim">{last ? `Last backup from this browser: ${day(last)}` : 'You haven’t made a backup from this browser yet.'}</p>
          </div>
          <div className="flex flex-wrap gap-3 px-1.5">
            <Plate icon="download" busy={busy === 'save'} disabled={Boolean(busy) || !careers.length} onClick={save} className="bg-flood text-night hover:brightness-110">{busy === 'save' ? 'Packing your careers' : 'Save a backup'}</Plate>
            <Plate icon="folder_open" busy={busy === 'open'} disabled={Boolean(busy)} onClick={() => file.current.click()} className="bg-night-600 hover:brightness-125">{busy === 'open' ? 'Reading the file' : 'Open a backup'}</Plate>
            <input ref={file} type="file" accept=".fcuniverse" aria-label="Backup file" className="hidden" onChange={(e) => { open(e.target.files[0]); e.target.value = '' }} />
          </div>
        </div>
        {note && <p role={note.bad ? 'alert' : 'status'} className={`flex items-center gap-2 px-5 py-3 font-semibold sm:px-6 ${note.bad ? 'bg-derby' : 'bg-pitch text-night'}`}><Icon name={note.bad ? 'error' : 'check_circle'} className="text-2xl" />{note.text}</p>}
        {opened && (
          <div className="border-t border-white/10">
            <h3 className="px-5 pt-5 text-2xl sm:px-6">{opened.created_at ? `Backup from ${day(opened.created_at)}` : 'In this backup'}</h3>
            <p className="px-5 text-chalk-dim sm:px-6">Tick the careers to bring back. Anything you leave out stays as it is in the app.</p>
            <ul className="mt-3">
              {opened.careers.map((c) => {
                const on = chosen.includes(c.id)
                return (
                  <li key={c.id} className="border-t border-white/5">
                    <ThemeScope club={c.team}>
                      <label className={`flex cursor-pointer items-center gap-4 px-5 py-3 transition sm:px-6 ${on ? 'bg-club-1/25' : 'hover:bg-white/5'}`}>
                        <input type="checkbox" checked={on} onChange={() => setChosen(on ? chosen.filter((id) => id !== c.id) : [...chosen, c.id])} className="h-5 w-5 shrink-0 accent-[rgb(var(--flood))]" />
                        <span className="stripes-small flex h-14 w-14 shrink-0 items-center justify-center rounded-full ring-2 ring-club-1"><ClubCrest club={c.team} name="" className="h-10 w-10" /></span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-head text-2xl font-extrabold uppercase italic leading-tight">{c.name}</span>
                          <span className="block text-chalk-dim">{[c.game_version, c.team.name, plural(c.seasons, 'season'), c.game_date && `up to ${formatGameDate(c.game_date)}`].filter(Boolean).join(', ')}</span>
                          <span className={`block font-semibold ${c.state === 'older' ? 'text-tangerine' : c.state === 'same' ? 'text-chalk-dim' : 'text-flood'}`}>{compared(c)}</span>
                        </span>
                      </label>
                    </ThemeScope>
                  </li>
                )
              })}
            </ul>
            <div className="flex flex-wrap items-center gap-4 border-t border-white/10 p-5 sm:px-6">
              <Plate icon="settings_backup_restore" busy={busy === 'restore'} disabled={Boolean(busy) || !chosen.length} onClick={restore} className="ml-1.5 bg-flood text-night hover:brightness-110">{busy === 'restore' ? 'Bringing them back' : `Bring back ${plural(chosen.length, 'career')}`}</Plate>
              <button type="button" disabled={Boolean(busy)} onClick={() => setOpened(null)} className="min-h-11 px-3 font-head text-lg font-bold uppercase text-chalk-dim hover:text-chalk">Close</button>
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
