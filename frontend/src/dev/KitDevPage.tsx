// Purpose: 개발용 경로 /_dev/kit — 공통 부품 규격 열세 갈래(docs/react/kit.md)를 고른 방향 겉(iX)으로 한 장에 그린다(「하나 더」 확인 그림 재료 · 화면 목록 밖).
// 팝업 · 확인창 · 붙여넣기 창(손잡이 포함) · 단추 · 작업 줄 · 저장 줄 · 공정 고르기 판은 공용 부품(ui/kit) 그대로 — 팝업은 견본 표지(KitSpecimen) 안이라 모달이 아니라 제자리에
// 열린 채 선다. 아직 부품을 짓지 않은 갈래는 규격 견본 짜임(kitSpecimen.css)으로 그린다.
// 질의: ?theme=dark · ?density=view(기본 work — 촘촘). 두 밀도는 「밀도」 띠에서 나란히 본다.
import { useEffect, useState, type ReactNode } from 'react'
import { Icon } from '../ui/Icon.tsx'
import { ActionRow, SaveRow } from '../ui/kit/ActionBar.tsx'
import { Button } from '../ui/kit/Button.tsx'
import { ConfirmDialog } from '../ui/kit/ConfirmDialog.tsx'
import { Dialog, KitSpecimen } from '../ui/kit/Dialog.tsx'
import { PasteWindow } from '../ui/kit/PasteWindow.tsx'
import { ProcessBoard, ProcessPicker } from '../ui/kit/ProcessPicker.tsx'
import '../tokens/gen/kit-ix.css'
import './kitSpecimen.css'

function Section(props: { id: string; title: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className="kx-section" data-wide={props.wide || undefined} aria-labelledby={`kx-${props.id}`}>
      <h2 id={`kx-${props.id}`} className="kx-section-title">
        <span className="kx-tag">{props.id}</span>
        {props.title}
      </h2>
      <div className="kx-section-body">{props.children}</div>
    </section>
  )
}

const shut = () => undefined

function Field(props: { label: string; value: string; num?: boolean; trail?: string }) {
  return (
    <span className="kx-field">
      <span className="kx-label">{props.label}</span>
      <span className="kx-input" data-num={props.num || undefined}>
        <span className="kx-input-val">{props.value}</span>
        {props.trail ? <Icon name={props.trail} /> : null}
      </span>
    </span>
  )
}

const MONTHS = ['26.11', '26.12', '27.01', '27.02']
const ROWS: [string, number[]][] = [
  ['DEMO-PROC-A', [104.2, 98.7, 96.1, 101.3]],
  ['DEMO-PROC-B', [88.4, 91.2, 93.5, 97.8]],
  ['DEMO-PROC-C', [112.0, 109.6, 107.4, 105.9]],
]

function Table(props: { edit?: boolean }) {
  return (
    <div className="kx-table" aria-label={props.edit ? '편집 표 견본' : '읽기 표 견본'}>
      <div className="kx-tr">
        <span className="kx-th">공정</span>
        {MONTHS.map((month) => (
          <span key={month} className="kx-th kx-num">
            {month}
          </span>
        ))}
      </div>
      {ROWS.map(([name, values], index) => (
        <div key={name} className="kx-tr" data-selected={index === 1 || undefined}>
          <span className="kx-td kx-pin">
            {name}
          </span>
          {values.map((value, column) => (
            <span
              key={MONTHS[column]}
              className="kx-td kx-num"
             
              data-edit={props.edit || undefined}
              data-changed={(props.edit && index === 0 && column === 2) || undefined}
            >
              {value.toFixed(1)}
            </span>
          ))}
        </div>
      ))}
    </div>
  )
}

const PROCESSES = [
  ...['A', 'B', 'C', 'D', 'E'].map((name) => ({ value: `DEMO-PROC-${name}`, label: `DEMO-PROC-${name}` })),
  { value: 'DEMO-PROC-F', label: 'DEMO-PROC-A (DEMO-PROC-F)' },
]

function Toolbar() {
  return (
    <div className="kx-toolbar" role="toolbar" aria-label="표 도구">
      <span className="kx-find">
        <Icon name="search" />
        <span>찾기</span>
      </span>
      <Button label="되돌리기" icon="undo" iconOnly kind="tertiary" />
      <Button label="다시 실행" icon="redo" iconOnly kind="tertiary" />
      <Button label="칸 폭 맞춤" icon="fit_width" iconOnly kind="tertiary" />
      <Button label="적용 전 (1)" kind="tertiary" />
      <Button label="단축키" icon="keyboard" iconOnly kind="tertiary" />
      <Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />
    </div>
  )
}

function Bars() {
  const heights = [62, 48, 71, 55, 66, 40]
  return (
    <svg className="kx-plot" viewBox="0 0 240 90" role="img" aria-label="막대 그림 견본">
      <line className="kx-plot-grid" x1="0" y1="30" x2="240" y2="30" />
      <line className="kx-plot-grid" x1="0" y1="60" x2="240" y2="60" />
      {heights.map((height, index) => (
        <rect key={height} className={`kx-cat-${index + 1}`} x={12 + index * 38} y={88 - height} width="24" height={height} />
      ))}
      <line className="kx-plot-axis" x1="0" y1="88" x2="240" y2="88" />
    </svg>
  )
}

function Density(props: { step: 'work' | 'view' }) {
  return (
    <div className="kx-density" data-density={props.step}>
      <span className="kx-density-name">{props.step === 'work' ? '촘촘(work)' : '덜(view)'}</span>
      <div className="kx-bar">
        <Button label="적용" icon="check" kind="primary" />
        <Button label="CSV" icon="download" />
        <Button label="더 보기" kind="tertiary" trailing={<Icon name="expand_more" />} />
      </div>
      <div className="kx-fields">
        <Field label="기간" value="26.11 → 27.10" trail="date_range" />
        <Field label="목표 확보율" value="110" num trail="percent" />
      </div>
      <Table />
    </div>
  )
}

export default function KitDevPage() {
  const query = new URLSearchParams(window.location.search)
  const density = query.get('density') === 'view' ? 'view' : 'work'
  const [tab, setTab] = useState(0)
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', query.get('theme') === 'dark' ? 'dark' : 'light')
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (
    <main className="kx-page" data-kit-theme="ix" data-density={density} data-testid="kit-dev">
      <h1 className="kx-title">공통 부품 규격 견본 · iX</h1>
      <div className="kx-grid">
        <Section id="K1" title="팝업 · 확인창 · 붙여넣기 창" wide>
          <KitSpecimen value>
            <div className="kx-dialogs">
              <PasteWindow
                title="Excel 붙여넣기 · DEMO 표"
                onClose={shut}
                sizeKey="kit-specimen"
                actions={
                  <>
                    <Button label="붙여넣기 적용" icon="content_paste" kind="primary" />
                    <Button label="CSV 양식 다운로드" icon="download" href="#template" download />
                  </>
                }
              >
                <textarea className="kx-paste" aria-label="붙여넣을 표" defaultValue={'공정\t26.11\t26.12\nDEMO-PROC-A\t104.2\t98.7'} />
              </PasteWindow>
              <Dialog
                open
                size="md"
                icon="layers"
                title="시나리오 · 리비전"
                onClose={shut}
                footer={
                  <>
                    <Button label="불러오기" icon="download" kind="primary" />
                    <Button label="편집 되돌리기" icon="restart_alt" />
                  </>
                }
              >
                <Field label="시나리오" value="DEMO-SIM-01 · 정기 검토" trail="expand_more" />
                <Field label="리비전 이름" value="r3 · 정기 확정" />
              </Dialog>
              <ConfirmDialog open title="입력 초기화" confirmLabel="초기화" confirmIcon="delete" danger onConfirm={shut} onClose={shut}>
                <p className="kx-line">DEMO 표 입력 12칸을 비웁니다. 되돌릴 수 없습니다.</p>
              </ConfirmDialog>
              <ProcessPicker
                options={PROCESSES}
                selected={['DEMO-PROC-B']}
                clear={{ kind: 'outer', ready: true, run: shut }}
                onApply={shut}
                onClose={shut}
              />
              <Dialog open size="md" kind="viewer" icon="help" title="Guide · DEMO 화면" onClose={shut}>
                <p className="kx-line">보는 팝업 — 작업 단추 없이 닫기만.</p>
              </Dialog>
              <Dialog
                open
                size="full"
                kind="viewer"
                icon="fullscreen"
                title="전체 화면 · DEMO 표"
                onClose={shut}
                footer={<Button label="닫기" />}
              >
                <Table />
              </Dialog>
            </div>
          </KitSpecimen>
        </Section>

        <Section id="K5" title="단추 · 작업 줄 · 저장 줄">
          <ActionRow tools={<Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />}>
            <Button label="변경사항 적용" icon="check" kind="primary" />
            <Button label="Excel 붙여넣기" icon="content_paste" cut="Excel " />
            <Button label="내려받기" icon="download" trailing={<Icon name="expand_more" />} />
            <Button label="열 숨김" icon="visibility_off" kind="tertiary" count={2} expanded={false} />
          </ActionRow>
          <SaveRow
            save={<Button label="저장" icon="save" kind="primary" disabled why="바뀐 값이 없습니다" />}
            memo={
              <span className="kx-input kx-memo">
                <span className="kx-input-val kx-placeholder">변경 메모</span>
              </span>
            }
          >
            <Button label="삭제" icon="delete" kind="danger" size="sm" />
            <Button label="작게" size="sm" />
            <Button label="크게" size="lg" />
            <Button label="지도" icon="map" pressed />
            <Button label="일하는 중" busy />
          </SaveRow>
        </Section>

        <Section id="K6" title="고르기 · 입력 칸">
          <fieldset className="kx-seg" aria-label="보기">
            {['값', '차이', '% 차이'].map((label, index) => (
              <button key={label} type="button" aria-pressed={index === 0} className="kx-seg-item">
                {label}
              </button>
            ))}
          </fieldset>
          <div className="kx-fields">
            <Field label="공정" value="DEMO-PROC-A 외 3" trail="expand_more" />
            <Field label="UPEH" value="1,240.5" num />
            <span className="kx-toggle" role="switch" aria-checked="true" aria-label="Past 포함">
              <span className="kx-toggle-track" />
              <span>Past 포함</span>
            </span>
          </div>
          {/* 공정 고르기 판 — 조건 카드 팝오버 속 · HOME 변형(구역 · 전체 ON · OFF · 복원 · 그룹). 팝업 꼴은 K1 칸. */}
          <div className="kx-popover">
            <ProcessBoard
              name="specimen_card"
              options={PROCESSES}
              selected={['DEMO-PROC-B', 'DEMO-PROC-A']}
              order="picked"
              wholeIsAll={false}
              clear={{ kind: 'draft', label: '선택 해제' }}
              onApply={shut}
            />
          </div>
          <ProcessBoard
            name="specimen_home"
            options={PROCESSES.map((item, index) => ({ ...item, note: index < 3 ? `${96 + index}%` : null, marked: index === 0 }))}
            selected={['DEMO-PROC-B', 'DEMO-PROC-D']}
            clear={{ kind: 'outer', ready: true, run: shut }}
            bulk={{ applied: ['DEMO-PROC-B'] }}
            presets={[{ key: 'FRONT', label: 'FRONT', values: ['DEMO-PROC-A'], why: null }]}
            groups={[
              { key: 'shortfall', title: '확보 기준 미달', values: PROCESSES.slice(0, 3).map((item) => item.value) },
              { key: 'sufficient', title: '확보 기준 충족', values: PROCESSES.slice(3).map((item) => item.value) },
            ]}
            notes={() => ['공식버전 자동 갱신이 뺀 공정 1개']}
            resend
            onApply={shut}
          />
        </Section>

        <Section id="K7" title="탭">
          <div className="kx-tabs" role="tablist" aria-label="탭 견본">
            {['UPEH', '보유대수', '효율', '일수'].map((label, index) => (
              <button
                key={label}
                type="button"
                role="tab"
                aria-selected={tab === index}
                className="kx-tab"
                onClick={() => setTab(index)}
              >
                {label}
                {index === 2 ? <span className="kx-dot" aria-label="적용 전 편집 있음" /> : null}
              </button>
            ))}
          </div>
        </Section>

        <Section id="K2" title="편집 표(시트 편집기)">
          <Toolbar />
          <Table edit />
        </Section>

        <Section id="K3" title="읽기 표">
          <Table />
        </Section>

        <Section id="K4" title="그림 틀">
          <div className="kx-figure">
            <div className="kx-figure-head">
              <span className="kx-figure-title">월별 확보율</span>
              <span className="kx-legend">
                <i className="kx-cat-1" />
                Case1
                <i className="kx-cat-2" />
                Case2
              </span>
              <span className="kx-fill" />
              <Button label="내려받기" icon="download" kind="tertiary" size="sm" trailing={<Icon name="expand_more" />} />
            </div>
            <Bars />
          </div>
        </Section>

        <Section id="K8" title="옆 판">
          <div className="kx-side">
            <div className="kx-side-head">
              <span>호기 상세</span>
              <Button label="닫기" icon="close" iconOnly kind="tertiary" size="sm" />
            </div>
            <dl className="kx-pairs">
              <dt>호기</dt>
              <dd>DEMO-EQ-07</dd>
              <dt>상태</dt>
              <dd>가용</dd>
            </dl>
          </div>
        </Section>

        <Section id="K9" title="빈 칸 · 받는 중 · 못 그림 · 거부 글">
          <div className="kx-states">
            <div className="kx-state" data-kind="empty">
              <Icon name="inbox" />
              <span>고른 공정에 값이 없습니다</span>
            </div>
            <div className="kx-state" data-kind="loading" aria-label="받는 중">
              <span className="kx-bone" />
              <span className="kx-bone" />
            </div>
            <div className="kx-state" data-kind="error">
              <span className="kx-mark">
                <Icon name="error" />
              </span>
              <span>데이터 Error</span>
            </div>
            <p className="kx-refusal" role="alert">
              0 ~ 200 사이 수만 받습니다
            </p>
          </div>
        </Section>

        <Section id="K10" title="KPI 칸">
          <div className="kx-kpis">
            <div className="kx-kpi">
              <span className="kx-kpi-label">평균 확보율</span>
              <span className="kx-kpi-value">103.2%</span>
              <span className="kx-verdict" data-tone="secure">
                ■ 확보
              </span>
            </div>
            <div className="kx-kpi">
              <span className="kx-kpi-label">부족 공정</span>
              <span className="kx-kpi-value">2</span>
              <span className="kx-verdict" data-tone="shortage">
                ■ 부족
              </span>
            </div>
          </div>
        </Section>

        <Section id="K11" title="펼침">
          <div className="kx-exp">
            <div className="kx-exp-head">
              <Icon name="expand_more" />
              <span>요약 공지</span>
            </div>
            <div className="kx-exp-body">DEMO 공지 두 줄</div>
          </div>
        </Section>

        <Section id="K12" title="팝오버 · 메뉴">
          <div className="kx-menu" role="menu" aria-label="내려받기">
            <span className="kx-menu-item" role="menuitem">
              CSV
            </span>
            <span className="kx-menu-item" role="menuitem" data-hover="">
              Excel(.xlsx)
            </span>
            <span className="kx-menu-item" role="menuitem">
              그림(.png)
            </span>
          </div>
        </Section>

        <Section id="K13" title="칩 · 배지">
          <div className="kx-chips">
            <span className="kx-chip" data-on="">
              공식 v4
            </span>
            <span className="kx-chip">Case1</span>
            <span className="kx-badge" data-tone="warning">
              확인 필요
            </span>
            <span className="kx-badge" data-tone="shortage">
              부족
            </span>
            <span className="kx-badge" data-tone="secure">
              확보
            </span>
          </div>
        </Section>

        <Section id="밀도" title="촘촘 · 덜" wide>
          <div className="kx-densities">
            <Density step="work" />
            <Density step="view" />
          </div>
        </Section>
      </div>
    </main>
  )
}
