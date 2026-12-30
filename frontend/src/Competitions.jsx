import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { seasonLabel } from './lib/format'
import { TrophyImage } from './components/media'
import { LeagueTable, MatchList } from './components/matches'
import { Async, EmptyState, PageHeader, PillGroup } from './components/ui'

const TYPES = [['continental', 'Europe'], ['cup', 'Cups'], ['league', 'Leagues']]

/** The stage being played: the first with matches left, otherwise the last one. */
const currentStage = (stages) => (stages.find((s) => s.played < s.fixtures.length) || stages[stages.length - 1])?.id

function Stage({ stage, clubId, european }) {
  const [only, setOnly] = useState('results')
  const results = stage.fixtures.filter((f) => f.status).reverse()
  const next = stage.fixtures.filter((f) => !f.status)
  const both = results.length > 0 && next.length > 0
  const show = both ? (only === 'results' ? results : next) : results.length ? results : next
  const matches = (
    <div>
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-xl">{both ? 'Matches' : results.length ? 'Results' : 'Fixtures'}</h3>
        {both && <PillGroup label="Matches" value={only} onChange={setOnly} options={[{ value: 'results', label: 'Results' }, { value: 'next', label: 'To play' }]} />}
      </div>
      <MatchList fixtures={show} clubId={clubId} />
    </div>
  )
  if (!stage.tables.length) return <div className="max-w-3xl">{matches}</div>
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      <div className="space-y-5">
        {stage.tables.map((t) => (
          <div key={t.group}>
            {stage.tables.length > 1 && <h3 className="mb-2 text-xl">Group {t.group?.replace('G', '')}</h3>}
            <LeagueTable rows={t.rows} clubId={clubId} european={european} />
          </div>
        ))}
      </div>
      {matches}
    </div>
  )
}

function Season({ careerId, competition, season, clubId }) {
  const state = useApi(`/careers/${careerId}/competitions/${competition.id}/fixtures${qs({ season })}`)
  const [picked, setPicked] = useState(null)
  return (
    <Async state={state} loadingLabel="Making the draw">
      {(data) => {
        const id = data.stages.some((s) => s.id === picked) ? picked : currentStage(data.stages)
        const stage = data.stages.find((s) => s.id === id)
        return (
          <div>
            <div className="mb-5 flex flex-wrap items-center gap-4">
              <TrophyImage src={competition.icon} name={data.name} className="h-14 w-14" />
              <div>
                <h2 className="text-3xl leading-none">{data.name}</h2>
                <p className="label mt-1">{data.season_label}</p>
              </div>
            </div>
            {data.stages.length > 1 && (
              <div className="mb-5">
                <PillGroup label="Stage" value={id} onChange={setPicked} options={data.stages.map((s) => ({ value: s.id, label: s.label }))} />
              </div>
            )}
            <Stage key={id} stage={stage} clubId={clubId} european={competition.type === 'continental'} />
          </div>
        )
      }}
    </Async>
  )
}

export default function Competitions() {
  const { career } = useOutletContext()
  const [season, setSeason] = useState(null)
  const [picked, setPicked] = useState(null)
  const state = useApi(career ? `/careers/${career.id}/competitions${qs({ season })}` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <div>
      <PageHeader kicker="Europe, cups and leagues" title="Competitions" accent="cyan">
        <p className="max-w-2xl text-lg text-chalk-dim">Every table, result and fixture your game is simulating in {career.name}.</p>
      </PageHeader>
      <Async state={state} loadingLabel="Checking the calendar">
        {(data) => {
          if (!data.seasons.length) {
            return <EmptyState icon="calendar_month" title="No fixtures yet">Sync this universe’s save to bring in its fixtures, results and tables.</EmptyState>
          }
          const comp = data.competitions.find((c) => c.id === picked) || data.competitions[0]
          return (
            <div>
              <div className="mb-6 flex flex-wrap items-center gap-3">
                <PillGroup label="Season" value={data.season} onChange={setSeason} options={data.seasons.map((y) => ({ value: y, label: seasonLabel(y) }))} />
                <label className="flex items-center gap-2">
                  <span className="label">Competition</span>
                  <select value={comp.id} onChange={(e) => setPicked(Number(e.target.value))} className="rounded-lg bg-night-800 px-3 py-2 font-head font-bold uppercase ring-1 ring-white/10">
                    {TYPES.map(([type, label]) => {
                      const list = data.competitions.filter((c) => c.type === type)
                      return list.length > 0 && (
                        <optgroup key={type} label={label}>
                          {list.map((c) => <option key={c.id} value={c.id}>{c.name}{c.mine ? ' ★' : ''}</option>)}
                        </optgroup>
                      )
                    })}
                  </select>
                </label>
                <span className="text-sm text-chalk-dim">★ your club is in it</span>
              </div>
              <Season key={`${comp.id}-${data.season}`} careerId={career.id} competition={comp} season={data.season} clubId={data.my_club_id} />
            </div>
          )
        }}
      </Async>
    </div>
  )
}
