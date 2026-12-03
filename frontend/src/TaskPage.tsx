import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import {
  ArrowRight,
  FileArchive,
  FileCode2,
  History,
  Pencil,
  Trash2,
  Upload,
} from "lucide-react"
import {
  api,
  date,
  extensions,
  percent,
  refresh,
  statuses,
  useData,
  type Run,
  type Task,
  type User,
} from "./data"
import { Back, DeleteDialog, Empty, Form, Lang, Modal, Title, Wait } from "./ui"
import { TaskForm } from "./Courses"

declare const __VERCEL__: boolean

export function Status({ value }: { value: Run["status"] }) {
  return (
    <span className={"badge state-" + value}>
      <i />
      {statuses[value]}
    </span>
  )
}

function UploadFile({
  task,
  template,
  after,
}: {
  task: Task
  template?: boolean
  after: (run?: Run) => Promise<void>
}) {
  const [file, setFile] = useState<File | null>(null)
  const [version, reset] = useState(0)
  const path = "/assignments/" + task.id
  const limit = template ? 256 * 1024 : 8 * 1024 * 1024
  return (
    <Form
      label={
        template
          ? task.template_filename
            ? "Ganti template"
            : "Simpan template"
          : "Mulai analisis"
      }
      submit={async () => {
        if (!file) throw Error("Pilih file terlebih dahulu.")
        if (file.size > limit)
          throw Error(
            template
              ? "Ukuran template maksimal 256 KiB."
              : "Ukuran ZIP maksimal 8 MiB.",
          )
        if (template) {
          await api(
            path + "/template?filename=" + encodeURIComponent(file.name),
            {
              method: "PUT",
              headers: { "Content-Type": "application/octet-stream" },
              body: file,
            },
          )
          await after()
        } else {
          let endpoint = path + "/runs"
          let body: File | undefined = file
          if (__VERCEL__ && file.size > 4 * 1024 * 1024) {
            const target = await api<{ ticket: string; url: string }>(
              path + "/upload-ticket", { method: "POST" },
            )
            const uploaded = await fetch(target.url, {
              method: "PUT", headers: { "Content-Type": "application/zip" }, body: file,
            })
            if (!uploaded.ok) throw Error("Gagal mengunggah ZIP ke penyimpanan.")
            endpoint += "?ticket=" + encodeURIComponent(target.ticket)
            body = undefined
          }
          const run = await api<Run>(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/zip" },
            body,
          })
          await after(run)
        }
        setFile(null)
        reset((v) => v + 1)
      }}
    >
      <label className="upload-box">
        <Upload size={22} />
        <b>
          {file?.name ?? (template ? "Pilih file template" : "Pilih arsip ZIP")}
        </b>
        <span>
          {template
            ? extensions[task.language] + " · Maks. 256 KiB"
            : ".zip · Maks. 8 MiB"}
        </span>
        <input
          key={version}
          aria-label={template ? "File template" : "Arsip ZIP submission"}
          type="file"
          required
          accept={template ? extensions[task.language] : ".zip,application/zip"}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
    </Form>
  )
}

export function TaskPage({ user }: { user: User }) {
  const { id } = useParams()
  const path = "/assignments/" + id
  const task = useData<Task>(path)
  const runs = useData<Run[]>(path + "/runs", (rs) =>
    Boolean(rs?.some((r) => r.status === "QUEUED" || r.status === "RUNNING")),
  )
  const [modal, setModal] = useState("")
  const navigate = useNavigate()
  if (!task.data) return <Wait error={task.error} retry={task.refetch} />
  const t = task.data,
    edit = user.role === "DOSEN"
  return (
    <>
      <Back to={"/kelas/" + t.class_id}>Kembali ke kelas</Back>
      <Title
        title={t.title}
        sub={
          <>
            <Lang language={t.language} />{" "}
            <span>Ambang awal {percent(t.default_threshold)}</span>
          </>
        }
        actions={
          edit && (
            <>
              <button onClick={() => setModal("edit")}>
                <Pencil size={15} />
                Edit tugas
              </button>
              <button
                className="icon"
                aria-label="Hapus tugas"
                onClick={() => setModal("delete")}
              >
                <Trash2 size={16} />
              </button>
            </>
          )
        }
      />
      <div className="task-sheet">
        <section className="panel">
          <h2>
            <FileArchive size={19} /> Unggah submission
          </h2>
          <p className="muted">
            Masukkan 2–100 mahasiswa dalam satu ZIP, maksimal 500 baris per
            mahasiswa. Gunakan satu file atau satu folder per mahasiswa.
          </p>
          <UploadFile
            task={t}
            after={async (r) => {
              await refresh(path + "/runs")
              if (r) navigate("/analisis/" + r.id)
            }}
          />
        </section>
        <section className="panel">
          <h2>
            <FileCode2 size={19} /> Template tugas
          </h2>
          <p className="muted">
            Bagian kode yang cocok dengan template dikecualikan dari perhitungan
            skor.
          </p>
          <p className="file-label">
            {t.template_filename ?? "Belum ada template"}
          </p>
          {edit && (
            <div className="actions">
              <button onClick={() => setModal("template")}>
                <Upload size={15} />
                {t.template_filename ? "Ganti template" : "Unggah template"}
              </button>
              {t.template_filename && (
                <button
                  className="icon"
                  aria-label="Hapus template"
                  onClick={() => setModal("clear")}
                >
                  <Trash2 size={16} />
                </button>
              )}
            </div>
          )}
        </section>
        <section className="panel">
          <h2>
            <History size={19} /> Riwayat analisis
          </h2>
          {!runs.data ? (
            <Wait error={runs.error} retry={runs.refetch} />
          ) : !runs.data.length ? (
            <Empty>Belum ada batch yang dianalisis.</Empty>
          ) : (
            runs.data.map((r) => (
              <Link className="list-row" key={r.id} to={"/analisis/" + r.id}>
                <div>
                  <b>Analisis #{r.id}</b>
                  <p>{date(r.created_at)}</p>
                </div>
                <Status value={r.status} />
                <ArrowRight size={17} />
              </Link>
            ))
          )}
        </section>
      </div>
      {modal === "edit" && (
        <TaskForm
          task={t}
          course={t.class_id}
          close={() => setModal("")}
          done={() => {}}
        />
      )}
      {modal === "template" && (
        <Modal
          title={t.template_filename ? "Ganti template" : "Unggah template"}
          close={() => setModal("")}
        >
          <UploadFile
            task={t}
            template
            after={async () => {
              await refresh(path)
              setModal("")
            }}
          />
        </Modal>
      )}
      {modal === "clear" && (
        <DeleteDialog
          name="template"
          note="Batch berikutnya akan dianalisis tanpa template ini."
          close={() => setModal("")}
          remove={async () => {
            await api(path + "/template", { method: "DELETE" })
            await refresh(path)
            setModal("")
          }}
        />
      )}
      {modal === "delete" && (
        <DeleteDialog
          name="tugas"
          note="Semua submission dan hasil analisis untuk tugas ini akan dihapus."
          close={() => setModal("")}
          remove={async () => {
            await api(path, { method: "DELETE" })
            await refresh("/classes/" + t.class_id + "/assignments")
            navigate("/kelas/" + t.class_id)
          }}
        />
      )}
    </>
  )
}
