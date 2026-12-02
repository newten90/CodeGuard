import { useState } from "react"
import {
  ArrowRight,
  Braces,
  Eye,
  EyeOff,
  FileCode2,
  Fingerprint,
  LockKeyhole,
  Mail,
} from "lucide-react"
import { api, json, setToken } from "./data"
import { Brand, Footer, Form, ServiceIndicator } from "./ui"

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
        <span>Python</span>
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
        <ServiceIndicator />
      </header>
      <main className="login-main">
        <section className="login-copy">
          <span className="login-symbol">
            <Fingerprint size={28} />
          </span>
          <h1>
            Masuk ke
            <br />
            CodeGuard<span className="violet">.</span>
          </h1>
          <p>
            Gunakan akun yang diberikan administrator untuk mengakses ruang
            kerja Anda.
          </p>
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
          <div className="art-heading">
            <span>
              <Braces size={17} /> Contoh perbandingan
            </span>
            <span className="window-dots" aria-hidden="true">
              ● ● ●
            </span>
          </div>
          <div className="samples">
            <Example />
            <Example second />
          </div>
          <div className="art-foot">
            <span className="art-icon">
              <ArrowRight size={20} />
            </span>
            <div>
              <h2>Nama berbeda, pola serupa.</h2>
              <p>
                Sorotan menunjukkan alur kode yang sama pada dua submission.
              </p>
            </div>
          </div>
        </aside>
      </main>
      <Footer />
    </div>
  )
}
