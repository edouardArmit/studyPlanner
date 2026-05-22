const API = "";
let programId = null;
let coreLayout = null;
let coursePool = [];
let maxUses = {};
let cellAssignments = {};
let cachedMajors = [];
let cachedMinors = [];
let cachedProgramCourses = [];
let pathCourses = [];

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

function setAppStatus(msg, kind = "") {
  const el = $("#app-status");
  if (!el) return;
  el.textContent = msg;
  el.className = "app-status" + (kind ? ` ${kind}` : "");
}

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  if (opts.admin) headers["X-Admin-Password"] = $("#admin-password").value;
  const res = await fetch(`${API}${path}`, { ...opts, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    const detail = err.detail;
    const msg = Array.isArray(detail)
      ? detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
      : typeof detail === "object"
        ? JSON.stringify(detail)
        : detail || res.statusText;
    throw new Error(msg);
  }
  return res.json();
}

function show(el) { el?.classList.remove("hidden"); }
function hide(el) { el?.classList.add("hidden"); }

function rowKey(studyYear, semester) {
  return `${studyYear}-${semester}`;
}

function cellKey(studyYear, semester, slot) {
  return `${rowKey(studyYear, semester)}-${slot}`;
}

function buildMaxUses(semesters, pathCourseList) {
  const limits = {};
  for (const row of semesters) {
    for (const code of row.slots) {
      if (code) limits[code] = (limits[code] || 0) + 1;
    }
  }
  for (const c of pathCourseList) {
    if (!limits[c.code]) limits[c.code] = 1;
  }
  return limits;
}

function mergeCoursePool(templateCourses, pathCourseList) {
  const byCode = {};
  for (const c of [...templateCourses, ...pathCourseList]) {
    byCode[c.code] = c;
  }
  return Object.values(byCode).sort((a, b) => a.code.localeCompare(b.code));
}

function countUses(code, excludeKey = null) {
  let n = 0;
  for (const [key, value] of Object.entries(cellAssignments)) {
    if (key === excludeKey) continue;
    if (value === code) n++;
  }
  return n;
}

function canSelectCode(code, forKey) {
  const limit = maxUses[code] || 0;
  if (!limit) return false;
  const used = countUses(code, forKey);
  const current = cellAssignments[forKey];
  if (current === code) return true;
  return used < limit;
}

function buildCellOptions(forKey) {
  const current = cellAssignments[forKey] || "";
  let html = '<option value="">—</option>';
  for (const c of coursePool) {
    if (!canSelectCode(c.code, forKey) && current !== c.code) continue;
    const sel = current === c.code ? " selected" : "";
    const title = c.title && c.title !== c.code ? c.title : "";
    html += `<option value="${c.code}"${sel}>${c.code}${title ? ` — ${title}` : ""} (${c.credit_points} CP)</option>`;
  }
  return html;
}

function initAssignmentsFromTemplate() {
  cellAssignments = {};
  if (!coreLayout?.semesters) return;
  for (const row of coreLayout.semesters) {
    row.slots.forEach((code, idx) => {
      if (code) cellAssignments[cellKey(row.study_year, row.semester, idx + 1)] = code;
    });
  }
}

function updateSummary() {
  const el = $("#elective-summary");
  if (!el || !pathCourses.length) {
    if (el) el.textContent = "";
    return;
  }
  const pathCodes = new Set(pathCourses.map((c) => c.code));
  const assignedPath = Object.values(cellAssignments).filter((c) => c && pathCodes.has(c)).length;
  el.textContent = `Major/minor course slots filled: ${assignedPath} / ${pathCourses.length} available courses`;
}

function renderPlanGrid() {
  const grid = $("#plan-grid");
  if (!coreLayout?.semesters?.length) {
    grid.innerHTML = "<p>No core layout loaded. Check bp162_core_layout.csv</p>";
    return;
  }

  const periods = coreLayout.semesters;
  let html = `<table class="semester-grid plan-table"><thead><tr><th></th>`;
  for (const period of periods) {
    html += `<th class="period-cell">${period.label}</th>`;
  }
  html += `</tr></thead><tbody>`;

  for (let slot = 1; slot <= 4; slot++) {
    html += `<tr><th class="course-row-header">Course ${slot}</th>`;
    for (const period of periods) {
      const key = cellKey(period.study_year, period.semester, slot);
      html += `<td><select class="course-select" data-key="${key}">${buildCellOptions(key)}</select></td>`;
    }
    html += "</tr>";
  }

  html += "</tbody></table>";
  grid.innerHTML = html;

  grid.querySelectorAll(".course-select").forEach((sel) => {
    sel.value = cellAssignments[sel.dataset.key] || "";
    sel.onchange = () => {
      const key = sel.dataset.key;
      if (sel.value) cellAssignments[key] = sel.value;
      else delete cellAssignments[key];
      refreshAllDropdowns();
      updateSummary();
    };
  });
  updateSummary();
}

function refreshAllDropdowns() {
  $$(".course-select").forEach((sel) => {
    const key = sel.dataset.key;
    const val = cellAssignments[key] || "";
    sel.innerHTML = buildCellOptions(key);
    sel.value = val;
  });
}

async function fetchMajorCourses(majorId) {
  try {
    return await api(`/api/student/majors/${majorId}/courses`);
  } catch (err) {
    const major = cachedMajors.find((m) => m.id === majorId);
    if (!major) throw err;
    if (!cachedProgramCourses.length) {
      cachedProgramCourses = await api(`/api/student/programs/${programId}/courses`);
    }
    return cachedProgramCourses.filter((c) => major.course_ids.includes(c.id));
  }
}

async function fetchMinorCourses(minorId) {
  try {
    return await api(`/api/student/minors/${minorId}/courses`);
  } catch (err) {
    const minor = cachedMinors.find((m) => m.id === minorId);
    if (!minor) throw err;
    if (!cachedProgramCourses.length) {
      cachedProgramCourses = await api(`/api/student/programs/${programId}/courses`);
    }
    return cachedProgramCourses.filter((c) => minor.course_ids.includes(c.id));
  }
}

async function loadCoreLayout() {
  try {
    return await api("/api/student/core-layout");
  } catch (err) {
    if (err.message === "Not Found") {
      throw new Error(
        "Server needs a restart — quit the old window and run ./scripts/start.sh, then hard-refresh (Cmd+Shift+R)."
      );
    }
    throw err;
  }
}

async function rebuildPlan() {
  if (!coreLayout) return;

  const path = $("#path-type").value;
  if (path === "major") {
    const majorId = +$("#major-select").value;
    pathCourses = majorId ? await fetchMajorCourses(majorId) : [];
  } else {
    const id1 = +$("#minor1-select").value;
    const id2 = +$("#minor2-select").value;
    if (id1 && id2) {
      const [a, b] = await Promise.all([fetchMinorCourses(id1), fetchMinorCourses(id2)]);
      pathCourses = [...a, ...b];
    } else {
      pathCourses = [];
    }
  }

  coursePool = mergeCoursePool(coreLayout.template_courses || [], pathCourses);
  maxUses = buildMaxUses(coreLayout.semesters, pathCourses);
  initAssignmentsFromTemplate();
  renderPlanGrid();
}

async function initStudent() {
  if (location.protocol === "file:") {
    setAppStatus("Run ./scripts/start.sh and open http://127.0.0.1:8787", "error");
    return;
  }

  setAppStatus("Loading…");
  try {
    let programs = await api("/api/student/programs");
    if (!programs.length) {
      await api("/api/student/ensure-seed", { method: "POST" });
      programs = await api("/api/student/programs");
    }
    programId = programs[0]?.id;
    if (!programId) {
      setAppStatus("No program data — reload seed in Admin", "error");
      return;
    }

    cachedMajors = await api(`/api/student/programs/${programId}/majors`);
    cachedMinors = await api(`/api/student/programs/${programId}/minors`);

    if (!cachedMajors.length) {
      setAppStatus("No majors in database — Admin → Reload BP162 seed data", "error");
      return;
    }

    $("#major-select").innerHTML = cachedMajors
      .map((m) => `<option value="${m.id}">${m.name}</option>`)
      .join("");
    const minorOpts = cachedMinors
      .map((m) => `<option value="${m.id}">${m.name}</option>`)
      .join("");
    $("#minor1-select").innerHTML = minorOpts || '<option value="">— none —</option>';
    $("#minor2-select").innerHTML = minorOpts || '<option value="">— none —</option>';
    const minorPairOpt = $("#path-type").querySelector('option[value="minor_pair"]');
    if (minorPairOpt) minorPairOpt.disabled = cachedMinors.length < 2;

    coreLayout = await loadCoreLayout();

    setAppStatus(
      `Ready — ${coreLayout.semester_count} semesters, ${coreLayout.total_core_credit_points} CP in template`,
      "ready"
    );
    await rebuildPlan();
  } catch (err) {
    setAppStatus(err.message, "error");
  }
}

$("#path-type")?.addEventListener("change", () => {
  const isMajor = $("#path-type").value === "major";
  $("#major-label").classList.toggle("hidden", !isMajor);
  $("#minor1-label").classList.toggle("hidden", isMajor);
  $("#minor2-label").classList.toggle("hidden", isMajor);
  rebuildPlan().catch((err) => setAppStatus(err.message, "error"));
});
$("#major-select")?.addEventListener("change", () => {
  rebuildPlan().catch((err) => setAppStatus(err.message, "error"));
});
$("#minor1-select")?.addEventListener("change", () => {
  rebuildPlan().catch((err) => setAppStatus(err.message, "error"));
});
$("#minor2-select")?.addEventListener("change", () => {
  rebuildPlan().catch((err) => setAppStatus(err.message, "error"));
});

// --- Admin ---

$("#nav-student")?.addEventListener("click", () => {
  $("#nav-student").classList.add("active");
  $("#nav-admin").classList.remove("active");
  show($("#student-view"));
  hide($("#admin-view"));
});
$("#nav-admin")?.addEventListener("click", () => {
  $("#nav-admin").classList.add("active");
  $("#nav-student").classList.remove("active");
  hide($("#student-view"));
  show($("#admin-view"));
  loadAdmin();
});
$$(".admin-tabs button").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".admin-tabs button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    $$(".admin-panel").forEach((p) => hide(p));
    show($(`#tab-${btn.dataset.tab}`));
  });
});

async function loadAdmin() {
  await loadCoursesTable();
  await loadCoreList();
  await loadMajorsList();
  await loadMinorsList();
  await loadOfferings();
}

async function loadCoursesTable() {
  const courses = await api("/api/admin/courses");
  $("#courses-table tbody").innerHTML = courses
    .map(
      (c) =>
        `<tr><td>${c.code}</td><td>${c.title}</td><td>${c.credit_points}</td>
      <td><button data-del-course="${c.id}">Delete</button></td></tr>`
    )
    .join("");
  $("#courses-table tbody").querySelectorAll("[data-del-course]").forEach((btn) => {
    btn.onclick = async () => {
      await api(`/api/admin/courses/${btn.dataset.delCourse}`, { method: "DELETE", admin: true });
      loadCoursesTable();
    };
  });
  const opts = courses.map((c) => `<option value="${c.id}">${c.code}</option>`).join("");
  $("#core-course-select").innerHTML = opts;
  $("#offering-course").innerHTML = opts;
  $("#prereq-target").innerHTML = opts;
}

$("#course-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  await api("/api/admin/courses", {
    method: "POST",
    admin: true,
    body: JSON.stringify({
      code: fd.get("code"),
      title: fd.get("title"),
      credit_points: +fd.get("credit_points"),
      course_guide_url: fd.get("course_guide_url") || null,
    }),
  });
  e.target.reset();
  loadCoursesTable();
});

async function loadCoreList() {
  if (!programId) return;
  const data = await api(`/api/admin/programs/${programId}/structure`);
  $("#core-list").innerHTML = data.program_courses
    .map(
      (pc) =>
        `<li>${pc.course.code} — ${pc.course.title}
        <button data-rm-core="${pc.course_id}">Remove</button></li>`
    )
    .join("");
}

async function loadMajorsList() {
  const courses = await api("/api/admin/courses");
  $("#major-courses-checkboxes").innerHTML = courses
    .map((c) => `<label><input type="checkbox" value="${c.id}" /> ${c.code}</label>`)
    .join("");
  const majors = await api(`/api/admin/programs/${programId}/majors`);
  $("#majors-list").innerHTML = majors
    .map((m) => `<li><strong>${m.name}</strong> (${m.course_ids.length} courses)</li>`)
    .join("");
}

$("#major-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const ids = [...$$("#major-courses-checkboxes input:checked")].map((el) => +el.value);
  await api(`/api/admin/programs/${programId}/majors`, {
    method: "POST",
    admin: true,
    body: JSON.stringify({ name: fd.get("name"), kind: fd.get("kind"), course_ids: ids }),
  });
  e.target.reset();
  loadMajorsList();
  initStudent();
});

async function loadMinorsList() {
  const courses = await api("/api/admin/courses");
  $("#minor-courses-checkboxes").innerHTML = courses
    .map((c) => `<label><input type="checkbox" value="${c.id}" /> ${c.code}</label>`)
    .join("");
  const minors = await api(`/api/admin/programs/${programId}/minors`);
  $("#minors-list").innerHTML = minors
    .map((m) => `<li><strong>${m.name}</strong> (${m.course_ids.length} courses)</li>`)
    .join("");
}

$("#minor-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const ids = [...$$("#minor-courses-checkboxes input:checked")].map((el) => +el.value);
  await api(`/api/admin/programs/${programId}/minors`, {
    method: "POST",
    admin: true,
    body: JSON.stringify({ name: fd.get("name"), kind: fd.get("kind"), course_ids: ids }),
  });
  e.target.reset();
  loadMinorsList();
  initStudent();
});

async function loadOfferings() {
  const rows = await api("/api/admin/offerings");
  $("#offerings-table tbody").innerHTML = rows
    .map(
      (o) =>
        `<tr><td>${o.course?.code || o.course_id}</td><td>${o.year}</td><td>${o.semester}</td>
      <td><button data-del-off="${o.id}">Delete</button></td></tr>`
    )
    .join("");
}

$("#seed-db")?.addEventListener("click", async () => {
  await api("/api/admin/seed", { method: "POST", admin: true });
  alert("Seed reloaded.");
  initStudent();
});

$("#export-db")?.addEventListener("click", async () => {
  const data = await api("/api/admin/export", { admin: true });
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "studyplanner-backup.json";
  a.click();
});

$("#import-file")?.addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  await api("/api/admin/import", { method: "POST", admin: true, body: await file.text() });
  alert("Import complete.");
  initStudent();
  loadAdmin();
});

initStudent().catch((err) => setAppStatus(err.message, "error"));
