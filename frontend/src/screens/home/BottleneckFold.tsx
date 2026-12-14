// Purpose: HOME 상세 B/N 10위까지 + 펼치기 — 처음에는 1 – 10위만(라벨 · 월 두 그릇을 서버 접은 높이로 자르고 그 위에 서버 10줄 짝 그림을 얹음), 두 칸 끝 짝 줄에 「11 – 20위 펼치기 ▾」 · 「접기 ▴」.
// 짝 그림은 그림 높이 자체가 접은 높이라 9 · 10위 칸 풍선이 그릇 안에서 선다(받은 그림을 자르기만 하면 10위 풍선 아래가 잘림). 받은 그림은 짝 밑에 그대로 그려 둔다 —
// 인쇄는 자르기를 풀고 짝을 숨겨 받은 그림(스무 줄)을 찍는다(접힌 줄이 인쇄에서 빠지지 않게). 펼침은 이 화면에 머무는 동안 기억한다(화면 값).
// 따라 보는 공정이 접힌 순위에도 있으면 펼치기 단추의 공용 풍선에만 「접힌 순위에 같은 공정 n칸」 을 그때 더한다(화면 글 · 배지 없음).
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { FigurePayload } from '../../charts/index.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import { BN_FOLLOW } from './follow.ts'
import type { MarkCell } from './overlay/marks.ts'
import { SCREEN, type BoardSlots, type FoldDraw } from './types.ts'

/** 펼침(화면 값) — 처음에는 접힘. */
export const BN_UNFOLD = 'bn.unfold'

/** 서버 새 덩이 home/bottleneck.fold — 머리 · 줄 높이 · 접는 순위 · 순위 수 · 접은 높이(px). */
export type FoldBlock = { head: number; row: number; fold_rank: number; ranks: number; height: number }

/** 접은 꼴 10줄 짝 덩이(home/bottleneck.labels.fold · months.fold — 옛 응답이면 없음: 그릇만 자른다). */
export type FoldPair = { labels?: FigurePayload | undefined; months?: FigurePayload | undefined }

export const FOLD_TEXT = {
  open: (fold: FoldBlock) => `${fold.fold_rank + 1} – ${fold.ranks}위 펼치기 ▾`,
  close: '접기 ▴',
  hidden: (count: number) => `접힌 순위에 같은 공정 ${count}칸`,
} as const

/** 받은 그림(감싸개 바로 밑, 또는 화면 자리 감싸개 capa-home-fig 바로 밑의 figure). */
const RECEIVED = ':scope > figure.capa-chart, :scope > .capa-home-fig > figure.capa-chart'

function FoldBox(props: { side: 'labels' | 'months'; figure: ReactNode; draw?: FoldDraw | undefined; pair?: FigurePayload | undefined; height: number }) {
  const [open] = useScreenValue(SCREEN, BN_UNFOLD, false)
  const box = useRef<HTMLDivElement>(null)
  const paired = !open && props.pair !== undefined && props.draw !== undefined
  // 짝을 얹은 동안 그 밑에 가려진 받은 그림은 읽기 도구에서 숨긴다 — 같은 이름 그림이 둘로 들리지 않게. 숨김은 그 figure 하나에만 단다:
  // 월 칸 감싸개에는 키보드 칸 판 · 따라 보기 겹층이 함께 들어 있다. 그림 자리 모양은 바꾸지 않는다(바꾸면 받은 그림을 다시 그린다).
  useLayoutEffect(() => {
    const received = box.current?.querySelector(RECEIVED)
    if (!received) return
    if (paired) received.setAttribute('aria-hidden', 'true')
    else received.removeAttribute('aria-hidden')
  })
  return (
    <div ref={box} className="capa-home-bn-fold" data-side={props.side} data-folded={open ? undefined : ''} style={{ ['--home-bn-fold' as string]: `${props.height}px` }}>
      {props.figure}
      {paired && props.pair && props.draw ? <div className="capa-home-bn-fold-pair">{props.draw(props.pair)}</div> : null}
    </div>
  )
}

/** 라벨 칸 끝 짝 줄의 펼치기 · 접기 단추. */
function FoldKey(props: { fold: FoldBlock; cells: readonly MarkCell[] }) {
  const [open, setOpen] = useScreenValue(SCREEN, BN_UNFOLD, false)
  const [process] = useScreenValue<string | null>(SCREEN, BN_FOLLOW, null)
  // 마지막으로 따라 본 공정 — 칸에서 단추로 손을 옮기면(떠남) 따라 보기는 걷히므로 그 공정을 쥔다. 상세 B/N 두 그릇 밖 다른 그림에 올리면
  // 놓는다(한참 전에 따라 본 공정 몫이 풍선에 남지 않게).
  const [last, setLast] = useState<string | null>(null)
  if (process !== null && process !== last) setLast(process)
  useEffect(() => {
    if (last === null) return
    const elsewhere = (event: Event) => {
      const figure = event.target instanceof Element ? event.target.closest('figure.capa-chart') : null
      if (figure && !figure.closest('.capa-home-bn-fold')) setLast(null)
    }
    document.addEventListener('pointerover', elsewhere)
    return () => document.removeEventListener('pointerover', elsewhere)
  }, [last])
  const tip = useTip('center')
  const hidden = last === null ? 0 : props.cells.filter((cell) => cell.process === last && (cell.rank ?? 0) > props.fold.fold_rank).length
  const text = !open && hidden > 0 ? FOLD_TEXT.hidden(hidden) : null
  return (
    <div className="capa-home-bn-foot" data-side="labels">
      <span className="capa-home-bn-unfold-wrap" {...tip.handlers}>
        <button
          type="button"
          className="capa-home-bn-unfold"
          data-key="home_bn_unfold"
          aria-expanded={open}
          aria-describedby={text && tip.open ? tip.id : undefined}
          onClick={() => setOpen(!open)}
        >
          {open ? FOLD_TEXT.close : FOLD_TEXT.open(props.fold)}
        </button>
        {text ? <TipBubble tip={tip} text={text} /> : null}
      </span>
    </div>
  )
}

/** 지금 보이는 순위 끝 — 접힘이면 접는 순위, 펼침이면 없음(전부). 따라 보기 · 키보드 칸이 접힌 순위를 빼게 한다. */
export function FoldLimit(props: { fold: FoldBlock | undefined; children: (limit: number | undefined) => ReactNode }) {
  const [open] = useScreenValue(SCREEN, BN_UNFOLD, false)
  const folds = props.fold !== undefined && props.fold.ranks > props.fold.fold_rank
  return props.children(folds && !open ? props.fold?.fold_rank : undefined)
}

/** 접기 자리(slots.bnFold) — 순위가 접는 순위 이하면 자리를 내지 않는다(단추 · 짝 줄 없음). */
export function bnFoldSlot(fold: FoldBlock | undefined, cells: readonly MarkCell[], pair: FoldPair): BoardSlots['bnFold'] {
  if (!fold || fold.ranks <= fold.fold_rank) return undefined
  return {
    labels: (figure, draw) => <FoldBox side="labels" figure={figure} draw={draw} pair={pair.labels} height={fold.height} />,
    months: (figure, draw) => <FoldBox side="months" figure={figure} draw={draw} pair={pair.months} height={fold.height} />,
    foot: [<FoldKey key="labels" fold={fold} cells={cells} />, <div key="months" className="capa-home-bn-foot" data-side="months" aria-hidden="true" />],
  }
}
