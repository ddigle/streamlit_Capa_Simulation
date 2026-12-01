// Streamlit 부품 다리 흉내(최소) — 지금 Space 편집기(editor.js)를 다시 짓지 않고 그대로 얹는다.
// Streamlit 1.63 Components v2 가 하는 일과 같은 차례다: 칸에 그림자 뿌리를 달고(isolate_styles), 그 안에 html 조각 하나와
// <style> 하나를 둔 묶음 칸을 넣는다. js 는 Blob 주소 모듈로 불러 기본 내보내기를 data 가 바뀔 때마다 같은 그림자 뿌리로 다시
// 부른다. 정리 함수는 마지막 실행이 돌려준 것 하나만 쥐고 칸을 내릴 때만 부른다(데이터가 바뀌어 다시 부를 때는 부르지 않는다).
// setStateValue 는 상태 값 묶음에 합쳐 알리고, setTriggerValue 는 이름 · 값 하나를 알린다(이름을 가리지 않고 그대로 넘긴다).

export type EditorAssets = { html: string; css: string; js: string; digest: string }

export type EditorData = Record<string, unknown>

/** 진입 함수 한 번이 부품에 넘긴 것 — 창구 `editor` 칸 꼴. */
export type EditorCall = { key: string; data: EditorData; events: string[] }

export type IslandEvent =
  | { kind: 'state'; name: string; value: unknown; state: Readonly<Record<string, unknown>> }
  | { kind: 'trigger'; name: string; value: unknown }

export type ComponentArgs = {
  name: string
  key: string
  data: EditorData
  parentElement: ShadowRoot | HTMLElement
  setStateValue: (name: string, value: unknown) => void
  setTriggerValue: (name: string, value: unknown) => void
}

export type Cleanup = (() => void) | void | undefined | null

export type EditorModule = { default: (component: ComponentArgs) => Cleanup | Promise<Cleanup> }

export type ModuleLoader = (assets: EditorAssets) => Promise<EditorModule>

/** Streamlit 이 이 부품을 등록한 이름 — sourceURL · name 칸에 그대로 쓴다. */
export const COMPONENT_NAME = 'capa_space_layout_editor'

const moduleCache = new Map<string, Promise<EditorModule>>()

/** 등록 js 를 Blob 주소 모듈로 불러온다(지문마다 한 번). Streamlit 과 같이 끝에 sourceURL 을 단다. */
export const loadBlobModule: ModuleLoader = (assets) => {
  const known = moduleCache.get(assets.digest)
  if (known) return known
  const source = `${assets.js}\n//# sourceURL=st-bidi-${COMPONENT_NAME}-${assets.digest}.js`
  const url = URL.createObjectURL(new Blob([source], { type: 'text/javascript' }))
  const loading = import(/* @vite-ignore */ url).then((loaded: unknown) => {
    const candidate = loaded as Partial<EditorModule> | null
    if (!candidate || typeof candidate.default !== 'function') {
      throw new Error('JS module does not have a default export function.')
    }
    return candidate as EditorModule
  })
  moduleCache.set(assets.digest, loading)
  loading.catch(() => moduleCache.delete(assets.digest))
  return loading
}

/** 칸에 그림자 뿌리 · html · css 를 한 번 세운다. 이미 섰으면(같은 칸에 다시 부름) 그대로 쓴다. */
export function mountShell(host: HTMLElement, assets: EditorAssets): ShadowRoot {
  const root = host.shadowRoot ?? host.attachShadow({ mode: 'open' })
  if (Array.from(root.children).some((child) => child.hasAttribute('data-island-shell'))) return root
  const shell = document.createElement('div')
  shell.dataset['islandShell'] = assets.digest
  const body = document.createElement('div')
  try {
    body.appendChild(document.createRange().createContextualFragment(assets.html))
  } catch {
    body.innerHTML = assets.html
  }
  shell.appendChild(body)
  const style = document.createElement('style')
  style.textContent = assets.css
  shell.appendChild(style)
  root.appendChild(shell)
  return root
}

/** 섬 하나의 다리 — 상태 값 묶음 · 마지막 정리 함수 · 실행 차례를 쥔다. */
export class IslandBridge {
  readonly key: string
  private state: Record<string, unknown> = {}
  private cleanup: Cleanup = null
  private disposed = false
  private emit: (event: IslandEvent) => void

  constructor(key: string, emit: (event: IslandEvent) => void = () => undefined) {
    this.key = key
    this.emit = emit
  }

  /** 이벤트 받는 쪽을 바꾼다(화면이 다시 그려져 받는 함수가 새로 와도 섬은 그대로). */
  listen(emit: (event: IslandEvent) => void): void {
    this.emit = emit
  }

  /** 상태 값 묶음(브라우저가 setStateValue 로 보낸 것 — 지금 화면의 부품 상태 칸). */
  get stateValue(): Readonly<Record<string, unknown>> {
    return this.state
  }

  /** 기본 내보내기를 이 data 로 부른다. 정리 함수는 마지막 것만 쥐고 앞 것은 부르지 않는다(Streamlit 과 같음). */
  async run(module: EditorModule, parentElement: ShadowRoot | HTMLElement, data: EditorData): Promise<void> {
    if (this.disposed) return
    const result = await module.default({
      name: COMPONENT_NAME,
      key: this.key,
      data,
      parentElement,
      setStateValue: (name, value) => {
        if (this.disposed) return
        this.state = { ...this.state, [name]: value }
        this.emit({ kind: 'state', name, value, state: this.state })
      },
      setTriggerValue: (name, value) => {
        if (this.disposed) return
        this.emit({ kind: 'trigger', name, value })
      },
    })
    if (this.disposed) {
      // 기다리는 사이에 칸을 내렸다 — 방금 단 리스너를 곧바로 걷는다.
      if (typeof result === 'function') result()
      return
    }
    this.cleanup = result
  }

  /** 칸을 내린다 — 마지막 정리 함수를 한 번 부른다. 다시 세우면(`revive`) 다음 run 이 리스너를 다시 단다. */
  teardown(): void {
    const last = this.cleanup
    this.cleanup = null
    if (typeof last === 'function') {
      try {
        last()
      } catch (error) {
        console.error('Failed to run custom component cleanup', error)
      }
    }
  }

  /** 숨겼다 다시 보일 때 · StrictMode 가 다시 세울 때 — 상태 값 묶음은 그대로 둔다. */
  revive(): void {
    this.disposed = false
  }

  dispose(): void {
    this.teardown()
    this.disposed = true
  }
}
