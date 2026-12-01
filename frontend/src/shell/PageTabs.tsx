// 화면 탭 줄 — 머리 띠 아래 고정. 고정 탭은 닫기가 없다. 탭을 옮길 때는 묻지 않는다(살려 두어 잃을 것이 없다 — UI-STA-02).
export type TabView = { key: string; label: string; pinned: boolean }

export function PageTabs(props: {
  tabs: readonly TabView[]
  active: string
  onGo: (key: string) => void
  onClose: (key: string) => void
}) {
  return (
    <div className="capa-page-tabs" role="tablist" data-testid="capa-shell-tabs">
      {props.tabs.map((tab) => (
        <div
          key={tab.key}
          className="capa-page-tab"
          data-tab={tab.key}
          data-pinned={tab.pinned || undefined}
          data-active={props.active === tab.key || undefined}
        >
          <button
            type="button"
            role="tab"
            aria-selected={props.active === tab.key}
            className="capa-page-tab-label"
            onClick={() => props.onGo(tab.key)}
          >
            {tab.label}
          </button>
          {tab.pinned ? null : (
            <button
              type="button"
              className="capa-page-tab-close"
              aria-label={`${tab.label} 닫기`}
              onClick={() => props.onClose(tab.key)}
            >
              ×
            </button>
          )}
        </div>
      ))}
    </div>
  )
}
