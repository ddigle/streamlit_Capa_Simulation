// Purpose: 모듈(색인) — 지금 앱 app_pages/internal_modules.py 와 같은 모습.
// 켜진 모듈마다 테두리 칸(이름 · 성숙도 · 담당, 설명 캡션,
// 화면 링크), 없으면 「켜진 모듈이 없습니다.」, 꺼짐 · 실패 수 한 줄(까닭은 풍선이 Admin 「모듈 상태」 를 가리킨다).
// DB 를 열지 않는다 — 목록은 서버의 모듈 찾기 결과 그대로다.
import { SHELL_TEXT } from '../../text/shell.ts'
import { Box, Help } from '../../ui/controls.tsx'
import { useModulesView } from './api.ts'
import { ModuleLink } from './ModuleBox.tsx'

export default function InternalModules() {
  const query = useModulesView()
  const view = query.data
  return (
    <div className="capa-modules" data-testid="internal-modules">
      <h1 className="capa-sr-only">{view?.title}</h1>
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {SHELL_TEXT.failed}
        </div>
      ) : null}
      {view?.empty ? <p className="st-caption">{view.empty}</p> : null}
      {view?.modules.map((item) => (
        <Box key={item.id} dataKey={`internal_module_${item.id}`}>
          <p className="capa-modules-line">
            <strong>{item.name}</strong>
            {item.tail}
          </p>
          {item.description ? <p className="st-caption">{item.description}</p> : null}
          {item.pages.map((page) => (
            <ModuleLink key={page.href} page={page} />
          ))}
        </Box>
      ))}
      {view?.counts ? (
        <p className="st-caption capa-modules-counts">
          {view.counts.text}
          <Help text={view.counts.help} />
        </p>
      ) : null}
    </div>
  )
}
