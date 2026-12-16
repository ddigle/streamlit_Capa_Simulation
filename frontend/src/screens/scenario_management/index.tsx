// Purpose: 시나리오 관리 — 지금 앱 app_pages/scenario_management.py 와 같은 탭 넷(Capa 시나리오 · 설비 시나리오 · DB 등록 · 자동 갱신 — 등급 밖 탭은 숨김).
// 열린 탭은 화면 값 칸에 둔다(탭을 다녀와도 그 탭). 설비 탭은 처음 열 때만 설비 DB 를
// 읽고(지금 앱과 같다) 그 뒤 살아 있다. DB 등록 · 자동 갱신 탭도 처음 열 때 탭 값을 받는다.
import { useEffect } from 'react'
import { useScenarioView } from '../../api/scenarioMgmt.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Tabs } from '../../ui/stlike/stlike.tsx'
import { CapaTab } from './CapaTab.tsx'
import { block, errorText, SCREEN, splitIcon, TITLE } from './common.ts'
import { EquipmentTab } from './EquipmentTab.tsx'
import { RegisterTab } from './RegisterTab.tsx'
import { AutoUpdateTab } from './AutoUpdateTab.tsx'
import './scenario.css'

export default function ScenarioManagement() {
  const revision = useApp((state) => state.revision)
  const resolved = useApp((state) => state.resolved)
  const view = useScenarioView({ revision, period: null }, resolved)
  const [tab, setTab] = useScreenValue<string>(SCREEN, 'tab', '')
  const [equipmentOpened, setEquipmentOpened] = useScreenValue(SCREEN, 'equipment_opened', false)
  const [registerOpened, setRegisterOpened] = useScreenValue(SCREEN, 'register_opened', false)
  const [autoOpened, setAutoOpened] = useScreenValue(SCREEN, 'auto_opened', false)
  const data = view.data
  const tabs = (data?.ui.tabs ?? []).map((text) => ({ key: text, ...splitIcon(text) }))
  // 기억된 탭이 등급 밖(숨은 탭)이면 첫 탭이다(지금 화면은 한 번 멈추고 첫 탭으로 — 새 화면은 바로 첫 탭).
  const current = tabs.some((item) => item.key === tab) ? tab : (tabs[0]?.key ?? '')
  const isEquipment = splitIcon(current).label === '설비 시나리오'

  const isRegister = splitIcon(current).label === 'DB 등록'

  useEffect(() => {
    if (isEquipment && !equipmentOpened) setEquipmentOpened(true)
  }, [isEquipment, equipmentOpened, setEquipmentOpened])

  // DB 등록 탭은 처음 열 때 탭 값을 받고(그 뒤 살아 있다 — 고르던 원천 · 올린 파일 · 친 글자가 탭을 다녀와도 남는다).
  useEffect(() => {
    if (isRegister && !registerOpened) setRegisterOpened(true)
  }, [isRegister, registerOpened, setRegisterOpened])

  // 자동 갱신 탭도 처음 열 때 탭 값을 받는다(관리자부터 서는 탭 — 그 뒤 살아 있다).
  const isAuto = splitIcon(current).label === '자동 갱신'
  useEffect(() => {
    if (isAuto && !autoOpened) setAutoOpened(true)
  }, [isAuto, autoOpened, setAutoOpened])

  // 탭 머리 상태 알림(SC-01)은 Capa 탭이 열렸을 때만 낸다(지금 open_tab_name — 닫힌 탭은 알리지 않음).
  useEffect(() => {
    if (!data || isEquipment || splitIcon(current).label !== 'Capa 시나리오') return
    const notes = block<{ items: AlertNote[] }>(data.blocks, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [data, current, isEquipment])

  return (
    <div className="smg-root" data-testid="scenario-management">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data?.blocks, 'title')?.items[0] ?? TITLE}</h1>
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {errorText(view.error, SHELL_TEXT.failed)}
        </div>
      ) : null}
      {data ? (
        <>
          <Tabs label="시나리오 관리 탭" tabs={tabs} value={current} onChange={setTab} />
          <div className="smg-tab-body" hidden={splitIcon(current).label !== 'Capa 시나리오'}>
            <CapaTab view={data} />
          </div>
          {equipmentOpened || isEquipment ? (
            <div className="smg-tab-body" hidden={!isEquipment}>
              <EquipmentTab active={isEquipment} />
            </div>
          ) : null}
          {registerOpened || isRegister ? (
            <div className="smg-tab-body" hidden={!isRegister}>
              <RegisterTab active={isRegister} />
            </div>
          ) : null}
          {autoOpened || isAuto ? (
            <div className="smg-tab-body" hidden={!isAuto}>
              <AutoUpdateTab active={isAuto} />
            </div>
          ) : null}
        </>
      ) : view.isPending ? (
        <LoadingLine />
      ) : null}
    </div>
  )
}
