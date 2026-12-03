import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react"
import { Link } from "react-router-dom"
import {
  AlertCircle,
  ArrowLeft,
  CodeXml,
  LoaderCircle,
  Scan,
  ShieldCheck,
  X,
} from "lucide-react"
import { feedback, type Language, languages } from "./data"

export function Brand() {
  return (
    <span className="brand">
      <span className="mark">
        <Scan size={31} />
        <CodeXml size={18} />
      </span>
      <span>CodeGuard<b className="brand-mu">Mu</b></span>
    </span>
  )
}
export function Back({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link className="back" to={to}>
      <ArrowLeft size={15} />
      {children}
    </Link>
  )
}
export function Title({
  title,
  sub,
  actions,
}: {
  title: string
  sub?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="page-title">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {actions && <div className="actions">{actions}</div>}
    </div>
  )
}
export function Lang({ language }: { language: Language }) {
  return (
    <span className="badge">
      <CodeXml size={14} />
      {languages[language]}
    </span>
  )
}
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="notice">
      <AlertCircle size={17} />
      <span>{children}</span>
    </div>
  )
}
export function Wait({
  error,
  retry,
}: {
  error?: unknown
  retry?: () => unknown
}) {
  return error ? (
    <div className="panel">
      <Notice>{feedback(error)}</Notice>
      {retry && <button onClick={retry}>Coba lagi</button>}
    </div>
  ) : (
    <div className="loading" role="status">
      <LoaderCircle className="spin" size={20} />
      Memuat data…
    </div>
  )
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string
  close: () => void
  children: ReactNode
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
    >
      <div className="modal-top">
        <h2 id={id}>{title}</h2>
        <button
          type="button"
          className="icon"
          aria-label="Tutup"
          onClick={close}
        >
          <X size={18} />
        </button>
      </div>
      {children}
    </dialog>
  )
}
export function Form({
  children,
  submit,
  label = "Simpan",
  danger = false,
}: {
  children: ReactNode
  submit: (data: FormData) => Promise<unknown>
  label?: string
  danger?: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function handle(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fields = new FormData(e.currentTarget)
    setBusy(true)
    setError("")
    try {
      await submit(fields)
    } catch (e) {
      setError(feedback(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={handle} className="form">
      <fieldset disabled={busy}>{children}</fieldset>
      {error && <Notice>{error}</Notice>}
      <button
        className={danger ? "danger" : "primary"}
        disabled={busy}
        type="submit"
      >
        {busy && <LoaderCircle className="spin" size={16} />}
        {label}
      </button>
    </form>
  )
}
export function DeleteDialog({
  name,
  note,
  close,
  remove,
}: {
  name: string
  note: string
  close: () => void
  remove: () => Promise<unknown>
}) {
  return (
    <Modal title={"Hapus " + name + "?"} close={close}>
      <Form label="Ya, hapus" danger submit={remove}>
        <p>{note}</p>
      </Form>
    </Modal>
  )
}
export function ServiceIndicator() {
  const [state, setState] = useState("Memeriksa layanan")
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort("timeout"), 5000)
    fetch("/api/health", { signal: controller.signal })
      .then(async (r) =>
        setState(
          r.ok && (await r.json()).status === "ok"
            ? "Layanan aktif"
            : "Layanan terkendala",
        ),
      )
      .catch(() => {
        if (controller.signal.reason !== "unmount")
          setState("Layanan terkendala")
      })
      .finally(() => window.clearTimeout(timeout))
    return () => {
      window.clearTimeout(timeout)
      controller.abort("unmount")
    }
  }, [attempt])
  return (
    <button
      type="button"
      title="Periksa ulang status layanan"
      aria-label={state + ". Periksa ulang status layanan"}
      onClick={() => {
        setState("Memeriksa layanan")
        retry((value) => value + 1)
      }}
      className={"service " + (state === "Layanan aktif" ? "online" : "")}
    >
      <i />
      {state}
    </button>
  )
}
export function Footer() {
  return (
    <footer>
      <ShieldCheck size={15} />
      Sistem deteksi kemiripan kode tugas mahasiswa
    </footer>
  )
}
