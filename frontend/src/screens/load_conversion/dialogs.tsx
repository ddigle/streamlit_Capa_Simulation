// Purpose: 생산 계획 팝업 둘 — 「Excel 붙여넣기 · PKG PLAN/수율」(large — 글 칸 · 적용 단추(빈 동안 잠금 + 까닭 풍선) · 오른쪽 「CSV 양식 다운로드」)와 「가상 제품 등록」(medium — 버려질 편집 값 줄 · 기준 제품 · 제품정보 · Stack · 등록 · 이 편집본에서 등록한 목록).
// 거부 글은 창 안에 그리지 않고 알림창 · Alarm 으로 낸다(지금 refuse_paste). 한 번에 하나 · Esc · 바깥 누름으로 닫힌다.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { Help } from '../../ui/Tip.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import {
  pasteTable,
  registerVirtual,
  templateHref,
  virtualOptions,
  type GridReply,
  type Period,
  type ScreenTexts,
  type TableId,
  type VirtualOptions,
  type WsSummary,
} from './api.ts'
import { flashAlert } from './GridTab.tsx'

/** 화면이 숨었다 다시 보이면(<Activity> — effect 정리 뒤 다시 섬) `forget` 을 부른다 — 닫지 않고 떠난 팝업이 돌아와
 *  저절로 뜨지 않게(지금 forget_page_dialogs). 처음 섬의 두 번 부름(StrictMode)에는 팝업이 아직 없다. */
export function useForgetOnHide(forget: () => void): void {
  const hidden = useRef(false)
  const latest = useRef(forget)
  useEffect(() => {
    latest.current = forget
  })
  useEffect(() => {
    if (hidden.current) {
      hidden.current = false
      latest.current()
    }
    return () => {
      hidden.current = true
    }
  }, [])
}

export function Modal(props: {
  title: string
  size: 'medium' | 'large'
  onClose: () => void
  children: ReactNode
  dataKey?: string
  closeLabel?: string
}) {
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  return (
    // 바깥(배경) 누름으로 닫는다(st.dialog 와 같다 — MODAL_PROPS) — 키보드는 Esc 가 닫는다(dialog 기본).
    <dialog
      ref={dialog}
      className="capa-st-dialog"
      data-size={props.size}
      data-key={props.dataKey}
      aria-labelledby={titleId}
      onClose={props.onClose}
      {...MODAL_PROPS}
    >
      <header className="capa-st-dialog-head">
        <h2 id={titleId}>{props.title}</h2>
        <button type="button" className="capa-st-dialog-close" aria-label={props.closeLabel} onClick={() => dialog.current?.close()}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-st-dialog-body">{props.children}</div>
    </dialog>
  )
}

export function PasteDialog(props: {
  table: TableId
  ws: WsSummary
  period: Period
  texts: ScreenTexts
  dropsEdits: boolean
  onDone: (reply: GridReply) => void
  onClose: () => void
}) {
  const { table, ws, period, texts } = props
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  // 창을 연 때 꼭 알릴 말(이 표에 적용하지 않은 편집이 있으면 버려진다) — 알림창으로 한 번.
  const announced = useRef(false)
  useEffect(() => {
    if (announced.current || !props.dropsEdits) return
    announced.current = true
    flashAlert({ text: texts.pasteDropsEdits, kind: 'warning', icon: 'warning' }, texts.title)
  }, [props.dropsEdits, texts.pasteDropsEdits, texts.title])

  const submit = async () => {
    if (!text.trim() || busy) return
    setBusy(true)
    try {
      const reply = await pasteTable(ws.ws, table, { text, expected_epoch: ws.epoch }, period)
      // 거절은 창 안에 그리지 않고 알림창 · Alarm 으로(지금 refuse_paste) — 창은 남는다.
      if (reply.refusal) flashAlert({ text: reply.refusal.text, kind: 'error', icon: 'error' }, texts.title)
      else props.onDone(reply)
    } catch (error) {
      flashAlert({ text: error instanceof Error ? error.message : String(error), kind: 'error', icon: 'error' }, texts.title)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={texts.pasteTitle[table]} size="large" onClose={props.onClose} dataKey={`paste_${table}`} closeLabel={texts.close}>
      <label className="capa-st-field">
        <span className="capa-sr-only">{texts.pasteLabel[table]}</span>
        <textarea
          className="capa-st-textarea"
          aria-label={texts.pasteLabel[table]}
          style={{ height: texts.pasteHeight }}
          value={text}
          onChange={(event) => setText(event.target.value)}
          data-key={table === 'RQ_PKG_PLAN' ? 'rq_pkg_plan_csv_clipboard' : 'rq_yield_csv_clipboard'}
        />
      </label>
      <div className="capa-st-dialog-actions">
        <button
          type="button"
          className="capa-button capa-button-primary"
          disabled={!text.trim() || busy}
          title={text.trim() ? undefined : texts.pasteEmptyWhy}
          onClick={() => void submit()}
        >
          <Icon name="content_paste" />
          {texts.pasteApply[table]}
        </button>
        <a className="capa-button capa-st-push-right" href={templateHref(ws.ws, table, period)} download>
          <Icon name="download" />
          {texts.csvTemplate}
        </a>
      </div>
    </Modal>
  )
}

export function VirtualProductDialog(props: {
  ws: WsSummary
  period: Period
  texts: ScreenTexts
  onDone: (reply: GridReply) => void
  onClose: () => void
}) {
  const { ws, period, texts } = props
  const [options, setOptions] = useState<VirtualOptions | null>(null)
  const [source, setSource] = useState(0)
  const [product, setProduct] = useState('')
  const [stack, setStack] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)

  useEffect(() => {
    let alive = true
    virtualOptions(ws.ws, period)
      .then((made) => {
        if (alive) setOptions(made)
      })
      .catch((error: unknown) => {
        if (alive) setRefusal(error instanceof Error ? error.message : String(error))
      })
    return () => {
      alive = false
    }
  }, [ws.ws, period])

  const picked = options?.options[source]
  // Stack 칸은 기준 제품마다 그 제품 값으로 다시 선다(지금 key 를 기준 제품마다 바꾸는 꼴).
  const stackValue = stack ?? picked?.stack ?? ''

  const submit = async () => {
    if (!picked || busy) return
    setBusy(true)
    setRefusal(null)
    try {
      const reply = await registerVirtual(
        ws.ws,
        { source_product: picked.product, source_stack: picked.stack, product, stack: stackValue, expected_epoch: ws.epoch },
        period,
      )
      if (reply.refusal) setRefusal(reply.refusal.text)
      else props.onDone(reply)
    } catch (error) {
      setRefusal(error instanceof Error ? error.message : String(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={texts.virtualTitle} size="medium" onClose={props.onClose} dataKey="virtual_product" closeLabel={texts.close}>
      {options && !options.options.length ? (
        <p className="capa-st-caption capa-st-caption-help">
          {texts.virtualEmpty}
          {/* 지금 st.caption(help=) — 캡션 끝 ⓘ 풍선(title 풍선 대신). */}
          <Help text={texts.virtualEmptyHelp} />
        </p>
      ) : null}
      {options?.dropped ? <p className="capa-st-caption">{options.dropped}</p> : null}
      {options && options.options.length ? (
        <>
          <label className="capa-st-field">
            <span className="capa-st-label">{texts.virtualSource}</span>
            <select
              className="capa-st-select"
              value={source}
              data-key="virtual_product_source"
              onChange={(event) => {
                setSource(Number(event.target.value))
                setStack(null)
              }}
            >
              {options.labels.map((label, index) => (
                <option key={label} value={index}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <div className="capa-st-row capa-st-row-fill">
            <label className="capa-st-field">
              <span className="capa-st-label">{texts.virtualProduct}</span>
              <input className="capa-st-input" value={product} onChange={(event) => setProduct(event.target.value)} data-key="virtual_product_name" />
            </label>
            <label className="capa-st-field">
              <span className="capa-st-label">{texts.virtualStack}</span>
              <input className="capa-st-input" value={stackValue} onChange={(event) => setStack(event.target.value)} data-key="virtual_product_stack" />
            </label>
          </div>
          <button
            type="button"
            className="capa-button capa-button-primary"
            disabled={busy}
            title={options.drop_help ?? undefined}
            onClick={() => void submit()}
            data-key="virtual_product_register"
          >
            <Icon name={texts.virtual.icon} />
            {texts.virtual.label}
          </button>
        </>
      ) : null}
      {refusal ? (
        <div className="capa-st-alert" data-kind="error" role="alert">
          <Icon name="error" />
          <span>{refusal}</span>
        </div>
      ) : null}
      {options?.registered ? (
        <>
          <p className="capa-st-strong">{texts.virtualRegistered}</p>
          <div className="capa-st-mini-table">
            <table>
              <thead>
                <tr>
                  {options.registered.columns.map((column) => (
                    <th key={column}>{column}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {options.registered.rows.map((row, index) => (
                  <tr key={index}>
                    {row.map((cell, column) => (
                      <td key={column}>{cell ?? ''}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </Modal>
  )
}
