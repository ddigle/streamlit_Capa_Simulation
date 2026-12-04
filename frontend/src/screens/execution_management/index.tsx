// Purpose: 실행 관리 — 지금 앱 app_pages/execution_management.py 와 같은 세 칸.
// 「세 영역」 테두리 칸(세 카드 · 이름 줄 풍선 ·
// 「열기」 또는 「지금 여기」) → 「이 영역의 화면」 테두리 칸(화면 이름 링크 카드, 한 줄 셋) → 「이행 현황판 자리」 점선.
// 데이터를 읽지 않는다 — 글 · 목차 · 숨김(운영 서버의 개발자가 아니면 구현 중 카드 · 점선 자리를 뺌)은 서버가 정한다.
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { Blocks, Meta } from '../../api/types.ts'
import { useShellNavigate } from '../../shell/navigate.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Box, Heading, Help, Slot } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import './execution.css'

type Link = { label: string; icon: string | null; href: string }
type Area = { screen: string; title: string; word: string; help: string; here: boolean; link: Link | null }
type View = {
  title: string
  areas_heading: { icon: string; text: string }
  areas: Area[]
  here: { icon: string; text: string }
  subpages_heading: { icon: string; text: string; help: string }
  subpages: { screen: string; label: string; icon: string | null }[]
  columns: number
  slot: { title: string; text: string; min_height: string; print_min_height?: string } | null
  blocks: Blocks
  meta: Meta
}

function PageLink(props: { screen: string; label: string; icon: string | null; dataKey: string }) {
  const go = useShellNavigate()
  return (
    <a
      className="capa-page-link"
      href={`/${props.screen}`}
      data-key={props.dataKey}
      data-nav={props.screen}
      onClick={(event) => {
        event.preventDefault()
        go(props.screen)
      }}
    >
      <Icon name={props.icon} />
      <span>{props.label}</span>
    </a>
  )
}

export default function ExecutionManagement() {
  const query = useQuery({
    queryKey: ['execution_management', 'view'],
    queryFn: () => getJson<View>('/views/execution-management'),
    staleTime: Infinity,
  })
  const view = query.data
  return (
    <div className="capa-execution" data-testid="execution-management">
      <h1 className="capa-sr-only">{view?.title}</h1>
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {SHELL_TEXT.failed}
        </div>
      ) : null}
      {view ? (
        <>
          <Box dataKey="execution_management_areas">
            <Heading icon={view.areas_heading.icon} text={view.areas_heading.text} />
            <div className="st-columns" style={{ ['--st-columns' as string]: String(view.areas.length) }}>
              {view.areas.map((area) => (
                <Box key={area.screen} dataKey={`execution_management_area_${area.screen}`}>
                  <p className="capa-execution-area">
                    <strong>{area.title}</strong> · {area.word}
                    <Help text={area.help} />
                  </p>
                  {area.here ? (
                    <p className="st-caption">
                      <Icon name={view.here.icon} /> {view.here.text}
                    </p>
                  ) : area.link ? (
                    <PageLink screen={area.screen} label={area.link.label} icon={area.link.icon} dataKey={`execution_management_open_${area.screen}`} />
                  ) : null}
                </Box>
              ))}
            </div>
          </Box>
          <Box dataKey="execution_management_subpages">
            <Heading icon={view.subpages_heading.icon} text={view.subpages_heading.text} help={view.subpages_heading.help} />
            <div className="st-columns" style={{ ['--st-columns' as string]: String(view.columns) }}>
              {view.subpages.map((item) => (
                <Box key={item.screen} dataKey={`execution_management_subpage_${item.screen}`}>
                  <PageLink screen={item.screen} label={item.label} icon={item.icon} dataKey={`execution_management_link_${item.screen}`} />
                </Box>
              ))}
            </div>
          </Box>
          {view.slot ? <Slot title={view.slot.title} text={view.slot.text} minHeight={view.slot.min_height} printMinHeight={view.slot.print_min_height} dataKey="em-dashboard-slot" /> : null}
        </>
      ) : null}
    </div>
  )
}
