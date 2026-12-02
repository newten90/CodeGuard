import { check, fail, sleep } from "k6";
import http from "k6/http";
import { Counter, Trend } from "k6/metrics";

const language = (__ENV.LOAD_LANGUAGE || "PYTHON").toUpperCase();
if (!["PYTHON", "JAVA", "CPP"].includes(language)) throw Error("LOAD_LANGUAGE tidak didukung");
const assignment = __ENV.LOAD_ASSIGNMENT_ID;
if (!/^[1-9]\d*$/.test(assignment || "")) throw Error("Isi LOAD_ASSIGNMENT_ID dengan ID tugas uji");
const base = (__ENV.LOAD_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api";
const archive = open("../.local/load/batch-" + language.toLowerCase() + ".zip", "b");
const elapsed = new Trend("batch_end_to_end_ms", true);
const completed = new Counter("complete_batches");
const budget = 300000;
const students = 100;
const pairCount = students * (students - 1) / 2;

export const options = {
  scenarios: { batch: { executor: "shared-iterations", vus: 1, iterations: 1, maxDuration: "5m15s", gracefulStop: "0s" } },
  maxRedirects: 0,
  thresholds: {
    batch_end_to_end_ms: ["max<300000"],
    complete_batches: ["count==1"],
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
  },
};

function expect(value, name) {
  if (!check(value, { [name]: Boolean })) fail(name);
}

export function setup() {
  let token = __ENV.LOAD_TOKEN;
  if (!token) {
    if (!__ENV.LOAD_EMAIL || !__ENV.LOAD_PASSWORD) throw Error("Isi LOAD_TOKEN atau kredensial LOAD_EMAIL dan LOAD_PASSWORD");
    const login = http.post(base + "/auth/login", JSON.stringify({
      email: __ENV.LOAD_EMAIL, password: __ENV.LOAD_PASSWORD,
    }), { headers: { "Content-Type": "application/json" } });
    expect(login.status === 200, "Login akun uji berhasil");
    token = login.json("access_token");
  }
  const headers = { Authorization: "Bearer " + token };
  const task = http.get(base + "/assignments/" + assignment, { headers });
  expect(task.status === 200, "Tugas uji dapat diakses");
  expect(task.json("language") === language && task.json("template_filename") === null,
    "Bahasa tugas sesuai fixture dan template kosong");
  return headers;
}

function resultsAgree(heat, pairs) {
  if (heat.students.length !== students || pairs.length !== pairCount || heat.matrix.length !== students) return false;
  const index = new Map(heat.students.map((student, i) => [student.id, i]));
  if (index.size !== students) return false;
  if (!heat.matrix.every((row, i) => row.length === students && row[i] === null)) return false;
  const seen = new Set();
  for (const p of pairs) {
    const i = index.get(p.left_id), j = index.get(p.right_id);
    if (i === undefined || j === undefined || p.left_id >= p.right_id) return false;
    if (!Number.isFinite(p.score) || p.score < 0 || p.score > 100) return false;
    if (heat.matrix[i][j] !== p.score || heat.matrix[j][i] !== p.score) return false;
    seen.add(p.left_id + "/" + p.right_id);
  }
  return seen.size === pairCount && pairs.some(p => p.score === 100 && p.lines_a > 0 && p.lines_b > 0);
}

export default function (headers) {
  completed.add(0);
  const start = Date.now();
  function remaining() {
    const ms = budget - (Date.now() - start);
    if (ms <= 0) fail("Batas waktu lima menit terlampaui");
    return ms;
  }
  const params = () => ({ headers, timeout: remaining() + "ms" });
  try {
    const upload = http.post(base + "/assignments/" + assignment + "/runs", archive, {
      headers: { ...headers, "Content-Type": "application/zip" }, timeout: remaining() + "ms",
    });
    expect(upload.status === 202, "ZIP diterima (HTTP 202)");
    const id = upload.json("id");
    const path = base + "/runs/" + id;
    for (;;) {
      const poll = http.get(path, params());
      expect(poll.status === 200, "Status run dapat dibaca");
      const state = poll.json("status");
      if (state === "SUCCEEDED") break;
      if (state !== "QUEUED" && state !== "RUNNING") fail("Run #" + id + " berstatus " + state);
      sleep(Math.min(1, remaining() / 1000));
    }
    const heat = http.get(path + "/heatmap", params());
    const pairs = http.get(path + "/pairs?threshold=0", params());
    expect(heat.status === 200 && pairs.status === 200, "Heatmap dan peringkat dapat dibaca");
    expect(resultsAgree(heat.json(), pairs.json()), "100 mahasiswa dan 4.950 pasangan unik cocok dengan heatmap");
    remaining();
    completed.add(1);
    console.log(language + " run #" + id + ": " + pairCount + " pasangan dalam " + (Date.now() - start) + " ms");
  } finally {
    elapsed.add(Date.now() - start);
  }
}
