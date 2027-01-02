import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { seasonLabel } from './lib/format'
import { DealPoster, DealRow } from './components/deals'
import { Async, EmptyState, Icon, PillGroup, SectionBanner, Tabs } from './components/ui'

const PAGE = 40
const SORTS = [['fee', 'Most expensive'], ['newest', 'Newest'], ['rating', 'Best player'], ['potential', 'Highest potential'], ['youngest', 'Youngest']]
const TYPES = [['', 'All deals'], ['buy', 'Transfers'], ['loan', 'Loans'], ['free', 'Free agents'], ['youth', 'Academy'], ['release', 'Releases']]

function Pick({ label, value, onChange, options }) {
  return (
    <label className="flex items-center gap-2">
      <span className="font-head text-base font-bold uppercase text-chalk-dim">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="min-h-11 rounded-lg bg-night-700 px-3 font-head text-lg font-bold uppercase">
        {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select>
    </label>
  )
}

export default function Transfers() {
  const { career } = useOutletContext()
  const [season, setSeason] = useState('')
  const [whose, setWhose] = useState('all')
  const [type, setType] = useState('')
  const [sort, setSort] = useState('fee')
  const [gender, setGender] = useState(0)
  const [term, setTerm] = useState('')
  const [q, setQ] = useState('')
  const [limit, setLimit] = useState(PAGE)
  useEffect(() => {
    const wait = setTimeout(() => setQ(term.trim()), 250)
    return () => clearTimeout(wait)
  }, [term])
  useEffect(() => setLimit(PAGE), [season, whose, type, sort, gender, q])
  const state = useApi(career ? `/careers/${career.id}/deals${qs({ season, mine: whose === 'mine' ? true : null, type, sort, gender, q, limit })}` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />

  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-display text-giant font-normal not-italic">Transfer centre</h1>
        <Tabs label="Whose deals" value={whose} onChange={setWhose} tabs={[{ id: 'all', label: 'Everyone', icon: 'public' }, { id: 'mine', label: 'Your clubs', icon: 'shield' }]} />
      </header>
      <Async state={state} loadingLabel="Ringing agents">
        {(data) => (
          <div className="space-y-10">
            {data.shortlisted > 0 && (
              <section>
                <SectionBanner title="Your shortlist" color="flood" />
                {data.shortlist.length
                  ? <ul className="grid gap-2">{data.shortlist.map((d) => <DealRow key={d.id} deal={d} careerId={career.id} />)}</ul>
                  : <p className="text-chalk-dim">None of the players on your shortlist has moved yet. When one does, the deal shows up here first.</p>}
              </section>
            )}

            {data.record && !q && <DealPoster deal={data.record} title={`${whose === 'mine' ? 'Your biggest deal' : 'Biggest deal on file'}${season ? ` of ${seasonLabel(Number(season))}` : ''}`} />}

            <section>
              <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-3">
                <label className="relative flex min-w-64 flex-1 items-center">
                  <span className="sr-only">Find a player or club</span>
                  <Icon name="search" className="pointer-events-none absolute left-3 text-2xl text-chalk-dim" />
                  <input type="search" value={term} onChange={(e) => setTerm(e.target.value)} placeholder="Find a player or club" className="min-h-11 w-full rounded-lg bg-night-700 pl-11 pr-3 placeholder:text-chalk-dim" />
                </label>
                <Pick label="Sort" value={sort} onChange={setSort} options={SORTS} />
                <Pick label="Season" value={season} onChange={setSeason} options={[['', 'All seasons'], ...data.seasons.map((y) => [y, seasonLabel(y)])]} />
              </div>
              <div className="mb-5 flex flex-wrap gap-3">
                <PillGroup label="Kind of deal" value={type} onChange={setType} options={TYPES.map(([value, label]) => ({ value, label }))} />
                <PillGroup label="Gender" value={gender} onChange={setGender} options={[{ value: 0, label: 'Men' }, { value: 1, label: 'Women' }]} />
              </div>
              {data.deals.length ? (
                <>
                  <p className="mb-3 text-chalk-dim" aria-live="polite">
                    {data.total.toLocaleString()} {data.total === 1 ? 'deal' : 'deals'}
                    {sort === 'fee' && data.total > data.with_fee && `, ${data.with_fee} with a known fee. The save only keeps fees for your own clubs, so the rest follow by player rating.`}
                  </p>
                  <ul className={`grid gap-2 transition-opacity ${state.loading ? 'opacity-60' : ''}`}>{data.deals.map((d) => <DealRow key={d.id} deal={d} careerId={career.id} />)}</ul>
                  {data.total > data.deals.length && limit < 1000 && (
                    <div className="mt-6 flex justify-center">
                      <button type="button" disabled={state.loading} onClick={() => setLimit(limit + PAGE)} className="skew-plate bg-club-1 px-8 py-3 text-club-ink transition hover:brightness-110 disabled:opacity-60"><span className="unskew block font-head text-xl font-extrabold uppercase italic">Show more</span></button>
                    </div>
                  )}
                </>
              ) : <EmptyState icon="swap_horiz" title="No deals found">{q || type || season || whose === 'mine' ? 'Try another season, kind of deal or name.' : 'Deals show up once players change clubs in your save and you sync it.'}</EmptyState>}
            </section>
          </div>
        )}
      </Async>
    </div>
  )
}
