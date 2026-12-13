// Purpose: 팝업 이름 · 닫기 한 길 소스 훑기(M1 4-5) — 제목이 보이는 팝업(<dialog>)은 이름을 그 제목에서 읽고(aria-labelledby, aria-label 없음), 닫기 단추는 글자 「×」 가 아니라 그림이며, 닫기 이름은 영어 「Close」 가 아니다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
/** 주석을 걷은 소스(주석 속 「<dialog>」 · 「×」 는 세지 않는다). */
const code = (name: string) =>
  fs
    .readFileSync(`${src}/${name}`, 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/(^|[^:])\/\/.*$/gm, '$1')

// 밖 — 제목 줄이 없는 판(날짜 판 · Alarm 판 · 머리 칩 판 — 판 이름은 aria-label)과 전체 화면 표 셋(보이는 제목 없이 표 이름 + 「전체 화면」).
const UNTITLED = new Set([
  'ui/stlike/DateRangeField.tsx',
  'shell/AlertCenter.tsx',
  'shell/HeaderChips.tsx',
  'grid/view/EditGrid.tsx',
  'ui/DataTable.tsx',
  'screens/space_status/FloorTable.tsx',
])

function sources(): string[] {
  return fs
    .readdirSync(src, { recursive: true })
    .map((name) => String(name).replace(/\\/g, '/'))
    .filter((name) => /\.tsx$/.test(name) && !/\.test\.tsx$/.test(name))
    .sort()
}

/** `<dialog …>` 여는 꼬리표들(JSX 값 안 중괄호 · 화살표 `=>` 를 건너 꼬리표 끝 `>` 까지). */
function dialogTags(body: string): string[] {
  const tags: string[] = []
  for (const match of body.matchAll(/<dialog[\s>]/g)) {
    let depth = 0
    let end = match.index + '<dialog'.length
    for (; end < body.length; end += 1) {
      const char = body[end]
      if (char === '{') depth += 1
      else if (char === '}') depth -= 1
      else if (char === '>' && depth === 0) break
    }
    tags.push(body.slice(match.index, end + 1))
  }
  return tags
}

describe('팝업 이름 · 닫기 한 길', () => {
  it('제목이 보이는 팝업은 이름을 제목에서 읽는다(aria-labelledby) — aria-label 로 따로 적지 않는다', () => {
    const titled = sources().filter((name) => !UNTITLED.has(name) && dialogTags(code(name)).length > 0)
    // 옛 팝업 껍데기 여섯(stlike · 표준 목표 · 생산 계획 · HOME · Admin · 필요 단축)과 기준 정보 붙여넣기 창은 공용 팝업 부품(ui/kit/Dialog) 하나로 모였다.
    expect(titled).toContain('ui/kit/Dialog.tsx')
    expect(titled.length).toBeGreaterThanOrEqual(7)
    const off = titled.flatMap((name) =>
      dialogTags(code(name))
        .filter((tag) => !/\saria-labelledby=/.test(tag) || /\saria-label=/.test(tag))
        .map(() => name),
    )
    expect(off).toEqual([])
    // 가리키는 id 를 그 파일의 제목(h2)이 단다 — 짝이 없으면 이름 없는 팝업이 된다.
    const unpaired = titled.flatMap((name) => {
      const body = code(name)
      return dialogTags(body)
        .map((tag) => /\saria-labelledby=(\{[^}]+\}|"[^"]+")/.exec(tag)?.[1] ?? '')
        .filter((value) => !value || !body.includes(`<h2 id=${value}`))
        .map((value) => `${name} ${value}`)
    })
    expect(unpaired).toEqual([])
    // 밖 목록은 지금 실제로 <dialog> 를 그리는 소스다(낡은 예외를 남기지 않는다).
    for (const name of UNTITLED) expect(dialogTags(code(name)).length).toBeGreaterThan(0)
  })

  it('팝업 닫기 단추는 글자 「×」 가 아니라 그림이고, 닫기 이름은 「Close」 가 아니다', () => {
    const titled = sources().filter((name) => !UNTITLED.has(name) && dialogTags(code(name)).length > 0)
    expect(titled.filter((name) => />\s*[×✕]\s*<\/button>/.test(code(name)))).toEqual([])
    expect(sources().filter((name) => /aria-label=["'{`]*Close["'`}]/.test(code(name)))).toEqual([])
  })
})
