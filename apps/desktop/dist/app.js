const API = "";
let programId = null;
let allCourses = [];
let selectedPlan = null;
let majorLabel = "";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  if (opts.admin) headers["X-Admin-Password"] = $("#admin-password").value;
  const res = await fetch(`${API}${path}`, { ...opts, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  if (res.headers.get("content-type")?.includes("application/pdf")) return res.blob();
  return res.status === 204 ? null : res.json();
}

function show(el) { el.classList.remove("hidden"); }
function hide(el) { el.classList.add("hidden"); }

// Navigation
$("#nav-student").onclick = () => {
  $("#nav-student").classList.add("active");
  $("#nav-admin").classList.remove("active");
  show($("#student-view"));
  hide($("#admin-view"));
};
$("#nav-admin").onclick = () => {
  $("#nav-admin").classList.add("active");
  $("#nav-student").classList.remove("active");
  hide($("#student-view"));
  show($("#admin-view"));
  loadAdmin();
};

$$(".admin-tabs button").forEach((btn) => {
  btn.onclick = () => {
    $$(".admin-tabs button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    $$(".admin-panel").forEach((p) => hide(p));
    show($(`#tab-${btn.dataset.tab}`));
  };
});

$("#combination-type").onchange = () => {
  const isMajor = $("#combination-type").value === "major";
  $("#major-label").classList.toggle("hidden", !isMajor);
  $("#minor1-label").classList.toggle("hidden", isMajor);
  $("#minor2-label").classList.toggle("hidden", isMajor);
};

async function init() {
  const programs = await api("/api/student/programs");
  const bp162 = programs.find((p) => p.code === "BP162P23") || programs[0];
  if (!bp162) return;
  programId = bp162.id;

  const [majors, minors, courses] = await Promise.all([
    api(`/api/student/programs/${programId}/majors`),
    api(`/api/student/programs/${programId}/minors`),
    api(`/api/student/programs/${programId}/courses`),
  ]);
  allCourses = courses;

  const majorSel = $("#major-select");
  majorSel.innerHTML = majors.map((m) => `<option value="${m.id}">${m.name}</option>`).join("");
  $("#minor1-select").innerHTML = minors.map((m) => `<option value="${m.id}">${m.name}</option>`).join("");
  $("#minor2-select").innerHTML = minors.map((m) => `<option value="${m.id}">${m.name}</option>`).join("");

  const completed = $("#completed-courses");
  completed.innerHTML = courses
    .map(
      (c) =>
        `<label><input type="checkbox" value="${c.id}" /> ${c.code} — ${c.title}</label>`
    )
    .join("");
}

$("#wizard-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const combination = fd.get("combination_type");
  const majorSel = $("#major-select");
  majorLabel =
    combination === "major"
      ? majorSel.options[majorSel.selectedIndex]?.text || ""
      : `${$("#minor1-select").selectedOptions[0]?.text} + ${$("#minor2-select").selectedOptions[0]?.text}`;

  const completed = [...$("#completed-courses input:checked")].map((el) => +el.value);
  const body = {
    program_id: programId,
    duration_years: +fd.get("duration_years"),
    combination_type: combination,
    major_id: combination === "major" ? +fd.get("major_id") : null,
    minor_id_1: combination === "minor_pair" ? +fd.get("minor_id_1") : null,
    minor_id_2: combination === "minor_pair" ? +fd.get("minor_id_2") : null,
    start_year: +fd.get("start_year"),
    start_semester: +fd.get("start_semester"),
    completed_course_ids: completed,
    max_credits_per_semester: +fd.get("max_credits"),
    max_plans: 8,
  };

  const result = await api("/api/student/solve", { method: "POST", body: JSON.stringify(body) });
  renderPlans(result);
};

function renderPlans(result) {
  hide($("#wizard"));
  show($("#plans"));
  hide($("#detail"));

  const diag = $("#diagnostics");
  diag.textContent = result.diagnostics?.length ? result.diagnostics.join(" ") : "";

  const cards = $("#plan-cards");
  if (!result.plans?.length) {
    cards.innerHTML = "<p>No plans found. Try adjusting completed courses or credit cap in Admin offerings.</p>";
    return;
  }
  cards.innerHTML = result.plans
    .map(
      (p) => `
    <div class="plan-card" data-rank="${p.rank}">
      <h3>Plan #${p.rank} <span class="score">Score: ${p.score.toFixed(1)}</span></h3>
      <p>${p.total_credits} credit points total</p>
      <ul>${p.rationale.map((r) => `<li>${r}</li>`).join("")}</ul>
      <p><em>Click to view semester grid and export PDF</em></p>
    </div>`
    )
    .join("");

  $$(".plan-card").forEach((card) => {
    card.onclick = () => {
      const rank = +card.dataset.rank;
      selectedPlan = result.plans.find((p) => p.rank === rank);
      renderSemesterView();
    };
  });
}

function renderSemesterView() {
  hide($("#plans"));
  show($("#detail"));
  const table = $("#semester-table");
  let html = `<h3>${majorLabel}</h3><table class="semester-grid"><thead><tr><th>Year</th><th>Semester</th><th>Course 1</th><th>Course 2</th><th>Course 3</th><th>Course 4</th></tr></thead><tbody>`;
  for (const sem of selectedPlan.semesters) {
    const cols = [...sem.courses, null, null, null, null].slice(0, 4);
    html += `<tr><td>${sem.year}</td><td>${sem.semester}</td>`;
    for (const c of cols) {
      html += c
        ? `<td><strong>${c.code}</strong><br/>${c.title}${c.course_guide_url ? `<br/><a href="${c.course_guide_url}" target="_blank">Guide</a>` : ""}</td>`
        : "<td></td>";
    }
    html += "</tr>";
  }
  table.innerHTML = html + "</tbody></table>";
}

$("#back-to-plans").onclick = () => {
  hide($("#detail"));
  show($("#plans"));
};

$("#export-pdf").onclick = async () => {
  const blob = await api("/api/student/export-pdf", {
    method: "POST",
    body: JSON.stringify({
      student_name: $("#student-name").value,
      student_id: $("#student-id").value,
      major_label: majorLabel,
      plan: selectedPlan,
    }),
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "study_plan.pdf";
  a.click();
  URL.revokeObjectURL(url);
};

// Admin
async function loadAdmin() {
  await loadCoursesTable();
  await loadCoreList();
  await loadMajorsList();
  await loadMinorsList();
  await loadOfferings();
  await loadPrereqEditor();
  try {
    const fields = await api("/api/student/pdf-fields");
    $("#pdf-fields-info").textContent = fields.fields?.length
      ? `PDF template fields detected: ${fields.fields.length}`
      : "No PDF template — export uses generated fallback PDF.";
  } catch (_) {}
}

async function loadCoursesTable() {
  const courses = await api("/api/admin/courses");
  allCourses = courses;
  const tbody = $("#courses-table tbody");
  tbody.innerHTML = courses
    .map(
      (c) =>
        `<tr><td>${c.code}</td><td>${c.title}</td><td>${c.credit_points}</td>
      <td><button data-del-course="${c.id}">Delete</button></td></tr>`
    )
    .join("");
  tbody.querySelectorAll("[data-del-course]").forEach((btn) => {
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

$("#course-form").onsubmit = async (e) => {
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
};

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
  $("#core-list").querySelectorAll("[data-rm-core]").forEach((btn) => {
    btn.onclick = async () => {
      await api(`/api/admin/programs/${programId}/core/${btn.dataset.rmCore}`, {
        method: "DELETE",
        admin: true,
      });
      loadCoreList();
    };
  });
}

$("#core-form").onsubmit = async (e) => {
  e.preventDefault();
  const cid = +$("#core-course-select").value;
  await api(`/api/admin/programs/${programId}/core/${cid}`, { method: "POST", admin: true });
  loadCoreList();
};

function courseCheckboxes(containerId) {
  return allCourses
    .map((c) => `<label><input type="checkbox" value="${c.id}" /> ${c.code}</label>`)
    .join("");
}

async function loadMajorsList() {
  $("#major-courses-checkboxes").innerHTML = courseCheckboxes();
  const majors = await api(`/api/admin/programs/${programId}/majors`);
  $("#majors-list").innerHTML = majors
    .map((m) => `<li><strong>${m.name}</strong> (${m.course_ids.length} courses)</li>`)
    .join("");
}

$("#major-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const ids = [...$("#major-courses-checkboxes input:checked")].map((el) => +el.value);
  await api(`/api/admin/programs/${programId}/majors`, {
    method: "POST",
    admin: true,
    body: JSON.stringify({ name: fd.get("name"), kind: fd.get("kind"), course_ids: ids }),
  });
  e.target.reset();
  loadMajorsList();
  init();
};

async function loadMinorsList() {
  $("#minor-courses-checkboxes").innerHTML = courseCheckboxes();
  const minors = await api(`/api/admin/programs/${programId}/minors`);
  $("#minors-list").innerHTML = minors
    .map((m) => `<li><strong>${m.name}</strong> (${m.course_ids.length} courses)</li>`)
    .join("");
}

$("#minor-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const ids = [...$("#minor-courses-checkboxes input:checked")].map((el) => +el.value);
  await api(`/api/admin/programs/${programId}/minors`, {
    method: "POST",
    admin: true,
    body: JSON.stringify({ name: fd.get("name"), kind: fd.get("kind"), course_ids: ids }),
  });
  e.target.reset();
  loadMinorsList();
};

let prereqChildren = [];

async function loadPrereqEditor() {
  const targetId = +$("#prereq-target").value;
  if (!targetId) return;
  try {
    const data = await api(`/api/admin/courses/${targetId}/prerequisites`);
    if (data.root) {
      $("#prereq-root-type").value = data.root.node_type;
      prereqChildren = data.root.children?.map((ch) => ({
        node_type: "COURSE",
        course_id: ch.course_id,
        course_code: ch.course_code,
      })) || [];
      if (data.root.node_type === "COURSE") {
        prereqChildren = [{ course_id: data.root.course_id, course_code: data.root.course_code }];
      }
    } else {
      prereqChildren = [];
    }
  } catch (_) {
    prereqChildren = [];
  }
  renderPrereqChildren();
}

$("#prereq-target").onchange = loadPrereqEditor;

function renderPrereqChildren() {
  const box = $("#prereq-children");
  box.innerHTML = prereqChildren
    .map(
      (ch, i) => `
    <div class="inline-form">
      <select data-idx="${i}">
        ${allCourses.map((c) => `<option value="${c.id}" ${c.id === ch.course_id ? "selected" : ""}>${c.code}</option>`).join("")}
      </select>
      <button data-rm="${i}">Remove</button>
    </div>`
    )
    .join("");
  box.querySelectorAll("select").forEach((sel) => {
    sel.onchange = () => {
      prereqChildren[+sel.dataset.idx].course_id = +sel.value;
      updatePrereqPreview();
    };
  });
  box.querySelectorAll("[data-rm]").forEach((btn) => {
    btn.onclick = () => {
      prereqChildren.splice(+btn.dataset.rm, 1);
      renderPrereqChildren();
    };
  });
  updatePrereqPreview();
}

function updatePrereqPreview() {
  const rootType = $("#prereq-root-type").value;
  let root;
  if (rootType === "COURSE") {
    const cid = prereqChildren[0]?.course_id || +$("#prereq-target").value;
    root = { node_type: "COURSE", course_id: cid, children: [] };
  } else {
    root = {
      node_type: rootType,
      children: prereqChildren.map((ch) => ({ node_type: "COURSE", course_id: ch.course_id, children: [] })),
    };
  }
  $("#prereq-preview").textContent = JSON.stringify({ target_course_id: +$("#prereq-target").value, root }, null, 2);
}

$("#prereq-root-type").onchange = updatePrereqPreview;
$("#add-prereq-child").onclick = () => {
  if (allCourses.length) prereqChildren.push({ course_id: allCourses[0].id });
  renderPrereqChildren();
};

$("#save-prereq").onclick = async () => {
  const rootType = $("#prereq-root-type").value;
  const targetId = +$("#prereq-target").value;
  let root;
  if (rootType === "COURSE") {
    root = { node_type: "COURSE", course_id: prereqChildren[0]?.course_id || targetId, children: [] };
  } else {
    root = {
      node_type: rootType,
      children: prereqChildren.map((ch) => ({ node_type: "COURSE", course_id: ch.course_id, children: [] })),
    };
  }
  await api(`/api/admin/courses/${targetId}/prerequisites`, {
    method: "PUT",
    admin: true,
    body: JSON.stringify({ target_course_id: targetId, root }),
  });
  alert("Prerequisites saved.");
};

async function loadOfferings() {
  const rows = await api("/api/admin/offerings");
  $("#offerings-table tbody").innerHTML = rows
    .map(
      (o) =>
        `<tr><td>${o.course?.code || o.course_id}</td><td>${o.year}</td><td>${o.semester}</td>
      <td><button data-del-off="${o.id}">Delete</button></td></tr>`
    )
    .join("");
  $("#offerings-table").querySelectorAll("[data-del-off]").forEach((btn) => {
    btn.onclick = async () => {
      await api(`/api/admin/offerings/${btn.dataset.delOff}`, { method: "DELETE", admin: true });
      loadOfferings();
    };
  });
}

$("#offering-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  await api("/api/admin/offerings", {
    method: "POST",
    admin: true,
    body: JSON.stringify({
      course_id: +$("#offering-course").value,
      year: +fd.get("year"),
      semester: +fd.get("semester"),
    }),
  });
  loadOfferings();
};

$("#seed-db").onclick = async () => {
  const r = await api("/api/admin/seed", { method: "POST", admin: true });
  alert(JSON.stringify(r));
  init();
  loadAdmin();
};

$("#export-db").onclick = async () => {
  const data = await api("/api/admin/export", { admin: true });
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "studyplanner-backup.json";
  a.click();
};

$("#import-file").onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const text = await file.text();
  await api("/api/admin/import", { method: "POST", admin: true, body: text });
  alert("Import complete.");
  init();
  loadAdmin();
};

init().catch((err) => {
  document.body.insertAdjacentHTML(
    "beforeend",
    `<p style="color:#f55;padding:1rem">Failed to connect to API. Run ./scripts/start.sh — ${err.message}</p>`
  );
});
