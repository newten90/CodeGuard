import { QueryClient, useQuery } from "@tanstack/react-query"
import { useSyncExternalStore } from "react"

export type Role = "ADMIN" | "DOSEN" | "ASISTEN"
export type Language = "PYTHON" | "JAVA" | "CPP"
export type User = {
  id: number
  full_name: string
  email: string
  role: Role
  active: boolean
}
export type Assistant = Pick<User, "id" | "full_name" | "email">
export type Course = {
  id: number
  name: string
  code: string
  lecturer_id: number
}
export type Task = {
  id: number
  class_id: number
  title: string
  language: Language
  default_threshold: string
  template_filename: string | null
}
export type Run = {
  id: number
  assignment_id: number
  language: Language
  status: "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED"
  threshold: string
  created_at: string
  error_message: string | null
}
export type Pair = {
  id: number
  left_id: number
  right_id: number
  student_a: string
  student_b: string
  score: number
  lines_a: number
  lines_b: number
}
export type Heat = {
  students: { id: number; student_key: string }[]
  matrix: (number | null)[][]
}
export type Side = {
  id: number
  student_key: string
  files: Record<string, string>
}
export type Range = { file: string; start_line: number; end_line: number }
export type Match = { left: Range; right: Range }
export type Detail = {
  id: number
  score: number
  left: Side
  right: Side
  matched_intervals: Match[]
}
export const languages: Record<Language, string> = {
  PYTHON: "Python",
  JAVA: "Java",
  CPP: "C++",
}
export const roles: Record<Role, string> = {
  ADMIN: "Administrator",
  DOSEN: "Dosen",
  ASISTEN: "Asisten praktikum",
}
export const statuses = {
  QUEUED: "Dalam antrean",
  RUNNING: "Memproses",
  FAILED: "Gagal",
  SUCCEEDED: "Selesai",
}
export const extensions: Record<Language, string> = {
  PYTHON: ".py",
  JAVA: ".java",
  CPP: ".cpp,.cc,.h",
}
export const percent = (value: number | string) =>
  Number(value).toLocaleString("id-ID", { maximumFractionDigits: 2 }) + "%"
export const date = (value: string) =>
  new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value))

export const cache = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 15000 } },
})
const tokenKey = "codeguard.access"
const token = () => sessionStorage.getItem(tokenKey)
const subscribe = (notify: () => void) => {
  window.addEventListener("cg-session", notify)
  return () => window.removeEventListener("cg-session", notify)
}
export const useToken = () => useSyncExternalStore(subscribe, token)
export function setToken(value: string | null) {
  if (value) sessionStorage.setItem(tokenKey, value)
  else sessionStorage.removeItem(tokenKey)
  cache.clear()
  window.dispatchEvent(new Event("cg-session"))
}

export async function response(path: string, options: RequestInit = {}) {
  const current = token()
  const headers = new Headers(options.headers)
  if (current) headers.set("Authorization", "Bearer " + current)
  const result = await fetch("/api" + path, {
    ...options,
    headers,
    cache: "no-store",
  })
  if (!result.ok) {
    if (
      result.status === 401 &&
      current &&
      current === token() &&
      path !== "/auth/login"
    )
      setToken(null)
    const body = await result.json().catch(() => ({}))
    const info = body.detail
    const message = Array.isArray(info)
      ? info.map((e) => e.loc.slice(1).join(".") + " — " + e.msg).join(", ")
      : info
    throw new Error(
      typeof message === "string"
        ? message
        : "Permintaan gagal (HTTP " + result.status + ")",
    )
  }
  return result
}
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const result = await response(path, options)
  return result.status === 204 ? (undefined as T) : result.json()
}
export const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
})
export function useData<T>(
  path: string,
  poll?: (data: T | undefined) => boolean,
  enabled = true,
) {
  const result = useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => api<T>(path, { signal }),
    enabled,
    refetchInterval: (q) => (poll?.(q.state.data) ? 1800 : false),
  })
  return { ...result, data: result.isError ? undefined : result.data }
}
export function refresh(...paths: string[]) {
  return Promise.all(
    paths.map((path) =>
      cache.invalidateQueries({ queryKey: [path], exact: true }),
    ),
  )
}
export function feedback(e: unknown) {
  return e instanceof TypeError
    ? "Koneksi ke layanan gagal. Periksa koneksi lalu coba lagi."
    : e instanceof Error
      ? e.message
      : "Permintaan gagal. Coba lagi."
}
