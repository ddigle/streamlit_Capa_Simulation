// Purpose: 풍선(help=) 글 그리기 — markdown.ts 가 푼 구조 값을 글자로만 넣는다(Guide 는 GuideTree).
import { parse, type Inline } from './markdown.ts'

function Spans(props: { parts: Inline[] }) {
  return (
    <>
      {props.parts.map((part, index) =>
        part.kind === 'strong' ? (
          <strong key={index}>{part.text}</strong>
        ) : part.kind === 'code' ? (
          <code key={index}>{part.text}</code>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </>
  )
}

export function Markdown(props: { text: string }) {
  return (
    <div className="capa-markdown">
      {parse(props.text).map((block, index) => {
        if (block.kind === 'heading') {
          return (
            <h4 key={index} data-level={block.level}>
              <Spans parts={block.inline} />
            </h4>
          )
        }
        if (block.kind === 'list') {
          return (
            <ul key={index}>
              {block.items.map((item, itemIndex) => (
                <li key={itemIndex}>
                  <Spans parts={item} />
                </li>
              ))}
            </ul>
          )
        }
        if (block.kind === 'table') {
          return (
            <div key={index} className="capa-markdown-table">
            <table>
              <thead>
                <tr>
                  {block.head.map((cell, cellIndex) => (
                    <th key={cellIndex} scope="col">
                      <Spans parts={cell} />
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {block.rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex}>
                        <Spans parts={cell} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          )
        }
        return (
          <p key={index}>
            <Spans parts={block.inline} />
          </p>
        )
      })}
    </div>
  )
}
