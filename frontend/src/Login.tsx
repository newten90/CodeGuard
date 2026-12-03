import { useState } from "react"
import {
  Eye,
  EyeOff,
  FileCode2,
  LockKeyhole,
  Mail,
} from "lucide-react"
import { api, json, setToken } from "./data"
import { Brand, Form, ServiceIndicator } from "./ui"

function Example({ second = false }: { second?: boolean }) {
  const lines = second
    ? [
        "def jumlah(nilai):",
        "    hasil = 0",
        "    for n in nilai:",
        "        hasil += n",
        "    return hasil",
      ]
    : [
        "def total(values):",
        "    result = 0",
        "    for v in values:",
        "        result += v",
        "    return result",
      ]
  return (
    <div className={"example-file " + (second ? "second" : "first")}>
      <div className="example-file-head">
        <FileCode2 size={15} />
        {second ? "jumlah.py" : "total.py"}

      </div>
      {lines.map((line, i) => (
        <div key={i} className={"sample-line " + (i >= 2 ? "hit" : "")}>
          <span>{i + 1}</span>
          <code>
            {line
              .split(/(\bdef\b|\breturn\b|\bfor\b|\bin\b)/g)
              .map((s, j) => (j % 2 ? <em key={j}>{s}</em> : s))}
          </code>
        </div>
      ))}
    </div>
  )
}
export default function Login() {
  const [show, setShow] = useState(false)
  return (
    <div className="login-page">
      <header className="public-head">
        <Brand />
        <p>Sistem deteksi kemiripan kode<br /> tugas mahasiswa</p>
      </header>
      <main className="login-main">
        <section className="login-copy">
          <div className="login-intro">
            <h1>Masuk ke ruang kerja</h1>
            <p>Gunakan akun dari administrator CodeGuardMu.</p>
          </div>
          <Form
            label="Masuk ke ruang kerja"
            submit={async (data) => {
              const result = await api<{ access_token: string }>(
                "/auth/login",
                json("POST", {
                  email: data.get("email"),
                  password: data.get("password"),
                }),
              )
              setToken(result.access_token)
            }}
          >
            <label>
              Email
              <div className="input-icon">
                <Mail size={17} />
                <input
                  name="email"
                  type="email"
                  autoComplete="username"
                  placeholder="nama@kampus.ac.id"
                  required
                />
              </div>
            </label>
            <label>
              Kata sandi
              <div className="input-icon">
                <LockKeyhole size={17} />
                <input
                  name="password"
                  type={show ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Masukkan kata sandi"
                  required
                />
                <button
                  type="button"
                  className="icon"
                  aria-label={
                    show ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"
                  }
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </label>
          </Form>
        </section>
        <aside className="login-art" aria-label="Contoh hasil analisis Python">
          <div className="example-caption">
            <h2>Contoh perbandingan</h2>
            <p>Kedua fungsi menjumlahkan nilai. Perhatikan pola perulangan di baris 3–5.</p>
          </div>
          <div className="samples">
            <Example />
            <Example second />
          </div>
        </aside>
      </main>
      <footer><ServiceIndicator /></footer>
    </div>
  )
}
