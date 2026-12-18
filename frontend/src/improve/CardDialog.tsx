// Purpose: 보기 전용 카드 창 — 3D 카드 핀 「자세히」 가 여는 공용 팝업(kit Dialog viewer) 안 CardWindow readOnly 와 「개선 지도에서 열기」(그 층 · 그 카드 · 그 범위로 데려감 — UI-NAV-01).
// 쓰기 칸 · 단추는 없다(CardWindow readOnly). 머리(제목 · 닫기)는 팝업 머리가 맡고 카드 창 머리 줄은 그리지 않는다(headSlot null). 데려가는 주소는 부르는 쪽이 준
// mapLink(층 · 카드 · 범위)다 — 카드 창이 싣는 링크(범위 없음) 대신 3D 에서 본 범위를 지킨다.
import { openAddress } from '../shell/navigate.ts'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { CardWindow } from './CardWindow.tsx'
import { mapHref, type MapLink } from './link.ts'
import type { ImproveCan, ImproveCategory } from './types.ts'

/** 보기 전용 — 쓰기 권한 없음(카드 창이 쓰기 단추를 그리지 않는다). */
const READ_ONLY: ImproveCan = { write: false, manage: false, categories: false, why: null }

export type CardDialogProps = {
  no: number
  onClose: () => void
  /** 「개선 지도에서 열기」 가 데려갈 곳 — 층 · 카드 · 범위(분류는 비움). */
  mapLink: MapLink
  /** 팝업 제목(핀 제목 — 카드를 받기 전에도 선다). */
  title: string
  categories: ImproveCategory[]
  /** 서버 업무 오늘(meta.today). */
  today: string
  /** 알림 줄의 화면 칸. */
  page: { title: string; href: string }
  /** 데려가기 — 기본은 주소 옮김(openAddress). 시험이 갈음한다. */
  open?: (href: string) => void
}

export function CardDialog(props: CardDialogProps) {
  const { no, onClose, mapLink } = props
  const open = props.open ?? ((href: string) => void openAddress(href))
  return (
    <Dialog open title={props.title} onClose={onClose} size="lg" kind="viewer" name="improve_card_view" testId="improve-card-dialog">
      <CardWindow
        no={no}
        readOnly
        categories={props.categories}
        can={READ_ONLY}
        limits={null}
        notices={null}
        today={props.today}
        page={props.page}
        headSlot={null}
        onClose={onClose}
        onSaved={() => undefined}
        onOpenMap={() => {
          onClose()
          open(mapHref(mapLink))
        }}
      />
    </Dialog>
  )
}
