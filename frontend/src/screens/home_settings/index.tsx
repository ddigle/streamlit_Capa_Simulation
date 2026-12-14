// Purpose: 「HOME 설정」 — 사이드바 상자(조회 조건 패널 바로 밑 · 「LOB 표시 조건」 카드 위)와 그 팝업(쓰는 묶음 다섯 탭).
// 지금 앱
// components/home_settings.py 와 같은 자리 · 같은 꼴(결정 9). HOME 화면(HOME 보기 갈래)이 사이드바에 <HomeSettingsBox /> 하나를 둔다.
//
// - 상자는 전폭 단추다(누르면 팝업 · 오른쪽 끝 ⇕). 읽어 두고 저장하지 않은 Past Data 가 있으면 왼쪽 주황 띠 · 팝업 안 Past Data 탭 점,
//   계산이 멈췄으면 잠긴 채 같은 자리에 선다(까닭 풍선).
// - 팝업 안 탭은 모두 그려 두고 고른 탭만 보인다 — 탭을 옮겨도 고친 칸이 남는다(지금 stateful_tabs). 닫으면 제출하지 않은 편집은
//   사라진다(Past Data 대기만 남는다 — Q8 가).
// - 재료는 팝업을 열 때마다 다시 받는다(남의 저장을 놓치지 않게). 저장은 편집기마다 그 자리에서 하고 결과 글은 누른 단추 바로 밑.
import { useQueryClient } from '@tanstack/react-query'
import { useContext, useEffect, useLayoutEffect, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { Source } from '../../api/queries.ts'
import { PageBoxSlotContext } from '../../shell/slots.tsx'
import { useApp } from '../../state/app.ts'
import { Icon } from '../../ui/Icon.tsx'
import { closeModal, MODAL_PROPS, openModal } from '../../ui/modal.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import { refusalText, settingsKey, useHomeSettings, useHomeSettingsBox, type SettingsData, type Toggles } from './api.ts'
import { alertsStore } from '../../state/alerts.ts'
import { CasesTab } from './CasesTab.tsx'
import { DisplayTab } from './DisplayTab.tsx'
import { MonthlyTab, ThresholdTab } from './MonthlyTabs.tsx'
import { clearNotices } from './parts.tsx'
import { PastTab } from './PastTab.tsx'
import { hasPastDraft, usePastDraft } from './pending.ts'
import { PAST_TAB, closeHomeSettings, openHomeSettings, setHomeSettingsTab, useHomeSettingsDialog } from './state.ts'
import './settings.css'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'

export { CASES_TAB, PAST_TAB, openHomeSettings } from './state.ts'

// 상자 글 — 지금 home_settings.SETTINGS_TITLE · SETTINGS_HELP · PENDING_HELP · STOPPED_HELP 와 같다. 재료를 받기 전에도 상자가 서야
// 해서(사이드바가 흔들리지 않게) 첫 글만 여기 두고, 받은 뒤에는 서버 글(texts)을 쓴다.
const BOX_TITLE = 'HOME 설정'

type BoxProps = {
  /** 계산 대상(리비전 · 조회기간) — 비우면 앱 전체 값. */
  source?: Source
  /** HOME 「LOB 표시 조건」 토글(Past Data 포함 · EDP 포함 · 확보율 보정) — 비우면 지금 앱 기본값. */
  toggles?: Toggles | null
  /** HOME 계산이 멈춘 회차 — 상자를 잠근다. */
  stopped?: boolean
  /** 상자를 꽂을 자리 — 비우면 바깥 틀의 화면 조작 상자 칸(PageBoxSlot). */
  slot?: HTMLElement | null
}

export function HomeSettingsBox(props: BoxProps) {
  const slotFromShell = useContext(PageBoxSlotContext)
  const slot = props.slot ?? slotFromShell
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const source = props.source ?? { revision, period }
  const open = useHomeSettingsDialog((state) => state.open)
  const drafts = usePastDraft()
  const pending = hasPastDraft(drafts)
  const texts = useHomeSettingsBox().data?.texts ?? null
  // 팝업 재료가 계산 멈춤(`stopped`)을 말하면 HOME 이 넘긴 값이 없어도 상자를 잠근다 — 지금 화면은 멈춘 회차에 팝업을 열 수 없다.
  // 잠긴 동안은 그 물음을 살려 두어(창 초점 · 다시 그리기마다 다시 묻는다) 멈춤이 풀리면 상자도 풀린다.
  const queryClient = useQueryClient()
  const held = queryClient.getQueryData<SettingsData>(settingsKey(source, props.toggles ?? null))
  const serverStopped = useHomeSettings(source, props.toggles ?? null, open || Boolean(held?.stopped)).data?.stopped ?? null
  const stopped = (props.stopped ?? false) || Boolean(serverStopped)
  useEffect(() => {
    if (stopped && open) closeHomeSettings()
  }, [stopped, open])
  const tip = stopped ? (serverStopped ?? texts?.stopped_help ?? '') : pending ? (texts?.pending_help ?? '') : (texts?.box_help ?? '')
  // 상자 단추 풍선 — 지금 st.button(help=) 풍선과 같은 공용 풍선 부품(마우스 1초 · 초점 0.8초, 맨 글).
  const boxTip = useTip('center')
  const box = (
    <div className="hs-settings-box" data-key={`sidebar_dialog_box_home_settings${pending ? '_pending' : ''}`} data-pending={pending || undefined}>
      <button
        type="button"
        className="hs-settings-button"
        data-testid="home-settings-open"
        disabled={stopped}
        aria-describedby={tip ? boxTip.id : undefined}
        aria-haspopup="dialog"
        onClick={() => openHomeSettings()}
        {...(tip ? boxTip.handlers : {})}
      >
        <Icon name="settings" />
        <span className="hs-settings-label">{texts?.title ?? BOX_TITLE}</span>
        {stopped ? null : <span className="hs-settings-mark" aria-hidden="true">⇕</span>}
      </button>
      {tip ? <TipBubble tip={boxTip} text={tip} /> : null}
    </div>
  )
  return (
    <>
      {slot ? createPortal(box, slot) : box}
      <HomeSettingsDialog open={open && !stopped} source={source} toggles={props.toggles ?? null} />
    </>
  )
}

function TabPanel(props: { active: boolean; children: ReactNode; label: string }) {
  return (
    <div role="tabpanel" aria-label={props.label} hidden={!props.active} className="hs-tabpanel">
      {props.children}
    </div>
  )
}

export function HomeSettingsDialog(props: { open: boolean; source: Source; toggles: Toggles | null }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const tab = useHomeSettingsDialog((state) => state.tab)
  const settings = useHomeSettings(props.source, props.toggles, props.open)
  const drafts = usePastDraft()
  // 화면 탭을 옮겨 이 화면이 <Activity hidden> 으로 숨으면 effect 가 걷힌다 — 그때 모달을 닫아 둔다(숨은 모달이 맨 위 층에 남아
  // 다른 화면을 막지 않게). 열림 값(브라우저 값)은 그대로라 돌아오면 effect 가 다시 연다. 숨기며 닫은 close 사건은 닫기로 읽지 않는다.
  const hiding = useRef(false)
  useEffect(() => {
    const element = dialog.current
    if (!element) return
    hiding.current = false
    // 여닫기 · 초점(열면 팝업 칸 · 닫으면 연 자리)은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog).
    if (props.open) openModal(element)
    else closeModal(element)
    if (!props.open) clearNotices()
    return () => {
      if (!element.open) return
      hiding.current = true
      element.close()
    }
  }, [props.open])
  const dismiss = () => {
    if (!hiding.current) closeHomeSettings()
  }
  const failed = settings.data?.error ?? null
  const data = failed ? undefined : settings.data
  const tabs = data?.texts.tabs ?? []
  // 팝업 몸이 구르는 동안 붙는 표 머리 줄(라인 그룹 — local.pageHead)은 붙박이 탭 줄 밑에 선다 — 탭 줄 높이를 팝업에 적는다(ui/pageHead 의
  // --capa-pagehead-inset 을 안 표가 물려받음).
  const tabRow = useRef<HTMLDivElement>(null)
  const shown = Boolean(props.open && data)
  useLayoutEffect(() => {
    const row = tabRow.current
    const box = dialog.current
    if (!shown || !row || !box) return
    // 소수 높이 그대로(offsetHeight 는 정수로 반올림해 붙은 머리 줄이 탭 줄 밑에서 뜬다).
    const measure = () => box.style.setProperty('--capa-pagehead-inset', `${row.getBoundingClientRect().height}px`)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(row)
    return () => observer.disconnect()
  }, [shown])
  // 공용 프로필을 읽지 못하면 지금 화면처럼 「데이터 Error」 마크와 HM-01 알림(알림창 · Alarm)이다.
  useEffect(() => {
    if (failed) alertsStore.getState().ingest([failed.note], { title: 'HOME', href: '' })
  }, [failed])
  return (
    <dialog
      ref={dialog}
      className="capa-dialog hs-dialog"
      data-testid="home-settings-dialog"
      aria-labelledby="home-settings-title"
      onClose={dismiss}
      onCancel={dismiss}
      {...MODAL_PROPS}
    >
      <header className="capa-dialog-head hs-dialog-head">
        <h2 id="home-settings-title">
          <Icon name="settings" /> {data?.texts.title ?? BOX_TITLE}
        </h2>
        <button type="button" className="hs-icon-button" aria-label="닫기" onClick={() => closeHomeSettings()}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body hs-dialog-body">
        {props.open && data ? (
          <>
            <div ref={tabRow} className="hs-tabs" role="tablist" aria-label={data.texts.title}>
              {tabs.map((item, index) => (
                <button
                  key={item.label}
                  type="button"
                  role="tab"
                  className="hs-tab"
                  aria-selected={tab === index}
                  data-key={`home_settings_tab_${index}`}
                  onClick={() => setHomeSettingsTab(index)}
                >
                  <Icon name={item.icon} />
                  <span>{item.label}</span>
                  {index === PAST_TAB && hasPastDraft(drafts) ? <span className="hs-tab-dot" aria-label="저장 안 함" /> : null}
                </button>
              ))}
            </div>
            <TabPanel active={tab === 0} label={tabs[0]?.label ?? ''}>
              <CasesTab data={data} />
            </TabPanel>
            <TabPanel active={tab === 1} label={tabs[1]?.label ?? ''}>
              <ThresholdTab data={data} />
            </TabPanel>
            <TabPanel active={tab === 2} label={tabs[2]?.label ?? ''}>
              <MonthlyTab data={data} />
            </TabPanel>
            <TabPanel active={tab === 3} label={tabs[3]?.label ?? ''}>
              <DisplayTab data={data} />
            </TabPanel>
            <TabPanel active={tab === 4} label={tabs[4]?.label ?? ''}>
              <PastTab data={data} profile={data.past} />
            </TabPanel>
          </>
        ) : props.open && failed ? (
          <DataErrorMark code={failed.code} text={failed.mark} next={failed.next} />
        ) : props.open && settings.isError ? (
          <p className="hs-notice hs-notice-error" role="alert">
            <Icon name="error" />
            <span>{refusalText(settings.error, 'HOME 설정을 읽지 못했습니다')}</span>
          </p>
        ) : props.open ? (
          // 처음 열기(받을 앞 내용이 없음)는 스피너 없이 빈 본문이다 — 지금 앱 st.dialog 도 회차가 닿기 전까지 빈 자리이고 스피너를
          // 세우지 않는다(ui/stale.ts 머리말 — 처음 읽기는 빈 자리).
          <div className="hs-loading" aria-busy="true" />
        ) : null}
      </div>
    </dialog>
  )
}

export default HomeSettingsBox
