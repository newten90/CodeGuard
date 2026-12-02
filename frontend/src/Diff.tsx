import { useEffect, useMemo, useRef, useState } from "react"
import { useLocation, useParams } from "react-router-dom"
import Prism from "prismjs"
import "prismjs/components/prism-python"
import "prismjs/components/prism-java"
import "prismjs/components/prism-c"
import "prismjs/components/prism-cpp"
import { ChevronLeft, ChevronRight, FileCode2, Highlighter } from "lucide-react"
import {
  percent,
  useData,
  type Detail,
  type Language,
  type Match,
  type Run,
  type Side,
} from "./data"
import { Back, Title, Wait } from "./ui"

type Piece = { text: string; kind: string }
function colorLines(source: string, lang: Language) {
  const lines: Piece[][] = [[]]
  function append(content: Prism.TokenStream, kind = "") {
    if (typeof content === "string") {
      content.split("\n").forEach((s, i) => {
        if (i) lines.push([])
        if (s) lines[lines.length - 1].push({ text: s, kind })
      })
    } else if (Array.isArray(content)) content.forEach((n) => append(n, kind))
    else append(content.content, content.type)
  }
  // Large files remain selectable and line-numbered without blocking on syntax highlighting.
  if (source.length > 100000) append(source)
  else append(Prism.tokenize(source, Prism.languages[lang.toLowerCase()]))
  return lines
}
function CodePanel({
  side,
  file,
  setFile,
  matches,
  which,
  language,
  focus,
}: {
  side: Side
  file: string
  setFile: (v: string) => void
  matches: Match[]
  which: "left" | "right"
  language: Language
  focus?: number
}) {
  const lines = useMemo(
    () => colorLines(side.files[file], language),
    [side, file, language],
  )
  const highlighted = useMemo(() => {
    const result = new Set<number>()
    for (const m of matches) {
      const r = m[which]
      if (r.file === file)
        for (let i = r.start_line; i <= r.end_line; i++) result.add(i)
    }
    return result
  }, [matches, which, file])
  const viewport = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const v = viewport.current
    if (v) {
      const line = focus
        ? v.querySelector<HTMLElement>('[data-line="' + focus + '"]')
        : null
      v.scrollTop = line ? line.offsetTop - 24 : 0
    }
  }, [file, focus])
  return (
    <section className="code-panel">
      <div className="code-head">
        <span className="side-letter">{which === "left" ? "A" : "B"}</span>
        <h2>{side.student_key}</h2>
      </div>
      <label className="file-select">
        <FileCode2 size={16} />
        <select
          aria-label={"File mahasiswa " + side.student_key}
          value={file}
          onChange={(e) => setFile(e.target.value)}
        >
          {Object.keys(side.files).map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
      </label>
      <div
        className="code-body"
        tabIndex={0}
        ref={viewport}
        aria-label={"Kode " + side.student_key}
      >
        <pre>
          {lines.map((line, i) => (
            <div
              className={
                "code-line " + (highlighted.has(i + 1) ? "matched" : "")
              }
              key={i}
              data-line={i + 1}
            >
              <span className="line-num" aria-hidden="true">
                {i + 1}
              </span>
              <code>
                {line.map((s, j) => (
                  <span key={j} className={"token " + s.kind}>
                    {s.text}
                  </span>
                ))}
              </code>
            </div>
          ))}
        </pre>
      </div>
    </section>
  )
}
function Compare({ pair, language }: { pair: Detail; language: Language }) {
  const matches = pair.matched_intervals
  const [index, setIndex] = useState<number | null>(matches.length ? 0 : null)
  const [left, setLeft] = useState(
    matches[0]?.left.file ?? Object.keys(pair.left.files)[0],
  )
  const [right, setRight] = useState(
    matches[0]?.right.file ?? Object.keys(pair.right.files)[0],
  )
  const active = index === null ? undefined : matches[index]
  function select(i: number) {
    setIndex(i)
    setLeft(matches[i].left.file)
    setRight(matches[i].right.file)
  }
  return (
    <>
      <div className="compare-tools">
        <span>
          <Highlighter size={17} />
          {matches.length} rentang cocok
        </span>
        {matches.length > 0 && (
          <div className="actions">
            <button
              aria-label="Rentang sebelumnya"
              disabled={index === 0}
              onClick={() =>
                select(index === null ? matches.length - 1 : index - 1)
              }
            >
              <ChevronLeft size={16} />
            </button>
            <span>
              {index === null
                ? "Pilih rentang"
                : index + 1 + " / " + matches.length}
            </span>
            <button
              aria-label="Rentang berikutnya"
              disabled={index === matches.length - 1}
              onClick={() => select(index === null ? 0 : index + 1)}
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>
      <div className="compare-grid">
        <CodePanel
          side={pair.left}
          file={left}
          setFile={(f) => {
            setLeft(f)
            setIndex(null)
          }}
          which="left"
          language={language}
          matches={matches}
          focus={active?.left.start_line}
        />
        <CodePanel
          side={pair.right}
          file={right}
          setFile={(f) => {
            setRight(f)
            setIndex(null)
          }}
          which="right"
          language={language}
          matches={matches}
          focus={active?.right.start_line}
        />
      </div>
    </>
  )
}
export default function Diff() {
  const { id, pairId } = useParams()
  const location = useLocation()
  const path = "/runs/" + id
  const run = useData<Run>(path),
    detail = useData<Detail>(path + "/pairs/" + pairId)
  if (!run.data || !detail.data || run.error || detail.error)
    return (
      <Wait
        error={detail.error || run.error}
        retry={() => {
          void run.refetch()
          void detail.refetch()
        }}
      />
    )
  return (
    <>
      <Back to={"/analisis/" + id + location.search}>
        Kembali ke hasil analisis
      </Back>
      <Title
        title="Perbandingan kode"
        sub={
          "Analisis #" +
          id +
          " · " +
          detail.data.left.student_key +
          " dan " +
          detail.data.right.student_key
        }
        actions={
          <span className="big-score">
            {percent(detail.data.score)} <small>kemiripan</small>
          </span>
        }
      />
      <Compare
        key={id + "-" + pairId}
        pair={detail.data}
        language={run.data.language}
      />
    </>
  )
}
