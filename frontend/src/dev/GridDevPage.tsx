// Purpose: 개발용 경로 /_dev/grid — 편집 표 시제품 시연 쪽(GridDemo)을 그 꼴(demo.css)째 세운다.
import '../grid/demo/demo.css'
import { GridDemo } from '../grid/demo/GridDemo.tsx'

export default function GridDevPage() {
  return <GridDemo />
}
