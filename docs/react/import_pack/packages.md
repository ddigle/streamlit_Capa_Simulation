# 새 화면 반입 꾸러미 — 결과물에 드는 오픈소스 표

> 생성물 — 손대지 않는다. `scripts/build_frontend_import_pack.py` 로 다시 짓고(사외 — 결과물을 지은 뒤), `tests/test_frontend_import_pack.py` 가 낡음을 막는다. 기계용 꾸러미 목록은 [`sbom.cdx.json`](sbom.cdx.json)(CycloneDX 1.5).

- **무엇.** 사외에서 지어 배포 ZIP 에 싣는 새 화면 결과물(`frontend/release/`)에 드는 오픈소스와 그 라이선스. 반입은 선례 근거 사용자 결정이고(결정 기록 「운영·배포」 2026-12-09), 조건대로 배포마다 이 표 · 꾸러미 목록 · 라이선스 전문을 그 판과 함께 남긴다.
- **라이선스 전문.** 결과물 고지 파일 `frontend/release/.vite/license.md`(빌드가 냄 — 결과물과 함께 커밋 · 배포 ZIP 에 실림, sha256 `0ec432e64920b1bcd19765564d98f3911d306eca4b453d190bde3d7b527640ce`). A 는 그 파일의 「## 이름 - 판」 절, B · C 는 끝의 「꾸러미가 아닌 결과물 파일 · 꾸러미 한 파일 안에 묶인 꾸러미」 절이다. B 가운데 그 절에 짧은 고지만 든 꾸러미는 원본 npm 꾸러미의 라이선스 파일을 바이트 그대로 [`licenses/`](licenses/) 에 둔다(B-1 — 원본에 라이선스 파일이 없으면 원본 고지 그대로).
- **지문.** 잠금 파일 sha256 `2f4262a717e1dc29a108f7a09b978ac84efcc7d72f366e58fd1f73fcce3fab0a` · 결과물 116파일 · 지문 목록 `frontend/release.sha256` sha256 `2a3990f01f933de85fe180011b5f82afc22b70d76e20233fbfdbb8591707834d`. 어느 하나가 바뀌면 이 표가 낡는다(`--check`).
- **빨간 줄(GPL 계열 · 상용 제한).** 없음 — 잠금 파일 · 꾸러미 밖 결과물 파일이 허용 목록 안(`scripts/export_frontend_licenses.py`), 결과물 고지의 꾸러미가 잠금 파일의 런타임 항목과 같은 판 · 라이선스, 결과물 JS · CSS · HTML 의 GPL 계열 · 상용 제한 낱말 0. 있으면 이 표를 짓지 않는다.
- **공개 취약점.** `npm audit` 는 사외 CI `frontend` 작업이 빌드마다 돌려 기록한다(막지 않음). 한 파일 안에 묶인 꾸러미(B)는 그 파일을 실은 꾸러미의 판으로만 본다.
- 출처는 모두 공개 npm 레지스트리다. 받은 파일의 무결성 값(SHA-512)은 꾸러미 목록의 `hashes` 칸에 있다.

## A. 결과물에 드는 npm 꾸러미 — 68개

라이선스 갈래: BSD-3-Clause 37 · ISC 22 · MIT 9

| # | 꾸러미 | 판 | 라이선스 | 누가 들이나 · 쓰임 | 전문 |
|---|---|---|---|---|---|
| 1 | `@tanstack/query-core` | 5.107.1 | MIT | ← @tanstack/react-query — 위 꾸러미의 바탕 | 있음 |
| 2 | `@tanstack/react-query` | 5.107.1 | MIT | 직접 — 서버 창구 응답 받기 · 잠깐 기억 | 있음 |
| 3 | `d3-array` | 3.2.4 | ISC | ← vega-selections (겹친 판 — `node_modules/vega-selections/node_modules/d3-array`) | 있음 |
| 4 | `d3-array` | 3.2.5 | ISC | ← d3-geo, d3-geo-projection, d3-scale 외 12 | 있음 |
| 5 | `d3-color` | 3.1.1 | ISC | ← d3-interpolate, d3-scale-chromatic, vega-functions 외 1 | 있음 |
| 6 | `d3-delaunay` | 6.0.6 | ISC | ← vega-voronoi | 있음 |
| 7 | `d3-dispatch` | 3.0.2 | ISC | ← d3-force | 있음 |
| 8 | `d3-dsv` | 3.0.2 | ISC | ← vega-loader | 있음 |
| 9 | `d3-ease` | 3.0.2 | BSD-3-Clause | ← vega-functions | 있음 |
| 10 | `d3-force` | 3.0.1 | ISC | ← vega-force | 있음 |
| 11 | `d3-format` | 3.1.3 | ISC | ← d3-scale, vega-format | 있음 |
| 12 | `d3-geo` | 3.1.2 | ISC | ← d3-geo-projection, vega-functions, vega-geo 외 1 | 있음 |
| 13 | `d3-geo-projection` | 4.0.1 | ISC | ← vega-projection | 있음 |
| 14 | `d3-hierarchy` | 3.1.3 | ISC | ← vega-hierarchy | 있음 |
| 15 | `d3-interpolate` | 3.0.2 | ISC | ← d3-scale, d3-scale-chromatic, vega-encode 외 1 | 있음 |
| 16 | `d3-path` | 3.1.1 | ISC | ← d3-shape, vega-scenegraph | 있음 |
| 17 | `d3-quadtree` | 3.0.2 | ISC | ← d3-force | 있음 |
| 18 | `d3-scale` | 4.0.3 | ISC | ← d3-scale-chromatic, vega-scale | 있음 |
| 19 | `d3-scale-chromatic` | 3.1.1 | ISC | ← vega-scale | 있음 |
| 20 | `d3-shape` | 3.2.1 | ISC | ← vega-scenegraph | 있음 |
| 21 | `d3-time` | 3.1.1 | ISC | ← d3-scale, d3-time-format, vega-time | 있음 |
| 22 | `d3-time-format` | 4.1.1 | ISC | ← d3-scale, vega-format | 있음 |
| 23 | `d3-timer` | 3.0.2 | ISC | ← d3-force, vega-view | 있음 |
| 24 | `internmap` | 2.0.3 | ISC | ← d3-array | 있음 |
| 25 | `json-stringify-pretty-compact` | 4.0.0 | MIT | ← vega-embed, vega-lite | 있음 |
| 26 | `plotly.js-dist-min` | 3.7.0 | MIT | 직접 — 그림(지금 앱 plotly 그림과 같은 엔진) | 있음 |
| 27 | `react` | 19.3.1 | MIT | 직접 — 화면 틀(React) | 있음 |
| 28 | `react-dom` | 19.3.1 | MIT | 직접 — 화면 틀(React 를 브라우저에 그림) | 있음 |
| 29 | `scheduler` | 0.28.0 | MIT | ← react-dom — React 의 작업 차례(react-dom 이 들임) | 있음 |
| 30 | `three` | 0.187.0 | MIT | 직접 | 있음 |
| 31 | `topojson-client` | 3.1.0 | ISC | ← vega-loader | 있음 |
| 32 | `vega` | 6.4.0 | BSD-3-Clause | 직접 — 그림(지금 앱 Altair 그림과 같은 엔진) | 있음 |
| 33 | `vega-canvas` | 2.0.0 | BSD-3-Clause | ← vega-geo, vega-label, vega-scenegraph 외 1 | 있음 |
| 34 | `vega-crossfilter` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 35 | `vega-dataflow` | 6.1.3 | BSD-3-Clause | ← vega, vega-crossfilter, vega-encode 외 13 | 있음 |
| 36 | `vega-embed` | 7.1.0 | BSD-3-Clause | 직접 — 그림(vega 그림을 화면에 붙임) | 있음 |
| 37 | `vega-encode` | 5.2.2 | BSD-3-Clause | ← vega | 있음 |
| 38 | `vega-event-selector` | 4.0.0 | BSD-3-Clause | ← vega, vega-lite, vega-parser 외 1 | 있음 |
| 39 | `vega-expression` | 6.1.0 | BSD-3-Clause | ← vega-lite (겹친 판 — `node_modules/vega-lite/node_modules/vega-expression`) | 있음 |
| 40 | `vega-expression` | 6.2.2 | BSD-3-Clause | ← vega, vega-functions, vega-selections 외 1 | 있음 |
| 41 | `vega-force` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 42 | `vega-format` | 2.1.3 | BSD-3-Clause | ← vega, vega-dataflow, vega-loader 외 1 | 있음 |
| 43 | `vega-functions` | 6.2.1 | BSD-3-Clause | ← vega, vega-parser, vega-view | 있음 |
| 44 | `vega-geo` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 45 | `vega-hierarchy` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 46 | `vega-interpreter` | 2.3.2 | BSD-3-Clause | ← vega-embed | 있음 |
| 47 | `vega-label` | 2.1.3 | BSD-3-Clause | ← vega | 있음 |
| 48 | `vega-lite` | 6.4.3 | BSD-3-Clause | 직접 — 그림(Altair 그림 명세 → vega) | 있음 |
| 49 | `vega-loader` | 5.1.3 | BSD-3-Clause | ← vega, vega-dataflow, vega-scenegraph | 있음 |
| 50 | `vega-parser` | 7.1.3 | BSD-3-Clause | ← vega | 있음 |
| 51 | `vega-projection` | 2.1.3 | BSD-3-Clause | ← vega, vega-geo | 있음 |
| 52 | `vega-regression` | 2.1.3 | BSD-3-Clause | ← vega | 있음 |
| 53 | `vega-runtime` | 7.1.3 | BSD-3-Clause | ← vega, vega-view | 있음 |
| 54 | `vega-scale` | 8.1.3 | BSD-3-Clause | ← vega, vega-encode, vega-functions 외 4 | 있음 |
| 55 | `vega-scenegraph` | 5.3.0 | BSD-3-Clause | ← vega, vega-functions, vega-label 외 2 | 있음 |
| 56 | `vega-schema-url-parser` | 3.0.2 | BSD-3-Clause | ← vega-embed | 있음 |
| 57 | `vega-selections` | 6.1.5 | BSD-3-Clause | ← vega-functions | 있음 |
| 58 | `vega-statistics` | 2.0.0 | BSD-3-Clause | ← vega, vega-functions, vega-geo 외 3 | 있음 |
| 59 | `vega-themes` | 3.0.0 | BSD-3-Clause | ← vega-embed | 있음 |
| 60 | `vega-time` | 3.3.0 | BSD-3-Clause | ← vega, vega-format, vega-functions 외 2 | 있음 |
| 61 | `vega-tooltip` | 1.0.0 | BSD-3-Clause | ← vega-embed | 있음 |
| 62 | `vega-transforms` | 5.2.2 | BSD-3-Clause | ← vega | 있음 |
| 63 | `vega-util` | 2.1.3 | BSD-3-Clause | ← vega, vega-crossfilter, vega-dataflow 외 25 | 있음 |
| 64 | `vega-view` | 6.2.0 | BSD-3-Clause | ← vega | 있음 |
| 65 | `vega-view-transforms` | 5.2.2 | BSD-3-Clause | ← vega | 있음 |
| 66 | `vega-voronoi` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 67 | `vega-wordcloud` | 5.1.3 | BSD-3-Clause | ← vega | 있음 |
| 68 | `zustand` | 5.1.0 | MIT | 직접 — 화면 상태(고른 값 · 열린 탭) 기억 | 있음 |

## B. 다른 꾸러미 한 파일 안에 미리 묶여 드는 것 — 16개

잠금 파일 · Vite 목록에는 묶은 꾸러미 한 줄로만 보인다. 고지는 저장소 고지 파일에서 결과물 고지 파일 끝에 붙는다.

| 묶은 꾸러미(파일) | 안에 든 꾸러미 | 판 | 라이선스 | 고지 |
|---|---|---|---|---|
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `buffer` | 5.7.1 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `buffer` | 6.0.3 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `ieee754` | 1.2.1 | BSD-3-Clause | 전문 — `frontend/src/charts/plotly-notices.txt` |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `is-buffer` | 1.1.6 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `pad-left` | 1.0.2 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `repeat-string` | 1.6.1 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `native-promise-only` | 0.8.1 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 고지 그대로(전문 파일 없음 — MIT) B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `polybooljs` | 1.2.2 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `safe-buffer` | 5.2.1 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `assert` | 2.1.0 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `object-assign` | 4.1.1 | MIT | 짧은 고지(라이선스 이름 · 저작자) — `frontend/src/charts/plotly-notices.txt` · 원본 전문 B-1 |
| `plotly.js-dist-min` (`plotly.js-dist-min/plotly.min.js`) | `maplibre-gl` | 4.7.1 | BSD-3-Clause | 전문 — `frontend/src/charts/plotly-notices.txt` |
| `vega-embed` (`vega-embed/build/embed.js`) | `fast-json-patch` | 3.1.2 | MIT | 전문 — `frontend/src/charts/vega-notices.txt` |
| `vega-embed` (`vega-embed/build/embed.js`) | `semver` | 7.8.6 | ISC | 전문 — `frontend/src/charts/vega-notices.txt` |
| `d3-delaunay` (`d3-delaunay/dist/d3-delaunay.mjs`) | `delaunator` | 5.1.0 | ISC | 전문 — `frontend/src/charts/vega-notices.txt` |
| `d3-delaunay` (`d3-delaunay/dist/d3-delaunay.mjs`) | `robust-predicates` | 3.0.3 | Unlicense | 전문 — `frontend/src/charts/vega-notices.txt` |

- 판 칸: `plotly.js-dist-min` — 판은 plotly.js v3.7.0 태그의 잠금 파일 둘(package-lock.json · stackgl_modules/package-lock.json)에서 찾음(묶은 파일 안 법적 주석에 판이 적힌 것은 native-promise-only · maplibre-gl 뿐) — 원본 글 파일이 있는 꾸러미의 판 근거는 B-1
- 판 칸: `vega-embed` — 판은 잠금 파일의 같은 이름 꾸러미 판(묶은 파일 안에는 판 표기 없음)
- 판 칸: `d3-delaunay` — 판은 잠금 파일의 같은 이름 꾸러미 판(묶은 파일 안에는 판 표기 없음)

### B-1. 짧은 고지만 든 꾸러미의 원본 라이선스 글 — 10줄 · 파일 9개(전문 8 · 원본 고지 그대로 1)

결과물 고지에는 묶은 파일의 법적 주석(라이선스 이름 · 저작자)만 남는다. 그 꾸러미 원본의 라이선스 파일을 공개 npm 레지스트리 꾸러미에서 바이트 그대로 옮겨 [`licenses/`](licenses/) 에 둔다 — 생성물이 아니고 손대지 않는다. 원본에 라이선스 파일이 없는 꾸러미는 원본이 적은 고지(README 의 라이선스 절 따위)를 그대로 옮기고 꼴 칸에 「원본 고지 그대로(전문 파일 없음 — 라이선스)」 라 적는다 — 표준 라이선스 글을 지어 넣지 않는다. sha256 은 생성기가 쥐고 있어 파일이 빠지거나 바뀌면 `--check` 빨간 줄이다. 판은 묶은 꾸러미 원본 저장소의 잠금 파일에서 찾았고, 정확히 안 맞는 것은 판 근거 칸에 적는다.

| 묶은 꾸러미 | 안에 든 꾸러미 | 판 | 파일 | sha256 | 꼴 | 원본 | 판 근거 |
|---|---|---|---|---|---|---|---|
| `plotly.js-dist-min` | `buffer` | 5.7.1 | [`licenses/buffer.txt`](licenses/buffer.txt) | `06bafa45fdad2579ba0e43b0c9b2c6290287c99c4203c300254a462b38a307f6` | 전문 | https://registry.npmjs.org/buffer/-/buffer-5.7.1.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 stackgl_modules/package-lock.json — 미리 묶은 stackgl 파일 안 사본. 그 사본은 babel 로 바뀌어 코드 대조는 5.x 까지만 맞음(6.x 의 BigInt 읽기 없음). 6.0.3 과 LICENSE 바이트 같음 |
| `plotly.js-dist-min` | `buffer` | 6.0.3 | [`licenses/buffer.txt`](licenses/buffer.txt) | `06bafa45fdad2579ba0e43b0c9b2c6290287c99c4203c300254a462b38a307f6` | 전문 | https://registry.npmjs.org/buffer/-/buffer-6.0.3.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 package-lock.json(개발 항목 — 빌드가 브라우저용으로 묶음). plotly.min.js 에 6.x 의 readBigUInt64LE 가 있음 |
| `plotly.js-dist-min` | `is-buffer` | 1.1.6 | [`licenses/is-buffer.txt`](licenses/is-buffer.txt) | `c7cc929b57080f4b9d0c6cf57669f0463fc5b39906344dfc8d3bc43426b30eac` | 전문 | https://registry.npmjs.org/is-buffer/-/is-buffer-1.1.6.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 stackgl_modules/package-lock.json — 묶인 코드가 그 판 index.js 와 같음 |
| `plotly.js-dist-min` | `pad-left` | 1.0.2 | [`licenses/pad-left.txt`](licenses/pad-left.txt) | `daca23d50b0f54d36d6da1b16c82dfea6461e2ae20de0e869957e44cc6d34781` | 전문 | https://registry.npmjs.org/pad-left/-/pad-left-1.0.2.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 stackgl_modules/package-lock.json — 묶인 코드가 그 판 index.js 와 같음 |
| `plotly.js-dist-min` | `repeat-string` | 1.6.1 | [`licenses/repeat-string.txt`](licenses/repeat-string.txt) | `3672fb6ef1c214578dfee689643516c2685f61ab08d130517ca8ea24f383a840` | 전문 | https://registry.npmjs.org/repeat-string/-/repeat-string-1.6.1.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 stackgl_modules/package-lock.json — 묶인 코드가 그 판 index.js 와 같음(LICENSE 의 해는 2014-2016, 묶인 법적 주석은 2014-2015 — 원본 그대로) |
| `plotly.js-dist-min` | `native-promise-only` | 0.8.1 | [`licenses/native-promise-only.txt`](licenses/native-promise-only.txt) | `9bb0e52c0c21ea627e2b52942855783cb41203b9008ca99069b1f9e0bdb675cf` | 원본 고지 그대로(전문 파일 없음 — MIT) | https://registry.npmjs.org/native-promise-only/-/native-promise-only-0.8.1.tgz 의 package/README.md 끝 절 「## License」 | 법적 주석 v0.8.1 · plotly.js v3.7.0 태그 package-lock.json 같음. 꾸러미 · 원본 저장소에 LICENSE 파일이 없어 README 의 License 절(MIT · getify.mit-license.org)을 그대로 옮김 — MIT 전문 아님 |
| `plotly.js-dist-min` | `polybooljs` | 1.2.2 | [`licenses/polybooljs.txt`](licenses/polybooljs.txt) | `6a3969e97bc3b992c17bfdcd6fcabd9b5688650cc0078235d512c014e86b716e` | 전문 | https://registry.npmjs.org/polybooljs/-/polybooljs-1.2.2.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 package-lock.json |
| `plotly.js-dist-min` | `safe-buffer` | 5.2.1 | [`licenses/safe-buffer.txt`](licenses/safe-buffer.txt) | `c7cc929b57080f4b9d0c6cf57669f0463fc5b39906344dfc8d3bc43426b30eac` | 전문 | https://registry.npmjs.org/safe-buffer/-/safe-buffer-5.2.1.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 package-lock.json — 법적 주석 머리(「safe-buffer. MIT License.」)는 5.2.x 에만 있음. 같은 잠금 파일의 겹친 판 5.1.2 도 주석 없이 함께 들었을 수 있음(LICENSE 바이트 같음) |
| `plotly.js-dist-min` | `assert` | 2.1.0 | [`licenses/assert.txt`](licenses/assert.txt) | `6239c6144c31e58cf925c34483606969c555574d64ffa96518ab5d7f45c75d43` | 전문 | https://registry.npmjs.org/assert/-/assert-2.1.0.tgz 의 package/LICENSE | plotly.js v3.7.0 태그 package-lock.json(개발 항목 — 빌드가 브라우저용으로 묶음) · stackgl 잠금 파일도 같은 판 |
| `plotly.js-dist-min` | `object-assign` | 4.1.1 | [`licenses/object-assign.txt`](licenses/object-assign.txt) | `6fb9754611c20f6649f68805e8c990e83261f29316e29de9e6cedae607b8634c` | 전문 | https://registry.npmjs.org/object-assign/-/object-assign-4.1.1.tgz 의 package/license | plotly.js v3.7.0 태그 package-lock.json |

## C. 꾸러미가 아닌 결과물 파일(글꼴) — 4개

| 결과물 안 이름 | 무엇 | 라이선스 | 크기(KB) | 출처 |
|---|---|---|---|---|
| `assets/archivo-700-DBjDfEMk.woff2` | Archivo (부분 글꼴 700) | OFL-1.1 | 8.4 | 저장소 static/fonts/archivo-700.woff2 사본(지금 앱 글꼴) |
| `assets/archivo-800-BWYwc9nB.woff2` | Archivo (부분 글꼴 800) | OFL-1.1 | 7.9 | 저장소 static/fonts/archivo-800.woff2 사본(지금 앱 글꼴) |
| `assets/source-sans-vf-upright-BsWL4Kly.woff2` | Source Sans 3 (본문 글꼴 3.052 가변 · 바로 선 꼴) | OFL-1.1 | 166.2 | streamlit 1.63.0 꾸러미 static/static/media/SourceSansVF-Upright.ttf.BsWL4Kly.woff2 사본 · 고지는 adobe-fonts/source-sans LICENSE.md |
| `assets/material-symbols-rounded-Bc71WqoX.woff2` | Material Symbols Rounded (아이콘 글꼴) | Apache-2.0 | 361.7 | streamlit 1.63.0 꾸러미 static/static/media/MaterialSymbols-Rounded.Bc71WqoX.woff2 사본 |

## D. 우리 화면 코드

- `frontend/src`(이 저장소 코드 — 오픈소스 꾸러미 아님). 결과물 CSS 는 우리 코드에서 나오고, 그림 엔진이 JS 안에서 넣는 자기 모양 글은 그 꾸러미 몫이다.

## E. 잠금 파일의 런타임 항목이지만 결과물에 들지 않는 것 — 29개

반입 대상이 아니다(결과물에 코드가 없다). 잠금 파일을 읽는 사람이 「왜 A 에 없나」 를 물을 수 있어 적는다.

| 꾸러미 | 판 | 라이선스 | 들이는 꾸러미 | 까닭 |
|---|---|---|---|---|
| `@types/estree` | 1.0.11 | MIT | estree-walker, vega-expression | 타입 정의(코드 검사용 글 — 브라우저 코드 없음) |
| `@types/geojson` | 7946.0.16 | MIT | vega-typings | 타입 정의(코드 검사용 글 — 브라우저 코드 없음) |
| `@types/react` | 19.3.0 | MIT | (앱) | 타입 정의(코드 검사용 글 — 브라우저 코드 없음) |
| `cliui` | 9.0.1 | ISC | yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `commander` | 7.2.0 | MIT | d3-dsv, d3-geo-projection | 명령줄 도구 쪽 의존(d3-dsv · d3-geo-projection 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `csstype` | 3.2.4 | MIT | @types/react | 타입 정의(코드 검사용 글 — 브라우저 코드 없음) |
| `delaunator` | 5.1.0 | ISC | d3-delaunay | 결과물에는 d3-delaunay 의 묶은 파일 안 사본으로 든다(B 표) |
| `emoji-regex` | 10.6.0 | MIT | string-width | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `escalade` | 3.2.0 | MIT | yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `fast-json-patch` | 3.1.2 | MIT | vega-embed | 결과물에는 vega-embed 의 묶은 파일 안 사본으로 든다(B 표) |
| `get-caller-file` | 2.0.5 | ISC | yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `get-east-asian-width` | 1.7.0 | MIT | string-width | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `iconv-lite` | 0.6.3 | MIT | d3-dsv | 명령줄 도구 쪽 의존(d3-dsv 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `robust-predicates` | 3.0.3 | Unlicense | delaunator | 결과물에는 d3-delaunay 의 묶은 파일 안 사본으로 든다(B 표) |
| `rw` | 1.3.3 | BSD-3-Clause | d3-dsv | 명령줄 도구 쪽 의존(d3-dsv 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `safer-buffer` | 2.1.2 | MIT | iconv-lite | 명령줄 도구 쪽 의존(d3-dsv 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `semver` | 7.8.6 | ISC | vega-embed | 결과물에는 vega-embed 의 묶은 파일 안 사본으로 든다(B 표) |
| `string-width` | 7.2.0 | MIT | cliui, wrap-ansi, yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `strip-ansi` | 7.2.0 | MIT | cliui, string-width, wrap-ansi | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `ansi-regex` | 6.6.0 | MIT | strip-ansi | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `commander` | 2.20.3 | MIT | topojson-client | 명령줄 도구 쪽 의존(topojson-client 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `tslib` | 2.9.1 | 0BSD | @emnapi/core, @emnapi/runtime, @emnapi/wasi-threads | 결과물에 코드가 묶이지 않음(결과물 고지 파일에 없음) |
| `tslib` | 2.8.1 | 0BSD | vega-lite | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `vega-typings` | 2.3.0 | BSD-3-Clause | vega | 타입 정의(코드 검사용 글 — 브라우저 코드 없음) |
| `wrap-ansi` | 9.0.2 | MIT | cliui | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `ansi-styles` | 6.2.3 | MIT | wrap-ansi | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `y18n` | 5.0.8 | ISC | yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `yargs` | 18.0.0 | MIT | vega-lite | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |
| `yargs-parser` | 22.0.0 | ISC | yargs | 명령줄 도구 쪽 의존(vega-lite 의 명령줄 실행 파일이 씀) — 결과물에 코드가 묶이지 않음 |

## F. 개발 도구 — 결과물에 들지 않음 · 반입 대상 아님 — 139개

사외에서만 쓴다. 꾸러미 폴더(`node_modules/`)는 커밋하지 않아 배포 ZIP 에 실리지 않고, 사내에는 설치 · 빌드가 없다. Node.js 22.22.1 · npm@10.9.11 도 사외(개발 PC · 사외 CI)에서만 쓴다.

라이선스 갈래: Apache-2.0 25 · BSD-2-Clause 1 · BSD-3-Clause 1 · ISC 1 · MIT 99 · MPL-2.0 12

| 꾸러미 | 판 | 라이선스 | 플랫폼 한정 |
|---|---|---|---|
| `@babel/code-frame` | 7.29.7 | MIT |  |
| `@babel/helper-validator-identifier` | 7.29.7 | MIT |  |
| `@babel/runtime` | 7.29.16 | MIT |  |
| `@dimforge/rapier3d-compat` | 0.12.0 | Apache-2.0 |  |
| `@emnapi/core` | 2.0.0-beta.2 | MIT |  |
| `@emnapi/runtime` | 2.0.0-beta.2 | MIT |  |
| `@emnapi/wasi-threads` | 2.2.0 | MIT |  |
| `@jridgewell/resolve-uri` | 3.1.3 | MIT |  |
| `@jridgewell/sourcemap-codec` | 1.6.0 | MIT |  |
| `@jridgewell/trace-mapping` | 0.3.31 | MIT |  |
| `@napi-rs/wasm-runtime` | 1.2.6 | MIT |  |
| `@oxc-project/types` | 0.156.0 | MIT |  |
| `@oxlint/binding-android-arm-eabi` | 1.94.0 | MIT | android/arm |
| `@oxlint/binding-android-arm64` | 1.94.0 | MIT | android/arm64 |
| `@oxlint/binding-darwin-arm64` | 1.94.0 | MIT | darwin/arm64 |
| `@oxlint/binding-darwin-x64` | 1.94.0 | MIT | darwin/x64 |
| `@oxlint/binding-freebsd-x64` | 1.94.0 | MIT | freebsd/x64 |
| `@oxlint/binding-linux-arm-gnueabihf` | 1.94.0 | MIT | linux/arm |
| `@oxlint/binding-linux-arm-musleabihf` | 1.94.0 | MIT | linux/arm |
| `@oxlint/binding-linux-arm64-gnu` | 1.94.0 | MIT | linux/arm64 |
| `@oxlint/binding-linux-arm64-musl` | 1.94.0 | MIT | linux/arm64 |
| `@oxlint/binding-linux-ppc64-gnu` | 1.94.0 | MIT | linux/ppc64 |
| `@oxlint/binding-linux-riscv64-gnu` | 1.94.0 | MIT | linux/riscv64 |
| `@oxlint/binding-linux-riscv64-musl` | 1.94.0 | MIT | linux/riscv64 |
| `@oxlint/binding-linux-s390x-gnu` | 1.94.0 | MIT | linux/s390x |
| `@oxlint/binding-linux-x64-gnu` | 1.94.0 | MIT | linux/x64 |
| `@oxlint/binding-linux-x64-musl` | 1.94.0 | MIT | linux/x64 |
| `@oxlint/binding-openharmony-arm64` | 1.94.0 | MIT | openharmony/arm64 |
| `@oxlint/binding-win32-arm64-msvc` | 1.94.0 | MIT | win32/arm64 |
| `@oxlint/binding-win32-ia32-msvc` | 1.94.0 | MIT | win32/ia32 |
| `@oxlint/binding-win32-x64-msvc` | 1.94.0 | MIT | win32/x64 |
| `@rolldown/binding-android-arm-eabi` | 1.2.19 | MIT | android/arm |
| `@rolldown/binding-android-arm64` | 1.2.19 | MIT | android/arm64 |
| `@rolldown/binding-darwin-arm64` | 1.2.19 | MIT | darwin/arm64 |
| `@rolldown/binding-darwin-x64` | 1.2.19 | MIT | darwin/x64 |
| `@rolldown/binding-freebsd-x64` | 1.2.19 | MIT | freebsd/x64 |
| `@rolldown/binding-linux-arm-gnueabihf` | 1.2.19 | MIT | linux/arm |
| `@rolldown/binding-linux-arm64-gnu` | 1.2.19 | MIT | linux/arm64 |
| `@rolldown/binding-linux-arm64-musl` | 1.2.19 | MIT | linux/arm64 |
| `@rolldown/binding-linux-ppc64-gnu` | 1.2.19 | MIT | linux/ppc64 |
| `@rolldown/binding-linux-s390x-gnu` | 1.2.19 | MIT | linux/s390x |
| `@rolldown/binding-linux-x64-gnu` | 1.2.19 | MIT | linux/x64 |
| `@rolldown/binding-linux-x64-musl` | 1.2.19 | MIT | linux/x64 |
| `@rolldown/binding-openharmony-arm64` | 1.2.19 | MIT | openharmony/arm64 |
| `@rolldown/binding-wasm32-wasi` | 1.2.19 | MIT | wasm32 |
| `@rolldown/binding-win32-arm64-msvc` | 1.2.19 | MIT | win32/arm64 |
| `@rolldown/binding-win32-x64-msvc` | 1.2.19 | MIT | win32/x64 |
| `@rolldown/pluginutils` | 1.1.1 | MIT |  |
| `@testing-library/dom` | 10.4.2 | MIT |  |
| `@testing-library/react` | 16.3.3 | MIT |  |
| `@tweenjs/tween.js` | 23.1.3 | MIT |  |
| `@tybys/wasm-util` | 0.10.5 | MIT |  |
| `@types/aria-query` | 5.0.4 | MIT |  |
| `@types/chai` | 5.2.3 | MIT |  |
| `@types/deep-eql` | 4.0.2 | MIT |  |
| `@types/node` | 26.6.11 | MIT |  |
| `@types/react-dom` | 19.3.0 | MIT |  |
| `@types/stats.js` | 0.17.4 | MIT |  |
| `@types/three` | 0.187.0 | MIT |  |
| `@types/webxr` | 0.5.24 | MIT |  |
| `@types/whatwg-mimetype` | 3.0.2 | MIT |  |
| `@types/ws` | 8.18.2 | MIT |  |
| `@typescript/typescript-aix-ppc64` | 7.0.2 | Apache-2.0 | aix/ppc64 |
| `@typescript/typescript-darwin-arm64` | 7.0.2 | Apache-2.0 | darwin/arm64 |
| `@typescript/typescript-darwin-x64` | 7.0.2 | Apache-2.0 | darwin/x64 |
| `@typescript/typescript-freebsd-arm64` | 7.0.2 | Apache-2.0 | freebsd/arm64 |
| `@typescript/typescript-freebsd-x64` | 7.0.2 | Apache-2.0 | freebsd/x64 |
| `@typescript/typescript-linux-arm` | 7.0.2 | Apache-2.0 | linux/arm |
| `@typescript/typescript-linux-arm64` | 7.0.2 | Apache-2.0 | linux/arm64 |
| `@typescript/typescript-linux-loong64` | 7.0.2 | Apache-2.0 | linux/loong64 |
| `@typescript/typescript-linux-mips64el` | 7.0.2 | Apache-2.0 | linux/mips64el |
| `@typescript/typescript-linux-ppc64` | 7.0.2 | Apache-2.0 | linux/ppc64 |
| `@typescript/typescript-linux-riscv64` | 7.0.2 | Apache-2.0 | linux/riscv64 |
| `@typescript/typescript-linux-s390x` | 7.0.2 | Apache-2.0 | linux/s390x |
| `@typescript/typescript-linux-x64` | 7.0.2 | Apache-2.0 | linux/x64 |
| `@typescript/typescript-netbsd-arm64` | 7.0.2 | Apache-2.0 | netbsd/arm64 |
| `@typescript/typescript-netbsd-x64` | 7.0.2 | Apache-2.0 | netbsd/x64 |
| `@typescript/typescript-openbsd-arm64` | 7.0.2 | Apache-2.0 | openbsd/arm64 |
| `@typescript/typescript-openbsd-x64` | 7.0.2 | Apache-2.0 | openbsd/x64 |
| `@typescript/typescript-sunos-x64` | 7.0.2 | Apache-2.0 | sunos/x64 |
| `@typescript/typescript-win32-arm64` | 7.0.2 | Apache-2.0 | win32/arm64 |
| `@typescript/typescript-win32-x64` | 7.0.2 | Apache-2.0 | win32/x64 |
| `@vitejs/plugin-react` | 6.3.0 | MIT |  |
| `@vitest/mocker` | 5.1.2 | MIT |  |
| `@vitest/spy` | 5.1.2 | MIT |  |
| `ansi-regex` | 5.0.1 | MIT |  |
| `ansi-styles` | 5.2.0 | MIT |  |
| `aria-query` | 5.3.0 | Apache-2.0 |  |
| `assertion-error` | 2.0.1 | MIT |  |
| `buffer-image-size` | 0.6.4 | MIT |  |
| `chai` | 6.3.0 | MIT |  |
| `dequal` | 2.0.3 | MIT |  |
| `detect-libc` | 2.1.2 | Apache-2.0 |  |
| `dom-accessibility-api` | 0.5.16 | MIT |  |
| `entities` | 7.0.1 | BSD-2-Clause |  |
| `es-module-lexer` | 2.3.2 | MIT |  |
| `estree-walker` | 3.0.3 | MIT |  |
| `expect-type` | 1.4.0 | Apache-2.0 |  |
| `fdir` | 6.5.0 | MIT |  |
| `fflate` | 0.8.4 | MIT |  |
| `fsevents` | 2.3.3 | MIT | darwin |
| `happy-dom` | 21.0.4 | MIT |  |
| `js-tokens` | 4.0.0 | MIT |  |
| `lightningcss` | 1.33.0 | MPL-2.0 |  |
| `lightningcss-android-arm64` | 1.33.0 | MPL-2.0 | android/arm64 |
| `lightningcss-darwin-arm64` | 1.33.0 | MPL-2.0 | darwin/arm64 |
| `lightningcss-darwin-x64` | 1.33.0 | MPL-2.0 | darwin/x64 |
| `lightningcss-freebsd-x64` | 1.33.0 | MPL-2.0 | freebsd/x64 |
| `lightningcss-linux-arm-gnueabihf` | 1.33.0 | MPL-2.0 | linux/arm |
| `lightningcss-linux-arm64-gnu` | 1.33.0 | MPL-2.0 | linux/arm64 |
| `lightningcss-linux-arm64-musl` | 1.33.0 | MPL-2.0 | linux/arm64 |
| `lightningcss-linux-x64-gnu` | 1.33.0 | MPL-2.0 | linux/x64 |
| `lightningcss-linux-x64-musl` | 1.33.0 | MPL-2.0 | linux/x64 |
| `lightningcss-win32-arm64-msvc` | 1.33.0 | MPL-2.0 | win32/arm64 |
| `lightningcss-win32-x64-msvc` | 1.33.0 | MPL-2.0 | win32/x64 |
| `lz-string` | 1.5.0 | MIT |  |
| `magic-string` | 1.4.5 | MIT |  |
| `meshoptimizer` | 1.1.1 | MIT |  |
| `nanoid` | 3.3.20 | MIT |  |
| `obug` | 3.0.0 | MIT |  |
| `oxlint` | 1.94.0 | MIT |  |
| `picocolors` | 1.1.1 | ISC |  |
| `picomatch` | 4.0.7 | MIT |  |
| `postcss` | 8.5.34 | MIT |  |
| `pretty-format` | 27.5.1 | MIT |  |
| `react-is` | 17.0.2 | MIT |  |
| `rolldown` | 1.2.19 | MIT |  |
| `source-map-js` | 1.3.0 | BSD-3-Clause |  |
| `std-env` | 4.3.0 | MIT |  |
| `tinybench` | 6.2.5 | MIT |  |
| `tinyexec` | 1.4.0 | MIT |  |
| `tinyglobby` | 0.2.17 | MIT |  |
| `typescript` | 7.0.2 | Apache-2.0 |  |
| `undici-types` | 8.9.0 | MIT |  |
| `vite` | 8.3.8 | MIT |  |
| `vitest` | 5.1.2 | MIT |  |
| `whatwg-mimetype` | 3.0.0 | MIT |  |
| `why-is-node-running` | 3.2.1 | MIT |  |
| `ws` | 8.23.1 | MIT |  |
