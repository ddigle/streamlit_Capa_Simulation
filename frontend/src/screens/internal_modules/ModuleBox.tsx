// Purpose: 사이드바 「모듈」 상자 · 모듈 화면 링크 · 모듈 화면 탭 칸 — 지금 navigation.build_navigation_pages 가 그룹 상자 끝에 더하는 모듈 그룹(머리 「현황 요약」 = 모듈 색인, 아래 켜진 모듈 화면들)과 같은 모습이다.
// 켜진 모듈이 없으면 상자를 세우지 않는다(색인은 주소로만 열림). 모듈 화면 본문은 탭 칸 밖 모듈 창(ModuleWindows — R1 새 앱 안
// 창)이 그린다.
import { useEffect, useRef, useState } from 'react'
import { useShellNavigate } from '../../shell/navigate.ts'
import { Icon } from '../../ui/Icon.tsx'
import { useModuleBox, type ModulePage } from './api.ts'

export function ModuleLink(props: { page: ModulePage }) {
  const go = useShellNavigate()
  return (
    <a
      className="capa-page-link"
      href={`/${props.page.href}`}
      data-nav={props.page.href}
      onClick={(event) => {
        event.preventDefault()
        go(props.page.href)
      }}
    >
      <Icon name={props.page.icon} />
      <span>{props.page.title}</span>
    </a>
  )
}

/** 모듈 화면 탭 이름 · 아이콘 · 풍선 제목 — 주소(mod-…)마다(`moduleTabs`). 모듈 상자 답을 함께 쓴다(바깥 틀 탭 줄이 부른다). */
export function useModuleTabs(): ModuleTabs {
  return moduleTabs(useModuleBox().data?.box?.pages)
}

export type ModuleTabs = {
  labels: ReadonlyMap<string, string>
  icons: ReadonlyMap<string, string | null>
  titles: ReadonlyMap<string, string>
}

/** 모듈 화면 탭 — 주소마다 이름(지금 page_tabs_state.tab_label — 「 (구현중)」 을 뗀 글, 구현 중이라는 것은 곁 「구현중」 표지가
 *  말한다) · 아이콘(지금 page_tabs.tab_icon — 그 선언 아이콘) · 풍선 제목(지금 _tooltip 의 spec.title — 사이드바 이름 그대로). */
export function moduleTabs(pages: readonly ModulePage[] | undefined): ModuleTabs {
  const list = pages ?? []
  return {
    labels: new Map(list.map((page) => [page.href, page.tab_label ?? page.title])),
    icons: new Map(list.map((page) => [page.href, page.icon])),
    titles: new Map(list.map((page) => [page.href, page.title])),
  }
}

/** 모듈 탭 「구현중」 표지 — 주소 → 풍선 글(성숙도 L0 · L1 모듈 화면만, 지금 page_tabs.wip_title). */
export function useModuleWip(): ReadonlyMap<string, string> {
  const box = useModuleBox().data?.box
  return new Map((box?.pages ?? []).filter((page) => page.implementing).map((page) => [page.href, page.wip_title ?? '']))
}

export function ModuleBox(props: { active: string; onGo: (key: string) => void }) {
  const { active, onGo } = props
  const box = useModuleBox().data?.box ?? null
  const [open, setOpen] = useState(false)
  const last = useRef<string | null>(null)

  // 화면이 바뀐 때만 「지금 화면이 든 상자만 편다」 — 같은 화면 안에서 여닫은 것은 둔다(다른 그룹 상자와 같은 규칙).
  useEffect(() => {
    if (!box || last.current === active) return
    last.current = active
    setOpen(active === box.main || box.pages.some((page) => page.href === active))
  }, [active, box])

  if (!box) return null
  const link = (key: string, label: string, icon: string | null, className = 'capa-nav-link') => (
    <a
      key={key}
      href={`/${key}`}
      className={className}
      data-nav={key}
      aria-current={active === key ? 'page' : undefined}
      onClick={(event) => {
        event.preventDefault()
        onGo(key)
      }}
    >
      <Icon name={icon} />
      <span>{label}</span>
    </a>
  )
  return (
    <section className="capa-nav-box" data-key={`${box.slug}_box`} data-open={open || undefined}>
      <button type="button" className="capa-nav-box-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name={box.icon} />
        <span>{box.title}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="capa-nav-chevron" />
      </button>
      {open ? (
        <div className="capa-nav-box-body">
          {link(box.main, box.label, box.icon)}
          {box.pages.map((page) => link(page.href, page.title, page.icon))}
        </div>
      ) : null}
    </section>
  )
}

/** 모듈 화면 탭 칸 — 본문은 이 칸 위에 겹친 모듈 창(ModuleWindows)이 그린다. 칸에는 읽기 도구용 제목만 둔다. */
export function ModuleWindow(props: { address: string }) {
  const box = useModuleBox().data?.box
  const title = box?.pages.find((page) => page.href === props.address)?.title ?? props.address
  return (
    <div className="capa-module-window" data-testid="module-window" data-address={props.address}>
      <h1 className="capa-sr-only">{title}</h1>
    </div>
  )
}
