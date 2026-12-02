import { useState } from "react"
import { Activity, Plus, Users } from "lucide-react"
import {
  api,
  json,
  refresh,
  roles,
  setToken,
  statuses,
  useData,
  type Run,
  type User,
} from "./data"
import { Form, Modal, Title, Wait } from "./ui"

export default function Admin({ me }: { me: User }) {
  const users = useData<User[]>("/users")
  const system = useData<{
    active_users: number
    runs: Record<Run["status"], number>
  }>("/admin/status")
  const [edit, setEdit] = useState<User | "new" | null>(null)
  const target = edit === "new" ? null : edit
  return (
    <>
      <Title
        title="Pengguna dan sistem"
        sub="Kelola akun dan pantau aktivitas analisis."
        actions={
          <button className="primary" onClick={() => setEdit("new")}>
            <Plus size={17} />
            Tambah pengguna
          </button>
        }
      />
      {system.data ? (
        <div className="stats">
          <div>
            <Users />
            <span>Akun aktif</span>
            <strong>{system.data.active_users}</strong>
          </div>
          {Object.entries(system.data.runs).map(([s, n]) => (
            <div key={s}>
              <Activity />
              <span>{statuses[s as Run["status"]]}</span>
              <strong>{n}</strong>
            </div>
          ))}
        </div>
      ) : (
        <Wait error={system.error} retry={system.refetch} />
      )}
      <section className="panel">
        <h2>Daftar pengguna</h2>
        {!users.data ? (
          <Wait error={users.error} retry={users.refetch} />
        ) : (
          <div className="scroll-table">
            <table>
              <thead>
                <tr>
                  <th>Pengguna</th>
                  <th>Peran</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {users.data.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <b>{u.full_name}</b>
                      <p>{u.email}</p>
                    </td>
                    <td>{roles[u.role]}</td>
                    <td>{u.active ? "Aktif" : "Nonaktif"}</td>
                    <td>
                      <button
                        aria-label={"Edit " + u.full_name}
                        onClick={() => setEdit(u)}
                      >
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {edit && (
        <Modal
          title={target ? "Edit pengguna" : "Tambah pengguna"}
          close={() => setEdit(null)}
        >
          <Form
            submit={async (f) => {
              const data: Record<string, unknown> = Object.fromEntries(f)
              if (target) {
                data.active = f.has("active")
                if (!data.password) delete data.password
              }
              await api(
                target ? "/users/" + target.id : "/users",
                json(target ? "PUT" : "POST", data),
              )
              setEdit(null)
              if (target?.id === me.id) setToken(null)
              else await refresh("/users", "/admin/status")
            }}
          >
            <label>
              Nama lengkap
              <input
                name="full_name"
                required
                defaultValue={target?.full_name}
                maxLength={160}
              />
            </label>
            <label>
              Email
              <input
                type="email"
                name="email"
                required
                defaultValue={target?.email}
              />
            </label>
            <label>
              Peran
              <select name="role" defaultValue={target?.role ?? "DOSEN"}>
                {Object.entries(roles).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {target ? "Kata sandi baru (opsional)" : "Kata sandi"}
              <input
                type="password"
                name="password"
                minLength={10}
                maxLength={256}
                required={!target}
                autoComplete="new-password"
              />
            </label>
            {target && (
              <label className="check">
                <input
                  type="checkbox"
                  name="active"
                  defaultChecked={target.active}
                />
                Akun aktif
              </label>
            )}
          </Form>
        </Modal>
      )}
    </>
  )
}
