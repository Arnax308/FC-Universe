import { useEffect, useRef, useState } from 'react'
import { Loader } from './Loading'
import Modal from './Modal'
import { ErrorState, Icon } from './ui'

const PLATE = 'skew-plate bg-flood px-6 py-2.5 text-night transition hover:brightness-110'
const PLATE_TEXT = 'unskew flex items-center gap-2 font-head text-xl font-extrabold uppercase italic'

function Picture({ draw, file, alt }) {
  const [card, setCard] = useState(null)
  const [error, setError] = useState(null)
  const first = useRef(draw) // drawn once, when the window opens
  useEffect(() => {
    let gone = false, url = null
    first.current()
      .then((canvas) => new Promise((done) => canvas.toBlob(done, 'image/png')))
      .then((blob) => {
        if (gone) return
        url = URL.createObjectURL(blob)
        setCard(url)
      })
      .catch((e) => !gone && setError(e))
    return () => { gone = true; if (url) URL.revokeObjectURL(url) }
  }, [])
  if (error) return <ErrorState error={error} />
  if (!card) return <Loader label="Printing the card" />
  return (
    <div className="flex flex-col items-center gap-5">
      <a href={card} download={`${file.replace(/[\\/:*?"<>|]/g, '-')}.png`} className={PLATE}><span className={PLATE_TEXT}><Icon name="download" className="text-2xl" /> Save picture</span></a>
      <img src={card} alt={alt} className="w-full max-w-md rounded-xl shadow-2xl" />
    </div>
  )
}

/** Button that opens a picture to save. `draw` returns a promise for its canvas. */
export default function PictureCard({ title, icon, draw, file, alt }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={PLATE}><span className={PLATE_TEXT}><Icon name={icon} className="text-2xl" /> {title}</span></button>
      <Modal open={open} onClose={() => setOpen(false)} title={title}>{open && <Picture draw={draw} file={file} alt={alt} />}</Modal>
    </>
  )
}
