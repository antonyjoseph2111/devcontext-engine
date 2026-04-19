let activeProjectId = null;

const $ = (id) => document.getElementById(id);

const state = {
  projects: [],
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || response.statusText);
  }
  return response.json();
}

function item(title, detail = "") {
  const node = document.createElement("div");
  node.className = "item";
  node.innerHTML = `<strong></strong><small></small>`;
  node.querySelector("strong").textContent = title;
  node.querySelector("small").textContent = detail;
  return node;
}

function setStack(id, items, emptyText) {
  const root = $(id);
  root.innerHTML = "";
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = emptyText;
    root.appendChild(empty);
    return;
  }
  items.forEach((node) => root.appendChild(node));
}

async function loadProjects() {
  state.projects = await api("/api/projects");
  renderProjects();
  if (!activeProjectId && state.projects.length) {
    activeProjectId = state.projects[0].id;
    renderProjects();
    await refreshMemoryLists();
  }
}

async function loadRuntime() {
  const runtime = await api("/api/runtime");
  $("project-root").value = runtime.default_root;
}

function renderProjects() {
  const root = $("projects");
  root.innerHTML = "";
  if (!state.projects.length) {
    root.innerHTML = `<p class="empty">No projects yet.</p>`;
    return;
  }
  state.projects.forEach((project) => {
    const button = document.createElement("button");
    button.className = `project ${project.id === activeProjectId ? "active" : ""}`;
    button.type = "button";
    button.innerHTML = `<strong></strong><small></small>`;
    button.querySelector("strong").textContent = project.name;
    button.querySelector("small").textContent = project.root_path;
    button.addEventListener("click", async () => {
      activeProjectId = project.id;
      renderProjects();
      await refreshMemoryLists();
    });
    root.appendChild(button);
  });
}

async function refreshMemoryLists() {
  if (!activeProjectId) return;
  const [decisions, entities, events] = await Promise.all([
    api(`/api/projects/${activeProjectId}/decisions`),
    api(`/api/projects/${activeProjectId}/entities`),
    api(`/api/projects/${activeProjectId}/events`),
  ]);
  renderDecisions(decisions);
  setStack(
    "entities",
    entities.slice(0, 12).map((entity) => item(entity.name, `${entity.type} · ${entity.file_path || "project memory"}`)),
    "No entities indexed yet."
  );
  setStack(
    "events",
    events.slice(0, 10).map((event) => item(event.event_type, event.description)),
    "No memory events yet."
  );
}

function renderDecisions(decisions) {
  setStack(
    "decisions",
    decisions.slice(0, 8).map((decision) => item(decision.title, decision.reason)),
    "No decisions logged yet."
  );
}

$("project-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    name: $("project-name").value,
    root_path: $("project-root").value,
  };
  const project = await api("/api/projects", { method: "POST", body: JSON.stringify(payload) });
  activeProjectId = project.id;
  await loadProjects();
});

$("ingest-button").addEventListener("click", async () => {
  if (!activeProjectId) {
    alert("Create or select a project first.");
    return;
  }
  $("ingest-button").textContent = "Ingesting...";
  try {
    const result = await api(`/api/projects/${activeProjectId}/ingest`, {
      method: "POST",
      body: JSON.stringify({ force: false }),
    });
    $("summary").textContent = `Indexed ${result.scanned_files} files, skipped ${result.skipped_files}, and remembered ${result.entities_upserted} entities.`;
    await refreshMemoryLists();
  } finally {
    $("ingest-button").textContent = "Ingest codebase";
  }
});

$("query-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!activeProjectId) {
    alert("Create or select a project first.");
    return;
  }
  const result = await api(`/api/projects/${activeProjectId}/query`, {
    method: "POST",
    body: JSON.stringify({ query: $("query").value, max_context_items: 12 }),
  });
  $("intent-pill").textContent = result.intent.replaceAll("_", " ");
  $("summary").textContent = result.summary;
  $("brief").textContent = result.prompt_brief;
  setStack(
    "files",
    result.relevant_files.map((file) => item(file.path, `${file.score} · ${file.reason}`)),
    "No relevant files yet."
  );
  setStack(
    "entities",
    result.entities.map((entity) => item(entity.name, `${entity.type} · ${entity.summary}`)),
    "No relevant entities yet."
  );
  renderDecisions(result.decisions);
});

$("decision-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!activeProjectId) {
    alert("Create or select a project first.");
    return;
  }
  await api(`/api/projects/${activeProjectId}/decisions`, {
    method: "POST",
    body: JSON.stringify({
      title: $("decision-title").value,
      reason: $("decision-reason").value,
      alternatives: [],
      related_entities: [],
      status: "active",
    }),
  });
  $("decision-title").value = "";
  $("decision-reason").value = "";
  await refreshMemoryLists();
});

Promise.all([loadRuntime(), loadProjects()]).catch((error) => {
  $("summary").textContent = error.message;
});
