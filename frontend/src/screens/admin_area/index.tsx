// Purpose: Admin Area — 잠금(개발자 아니면 「개발자만 여는 화면입니다」 + 「HOME 으로」) 뒤 왼쪽 목록(무리 다섯) + 고른 일 하나가 면 전체(보드 답 D4-A).
// 무리 — 공용 설정(Proc Rename · 표시순서 관리 · 라인 그룹 · 부하 예외 · 부대공정) · 이력(접속 · 작업 기록 · 설정 판 이력 — D4-B) · 시스템 점검(서버 시작 점검 ·
// BDQ 자동 로그인 · 통합인증 점검 · 모듈 상태 · 원천 품질) · 배포 · 업데이트(DB 동기화 · 배포 확인 · 운영 탐침 — MB-ADMIN ① · 전달 묶음 — D4-C) · 사용자 · 공지(접속 명단 · 공지). 줄
// 이름은 지금 화면 이름 그대로이고, 서지 않는 기능(조건이 맞지 않는 서버)은 줄이 빠지며 줄이 없는 무리는 머리도 숨는다. 고른 줄은 화면 값
// 칸(`tab`)이라 다녀와도 그대로이고, 면은 한 번 연 뒤 숨겨 둔다(편집 중 값 · 스크롤이 남는다). 「그 화면으로」 대상(서버 시작 점검 ·
// 통합인증 · 접속 명단 · 동기화 · 자동 로그인)은 그 줄을 고른다(UI-NAV-01). 알림은 지금처럼 고른 줄의 것만 껍데기에 알린다.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ApiError, markTableCsv, useMe } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { openAddress } from '../../shell/navigate.ts'
import { alertsStore } from '../../state/alerts.ts'
import { previewGrade, useGradePreview } from '../../state/gradePreview.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Icon } from '../../ui/Icon.tsx'
import './admin.css'
import { alertsOf, block, SCREEN, send, useAdminAccess, useAdminDiag, useAdminSso, useAdminView, type RawTable, type Section } from './api.ts'
import { useAdminModules, type InlinePart } from '../internal_modules/api.ts'
import { AdminList, panelId, readFolded, tabId, writeFolded, type ListGroup, type ListItem, type Tone } from './AdminList.tsx'
import { GradePreviewPopover } from './GradePreview.tsx'
import { AccessListBody } from './AccessList.tsx'
import { SSO_COPY, SsoBody } from './SsoStatus.tsx'
import { DEPLOY_CHECK_BLOCK, DeployCheckBody, useDeployCheck } from './DeployCheck.tsx'
import { START_CHECK_BLOCK, START_CHECK_COPY, START_CHECK_TARGET, StartCheckBody, useStartCheck } from './StartCheck.tsx'
import { SYNC_COPY_NAME, SyncBody } from './SyncPanel.tsx'
import { SETTING_HISTORY, SettingHistoryPane, useSettingHistory } from './SettingHistory.tsx'
import { HANDOFF, HandoffPane, useHandoff } from './Handoff.tsx'
import { OPS_PROBE, OPS_PROBE_BLOCK, OPS_PROBE_COPY, OPS_PROBE_NAME, OpsProbeBody, useOpsProbe } from './OpsProbe.tsx'
import { Button, DiagnosticCopy, flash, Help, Notice, useFlashCodes } from './parts.tsx'
import {
  DisplayOrderTab,
  ExtraProcessTab,
  NoticeTab,
  ProcessGroupTab,
  ProcessRenameTab,
  RouteExceptionsTab,
  SourceQualityTab,
  toTable,
} from './tabs.tsx'

const TITLE = 'Admin Area'
const HOME_LABEL = 'HOME 으로'
const LOG_TAB = '접속 · 작업 기록'
/** 진단 줄 이름 — 지금 화면 이름 그대로(알림 · 런북 · Guide 가 이 이름으로 그 자리를 부른다). */
export const START = '서버 시작 점검'
export const DEPLOY = '배포 확인'
export const LOGIN = 'BDQ 자동 로그인'
export const SYNC = 'DB 동기화'
export const SSO = '통합인증 점검'
export const ACCESS = '접속 명단'
export const MODULES = '모듈 상태'
const FIRST = 'Proc Rename'

/** 무리 다섯과 그 줄 차례(보드 답 D4-A). 서버 탭 목록에만 있고 여기 없는 이름은 「공용 설정」 끝에 선다. */
export const GROUPS: { label: string; ids: string[] }[] = [
  { label: '공용 설정', ids: ['Proc Rename', '표시순서 관리', '라인 그룹', '부하 예외', '부대공정'] },
  { label: '이력', ids: [LOG_TAB, SETTING_HISTORY] },
  { label: '시스템 점검', ids: [START, LOGIN, SSO, MODULES, '원천 품질'] },
  { label: '배포 · 업데이트', ids: [SYNC, DEPLOY, OPS_PROBE, HANDOFF] },
  { label: '사용자 · 공지', ids: [ACCESS, '공지'] },
]

/** 「그 화면으로」 대상 종류 → 고를 줄(지금 open_sso_status · open_access_list · open_bdq_login · 동기화 · open_start_check — UI-NAV-01).
 *  종류 이름은 서버(api/admin_access · bdq_login_admin.BDQ_LOGIN_TARGET_KIND · object_sync_status.SYNC_TARGET_KIND ·
 *  container_start_check.START_CHECK_TARGET_KIND)와 같다. */
export const GOTO_ITEMS: Record<string, string> = {
  sso_status: SSO,
  access_list: ACCESS,
  object_sync: SYNC,
  bdq_login: LOGIN,
  [START_CHECK_TARGET]: START,
}

type TabItem = { label: string; icon: string }
/** 그 탭을 읽지 못한 표지(서버 tab_errors — AD-07): 면 안 「데이터 Error」 마크 · 고른 줄에서만 내는 알림. */
type TabFailure = { code: string; mark: string; next: string | null; message: string; note: AlertNote }

function alertBlockFor(tab: string): string {
  if (tab === 'Proc Rename') return `${SCREEN}/alerts`
  if (tab === '표시순서 관리') return `${SCREEN}@표시순서 관리/alerts`
  if (tab === '부대공정') return `${SCREEN}@부대공정/alerts`
  return ''
}

function goHome(event: React.MouseEvent<HTMLAnchorElement>) {
  event.preventDefault()
  openAddress('/')
}

function Locked(props: { text: string }) {
  return (
    <div className="adm-locked" data-key="admin_area_locked">
      <Notice kind="warning" icon="lock">
        {props.text}
      </Notice>
      <a className="adm-page-link" href="/" onClick={goHome}>
        <Icon name="home" />
        <span>{HOME_LABEL}</span>
      </a>
    </div>
  )
}

function BdqBody(props: { section: Section }) {
  const [account, setAccount] = useState('')
  const [password, setPassword] = useState('')
  const [refusal, setRefusal] = useState<string | null>(null)
  const submit = async () => {
    const answer = await send('PUT', '/admin/bdq-login', { account, password })
    setPassword('')
    if (answer.ok) {
      setRefusal(null)
      flash(answer.message)
    } else setRefusal(answer.message)
  }
  const forget = async () => {
    const answer = await send('DELETE', '/admin/bdq-login', {})
    flash(answer.message, answer.ok ? 'success' : 'error')
  }
  return (
    <>
      {['status', 'last', 'diag'].map((name) =>
        props.section[name] ? (
          <p key={name} className="adm-caption">
            {String(props.section[name])}
          </p>
        ) : null,
      )}
      <form
        className="adm-row"
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <input className="adm-input" aria-label="계정" placeholder="계정" value={account} onChange={(event) => setAccount(event.target.value)} />
        <input className="adm-input" aria-label="비밀번호" placeholder="비밀번호" type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        <Button label="넣기" icon="login" kind="primary" type="submit" />
        <Button label="지우기" icon="delete" onClick={forget} />
      </form>
      {refusal ? (
        <Notice kind="error" icon="block">
          {refusal}
        </Notice>
      ) : null}
    </>
  )
}

function Parts(props: { parts: InlinePart[] }) {
  return (
    <>
      {props.parts.map((part, index) => (part.kind === 'code' ? <code key={index}>{part.text}</code> : <span key={index}>{part.text}</span>))}
    </>
  )
}

/** 모듈 상태 몸 — 고를 때만 서서 J21(/admin/modules)을 읽는다. 지금 render_module_status 차례: 뿌리 오류(folder_off) → 모듈 표 → 환경변수 줄
 *  (풍선 — 바꾼 것은 앱을 다시 띄운 뒤 보임). 「복사」 는 면 머리 몫이라 글만 올려 준다. */
function ModulesBody(props: { section: Section; onCopy: (text: string) => void }) {
  const answer = useAdminModules(true)
  const data = answer.data
  const { onCopy } = props
  useEffect(() => {
    if (data?.copy) onCopy(data.copy)
  }, [data?.copy, onCopy])
  if (answer.isError) {
    return <p className="adm-caption">{(answer.error instanceof ApiError ? answer.error.detail : null) ?? '모듈 상태를 읽지 못했습니다'}</p>
  }
  if (!data) return <p className="adm-caption">{String(props.section.title ?? '')}</p>
  return (
    <div className="adm-module-status" data-key="admin_area_module_status_content">
      {data.root_error ? (
        <p className="adm-caption adm-caption-icon">
          <Icon name="folder_off" />
          <span>{data.root_error}</span>
        </p>
      ) : null}
      {data.table ? <DataTable screen={SCREEN} name="module_status" table={data.table} label={MODULES} fullscreen={false} /> : null}
      <p className="adm-caption" data-key="admin_area_module_status_environment">
        <Parts parts={data.environment_parts} />
        <Help text={data.restart_notice_parts.map((part) => part.text).join('')} />
      </p>
    </div>
  )
}

function AuditTab() {
  const [rows, setRows] = useState<RawTable | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    let alive = true
    fetch('/api/v1/admin/audit', { credentials: 'same-origin' })
      .then(async (response) => {
        const body = (await response.json()) as { data?: { blocks?: Record<string, RawTable> }; message?: string }
        // 표 도구 막대 CSV 자리 — getJson 과 같은 바꿈(서버가 원본 프레임을 건넨 표).
        markTableCsv(body.data, '/admin/audit')
        if (!alive) return
        if (!response.ok) setError(body.message ?? `HTTP ${response.status}`)
        else setRows(body.data?.blocks?.[`${SCREEN}/audit`] ?? null)
      })
      .catch(() => alive && setError('기록을 읽지 못했습니다'))
    return () => {
      alive = false
    }
  }, [])
  if (error) return <p className="adm-caption">{error}</p>
  return rows ? <DataTable screen={SCREEN} name="audit" table={toTable(rows, 560)} label={LOG_TAB} /> : null
}

/** 진단 면 — 제목 줄 한 줄(이름 · 오른쪽 끝 「복사」 — UI-LAY-11) 아래 몸. */
function DiagPane(props: { label: string; copy?: string | undefined; copyName?: string; children: ReactNode; name: string }) {
  return (
    <div className="adm-pane-diag" data-key={props.name}>
      <div className="adm-heading-row adm-pane-head">
        <div className="adm-heading-box">
          <h2 className="adm-pane-title">{props.label}</h2>
        </div>
        {props.copy ? (
          <div className="adm-heading-tools adm-heading-tools-end">
            <DiagnosticCopy text={props.copy} name={props.copyName ?? props.name} />
          </div>
        ) : null}
      </div>
      {props.children}
    </div>
  )
}

const ITEM_TONES: readonly Tone[] = ['ok', 'wait', 'bad']

function toneOf(value: unknown): Tone | undefined {
  return ITEM_TONES.includes(value as Tone) ? (value as Tone) : undefined
}

/** 목록 줄 — 판정이 있는 면(서버가 실은 판정 낱말 · 점)은 둘째 줄을 단다. */
function listed(id: string, section: Record<string, unknown> | undefined): ListItem {
  const verdict = typeof section?.verdict === 'string' && section.verdict ? section.verdict : undefined
  return { id, label: id, verdict, tone: verdict ? toneOf(section?.tone) : undefined }
}

export default function AdminArea() {
  // 「이 등급으로 보기」 — 운영 + 통합인증 켜짐의 실제 개발자에게만(서버 /me 자격). 개발 PC · 이 시험 빌드는 서지 않는다. 보는
  // 등급은 늘 개발자 아래라 보는 동안 이 화면은 잠긴다 — 창구를 다시 묻지 않고(보는 등급으로 물으면 403) 잠김 판을 바로 세운다.
  const preview = useMe().data?.preview
  const previewShown = Boolean(preview?.available)
  const viewing = useGradePreview()
  const previewing = previewShown && viewing !== null
  const blocked = () => previewShown && previewGrade() !== null
  const view = useAdminView(() => !blocked())
  const blocks = view.data?.blocks
  const locked = view.error instanceof ApiError && view.error.status === 403
  const open = Boolean(blocks) && !blocked()
  const diag = useAdminDiag(() => Boolean(blocks) && !blocked())
  const sections = diag.data?.blocks['admin_area/diag']
  // 「통합인증 점검」 — 꺼짐 + 개발(개발 PC · 이 시험 빌드)은 visible 거짓이라 줄이 서지 않는다.
  const ssoQuery = useAdminSso(() => Boolean(blocks) && !blocked())
  const sso = ssoQuery.data?.blocks['admin_area/sso_status']
  // 「접속 명단」 — 통합인증 · S3 명단이 켜진 서버의 실제 개발자에게만(그 밖은 visible 거짓).
  const accessQuery = useAdminAccess(() => Boolean(blocks) && !blocked())
  const access = accessQuery.data?.blocks['admin_area/access_list']
  // 「서버 시작 점검」 · 「배포 확인」 — 결과 파일이 있는 서버(C-DEP)만. 잠김이 정해진 뒤에만 묻는다.
  const startQuery = useStartCheck(open)
  const start = startQuery.data?.blocks[START_CHECK_BLOCK]
  const deployQuery = useDeployCheck(open)
  const deploy = deployQuery.data?.blocks[DEPLOY_CHECK_BLOCK]
  // 「운영 탐침」 — 탐침을 붙인 서버(C-DEP 새 입구)의 실제 개발자만. 그 밖은 visible 거짓이라 줄이 서지 않는다.
  const probeQuery = useOpsProbe(open)
  const probe = probeQuery.data?.blocks[OPS_PROBE_BLOCK]
  const [modulesCopy, setModulesCopy] = useState('')
  const historyQuery = useSettingHistory(false)
  const handoffQuery = useHandoff(false, probe)

  const tabs = block<{ items: TabItem[] }>(blocks, `${SCREEN}/tabs`)?.items
  const groups: ListGroup[] = useMemo(() => {
    const labels = (tabs ?? []).map((item) => item.label)
    const items = new Map<string, ListItem>()
    for (const label of labels) items.set(label, { id: label, label })
    // 설정 판 이력 — 공용 설정을 읽는 화면이면 늘(D4-B).
    if (labels.length) items.set(SETTING_HISTORY, { id: SETTING_HISTORY, label: SETTING_HISTORY })
    // 전달 묶음 — 어느 서버에서나(없는 칸은 묶음 안에서 「없음」 — D4-C 줄 1).
    if (labels.length) items.set(HANDOFF, { id: HANDOFF, label: HANDOFF })
    if (start?.visible) items.set(START, listed(START, start as Record<string, unknown>))
    if (deploy?.visible) items.set(DEPLOY, listed(DEPLOY, undefined))
    if (probe?.visible) items.set(OPS_PROBE, listed(OPS_PROBE, undefined))
    if (sections?.bdq.visible) items.set(LOGIN, listed(LOGIN, sections.bdq))
    if (sections?.sync.visible) items.set(SYNC, listed(SYNC, sections.sync))
    if (sections?.modules.visible) items.set(MODULES, listed(MODULES, sections.modules))
    if (sso?.visible) items.set(SSO, listed(SSO, sso as Record<string, unknown>))
    if (access?.visible) items.set(ACCESS, listed(ACCESS, undefined))
    const placed = new Set(GROUPS.flatMap((group) => group.ids))
    const extra = labels.filter((label) => !placed.has(label))
    return GROUPS.map((group, index) => ({
      label: group.label,
      items: [...group.ids, ...(index === 0 ? extra : [])].flatMap((id) => {
        const item = items.get(id)
        return item ? [item] : []
      }),
    }))
  }, [tabs, start, deploy, probe, sections, sso, access])
  const shown = groups.flatMap((group) => group.items.map((item) => item.id))

  const [picked, setPicked] = useScreenValue(SCREEN, 'tab', FIRST)
  const active = shown.includes(picked) ? picked : (shown[0] ?? picked)
  const [seen, setSeen] = useScreenValue<string[]>(SCREEN, 'tabs.seen', [])
  const [folded, setFolded] = useState(readFolded)
  useFlashCodes(block(blocks, `${SCREEN}/flash`))
  const failures = block<Record<string, TabFailure>>(blocks, `${SCREEN}/tab_errors`) ?? {}

  // 「그 화면으로」 가 실은 대상 — 그 줄을 고르고 한 번 쓰고 비운다(지금 알림 칸 _on_goto → open_* 콜백).
  const [arrival, setArrival] = useScreenValue<{ kind?: string } | null>(SCREEN, 'goto_target', null)
  useEffect(() => {
    const id = arrival?.kind ? GOTO_ITEMS[arrival.kind] : undefined
    if (!id) return
    setArrival(null)
    setPicked(id)
  }, [arrival, setArrival, setPicked])

  useEffect(() => {
    if (!seen.includes(active)) setSeen([...seen, active])
  }, [active, seen, setSeen])

  // 고를 때마다 다시 읽는 면(지금 펼침은 연 회차마다 다시 짓는다) — 시작 점검 · 배포 확인은 이 프로세스의 지금 값, 통합인증은 사건 고리 ·
  // 누계, 접속 명단은 명단 판, 동기화 · 자동 로그인 · 모듈 상태는 진단 한 벌(목록 둘째 줄 판정도 함께). 이미 읽는 중이면 그 읽기를 쓴다.
  const { refetch: refetchDiag } = diag
  const { refetch: refetchStart } = startQuery
  const { refetch: refetchDeploy } = deployQuery
  const { refetch: refetchProbe } = probeQuery
  const { refetch: refetchSso } = ssoQuery
  const { refetch: refetchAccess } = accessQuery
  const { refetch: refetchHistory } = historyQuery
  const { refetch: refetchHandoff } = handoffQuery
  useEffect(() => {
    if (!open) return
    const again = { cancelRefetch: false }
    if (active === START) void refetchStart(again)
    else if (active === DEPLOY) void refetchDeploy(again)
    else if (active === OPS_PROBE) void refetchProbe(again)
    else if (active === SSO) void refetchSso(again)
    else if (active === ACCESS) void refetchAccess(again)
    else if (active === SETTING_HISTORY) void refetchHistory(again)
    else if (active === HANDOFF) void refetchHandoff(again)
    else if (active === SYNC || active === LOGIN || active === MODULES) void refetchDiag(again)
  }, [active, open, refetchStart, refetchDeploy, refetchProbe, refetchSso, refetchAccess, refetchHistory, refetchHandoff, refetchDiag])

  // 고른 줄의 알림만 껍데기에 알린다(닫힌 줄은 그 회차에 알리지 않음). 공통 셋(AD-02 · AD-03 · MO-01)은 어느 줄에서나 낸다.
  useEffect(() => {
    if (!blocks) return
    const name = alertBlockFor(active)
    const notes = name ? alertsOf(blocks, name) : alertsOf(blocks, `${SCREEN}/alerts`).filter((note) => note.code !== 'AD-06')
    // 읽지 못한 탭은 고른 회차에만 그 탭 알림(AD-07)을 낸다(지금 render_data_error 가 열린 탭 몸에서만).
    const failed = (block<Record<string, TabFailure>>(blocks, `${SCREEN}/tab_errors`) ?? {})[active]
    alertsStore.getState().ingest(failed ? [...notes, failed.note] : notes, { title: TITLE, href: SCREEN })
  }, [blocks, active])

  if (previewing || locked) {
    const text = previewing ? preview?.texts.locked : (view.error as ApiError).detail
    return (
      <div className="adm-screen" data-testid="admin-area">
        <h1 className="capa-sr-only">{TITLE}</h1>
        <Locked text={text ?? '개발자만 여는 화면입니다'} />
      </div>
    )
  }
  const fold = (next: boolean) => {
    setFolded(next)
    writeFolded(next)
  }
  const body = (id: string): ReactNode => {
    if (!blocks) return null
    const failure = failures[id]
    if (failure) return <DataErrorMark code={failure.code} text={failure.mark} next={failure.next} />
    switch (id) {
      case 'Proc Rename':
        return <ProcessRenameTab blocks={blocks} />
      case '표시순서 관리':
        return <DisplayOrderTab blocks={blocks} />
      case '원천 품질':
        return <SourceQualityTab blocks={blocks} />
      case '부대공정':
        return <ExtraProcessTab blocks={blocks} />
      case '라인 그룹':
        return <ProcessGroupTab blocks={blocks} />
      case LOG_TAB:
        return <AuditTab />
      case '부하 예외':
        return <RouteExceptionsTab blocks={blocks} />
      case '공지':
        return <NoticeTab blocks={blocks} />
      case SETTING_HISTORY:
        return <SettingHistoryPane enabled={open} onOpen={setPicked} />
      case HANDOFF:
        return <HandoffPane enabled={open} probe={probe} />
      case START:
        return start?.visible ? (
          <DiagPane label={START} copy={start.copy} copyName={START_CHECK_COPY} name="admin_area_container_start_check">
            <StartCheckBody section={start} bare />
          </DiagPane>
        ) : null
      case DEPLOY:
        return deploy?.visible ? (
          <DiagPane label={DEPLOY} name="admin_area_deploy_check">
            <DeployCheckBody section={deploy} />
          </DiagPane>
        ) : null
      case OPS_PROBE:
        return probe?.visible ? (
          <DiagPane label={OPS_PROBE} copy={probe.copy} copyName={OPS_PROBE_COPY} name={OPS_PROBE_NAME}>
            <OpsProbeBody section={probe} />
          </DiagPane>
        ) : null
      case LOGIN:
        return sections?.bdq.visible ? (
          <DiagPane label={LOGIN} name="bdq_login_admin">
            <BdqBody section={sections.bdq} />
          </DiagPane>
        ) : null
      case SYNC:
        return sections?.sync.visible ? (
          <DiagPane label={SYNC} copy={typeof sections.sync.copy === 'string' ? sections.sync.copy : undefined} copyName={SYNC_COPY_NAME} name="object_sync_status">
            <SyncBody section={sections.sync} bare />
          </DiagPane>
        ) : null
      case SSO:
        return sso?.visible ? (
          <DiagPane label={SSO} copy={sso.copy} copyName={SSO_COPY} name="sso_status_pane">
            <SsoBody section={sso} bare />
          </DiagPane>
        ) : null
      case ACCESS:
        return access?.visible ? (
          <DiagPane label={access.title} name="access_list_pane">
            <AccessListBody section={access} />
          </DiagPane>
        ) : null
      case MODULES:
        return sections?.modules.visible ? (
          <DiagPane label={MODULES} copy={modulesCopy} copyName="module_status" name="admin_area_module_status">
            <ModulesBody section={sections.modules} onCopy={setModulesCopy} />
          </DiagPane>
        ) : null
      default:
        return null
    }
  }
  return (
    <div className="adm-screen adm-split" data-testid="admin-area" data-folded={folded || undefined}>
      <h1 className="capa-sr-only">{block<{ items: string[] }>(blocks, `${SCREEN}/title`)?.items[0] ?? TITLE}</h1>
      {shown.length ? (
        <AdminList
          groups={groups}
          active={active}
          onPick={setPicked}
          folded={folded}
          onFold={fold}
          foot={preview && previewShown ? <GradePreviewPopover preview={preview} /> : null}
        />
      ) : null}
      <div className="adm-work" data-key="admin_area_work">
        {view.isError && !locked ? (
          <div className="capa-data-error" role="alert">
            {(view.error instanceof ApiError ? view.error.detail : null) ?? '화면 값을 받지 못했습니다'}
          </div>
        ) : null}
        {shown.map((id) =>
          seen.includes(id) || id === active ? (
            <div key={id} role="tabpanel" id={panelId(id)} aria-labelledby={tabId(id)} hidden={id !== active} className="adm-tab-panel" data-item={id}>
              {body(id)}
            </div>
          ) : null,
        )}
      </div>
    </div>
  )
}
