// Purpose: 사이드바 — 앱 이름 · HOME · 그룹 상자(지금 화면이 든 그룹만 펴고 같은 화면 안에서는 사용자가 여닫은 대로) · 「조회 조건」 구역(조건 패널 + 화면 카드 칸) · Support 상자 · 앱 정보 카드.
// 차례 · 라벨은 서버
// 껍데기 목록(navigation · app.py 선언에서 뽑음)을 그대로 그린다. 새 화면 전용 상자(react_groups — 머리 없는 상자)는 선언한
// 상자 바로 뒤에 같은 꼴로 서고, 화면 칸 조건 한 줄(PageConditionRow)은 화면이 SidebarPageCondition 안에 꽂는다.
import { useQueryClient } from '@tanstack/react-query'
import { Fragment, useEffect, useRef, useState, type ReactNode } from 'react'
import type { CreditLine } from '../api/queries.ts'
import type { ConditionRow, Conditions, Manifest, ReactGroup, ScreenDecl } from '../api/types.ts'
import { endPreview } from '../state/gradePreview.ts'
import { StButton } from '../ui/stlike/stlike.tsx'
import { SHELL_TEXT } from '../text/shell.ts'
import { Help } from '../ui/controls.tsx'
import { Icon } from '../ui/Icon.tsx'
import { Tipped } from '../ui/Tip.tsx'
import { ModuleBox } from '../screens/internal_modules/ModuleBox.tsx'
import { CommunityBox } from '../screens/community/CommunityBox.tsx'
import { BrandLabel } from './intro/BrandLabel.tsx'
import { watchPageBox } from './pageBoxReveal.ts'

function NavLink(props: {
  screen: ScreenDecl
  label?: string
  active: boolean
  onGo: (key: string) => void
  className?: string
}) {
  return (
    <a
      href={props.screen.path}
      className={props.className ?? 'capa-nav-link'}
      data-nav={props.screen.id}
      aria-current={props.active ? 'page' : undefined}
      onClick={(event) => {
        event.preventDefault()
        props.onGo(props.screen.id)
      }}
    >
      <Icon name={props.screen.icon} />
      <span>{props.label ?? props.screen.title}</span>
    </a>
  )
}

function Box(props: {
  slug: string
  title: string
  icon: string | null
  open: boolean
  onToggle: () => void
  children: ReactNode
}) {
  return (
    <section className="capa-nav-box" data-key={`${props.slug}_box`} data-open={props.open || undefined}>
      <button type="button" className="capa-nav-box-head" aria-expanded={props.open} onClick={props.onToggle}>
        <Icon name={props.icon} />
        <span>{props.title}</span>
        <Icon name={props.open ? 'expand_less' : 'expand_more'} className="capa-nav-chevron" />
      </button>
      {props.open ? <div className="capa-nav-box-body">{props.children}</div> : null}
    </section>
  )
}

/** 값 칸이 말줄임됐을 때만 전체 글을 브라우저 풍선(title)으로 — 지금 help 없는 한 줄 단추(st.button wrap=False — Streamlit
 *  addTitleTooltip: 말줄임이면 title). 마우스가 들어올 때 잰다. */
export function overflowTitle(button: HTMLElement, value: string): void {
  const text = button.querySelector<HTMLElement>('.capa-condition-value')
  if (text && text.scrollWidth > text.clientWidth + 1) button.setAttribute('title', value)
  else button.removeAttribute('title')
}

/** 조회 조건 값 칸 — 지금 condition_field 의 st.button(help 가 있으면 Streamlit 풍선, 없으면 말줄임 때만 title). */
function ConditionField(props: { row: ConditionRow; onOpen?: ((slug: ConditionRow['slug']) => void) | undefined }) {
  const { row } = props
  const button = (
    <button
      type="button"
      className="capa-condition-field"
      data-key={`sidebar_${row.slug}_field`}
      data-pending={row.pending || undefined}
      data-accent={row.accent || undefined}
      disabled={row.disabled ?? false}
      onPointerEnter={row.help ? undefined : (event) => overflowTitle(event.currentTarget, row.value)}
      onClick={() => props.onOpen?.(row.slug)}
    >
      <Icon name={row.icon} />
      <span className="capa-condition-value">{row.value}</span>
      <Icon name="unfold_more" className="capa-condition-chevron" />
    </button>
  )
  if (!row.help) return button
  return (
    <Tipped text={row.help} className="capa-condition-tip" stretch markdown={false}>
      {button}
    </Tipped>
  )
}

export type PageConditionRowProps = {
  /** 칸 열쇠 낱말 — DOM `data-slug="page_<slug>"`, 값 단추 `data-key="sidebar_page_<slug>_field"`. */
  slug: string
  name: string
  /** 값 칸 — 주면 값 단추 대신 이것(DateRangeField 처럼 제 값 칸이 있는 부품은 `field` 로 넘기고 name 줄은 그리지 않는다). */
  field?: ReactNode
  /** 값 단추 글(field 를 주지 않을 때). */
  value?: string
  icon?: string | null
  /** 이름 줄 끝 상태 표지(공통 줄 status 꼴). */
  status?: { text: string; color?: string; icon?: string } | null
  /** 값 단추 풍선(잠긴 동안은 why 가 먼저). */
  help?: string | null
  disabled?: boolean
  /** 잠긴 까닭(잠긴 동안만 풍선 — UI-INP-07). */
  why?: string | null
  stale?: boolean
  onOpen?: () => void
}

/** 화면 칸 조건 한 줄 — 공통 줄과 같은 짜임(이름 줄 + 값 단추). 화면은 SidebarPageCondition 안에 둔다. 잠긴 단추는 감싼 칸이 초점을
 *  받아 까닭 풍선을 키보드로도 연다. */
export function PageConditionRow(props: PageConditionRowProps) {
  const locked = props.disabled ?? false
  const value = props.value ?? ''
  const tip = (locked ? props.why : null) ?? props.help ?? null
  const field = props.field ?? (
    <button
      type="button"
      className="capa-condition-field"
      data-key={`sidebar_page_${props.slug}_field`}
      disabled={locked}
      onPointerEnter={tip ? undefined : (event) => overflowTitle(event.currentTarget, value)}
      onClick={props.onOpen}
    >
      <Icon name={props.icon} />
      <span className="capa-condition-value">{value}</span>
      <Icon name="unfold_more" className="capa-condition-chevron" />
    </button>
  )
  return (
    <div className="capa-condition" data-slug={`page_${props.slug}`} data-stale={props.stale ? 'true' : undefined}>
      {props.field ? null : (
        <div className="capa-condition-name">
          <span>{props.name}</span>
          {props.status ? (
            <span className="capa-condition-status" data-color={props.status.color} data-icon={props.status.icon}>
              <Icon name={props.status.icon} />
              {props.status.text}
            </span>
          ) : null}
        </div>
      )}
      {tip && !props.field ? (
        <Tipped text={tip} className="capa-condition-tip" stretch markdown={false} focusable={locked}>
          {field}
        </Tipped>
      ) : (
        field
      )}
    </div>
  )
}

export function ConditionPanel(props: {
  conditions: Conditions | undefined
  setPageConditionSlot?: ((element: HTMLElement | null) => void) | undefined
  onOpen?: ((slug: ConditionRow['slug']) => void) | undefined
  /** 공통 줄이 없어도 화면 칸 자리를 세우는 화면(navigation `has_page_conditions`). */
  pageOnly?: boolean | undefined
}) {
  const { setPageConditionSlot } = props
  const rows = props.conditions?.rows ?? []
  if (!rows.length && !props.pageOnly) return null
  return (
    <div className="capa-conditions" data-key="sidebar_conditions_box">
      {rows.map((row) => (
        <div key={row.slug} className="capa-condition" data-slug={row.slug} data-stale={row.stale ? 'true' : undefined}>
          <div className="capa-condition-name">
            <span>{row.name}</span>
            {row.status ? (
              <span className="capa-condition-status" data-color={row.status.color} data-icon={row.status.icon}>
                <Icon name={row.status.icon} />
                {row.status.text}
              </span>
            ) : null}
          </div>
          <ConditionField row={row} onOpen={props.onOpen} />
          {row.mark ? (
            <span className="capa-condition-mark" data-key={`sidebar_${row.slug}_lock_mark`}>
              {row.mark.text}
              <Help text={row.mark.help} />
            </span>
          ) : null}
        </div>
      ))}
      {/* 화면 칸(HOME 「공정 필터」 · 「주요공정 히트맵」) — 지금 page_condition_slot 차례. */}
      <div className="capa-page-conditions" ref={setPageConditionSlot} />
    </div>
  )
}

/** 로그아웃 주소에 지금 화면 경로를 싣는다(지금 sso_identity.logout_url — `/` 면 싣지 않는다 · 로그아웃 화면이 다시 정화). */
function logoutHref(base: string): string {
  const back = `${window.location.pathname}${window.location.search}`
  return back === '/' ? base : `${base}?${new URLSearchParams({ next: back }).toString()}`
}

/** 「끝내기」 — 「이 등급으로 보기」 를 끝내고 실제 등급의 화면으로 돌아온다(지금 카드 칸 안 tertiary 단추 grade_preview_end). */
function PreviewEnd(props: { label: string }) {
  const client = useQueryClient()
  return (
    <StButton kind="tertiary" name="grade_preview_end" onClick={() => endPreview(client)}>
      {props.label}
    </StButton>
  )
}

/** 앱 정보 카드 셋째 줄(통합인증 켜짐) — 「이름 · 부서 · (등급 표지) · 로그아웃」 + 남은 시간 꼬리. 사람 글은 글로만 그린다. */
export function CreditSsoLine(props: { line: CreditLine }) {
  const { line } = props
  return (
    <>
      <div data-key="sidebar_app_credits_sso">
        {line.parts.map((part) => `${part} · `).join('')}
        <a href={logoutHref(line.logout.href)} target="_self">
          {line.logout.label}
        </a>
        {line.suffix ?? ''}
      </div>
      {line.end ? <PreviewEnd label={line.end} /> : null}
    </>
  )
}

export function Sidebar(props: {
  manifest: Manifest
  active: string
  conditions: Conditions | undefined
  showConditions: boolean
  credits: string[] | undefined
  /** 앱 정보 카드 셋째 줄 — 통합인증 켜짐에 신원이 있을 때만. */
  creditsSso?: CreditLine | null | undefined
  onGo: (key: string) => void
  setCardSlot: (element: HTMLElement | null) => void
  setPageBoxSlot?: (element: HTMLElement | null) => void
  setPageConditionSlot?: (element: HTMLElement | null) => void
  onCollapse: () => void
  onOpenCondition?: (slug: ConditionRow['slug']) => void
  /** 지금 화면이 공통 줄 없이도 화면 칸 조건을 세우나(navigation `has_page_conditions` — 멈춘 화면은 거짓). */
  pageConditions?: boolean
}) {
  const { manifest, active, onGo, credits, setCardSlot, setPageBoxSlot, conditions, showConditions, onCollapse } = props
  const byId = new Map(manifest.screens.map((screen) => [screen.id, screen]))
  const reactGroups = manifest.react_groups ?? []
  const [open, setOpen] = useState<Record<string, boolean>>({})
  const lastActive = useRef<string | null>(null)

  // 화면이 바뀐 때만 「지금 화면이 든 그룹만 편다」 로 되돌린다 — 같은 화면 안에서 여닫은 것은 둔다.
  // Support 는 그 안 화면으로 들어온 때만 편다(떠날 때 억지로 접지 않는다 — app.py 와 같은 규칙).
  useEffect(() => {
    if (lastActive.current === active) return
    lastActive.current = active
    setOpen((before) => {
      const next: Record<string, boolean> = { ...before }
      for (const group of manifest.groups) {
        if (group.subpages.length) next[group.slug] = group.main === active || group.subpages.includes(active)
      }
      for (const group of manifest.react_groups ?? []) next[group.slug] = group.pages.includes(active)
      if (manifest.support.pages.includes(active)) next.support = true
      return next
    })
  }, [active, manifest])

  const toggle = (slug: string) => setOpen((before) => ({ ...before, [slug]: !before[slug] }))
  const home = byId.get(manifest.home)
  // 새 화면 상자 — 「현황 요약」 줄 없이 페이지 링크만. 자리(after)가 그리는 상자에 없으면 상자들 끝에 선다.
  const groupSlugs = new Set(manifest.groups.filter((group) => byId.has(group.main)).map((group) => group.slug))
  const reactBox = (group: ReactGroup) => (
    <Box
      key={group.slug}
      slug={group.slug}
      title={group.title}
      icon={group.icon}
      open={open[group.slug] ?? false}
      onToggle={() => toggle(group.slug)}
    >
      {group.pages.map((name) => {
        const screen = byId.get(name)
        return screen ? <NavLink key={name} screen={screen} active={active === name} onGo={onGo} /> : null
      })}
    </Box>
  )
  const reactAfter = (slug: string | null) => reactGroups.filter((group) => group.after === slug).map(reactBox)
  const reactLoose = reactGroups.filter((group) => group.after !== null && !groupSlugs.has(group.after)).map(reactBox)

  // 화면 조작 상자가 바닥 앱 정보 카드에 걸린 채 서면 사이드바가 그만큼 굴린다(지금 page_box_reveal — pageBoxReveal.ts).
  const side = useRef<HTMLElement>(null)
  useEffect(() => (side.current ? watchPageBox(side.current) : undefined), [])

  return (
    <nav className="capa-sidebar" data-testid="capa-shell-sidebar" aria-label="화면" ref={side}>
      <div className="capa-brand capa-sidebar-brand">
        {/* 앱 이름 라벨 + Summary 단추(입장 화면 섬 — 서버 조각이 오기 전에는 이름만). */}
        <BrandLabel
          fallback={
            <>
              <img src="/app/static/icons/capa_mark.svg" alt="" width={30} height={30} />
              <div>
                <div className="capa-brand-name">{SHELL_TEXT.appName}</div>
                <div className="capa-brand-sub">{SHELL_TEXT.appSub}</div>
              </div>
            </>
          }
        />
        <button type="button" className="capa-sidebar-toggle" data-key="sidebar_collapse" aria-label="사이드바 접기" onClick={onCollapse}>
          <Icon name="keyboard_double_arrow_left" />
        </button>
      </div>
      {home ? (
        <NavLink screen={home} active={active === home.id} onGo={onGo} className="capa-nav-home" />
      ) : null}
      {reactAfter(null)}
      {manifest.groups.map((group) => {
        const main = byId.get(group.main)
        if (!main) return null
        if (!group.subpages.length) {
          return (
            <Fragment key={group.slug}>
              <section className="capa-nav-box capa-nav-single" data-key={`${group.slug}_box`}>
                <NavLink screen={main} active={active === main.id} onGo={onGo} className="capa-nav-box-head" />
              </section>
              {reactAfter(group.slug)}
            </Fragment>
          )
        }
        return (
          <Fragment key={group.slug}>
            <Box
              slug={group.slug}
              title={main.title}
              icon={main.icon}
              open={open[group.slug] ?? false}
              onToggle={() => toggle(group.slug)}
            >
              <NavLink screen={main} label={manifest.group_main_label} active={active === main.id} onGo={onGo} />
              {group.subpages.map((name) => {
                const screen = byId.get(name)
                return screen ? <NavLink key={name} screen={screen} active={active === name} onGo={onGo} /> : null
              })}
            </Box>
            {reactAfter(group.slug)}
          </Fragment>
        )
      })}
      {reactLoose}
      {/* 모듈 상자 — 켜진 모듈이 있을 때만 그룹 상자 끝에 선다(지금 navigation 의 모듈 그룹). */}
      <ModuleBox active={active} onGo={onGo} />
      {/* 커뮤니티 상자 — 상태 창구가 켜짐일 때만 모듈 상자 뒤에 선다(껍데기 목록 밖). */}
      <CommunityBox active={active} onGo={onGo} />
      <div className="capa-sidebar-conditions" data-shown={showConditions || undefined}>
        {showConditions ? (
          <div className="capa-section-title" data-key="sidebar_section_conditions">
            <span>{manifest.conditions_section.title}</span>
            <span className="capa-section-hint">{manifest.conditions_section.hint}</span>
          </div>
        ) : null}
        {showConditions ? (
          <ConditionPanel
            conditions={conditions}
            setPageConditionSlot={props.setPageConditionSlot}
            onOpen={props.onOpenCondition}
            pageOnly={props.pageConditions ?? false}
          />
        ) : null}
        {/* 화면 조작 상자(Space 「Space 도면」) — 조건 패널 바로 밑 · 카드 위(지금 page_box_key 차례). */}
        <div className="capa-sidebar-page-box" ref={setPageBoxSlot} />
        <div className="capa-sidebar-cards" ref={setCardSlot} />
      </div>
      <div className="capa-sidebar-bottom">
        <Box
          slug="sidebar_admin"
          title={manifest.support.label}
          icon={manifest.support.icon}
          open={open.support ?? false}
          onToggle={() => toggle('support')}
        >
          {manifest.support.pages.map((name) => {
            const screen = byId.get(name)
            return screen ? <NavLink key={name} screen={screen} active={active === name} onGo={onGo} /> : null
          })}
        </Box>
        <footer className="capa-credits" data-key="sidebar_app_credits">
          {(credits ?? []).map((line) => (
            <div key={line}>{line}</div>
          ))}
          {props.creditsSso ? <CreditSsoLine line={props.creditsSso} /> : null}
        </footer>
      </div>
    </nav>
  )
}
