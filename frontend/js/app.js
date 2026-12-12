const API = "/api";

function nav(active) {
  return `
  <aside class="sidebar" id="sidebar">
    <a class="brand" href="index.html"><div class="brand-mark">AI</div><span class="brand-name">ResumeAI</span></a>
    <nav>
      <a class="nav-link ${active==='dashboard'?'active':''}" href="dashboard.html"><span>⌂</span><b class="nav-label">Dashboard</b></a>
      <a class="nav-link ${active==='upload'?'active':''}" href="upload.html"><span>↥</span><b class="nav-label">Resume Upload</b></a>
      <a class="nav-link ${active==='analysis'?'active':''}" href="analysis.html"><span>◫</span><b class="nav-label">Analysis</b></a>
      <a class="nav-link ${active==='ats'?'active':''}" href="ats.html"><span>◎</span><b class="nav-label">ATS Score</b></a>
      <a class="nav-link ${active==='match'?'active':''}" href="job_match.html"><span>⌁</span><b class="nav-label">Job Matching</b></a>
      <a class="nav-link ${active==='skills'?'active':''}" href="skill_gap.html"><span>⌘</span><b class="nav-label">Skill Gap</b></a>
      <a class="nav-link ${active==='career'?'active':''}" href="career.html"><span>◇</span><b class="nav-label">Career Paths</b></a>
      <a class="nav-link ${active==='interview'?'active':''}" href="interview.html"><span>◉</span><b class="nav-label">Interview Prep</b></a>
      <a class="nav-link ${active==='history'?'active':''}" href="history.html"><span>↻</span><b class="nav-label">History</b></a>
    </nav>
  </aside>`;
}

function shell(title, active, content) {
  document.getElementById("app").innerHTML = `
    <div class="app-shell">${nav(active)}
      <main class="main">
        <header class="topbar">
          <div style="display:flex;align-items:center;gap:10px"><button class="mobile-toggle" id="menuBtn">☰</button><div class="page-title">${title}</div></div>
          <a class="btn btn-primary" href="upload.html">+ Analyze Resume</a>
        </header>
        <div class="content">${content}</div>
      </main>
    </div>`;
  document.getElementById("menuBtn")?.addEventListener("click",()=>document.getElementById("sidebar").classList.toggle("open"));
}

function getAnalysisId() {
  return sessionStorage.getItem("analysisId");
}

function setAnalysisId(id) {
  sessionStorage.setItem("analysisId", String(id));
}

async function api(path, options={}) {
  const response = await fetch(API + path, options);
  let data;
  try { data = await response.json(); } catch (_) { data = null; }
  if (!response.ok) throw new Error(data?.detail || `Request failed (${response.status})`);
  return data;
}

function toast(message, error=false) {
  const el=document.createElement("div");
  el.className="toast"+(error?" error":"");
  el.textContent=message;
  document.body.appendChild(el);
  setTimeout(()=>el.remove(),3800);
}

function tags(items, green=false) {
  if (!items?.length) return `<span class="muted">None detected</span>`;
  return items.map(item=>`<span class="tag ${green?'green':''}">${escapeHtml(item)}</span>`).join("");
}

function escapeHtml(value) {
  const div=document.createElement("div");
  div.textContent=value ?? "";
  return div.innerHTML;
}
