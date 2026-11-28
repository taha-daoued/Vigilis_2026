import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { pageIndex, readFloor, sessionFloor, writeFloor } from '../lib/header'
import { useSession } from '../stores/session'
import { Icon } from './Icon'

/** Flèche « retour » : page précédente de la session en cours ; grisée s'il n'y en a pas. */
export function BackButton() {
  const navigate = useNavigate()
  useLocation() // redessine le bouton à chaque changement de page
  const userId = useSession((s) => s.user?.id ?? '')
  const idx = pageIndex(window.history.state)
  const floor = sessionFloor(readFloor(), userId, idx)
  useEffect(() => { writeFloor(floor) })
  return (
    <button type="button" className="btn btn-ghost !px-2 disabled:opacity-40" title="Retour" aria-label="Retour"
      disabled={idx <= floor.idx} onClick={() => navigate(-1)}>
      <Icon name="back" />
    </button>
  )
}
