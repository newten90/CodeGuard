import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import {
  ArrowRight,
  BookOpen,
  FileCode2,
  Folder,
  Pencil,
  Plus,
  Search,
  Trash2,
  UserMinus,
  Users,
} from "lucide-react"
import {
  api,
  json,
  languages,
  percent,
  refresh,
  useData,
  type Assistant,
  type Course,
  type Task,
  type User,
} from "./data"
import { Back, DeleteDialog, Empty, Form, Lang, Modal, Title, Wait } from "./ui"

function CourseForm({
  course,
  close,
  done,
}: {
  course?: Course
  close: () => void
  done: (c: Course) => void
}) {
  return (
    <Modal title={course ? "Edit kelas" : "Buat kelas"} close={close}>
      <Form
        submit={async (f) => {
          const c = await api<Course>(
            course ? "/classes/" + course.id : "/classes",
            json(course ? "PUT" : "POST", Object.fromEntries(f)),
          )
          await refresh("/classes", "/classes/" + c.id)
          close()
          done(c)
        }}
      >
        <label>
          Nama kelas
          <input
            name="name"
            required
            maxLength={160}
            defaultValue={course?.name}
            autoFocus
          />
        </label>
        <label>
          Kode kelas
          <input
            name="code"
            required
            maxLength={64}
            defaultValue={course?.code}
          />
        </label>
      </Form>
    </Modal>
  )
}
function TaskForm({
  course,
  task,
  close,
  done,
}: {
  course: number
  task?: Task
  close: () => void
  done: (t: Task) => void
}) {
  const [language, setLanguage] = useState(task?.language ?? "PYTHON")
  return (
    <Modal title={task ? "Edit tugas" : "Buat tugas"} close={close}>
      <Form
        submit={async (f) => {
          const t = await api<Task>(
            task
              ? "/assignments/" + task.id
              : "/classes/" + course + "/assignments",
            json(task ? "PUT" : "POST", Object.fromEntries(f)),
          )
          await refresh(
            "/classes/" + course + "/assignments",
            "/assignments/" + t.id,
          )
          close()
          done(t)
        }}
      >
        <label>
          Judul tugas
          <input
            name="title"
            required
            maxLength={200}
            defaultValue={task?.title}
            autoFocus
          />
        </label>
        <label>
          Bahasa pemrograman
          <select
            name="language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as Task["language"])}
          >
            {Object.entries(languages).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        {task?.template_filename && language !== task.language && (
          <p>Perubahan bahasa akan menghapus template tugas ini.</p>
        )}
        <label>
          Ambang kemiripan awal (%)
          <input
            type="number"
            name="default_threshold"
            min="0"
            max="100"
            step="0.01"
            required
            defaultValue={task?.default_threshold ?? 50}
          />
        </label>
      </Form>
    </Modal>
  )
}
export { TaskForm }

export function Courses({ user }: { user: User }) {
  const list = useData<Course[]>("/classes")
  const [search, setSearch] = useState("")
  const [create, setCreate] = useState(false)
  const navigate = useNavigate()
  const shown = list.data?.filter((c) =>
    (c.code + " " + c.name).toLowerCase().includes(search.trim().toLowerCase()),
  )
  return (
    <>
      <Title
        title="Kelas saya"
        sub={
          user.role === "DOSEN"
            ? "Kelola tugas dan tinjau hasil analisis kelas yang Anda ampu."
            : "Akses tugas dan hasil analisis kelas tempat Anda bertugas."
        }
        actions={
          user.role === "DOSEN" && (
            <button className="primary" onClick={() => setCreate(true)}>
              <Plus size={17} />
              Buat kelas
            </button>
          )
        }
      />
      <div className="section-bar">
        <h2>Daftar kelas {list.data && <small>{list.data.length}</small>}</h2>
        <div className="search">
          <Search size={16} />
          <input
            aria-label="Cari kelas"
            placeholder="Cari nama atau kode kelas"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>
      {!shown ? (
        <Wait error={list.error} retry={list.refetch} />
      ) : !shown.length ? (
        <Empty>
          <BookOpen />
          <h3>{search ? "Kelas tidak ditemukan" : "Belum ada kelas"}</h3>
          <p>
            {search
              ? "Coba nama atau kode kelas lain."
              : user.role === "DOSEN"
                ? "Buat kelas pertama untuk menambahkan tugas."
                : "Kelas akan muncul setelah dosen menugaskan Anda."}
          </p>
        </Empty>
      ) : (
        <div className="course-grid">
          {shown.map((c) => (
            <Link className="course-card" to={"/kelas/" + c.id} key={c.id}>
              <div className="card-head">
                <span className="tile-icon">
                  <Folder />
                </span>
                <code>{c.code}</code>
              </div>
              <h2>{c.name}</h2>
              <div className="card-link">
                Buka kelas <ArrowRight size={16} />
              </div>
            </Link>
          ))}
        </div>
      )}
      {create && (
        <CourseForm
          close={() => setCreate(false)}
          done={(c) => navigate("/kelas/" + c.id)}
        />
      )}
    </>
  )
}

function Members({ id, canEdit }: { id: number; canEdit: boolean }) {
  const path = "/classes/" + id + "/assistants"
  const list = useData<Assistant[]>(path)
  const [add, setAdd] = useState(false)
  const [remove, setRemove] = useState<Assistant | null>(null)
  const directory = useData<Assistant[]>("/assistants", undefined, add)
  const available = directory.data?.filter(
    (a) => !list.data?.some((m) => m.id === a.id),
  )
  return (
    <section className="panel">
      <div className="section-bar">
        <h2>
          <Users size={18} /> Asisten kelas
        </h2>
        {canEdit && (
          <button onClick={() => setAdd(true)}>
            <Plus size={15} />
            Tugaskan
          </button>
        )}
      </div>
      {!list.data ? (
        <Wait error={list.error} retry={list.refetch} />
      ) : !list.data.length ? (
        <p className="muted">Belum ada asisten yang ditugaskan.</p>
      ) : (
        list.data.map((m) => (
          <div className="list-row" key={m.id}>
            <div>
              <b>{m.full_name}</b>
              <p>{m.email}</p>
            </div>
            {canEdit && (
              <button
                className="icon"
                aria-label={"Cabut akses " + m.full_name}
                onClick={() => setRemove(m)}
              >
                <UserMinus size={16} />
              </button>
            )}
          </div>
        ))
      )}
      {add && (
        <Modal title="Tugaskan asisten" close={() => setAdd(false)}>
          {!available ? (
            <Wait error={directory.error} retry={directory.refetch} />
          ) : !available.length ? (
            <p>Tidak ada asisten aktif lain yang tersedia.</p>
          ) : (
            <Form
              label="Tugaskan"
              submit={async (f) => {
                await api(path + "/" + f.get("id"), { method: "PUT" })
                await refresh(path)
                setAdd(false)
              }}
            >
              <label>
                Asisten praktikum
                <select name="id" required>
                  {available.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.full_name} · {a.email}
                    </option>
                  ))}
                </select>
              </label>
            </Form>
          )}
        </Modal>
      )}
      {remove && (
        <Modal title="Cabut akses asisten?" close={() => setRemove(null)}>
          <Form
            danger
            label="Cabut akses"
            submit={async () => {
              await api(path + "/" + remove.id, { method: "DELETE" })
              await refresh(path)
              setRemove(null)
            }}
          >
            <p>
              {remove.full_name} akan kehilangan akses ke tugas dan hasil
              analisis kelas ini.
            </p>
          </Form>
        </Modal>
      )}
    </section>
  )
}

export function ClassPage({ user }: { user: User }) {
  const { id } = useParams()
  const path = "/classes/" + id
  const course = useData<Course>(path)
  const tasks = useData<Task[]>(path + "/assignments")
  const [modal, setModal] = useState("")
  const navigate = useNavigate()
  const edit = user.role === "DOSEN"
  if (!course.data) return <Wait error={course.error} retry={course.refetch} />
  const c = course.data
  return (
    <>
      <Back to="/">Kelas saya</Back>
      <Title
        title={c.name}
        sub={<code>{c.code}</code>}
        actions={
          edit && (
            <>
              <button onClick={() => setModal("edit")}>
                <Pencil size={15} />
                Edit kelas
              </button>
              <button
                className="icon"
                aria-label="Hapus kelas"
                onClick={() => setModal("delete")}
              >
                <Trash2 size={16} />
              </button>
            </>
          )
        }
      />
      <div className="two-col">
        <section className="panel">
          <div className="section-bar">
            <h2>
              <FileCode2 size={19} /> Tugas kelas
            </h2>
            {edit && (
              <button className="primary" onClick={() => setModal("task")}>
                <Plus size={16} />
                Buat tugas
              </button>
            )}
          </div>
          {!tasks.data ? (
            <Wait error={tasks.error} retry={tasks.refetch} />
          ) : !tasks.data.length ? (
            <Empty>Belum ada tugas di kelas ini.</Empty>
          ) : (
            tasks.data.map((t) => (
              <Link key={t.id} className="list-row" to={"/tugas/" + t.id}>
                <div>
                  <b>{t.title}</b>
                  <p>Ambang {percent(t.default_threshold)}</p>
                </div>
                <Lang language={t.language} />
                <ArrowRight size={16} />
              </Link>
            ))
          )}
        </section>
        <Members id={c.id} canEdit={edit} />
      </div>
      {modal === "edit" && (
        <CourseForm course={c} close={() => setModal("")} done={() => {}} />
      )}
      {modal === "task" && (
        <TaskForm
          course={c.id}
          close={() => setModal("")}
          done={(t) => navigate("/tugas/" + t.id)}
        />
      )}
      {modal === "delete" && (
        <DeleteDialog
          name="kelas"
          note={
            "Semua tugas, submission dan hasil analisis di " +
            c.name +
            " akan dihapus."
          }
          close={() => setModal("")}
          remove={async () => {
            await api(path, { method: "DELETE" })
            await refresh("/classes")
            navigate("/")
          }}
        />
      )}
    </>
  )
}
