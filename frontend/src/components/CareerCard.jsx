import { useEffect, useState } from 'react'
import { apiGet } from '../lib/api'
import { drawCareerCard } from '../lib/careerCard'
import { Loader } from './Loading'
import Modal from './Modal'
import { ErrorState, Icon } from './ui'

const PLATE = 'skew-plate bg-flood px-6 py-2.5 text-night transition hover:brightness-110'
const PLATE_TEXT = 'unskew flex items-center gap-2 font-head text-xl font-extrabold uppercase italic'

function Picture({ career }) {
  const [card, setCard] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let gone = false, url = null
    Promise.all([apiGet(`/careers/${career.id}/profile`), apiGet(`/careers/${career.id}/chapters`)])
      .then(([profile, story]) => drawCareerCard({ career, profile: profile.data, ...story }))
      .then((canvas) => new Promise((done) => canvas.toBlob(done, 'image/png')))
      .then((blob) => {
        if (gone) return
        url = URL.createObjectURL(blob)
        setCard(url)
      })
      .catch((e) => !gone && setError(e))
    return () => { gone = true; if (url) URL.revokeObjectURL(url) }
  }, [career])
  if (error) return <ErrorState error={error} />
  if (!card) return <Loader label="Printing the card" />
  const file = `${career.name} career card`.replace(/[\\/:*?"<>|]/g, '')
  return (
    <div className="flex flex-col items-center gap-5">
      <a href={card} download={`${file}.png`} className={PLATE}><span className={PLATE_TEXT}><Icon name="download" className="text-2xl" /> Save picture</span></a>
      <img src={card} alt={`${career.manager_name}’s career: clubs, trophies and best players`} className="w-full max-w-md rounded-xl shadow-2xl" />
    </div>
  )
}

/** Button that turns the career into a picture to save. */
export default function CareerCard({ career }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={PLATE}><span className={PLATE_TEXT}><Icon name="id_card" className="text-2xl" /> Career card</span></button>
      <Modal open={open} onClose={() => setOpen(false)} title="Career card">{open && <Picture career={career} />}</Modal>
    </>
  )
}
