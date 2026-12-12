// Purpose: Admin Area — 지금 앱 app_pages/admin_area.py 와 같은 차례.
// 잠금(개발자 아니면 「개발자만 여는 화면입니다」 +
// 「HOME 으로」) → 진단 펼침(동기화 · 사내 DB 계정 — 조건이 맞는 서버에서만) → 안쪽 탭 줄(끝에 모듈 상태 팝오버)
// → 탭 일곱(+ 감사 기록이 켜진 서버의 개발자에게 「접속 · 작업 기록」). 열린 탭은 화면 값 칸이라 다녀와도 그대로이고,
// 탭 몸은 한 번 연 뒤 숨겨 둔다(편집 중 값 · 스크롤이 남는다). 알림은 지금처럼 열린 탭의 것만 껍데기에 알린다.
import { useEffect, useState } from 'react'
import { ApiError, useMe, markTableCsv } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { openAddress } from '../../shell/navigate.ts'
import { alertsStore } from '../../state/alerts.ts'
import { previewGrade, useGradePreview } from '../../state/gradePreview.ts'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Icon } from '../../ui/Icon.tsx'
import './admin.css'
import { alertsOf, block, SCREEN, send, useAdminAccess, useAdminDiag, useAdminSso, useAdminView, type RawTable, type Section } from './api.ts'
import { useAdminModules, type InlinePart } from '../internal_modules/api.ts'
import { GradePreviewPopover } from './GradePreview.tsx'
import { AccessListPanel } from './AccessList.tsx'
import { SsoPanel } from './SsoStatus.tsx'
import { DeployCheckPanel } from './DeployCheck.tsx'
import { StartCheckPanel } from './StartCheck.tsx'
import { Button, DiagnosticCopy, Expander, flash, Help, Notice, Popover, useFlashCodes } from './parts.tsx'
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
/** 「그 화면으로」 대상 종류 → 여는 펼침(지금 open_sso_status · open_access_list · open_bdq_login · 동기화 펼침 받는 쪽 —
 *  UI-NAV-01). 종류 이름은 서버(api/admin_access · bdq_login_admin.BDQ_LOGIN_TARGET_KIND ·
 *  object_sync_status.SYNC_TARGET_KIND)와 같다. 「서버 시작 점검」 대상은 그 조각(StartCheck)이 스스로 받는다. */
const GOTO_EXPANDERS: Record<string, string> = {
  sso_status: 'sso_status',
  access_list: 'access_list',
  object_sync: 'object_sync_status',
  bdq_login: 'bdq_login_admin',
}

type TabItem = { label: string; icon: string }
/** 그 탭을 읽지 못한 표지(서버 tab_errors — AD-07): 탭 안 「데이터 Error」 마크 · 열린 탭에서만 내는 알림. */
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

function SyncPanel(props: { section: Section }) {
  const lines = (props.section.lines as string[] | undefined) ?? []
  const upload = async () => {
    const answer = await send('POST', '/admin/sync/upload', {})
    flash(answer.message, answer.ok ? 'success' : 'error')
  }
  return (
    <Expander title={String(props.section.title ?? 'DB 동기화')} icon="cloud_sync" name="object_sync_status">
      {lines.map((line) => (
        <p key={line} className="adm-caption">
          {line}
        </p>
      ))}
      {props.section.upload ? <Button label="지금 올리기" icon="cloud_upload" onClick={upload} name="object_sync_upload" /> : null}
    </Expander>
  )
}

function BdqPanel(props: { section: Section }) {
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
    <Expander title="BigDataQuery 자동 로그인" icon="key" name="bdq_login_admin">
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
    </Expander>
  )
}

function Parts(props: { parts: InlinePart[] }) {
  return (
    <>
      {props.parts.map((part, index) => (part.kind === 'code' ? <code key={index}>{part.text}</code> : <span key={index}>{part.text}</span>))}
    </>
  )
}

/** 팝오버 몸 — 열 때만 서서 J21(/admin/modules)을 읽는다. 지금 render_module_status 차례: 「복사」 → 뿌리 오류(folder_off)
 * → 모듈 표 → 환경변수 줄(풍선 — 바꾼 것은 앱을 다시 띄운 뒤 보임). */
function ModulesBody(props: { section: Section }) {
  const answer = useAdminModules(true)
  const data = answer.data
  if (answer.isError) {
    return <p className="adm-caption">{(answer.error instanceof ApiError ? answer.error.detail : null) ?? '모듈 상태를 읽지 못했습니다'}</p>
  }
  if (!data) return <p className="adm-caption">{String(props.section.title ?? '')}</p>
  return (
    <div className="adm-module-status" data-key="admin_area_module_status_content">
      {data.copy ? <DiagnosticCopy text={data.copy} name="module_status" /> : null}
      {data.root_error ? (
        <p className="adm-caption adm-caption-icon">
          <Icon name="folder_off" />
          <span>{data.root_error}</span>
        </p>
      ) : null}
      {data.table ? <DataTable screen={SCREEN} name="module_status" table={data.table} label="모듈 상태" fullscreen={false} /> : null}
      <p className="adm-caption" data-key="admin_area_module_status_environment">
        <Parts parts={data.environment_parts} />
        <Help text={data.restart_notice_parts.map((part) => part.text).join('')} />
      </p>
    </div>
  )
}

function ModulesPopover(props: { section: Section }) {
  return (
    <Popover label={String(props.section.title ?? '모듈 상태')} icon="extension" name="admin_area_module_status" wide>
      <ModulesBody section={props.section} />
    </Popover>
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
  const diag = useAdminDiag(() => Boolean(blocks) && !blocked())
  const sections = diag.data?.blocks['admin_area/diag']
  // 「통합인증 점검」 — 꺼짐 + 개발(개발 PC · 이 시험 빌드)은 visible 거짓이라 그리지 않는다.
  // 펼 때 다시 묻는다(onOpen) — 지금 펼침은 회차마다 다시 지어 사건 고리 · 누계가 늘 그때 값이다.
  const ssoQuery = useAdminSso(() => Boolean(blocks) && !blocked())
  const sso = ssoQuery.data?.blocks['admin_area/sso_status']
  // 「접속 명단」 — 통합인증 · S3 명단이 켜진 서버의 실제 개발자에게만(그 밖은 visible 거짓).
  const accessQuery = useAdminAccess(() => Boolean(blocks) && !blocked())
  const access = accessQuery.data?.blocks['admin_area/access_list']
  // 「그 화면으로」 가 실은 대상 — 그 펼침을 열고 한 번 쓰고 비운다(지금 알림 칸 _on_goto → open_* 콜백).
  const [arrival, setArrival] = useScreenValue<{ kind?: string } | null>(SCREEN, 'goto_target', null)
  useEffect(() => {
    const name = arrival?.kind ? GOTO_EXPANDERS[arrival.kind] : undefined
    if (!name) return
    setArrival(null)
    writeScreenValue(SCREEN, `expander.${name}`, true)
  }, [arrival, setArrival])
  const tabs = block<{ items: TabItem[] }>(blocks, `${SCREEN}/tabs`)?.items ?? []
  const [picked, setPicked] = useScreenValue(SCREEN, 'tab', 'Proc Rename')
  const active = tabs.some((item) => item.label === picked) ? picked : (tabs[0]?.label ?? picked)
  const [seen, setSeen] = useScreenValue<string[]>(SCREEN, 'tabs.seen', [])
  useFlashCodes(block(blocks, `${SCREEN}/flash`))
  const failures = block<Record<string, TabFailure>>(blocks, `${SCREEN}/tab_errors`) ?? {}

  useEffect(() => {
    if (!seen.includes(active)) setSeen([...seen, active])
  }, [active, seen, setSeen])

  // 열린 탭의 알림만 껍데기에 알린다(지금 화면 — 닫힌 탭은 그 회차에 알리지 않음). 공통 셋(AD-02 · AD-03 · MO-01)은
  // 어느 탭에서나 낸다.
  useEffect(() => {
    if (!blocks) return
    const name = alertBlockFor(active)
    const notes = name ? alertsOf(blocks, name) : alertsOf(blocks, `${SCREEN}/alerts`).filter((note) => note.code !== 'AD-06')
    // 읽지 못한 탭은 열린 회차에만 그 탭 알림(AD-07)을 낸다 — 닫힌 탭은 알리지 않는다(지금 render_data_error 가 열린 탭 몸에서만).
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
  const body = (label: string) => {
    if (!blocks) return null
    const failure = failures[label]
    if (failure) return <DataErrorMark code={failure.code} text={failure.mark} next={failure.next} />
    switch (label) {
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
      default:
        return null
    }
  }
  return (
    <div className="adm-screen" data-testid="admin-area">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(blocks, `${SCREEN}/title`)?.items[0] ?? TITLE}</h1>
      {view.isError && !locked ? (
        <div className="capa-data-error" role="alert">
          {(view.error instanceof ApiError ? view.error.detail : null) ?? '화면 값을 받지 못했습니다'}
        </div>
      ) : null}
      {/* 차례(지금 app_pages/admin_area.py): 「서버 시작 점검」 → 「배포 확인」 → BigDataQuery 자동 로그인 → DB 동기화 → 통합인증
          점검 → 접속 명단 → 탭. 시작 점검 · 배포 확인은 잠김이 정해진 뒤에만 묻는다(결과 파일이 없는 서버는 그리지 않는다). */}
      <StartCheckPanel enabled={Boolean(blocks) && !blocked()} />
      <DeployCheckPanel enabled={Boolean(blocks) && !blocked()} />
      {sections?.bdq.visible ? <BdqPanel section={sections.bdq} /> : null}
      {sections?.sync.visible ? <SyncPanel section={sections.sync} /> : null}
      {sso?.visible ? <SsoPanel section={sso} onOpen={() => void ssoQuery.refetch()} /> : null}
      {access?.visible ? <AccessListPanel section={access} onOpen={() => void accessQuery.refetch()} /> : null}
      {tabs.length ? (
        <div
          className="adm-tabs-box"
          data-key="admin_area_tabs_box"
          data-tools={sections?.modules.visible || undefined}
          data-preview={previewShown || undefined}
        >
          {/* 모듈 상태 단추는 탭 줄(가로 굴림 칸) 밖 같은 높이 오른쪽 끝에 얹는다 — 굴림 칸 안이면 펼친 몸이 잘린다(지금
              module_status.tools_style 의 절대 위치 · 탭 줄 오른쪽 비움과 같은 꼴). */}
          {sections?.modules.visible ? (
            <span className="adm-tabs-tools">
              <ModulesPopover section={sections.modules} />
            </span>
          ) : null}
          {/* 「이 등급으로 보기」 — 같은 줄 오른쪽 끝, 모듈 상태 단추가 있으면 그 왼쪽(지금 _preview_style). */}
          {preview && previewShown ? (
            <span className="adm-tabs-preview" data-beside={sections?.modules.visible || undefined}>
              <GradePreviewPopover preview={preview} />
            </span>
          ) : null}
          <div className="adm-tabs" role="tablist" aria-label="Admin Area 탭">
            {tabs.map((item) => (
              <button
                key={item.label}
                type="button"
                role="tab"
                className="adm-tab"
                id={`admin-tab-${item.label}`}
                aria-selected={item.label === active}
                aria-controls={`admin-panel-${item.label}`}
                onClick={() => setPicked(item.label)}
              >
                <Icon name={item.icon} />
                <span>{item.label}</span>
              </button>
            ))}
          </div>
          {tabs.map((item) =>
            seen.includes(item.label) || item.label === active ? (
              <div
                key={item.label}
                role="tabpanel"
                id={`admin-panel-${item.label}`}
                aria-labelledby={`admin-tab-${item.label}`}
                hidden={item.label !== active}
                className="adm-tab-panel"
              >
                {body(item.label)}
              </div>
            ) : null,
          )}
        </div>
      ) : null}
    </div>
  )
}
