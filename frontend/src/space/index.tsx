// Space 현황 화면 입구(늦게 받는 조각) — 주소의 `?floor=` 로 처음 층을 열고, 층을 바꾸면 주소 낱말만 고친다.
import { useCallback } from 'react'
import { SpaceScreen } from './SpaceScreen.tsx'

const FLOOR_PARAM = 'floor'

function firstFloor(): string | null {
  const word = new URLSearchParams(window.location.search).get(FLOOR_PARAM)
  return word && /^C\d-\d+F$/.test(word) ? word : null
}

export default function SpaceStatus() {
  const onFloorChange = useCallback((floor: string | null) => {
    const url = new URL(window.location.href)
    if (floor) url.searchParams.set(FLOOR_PARAM, floor)
    else url.searchParams.delete(FLOOR_PARAM)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
  }, [])
  return <SpaceScreen initialFloor={firstFloor()} onFloorChange={onFloorChange} />
}
