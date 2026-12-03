import { useMemo, useState } from "react"
import { Link, useParams, useSearchParams } from "react-router-dom"
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Download,
  Grid2X2,
  ListOrdered,
  SlidersHorizontal,
} from "lucide-react"
import {
  date,
  feedback,
  percent,
  response,
  useData,
  type Heat,
  type Pair,
  type Run,
} from "./data"
import { Back, Empty, Lang, Notice, Title, Wait } from "./ui"
import { Status } from "./TaskPage"

function Downloads({ id, threshold }: { id: number; threshold: number }) {
  const [busy, setBusy] = useState(""),
    [error, setError] = useState("")
  async function download(format: string) {
    setBusy(format)
    setError("")
    try {
      const res = await response(
        "/runs/" + id + "/export/" + format + "?threshold=" + threshold,
      )
      const url = URL.createObjectURL(await res.blob())
      const a = document.createElement("a")
      a.href = url
      a.download = "codeguard-" + id + "." + format
      a.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 30000)
    } catch (e) {
      setError(feedback(e))
    } finally {
      setBusy("")
    }
  }
  return (
    <div>
      <div className="actions">
        {["csv", "pdf"].map((f) => (
          <button key={f} disabled={Boolean(busy)} onClick={() => download(f)}>
            <Download size={15} />
            {busy === f ? "Mengunduh…" : f.toUpperCase()}
          </button>
        ))}
      </div>
      {error && <Notice>{error}</Notice>}
    </div>
  )
}

function Heatmap({
  data,
  pairs,
  threshold,
  id,
  query,
}: {
  data: Heat
  pairs: Pair[]
  threshold: number
  id: number
  query: string
}) {
  const [row, setRow] = useState(0),
    [col, setCol] = useState(0)
  const indices = useMemo(
    () => new Map(pairs.map((p) => [p.left_id + "-" + p.right_id, p.id])),
    [pairs],
  )
  const names = data.students,
    size = 10
  const pages = Array.from(
    { length: Math.ceil(names.length / size) },
    (_, i) => i,
  )
  const axis = (label: string, page: number, set: (n: number) => void) => (
    <label>
      {label}
      <select
        aria-label={label}
        value={page}
        onChange={(e) => set(Number(e.target.value))}
      >
        {pages.map((n) => (
          <option value={n} key={n}>
            {n * size + 1}–{Math.min((n + 1) * size, names.length)}
          </option>
        ))}
      </select>
    </label>
  )
  return (
    <>
      {pages.length > 1 && (
        <div className="axis">
          {axis("Baris", row, setRow)}
          {axis("Kolom", col, setCol)}
        </div>
      )}
      <div className="scroll-table">
        <table className="heat">
          <caption className="sr-only">
            Matriks kemiripan antar mahasiswa
          </caption>
          <thead>
            <tr>
              <th>Mahasiswa</th>
              {names.slice(col * size, (col + 1) * size).map((n) => (
                <th key={n.id} title={n.student_key}>
                  {n.student_key}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {names.slice(row * size, (row + 1) * size).map((a, i) => (
              <tr key={a.id}>
                <th scope="row">{a.student_key}</th>
                {names.slice(col * size, (col + 1) * size).map((b, j) => {
                  const score = data.matrix[row * size + i][col * size + j]
                  if (score === null)
                    return (
                      <td key={b.id} className="diagonal">
                        —
                      </td>
                    )
                  const pair = indices.get(
                    Math.min(a.id, b.id) + "-" + Math.max(a.id, b.id),
                  )
                  const shade =
                    score < threshold
                      ? "below"
                      : "shade" + Math.min(4, Math.floor(score / 21))
                  return (
                    <td key={b.id}>
                      <Link
                        className={shade}
                        to={"/analisis/" + id + "/pasangan/" + pair + query}
                        aria-label={
                          a.student_key +
                          " dan " +
                          b.student_key +
                          ", " +
                          percent(score)
                        }
                        title={
                          a.student_key +
                          " × " +
                          b.student_key +
                          " · " +
                          percent(score)
                        }
                      >
                        {percent(score)}
                      </Link>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">
        Pilih sel untuk membuka perbandingan. Sel abu-abu berada di bawah
        ambang.
      </p>
    </>
  )
}

function Results({ run }: { run: Run }) {
  const path = "/runs/" + run.id
  const pairs = useData<Pair[]>(path + "/pairs?threshold=0")
  const heat = useData<Heat>(path + "/heatmap")
  const [params, setParams] = useSearchParams()
  const raw = params.get("ambang")
  const threshold =
    raw !== null && raw.trim() !== "" && Number.isFinite(Number(raw))
      ? Math.min(100, Math.max(0, Number(raw)))
      : Number(run.threshold)
  const mode = params.get("tampilan") === "matriks" ? "matriks" : "peringkat"
  const [page, setPage] = useState(0)
  function update(name: string, value: string) {
    setPage(0)
    const p = new URLSearchParams(params)
    p.set(name, value)
    setParams(p, { replace: true })
  }
  if (!pairs.data || !heat.data || pairs.error || heat.error)
    return (
      <Wait
        error={pairs.error || heat.error}
        retry={() => {
          void pairs.refetch()
          void heat.refetch()
        }}
      />
    )
  const filtered = pairs.data.filter((p) => p.score >= threshold)
  const last = Math.max(0, Math.ceil(filtered.length / 20) - 1),
    current = Math.min(page, last)
  const query = params.size ? "?" + params.toString() : ""
  return (
    <div className="analysis-sheet">
      <aside className="analysis-margin" aria-label="Ringkasan dan filter">
        <div className="stats">
          <div>
            <span>Mahasiswa</span>
            <strong>{heat.data.students.length}</strong>
          </div>
          <div>
            <span>Pasangan diperiksa</span>
            <strong>{pairs.data.length.toLocaleString("id-ID")}</strong>
          </div>
          <div className="accent-stat">
            <span>Memenuhi ambang</span>
            <strong>{filtered.length.toLocaleString("id-ID")}</strong>
          </div>
        </div>
        <section className="threshold">
          <div>
            <SlidersHorizontal size={19} />
            <label htmlFor="threshold">Ambang kemiripan</label>
          </div>
          <input
            id="threshold"
            type="range"
            min="0"
            max="100"
            step="0.01"
            value={threshold}
            onChange={(e) => update("ambang", e.target.value)}
          />
          <output htmlFor="threshold">{percent(threshold)}</output>
        </section>
      </aside>
      <section className="panel">
        <div className="section-bar">
          <div className="segments">
            <button
              aria-pressed={mode === "peringkat"}
              onClick={() => update("tampilan", "peringkat")}
            >
              <ListOrdered size={16} /> Peringkat
            </button>
            <button
              aria-pressed={mode === "matriks"}
              onClick={() => update("tampilan", "matriks")}
            >
              <Grid2X2 size={16} /> Heatmap
            </button>
          </div>
          <Downloads id={run.id} threshold={threshold} />
        </div>
        {mode === "matriks" ? (
          <Heatmap
            data={heat.data}
            pairs={pairs.data}
            threshold={threshold}
            id={run.id}
            query={query}
          />
        ) : filtered.length === 0 ? (
          <Empty>
            Tidak ada pasangan yang mencapai ambang {percent(threshold)}.
          </Empty>
        ) : (
          <>
            <div className="scroll-table">
              <table>
                <thead>
                  <tr>
                    <th>Peringkat</th>
                    <th>Mahasiswa A</th>
                    <th>Mahasiswa B</th>
                    <th>Skor</th>
                    <th>Baris cocok A / B</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {filtered
                    .slice(current * 20, (current + 1) * 20)
                    .map((p, i) => (
                      <tr key={p.id}>
                        <td className="mono">{current * 20 + i + 1}</td>
                        <td>{p.student_a}</td>
                        <td>{p.student_b}</td>
                        <td>
                          <span className="score">{percent(p.score)}</span>
                        </td>
                        <td>
                          {p.lines_a} / {p.lines_b}
                        </td>
                        <td>
                          <Link
                            className="inline-link"
                            aria-label={
                              "Bandingkan " +
                              p.student_a +
                              " dan " +
                              p.student_b
                            }
                            to={
                              "/analisis/" +
                              run.id +
                              "/pasangan/" +
                              p.id +
                              query
                            }
                          >
                            Bandingkan <ArrowUpRight size={14} />
                          </Link>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
            {last > 0 && (
              <div className="pager">
                <button
                  aria-label="Halaman sebelumnya"
                  disabled={current === 0}
                  onClick={() => setPage(current - 1)}
                >
                  <ChevronLeft size={16} />
                </button>
                Halaman {current + 1} dari {last + 1}
                <button
                  aria-label="Halaman berikutnya"
                  disabled={current === last}
                  onClick={() => setPage(current + 1)}
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  )
}

export function Analysis() {
  const { id } = useParams()
  const run = useData<Run>(
    "/runs/" + id,
    (r) => r?.status === "QUEUED" || r?.status === "RUNNING",
  )
  if (!run.data || run.error)
    return <Wait error={run.error} retry={run.refetch} />
  const r = run.data
  return (
    <>
      <Back to={"/tugas/" + r.assignment_id}>Kembali ke tugas</Back>
      <Title
        title={"Analisis #" + r.id}
        sub={
          <>
            <Lang language={r.language} /> <span>{date(r.created_at)}</span>
          </>
        }
        actions={<Status value={r.status} />}
      />
      {r.status === "SUCCEEDED" ? (
        <Results key={r.id} run={r} />
      ) : r.status === "FAILED" ? (
        <Notice>
          {r.error_message ?? "Analisis gagal."} Periksa submission dan unggah
          kembali di halaman tugas.
        </Notice>
      ) : (
        <div className="empty">
          <Clock3 />
          <h2>
            {r.status === "QUEUED" ? "Menunggu worker" : "Analisis berlangsung"}
          </h2>
          <p>Status akan diperbarui secara otomatis.</p>
        </div>
      )}
    </>
  )
}
