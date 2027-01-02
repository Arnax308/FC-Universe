import { apiGet } from '../lib/api'
import { drawCareerCard } from '../lib/careerCard'
import PictureCard from './PictureCard'

/** Button that turns the career into a picture to save. */
export default function CareerCard({ career }) {
  const draw = async () => {
    const [profile, story] = await Promise.all([apiGet(`/careers/${career.id}/profile`), apiGet(`/careers/${career.id}/chapters`)])
    return drawCareerCard({ career, profile: profile.data, ...story })
  }
  return <PictureCard title="Career card" icon="id_card" draw={draw} file={`${career.name} career card`} alt={`${career.manager_name}’s career: clubs, trophies and best players`} />
}
