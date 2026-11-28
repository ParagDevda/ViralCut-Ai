import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  AlertCircle, ArrowDownToLine, ArrowLeft, ArrowRight, BadgeCheck, Captions, Check,
  CheckCircle2, ChevronDown, Clapperboard, Clock3, FileVideo2, Film, FolderOpen,
  Gauge, LoaderCircle, Plus, Scissors, Settings2, Sparkles, ThumbsDown,
  ThumbsUp, Upload, Youtube,
} from 'lucide-react'
import { api, formatDate, formatTime, type Branding, type Capabilities, type Clip, type Dashboard, type Project } from './api'

type Page = 'dashboard' | 'new' | 'project' | 'branding'
const categories = [
  'Motivation and self-improvement', 'Podcasts and interviews', 'Business and finance',
  'Technology and AI', 'Education and tutorials', 'Entertainment', 'General conversations',
]
const platforms = ['YouTube Shorts', 'Instagram Reels', 'TikTok', 'Multiple']
const stages = ['Video acquisition', 'Speech transcription', 'Moment selection', 'Rendering', 'Metadata']

function statusTone(status: string) {
  if (status === 'completed') return 'status-complete'
  if (status === 'failed') return 'status-failed'
  if (status === 'processing' || status === 'queued') return 'status-active'
  return 'status-ready'
}

function App() {
  const [page, setPage] = useState<Page>('dashboard')
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [selected, setSelected] = useState<Project | null>(null)
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)
  const [branding, setBranding] = useState<Branding | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const refresh = useCallback(async () => {
    try {
      const [nextDashboard, nextProjects, nextCapabilities] = await Promise.all([
        api.dashboard(), api.projects(), api.capabilities(),
      ])
      setDashboard(nextDashboard)
      setProjects(nextProjects)
      setCapabilities(nextCapabilities)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not connect to the API.')
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  const openProject = useCallback(async (id: string) => {
    setError('')
    setPage('project')
    try { setSelected(await api.project(id)) }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load project.') }
  }, [])

  useEffect(() => {
    if (!selected || !['queued', 'processing'].includes(selected.status)) return
    const timer = window.setInterval(async () => {
      try {
        const next = await api.project(selected.id)
        setSelected(next)
        await refresh()
      } catch { /* keep the last observed job state visible */ }
    }, 2500)
    return () => window.clearInterval(timer)
  }, [selected?.id, selected?.status, refresh])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 3200)
    return () => window.clearTimeout(timer)
  }, [toast])

  async function handleCreated(project: Project) {
    setBusy(true)
    setError('')
    try {
      await api.process(project.id)
      setToast('Project created. Processing has started.')
      await openProject(project.id)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start processing.')
      setSelected(project)
      setPage('project')
    } finally { setBusy(false) }
  }

  async function handleReview(clip: Clip, approved: boolean) {
    if (!selected) return
    try {
      const saved = await api.review(clip.id, approved)
      setSelected({ ...selected, clips: selected.clips?.map(item => item.id === saved.id ? saved : item) })
      setToast(approved ? 'Clip approved for export.' : 'Clip marked for rejection.')
      await refresh()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not save your review.') }
  }

  async function handleRegenerate() {
    if (!selected) return
    const authorize = selected.engine === 'reap'
      ? window.confirm('This will send the source to Reap again and may consume Reap plan credits. Continue?')
      : false
    if (selected.engine === 'reap' && !authorize) return
    setBusy(true)
    try {
      const project = await api.regenerate(selected.id, authorize)
      await openProject(project.id)
      await refresh()
      setToast('A new run has started.')
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not regenerate clips.') }
    finally { setBusy(false) }
  }

  async function showBranding() {
    setError('')
    try { setBranding(await api.branding()); setPage('branding') }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load branding settings.') }
  }

  async function saveBranding(next: Branding) {
    setBusy(true)
    try {
      setBranding(await api.saveBranding(next))
      setToast('Brand settings saved.')
      setPage('dashboard')
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not save brand settings.') }
    finally { setBusy(false) }
  }

  const activeCount = useMemo(() => projects.filter(p => ['queued', 'processing'].includes(p.status)).length, [projects])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="brand-lockup" onClick={() => setPage('dashboard')}>
          <span className="brand-mark"><Scissors size={20} strokeWidth={2.5} /></span>
          <span><strong>viralcut</strong><small>AI STUDIO</small></span>
        </button>
        <div className="workspace-switch"><span className="workspace-avatar">V</span><span className="workspace-name">My workspace<small>Personal studio</small></span><ChevronDown size={15} /></div>
        <div className="side-label">WORKSPACE</div>
        <nav className="side-nav">
          <button className={page === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('dashboard')}><Gauge size={17} />Overview</button>
          <button className={page === 'new' ? 'nav-item selected' : 'nav-item'} onClick={() => { setError(''); setPage('new') }}><Plus size={17} />New project</button>
          <button className={page === 'branding' ? 'nav-item selected' : 'nav-item'} onClick={() => void showBranding()}><Settings2 size={17} />Brand settings</button>
        </nav>
        <div className="side-divider" />
        <div className="side-label side-label-row">RECENT PROJECTS <span>{projects.length}</span></div>
        <div className="side-projects">
          {projects.slice(0, 7).map(project => (
            <button key={project.id} className={`side-project ${selected?.id === project.id ? 'active' : ''}`} onClick={() => void openProject(project.id)}>
              <span className="side-project-icon"><FileVideo2 size={15} /></span><span className="side-project-text">{project.name}<small>{project.status === 'completed' ? `${project.clips_generated ?? project.clips?.length ?? 0} clips` : project.stage}</small></span>
              <i className={`status-dot ${statusTone(project.status)}`} />
            </button>
          ))}
          {projects.length === 0 && <p className="side-empty">Your projects will appear here.</p>}
        </div>
        <div className="sidebar-bottom">
          <div className="local-card"><span className="local-dot" /><div><strong>{activeCount ? `${activeCount} job${activeCount > 1 ? 's' : ''} running` : 'Local studio ready'}</strong><small>{capabilities?.local_transcription_available ? `Whisper ${capabilities.local_transcription_model} available` : 'Local transcription not installed'}</small></div></div>
          <div className="account-row"><span className="account-avatar">P</span><span>Parag Devda<small>Local account</small></span><ChevronDown size={15} /></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{page === 'dashboard' ? 'Overview' : page === 'new' ? 'New project' : page === 'branding' ? 'Brand settings' : selected?.name ?? 'Project'}</strong></div>
          <div className="topbar-right"><span className="connection-pill"><span />API connected</span><button className="help-button" aria-label="Refresh dashboard" title="Refresh data" onClick={() => void refresh()}>↻</button></div>
        </header>

        <div className="content-wrap">
          {error && <div className="alert alert-error"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss">×</button></div>}
          {page === 'dashboard' && <DashboardView dashboard={dashboard} projects={projects} onNew={() => { setError(''); setPage('new') }} onOpen={openProject} />}
          {page === 'new' && <NewProjectView capabilities={capabilities} busy={busy} onSubmit={handleCreated} />}
          {page === 'project' && selected && <ProjectView project={selected} busy={busy} onBack={() => setPage('dashboard')} onReview={handleReview} onRegenerate={handleRegenerate} />}
          {page === 'project' && !selected && <div className="loading-state"><LoaderCircle className="spin" />Loading project…</div>}
          {page === 'branding' && branding && <BrandingView initial={branding} busy={busy} onCancel={() => setPage('dashboard')} onSave={saveBranding} />}
        </div>
      </main>
      {toast && <div className="toast"><CheckCircle2 size={18} />{toast}</div>}
    </div>
  )
}

function DashboardView({ dashboard, projects, onNew, onOpen }: {
  dashboard: Dashboard | null; projects: Project[]; onNew: () => void; onOpen: (id: string) => void
}) {
  const cards = [
    { label: 'TOTAL PROJECTS', value: dashboard?.total_projects ?? 0, icon: FolderOpen, color: 'violet' },
    { label: 'VIDEOS PROCESSED', value: dashboard?.videos_processed ?? 0, icon: Film, color: 'blue' },
    { label: 'CLIPS GENERATED', value: dashboard?.clips_generated ?? 0, icon: Scissors, color: 'orange' },
    { label: 'IN PROGRESS', value: projects.filter(p => ['processing', 'queued'].includes(p.status)).length, icon: Clock3, color: 'green' },
  ]
  return <>
    <section className="welcome-row"><div><div className="eyebrow"><Sparkles size={14} /> YOUR CREATIVE WORKSPACE</div><h1>Make every moment <em>count.</em></h1><p>Turn long-form conversations into short-form stories worth watching.</p></div><button className="primary-button" onClick={onNew}><Plus size={17} />Create a project</button></section>
    <section className="stat-grid">
      {cards.map(({ label, value, icon: Icon, color }) => <div className="stat-card" key={label}><div className={`stat-icon ${color}`}><Icon size={18} /></div><div className="stat-copy"><span>{label}</span><strong>{value}</strong><small>{label === 'IN PROGRESS' ? 'Real-time job status' : 'Across your workspace'}</small></div></div>)}
    </section>
    <section className="feature-strip"><div className="feature-glyph"><Clapperboard size={20} /></div><div><strong>Your next great clip starts with context.</strong><p>Upload a video, choose what matters, then review each moment before it leaves your studio.</p></div><button onClick={onNew}>Start clipping <ArrowRight size={15} /></button><div className="feature-orb" /></section>
    <section className="project-section">
      <div className="section-heading"><div><span className="eyebrow">YOUR LIBRARY</span><h2>Recent projects <span>{projects.length}</span></h2></div><button className="text-button" onClick={onNew}>New project <Plus size={15} /></button></div>
      {projects.length ? <div className="project-table"><div className="table-head"><span>PROJECT</span><span>SOURCE</span><span>CLIPS</span><span>STATUS</span><span>CREATED</span><span /></div>
        {projects.map(project => <button className="project-row" key={project.id} onClick={() => onOpen(project.id)}><span className="project-name-cell"><span className="project-thumb"><FileVideo2 size={18} /></span><span><strong>{project.name}</strong><small>{project.category}</small></span></span><span className="muted-cell">{project.original_name ?? (project.source_type === 'youtube' ? 'YouTube link' : 'Video upload')}</span><span className="clip-count">{project.clips_generated ?? project.clips?.length ?? '—'}</span><span><i className={`status-badge ${statusTone(project.status)}`}><i />{project.status}</i></span><span className="muted-cell">{formatDate(project.created_at)}</span><ArrowRight className="row-arrow" size={16} /></button>)}
      </div> : <div className="empty-state"><div className="empty-art"><div className="empty-video"><Film size={32} /></div><span className="spark spark-one">✦</span><span className="spark spark-two">✦</span><span className="empty-orbit" /></div><h3>Your studio is ready</h3><p>Start with a podcast, interview, lesson, or any authorized video.</p><button className="primary-button" onClick={onNew}><Plus size={16} />Create your first project</button></div>}
    </section>
    <div className="dashboard-foot"><span><span className="tiny-green" /> Files stay on this device in local mode</span><span>Publishing is disabled — review and download only</span></div>
  </>
}

function NewProjectView({ capabilities, busy, onSubmit }: { capabilities: Capabilities | null; busy: boolean; onSubmit: (project: Project) => void }) {
  const [name, setName] = useState('')
  const [category, setCategory] = useState(categories[1])
  const [platform, setPlatform] = useState(platforms[0])
  const [clipCount, setClipCount] = useState(5)
  const [minDuration, setMinDuration] = useState(30)
  const [maxDuration, setMaxDuration] = useState(60)
  const [language, setLanguage] = useState('auto')
  const [captionStyle, setCaptionStyle] = useState('bold')
  const [sourceKind, setSourceKind] = useState<'upload' | 'url'>('upload')
  const [sourceUrl, setSourceUrl] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [engine, setEngine] = useState<'local' | 'reap'>('local')
  const [externalConsent, setExternalConsent] = useState(false)
  const [formError, setFormError] = useState('')
  const [dragging, setDragging] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setFormError('')
    if (!name.trim()) return setFormError('Give your project a name to continue.')
    if (minDuration > maxDuration) return setFormError('Minimum duration must not exceed maximum duration.')
    if (sourceKind === 'upload' && !file) return setFormError('Choose a video file to upload.')
    if (sourceKind === 'url' && !sourceUrl.trim()) return setFormError('Paste a YouTube video URL.')
    if (engine === 'reap' && !externalConsent) return setFormError('Confirm external processing and possible Reap credit use.')
    const data = new FormData()
    data.set('name', name.trim())
    data.set('category', category)
    data.set('target_platform', platform)
    data.set('clip_count', String(clipCount))
    data.set('min_duration', String(minDuration))
    data.set('max_duration', String(maxDuration))
    data.set('subtitle_language', language)
    data.set('caption_style', captionStyle)
    data.set('engine', engine)
    data.set('authorize_external_processing', String(externalConsent))
    if (sourceKind === 'url') data.set('source_url', sourceUrl.trim())
    if (sourceKind === 'upload' && file) data.set('file', file)
    try { onSubmit(await api.createProject(data)) }
    catch (err) { setFormError(err instanceof Error ? err.message : 'Could not create the project.') }
  }

  return <>
    <div className="page-title-row"><div><button className="back-link" onClick={() => window.history.length > 1 ? window.history.back() : undefined}><ArrowLeft size={15} /> New project</button><h1>Set up your next clip batch</h1><p>Choose a source and tell us what a good moment looks like.</p></div><div className="step-chip"><span>01</span> PROJECT SETTINGS <span className="step-line" /> <span className="step-dim">02</span> PROCESS & REVIEW</div></div>
    <form onSubmit={submit} className="new-project-layout">
      <div className="form-main">
        <section className="form-card source-card"><div className="form-card-heading"><span className="number-badge">1</span><div><h2>Start with a video</h2><p>Use a local file or an authorized public YouTube source.</p></div></div>
          <div className="source-tabs"><button type="button" className={sourceKind === 'upload' ? 'source-tab active' : 'source-tab'} onClick={() => { setSourceKind('upload'); setFile(null) }}><Upload size={16} />Upload video</button><button type="button" className={sourceKind === 'url' ? 'source-tab active' : 'source-tab'} onClick={() => { setSourceKind('url'); setFile(null); setEngine('reap') }}><Youtube size={17} />YouTube URL <span className="tab-reap">REAP</span></button></div>
          {sourceKind === 'upload' ? <label className={`upload-zone ${dragging ? 'dragging' : ''}`} onDragOver={e => { e.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={e => { e.preventDefault(); setDragging(false); const dropped = e.dataTransfer.files[0]; if (dropped) setFile(dropped) }}>
            <input type="file" accept="video/*,.mp4,.mov,.mkv,.webm,.avi,.m4v,.mpeg,.mpg" onChange={e => setFile(e.target.files?.[0] ?? null)} />
            <span className="upload-icon"><Upload size={21} /></span><strong>{file ? file.name : 'Drop your video here, or browse'}</strong><span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB · ${file.type || 'video file'}` : 'MP4, MOV, MKV, WebM, AVI · up to 5 GB'}</span>{file && <button className="remove-file" type="button" onClick={e => { e.preventDefault(); e.stopPropagation(); setFile(null) }}>Remove file</button>}
          </label> : <div className="url-input-wrap"><span className="youtube-icon"><Youtube size={19} /></span><input type="url" placeholder="https://www.youtube.com/watch?v=…" value={sourceUrl} onChange={e => setSourceUrl(e.target.value)} /><span className="url-safe">YouTube</span></div>}
          <div className="privacy-note"><CheckCircle2 size={14} /><span>{engine === 'local' ? 'Local mode keeps your source video on this device.' : 'Reap receives your source video for processing only after you authorize this project.'}</span></div>
        </section>

        <section className="form-card"><div className="form-card-heading"><span className="number-badge">2</span><div><h2>Project details</h2><p>These details help keep your clips organized.</p></div></div>
          <label className="field-label">PROJECT NAME<input required maxLength={100} placeholder="e.g. Founder podcast — episode 12" value={name} onChange={e => setName(e.target.value)} /></label>
          <div className="field-grid"><label className="field-label">CONTENT CATEGORY<select value={category} onChange={e => setCategory(e.target.value)}>{categories.map(item => <option key={item}>{item}</option>)}</select></label><label className="field-label">TARGET PLATFORM<select value={platform} onChange={e => setPlatform(e.target.value)}>{platforms.map(item => <option key={item}>{item}</option>)}</select></label></div>
        </section>

        <section className="form-card"><div className="form-card-heading"><span className="number-badge">3</span><div><h2>Clip preferences</h2><p>Set the target length and caption language.</p></div></div>
          <div className="clip-count-row"><div><label className="field-label">NUMBER OF CLIPS</label><span className="field-hint">We’ll create up to this many distinct moments.</span></div><div className="stepper"><button type="button" onClick={() => setClipCount(Math.max(1, clipCount - 1))}>−</button><strong>{clipCount}</strong><button type="button" onClick={() => setClipCount(Math.min(10, clipCount + 1))}>+</button></div></div>
          <div className="range-section"><div className="range-head"><span className="field-label">DURATION RANGE</span><span className="range-value"><b>{minDuration}s</b><i>to</i><b>{maxDuration}s</b></span></div><div className="range-controls"><label>Minimum<input type="range" min="10" max="120" step="5" value={minDuration} onChange={e => { const n = Number(e.target.value); setMinDuration(n); if (n > maxDuration) setMaxDuration(n) }} /></label><label>Maximum<input type="range" min="15" max="180" step="5" value={maxDuration} onChange={e => { const n = Number(e.target.value); setMaxDuration(n); if (n < minDuration) setMinDuration(n) }} /></label></div></div>
          <div className="field-grid"><label className="field-label">SUBTITLE LANGUAGE<select value={language} onChange={e => setLanguage(e.target.value)}><option value="auto">Auto-detect</option><option value="en">English</option><option value="hi">Hindi</option></select></label><label className="field-label">CAPTION STYLE<select value={captionStyle} onChange={e => setCaptionStyle(e.target.value)}><option value="bold">Bold highlight</option><option value="clean">Clean subtitle</option><option value="highlight">High contrast box</option></select></label></div>
        </section>

        <section className="form-card"><div className="form-card-heading"><span className="number-badge">4</span><div><h2>Processing engine</h2><p>Choose where the video is analyzed and rendered.</p></div></div>
          <div className="engine-options"><button type="button" className={`engine-choice ${engine === 'local' ? 'chosen' : ''}`} onClick={() => setEngine('local')}><span className="engine-choice-icon local"><Clapperboard size={17} /></span><span><strong>Local processing</strong><small>FFmpeg + local speech model. No video upload to a third party.</small></span><i className="radio-dot" /></button><button type="button" className={`engine-choice ${engine === 'reap' ? 'chosen' : ''}`} onClick={() => setEngine('reap')}><span className="engine-choice-icon reap"><Sparkles size={17} /></span><span><strong>Reap AI</strong><small>AI clip selection, captions and speaker-aware reframing.</small></span><i className="radio-dot" /></button></div>
          {engine === 'local' && !capabilities?.local_transcription_available && <div className="notice notice-warn"><AlertCircle size={16} /><span>Local transcription requires the optional AI dependencies. Install with <code>pip install -r backend/requirements-ai.txt</code>. The Whisper model downloads locally on the first job.</span></div>}
          {engine === 'reap' && <div className="reap-authorize"><div className="notice notice-info"><Sparkles size={16} /><span>The backend requires a Reap API key in <code>.env</code>. Codex MCP OAuth and API-key access are separate. Reap’s API may require an active plan and can consume media credits.</span></div><label className="consent-check"><input type="checkbox" checked={externalConsent} onChange={e => setExternalConsent(e.target.checked)} /><span>I authorize sending this source video to Reap for processing and understand it may use plan or media credits.</span></label>{!capabilities?.reap_api_configured && <a className="inline-link" href="https://docs.reap.video/api-reference/2_authentication" target="_blank" rel="noreferrer">How to create a Reap API key <ArrowRight size={13} /></a>}</div>}
        </section>
      </div>
      <aside className="form-summary"><div className="summary-sticky"><div className="summary-art"><span className="summary-orb" /><div className="summary-phone"><div className="phone-video"><div className="phone-shape" /><span className="phone-play">▶</span><div className="phone-caption">MAKE IT<br /><b>COUNT.</b></div></div><div className="phone-bar"><i /><i /><i /></div></div><span className="summary-star star-a">✦</span><span className="summary-star star-b">✦</span></div><div className="summary-copy"><span className="eyebrow">PROJECT SUMMARY</span><h3>{name || 'Your next project'}</h3><p>{category} · {platform}</p></div><div className="summary-divider" /><div className="summary-stat-row"><span>Clip batch</span><strong>{clipCount} clips <i>·</i> {minDuration}–{maxDuration}s</strong></div><div className="summary-stat-row"><span>Captions</span><strong>{language === 'auto' ? 'Auto-detect' : language === 'hi' ? 'Hindi' : 'English'} · {captionStyle}</strong></div><div className="summary-stat-row"><span>Engine</span><strong>{engine === 'local' ? 'Local' : 'Reap AI'}</strong></div><div className="summary-callout"><BadgeCheck size={16} /><span>Every clip is ready for your review. Publishing stays in your hands.</span></div>{formError && <div className="form-error"><AlertCircle size={15} />{formError}</div>}<button className="primary-button submit-project" disabled={busy || (engine === 'local' && !capabilities?.local_transcription_available) || (engine === 'reap' && !capabilities?.reap_api_configured)} type="submit">{busy ? <LoaderCircle className="spin" size={17} /> : <Sparkles size={17} />}{busy ? 'Starting project…' : 'Create and analyze'}<ArrowRight size={16} /></button><small className="submit-foot">{engine === 'reap' ? 'External processing is consent-gated.' : 'Your media stays in this project folder.'}</small></div></aside>
    </form>
  </>
}

function ProjectView({ project, busy, onBack, onReview, onRegenerate }: {
  project: Project; busy: boolean; onBack: () => void; onReview: (clip: Clip, approved: boolean) => void; onRegenerate: () => void
}) {
  const clips = project.clips ?? []
  const busyState = ['processing', 'queued'].includes(project.status)
  return <>
    <div className="project-detail-head"><div><button className="back-link" onClick={onBack}><ArrowLeft size={15} /> All projects</button><div className="project-heading-inline"><span className="project-heading-icon"><FileVideo2 size={21} /></span><div><h1>{project.name}</h1><p>{project.category} <span>·</span> {project.target_platform} <span>·</span> Created {formatDate(project.created_at)}</p></div></div></div><div className="project-head-actions">{project.report_url && <a className="secondary-button" href={project.report_url}><ArrowDownToLine size={15} /> Report</a>}{project.status === 'completed' && <button className="secondary-button" disabled={busy} onClick={onRegenerate}><Sparkles size={15} /> Regenerate</button>}</div></div>
    <div className="job-summary-card"><div className="job-status-line"><div className={`job-badge ${statusTone(project.status)}`}>{busyState ? <LoaderCircle className="spin" size={15} /> : project.status === 'completed' ? <CheckCircle2 size={15} /> : <AlertCircle size={15} />}<strong>{project.status === 'completed' ? 'Processing complete' : project.status === 'failed' ? 'Processing failed' : project.status === 'ready' ? 'Ready to process' : project.status === 'queued' ? 'Queued' : 'Processing'}</strong></div><span className="engine-tag">{project.engine === 'reap' ? <Sparkles size={13} /> : <Clapperboard size={13} />}{project.engine === 'reap' ? 'Reap AI' : 'Local engine'}</span><span className="job-source">{project.original_name ?? (project.source_url ? 'YouTube source' : 'Video upload')}</span><span className="job-duration"><Clock3 size={14} />{project.duration_seconds ? `${Math.round(project.duration_seconds / 60)} min source` : `${project.min_duration}–${project.max_duration}s clips`}</span></div>
      {busyState ? <div className="progress-content"><div className="progress-track"><span style={{ width: project.progress == null ? '38%' : `${Math.max(project.progress, 5)}%` }} className={project.progress == null ? 'indeterminate' : ''} /></div><div className="progress-meta"><span>{project.stage}</span><span>{project.progress == null ? 'Waiting on Reap job status' : `${project.progress}%`}</span></div><div className="stage-list">{stages.map((stage, index) => { const active = project.stage.toLowerCase().includes(stage.split(' ')[0].toLowerCase()) || (stage === 'Moment selection' && project.stage.toLowerCase().includes('selection')); const completed = project.progress != null && project.progress >= [12, 30, 50, 92, 99][index]; return <div key={stage} className={`stage-item ${active ? 'active' : ''} ${completed ? 'done' : ''}`}><span>{completed ? <Check size={12} /> : index + 1}</span>{stage}</div> })}</div></div> : project.status === 'failed' ? <div className="job-error"><AlertCircle size={16} />{project.error || 'Processing stopped. Review the error and retry.'}</div> : <div className="progress-meta complete-meta"><span>{project.status === 'completed' ? `${clips.length} clips are ready to review` : project.stage}</span><span>{project.status === 'completed' ? 'Ready for your review' : 'Start processing from a new project.'}</span></div>}
    </div>
    {project.status === 'completed' && <div className="review-callout"><span className="review-callout-icon"><BadgeCheck size={18} /></span><span><strong>Review each moment before you download.</strong><small>Check the context, captions and metadata. Approve clips you want to keep.</small></span><span className="review-counter">{clips.filter(c => c.approved).length} / {clips.length} approved</span></div>}
    {clips.length > 0 ? <section className="clips-section"><div className="section-heading clips-heading"><div><span className="eyebrow">YOUR SELECTED MOMENTS</span><h2>Clip review <span>{clips.length}</span></h2></div><span className="score-disclaimer">Scores are editorial estimates, not predictions of virality.</span></div><div className="clip-grid">{clips.map((clip, index) => <ClipCard key={clip.id} clip={clip} index={index} onReview={onReview} />)}</div></section> : project.status === 'completed' ? <div className="empty-state compact"><div className="empty-icon-round"><Captions size={24} /></div><h3>No clips were returned</h3><p>Try a new run with different clip settings.</p></div> : null}
  </>
}

function ClipCard({ clip, index, onReview }: { clip: Clip; index: number; onReview: (clip: Clip, approved: boolean) => void }) {
  const [title, setTitle] = useState(clip.recommended_title)
  const stateClass = clip.approved === true ? 'approved' : clip.approved === false ? 'rejected' : ''
  return <article className={`clip-card ${stateClass}`}>
    <div className="clip-video-wrap">{clip.video_url ? <video controls preload="metadata" src={clip.video_url} /> : <div className="clip-video-placeholder"><Film size={28} /><span>Clip preview unavailable</span></div>}<span className="clip-index">CLIP {String(index + 1).padStart(2, '0')}</span><span className="clip-score" title={clip.score_type ?? 'Editorial estimate'}><Sparkles size={12} />{clip.engagement_score ? `${clip.engagement_score.toFixed(1)}` : '—'}<small>/10</small></span></div>
    <div className="clip-card-content"><div className="clip-time-line"><span><Clock3 size={13} />{formatTime(clip.start_seconds)} – {formatTime(clip.end_seconds)}</span><span>{Math.round(clip.duration)} sec</span></div><label className="field-label title-edit">RECOMMENDED TITLE<select aria-label="Choose title" value={title} onChange={e => setTitle(e.target.value)}>{clip.title_options.map((option, optionIndex) => <option key={`${option}-${optionIndex}`} value={option}>{option}</option>)}</select></label><p className="clip-description">{clip.description || clip.summary}</p><div className="clip-hook"><span>OPENING HOOK</span><p>{clip.hook || clip.summary}</p></div><div className="hashtags">{clip.hashtags.slice(0, 5).map(tag => <span key={tag}>{tag}</span>)}</div><div className="clip-footer"><div className="review-actions"><button className={clip.approved === true ? 'review-btn approve active' : 'review-btn approve'} onClick={() => onReview(clip, true)}><ThumbsUp size={14} />Approve</button><button className={clip.approved === false ? 'review-btn reject active' : 'review-btn reject'} onClick={() => onReview(clip, false)}><ThumbsDown size={14} />Reject</button></div><div className="download-actions">{clip.caption_url && <a href={clip.caption_url} title="Download captions" className="download-icon"><Captions size={16} /></a>}{clip.download_url && <a href={clip.download_url} download className="download-icon" title="Download clip"><ArrowDownToLine size={16} /></a>}</div></div></div>
  </article>
}

function BrandingView({ initial, busy, onCancel, onSave }: { initial: Branding; busy: boolean; onCancel: () => void; onSave: (value: Branding) => void }) {
  const [value, setValue] = useState(initial)
  const set = (key: keyof Branding, next: string) => setValue(current => ({ ...current, [key]: next }))
  return <><div className="page-title-row"><div><button className="back-link" onClick={onCancel}><ArrowLeft size={15} /> Settings</button><h1>Make the clips feel like yours.</h1><p>Set your caption colors and brand identifiers. They can be changed at any time.</p></div></div><div className="branding-layout"><div className="form-card branding-form"><div className="form-card-heading"><span className="number-badge"><Settings2 size={16} /></span><div><h2>Brand identity</h2><p>Applied to local captions where supported.</p></div></div><label className="field-label">BRAND NAME<input maxLength={80} value={value.brand_name} onChange={e => set('brand_name', e.target.value)} placeholder="Your brand name" /></label><label className="field-label">CAPTION FONT<input maxLength={80} value={value.caption_font} onChange={e => set('caption_font', e.target.value)} placeholder="Arial" /></label><div className="color-fields"><label className="field-label">CAPTION COLOR<span className="color-input"><input type="color" value={value.caption_color} onChange={e => set('caption_color', e.target.value)} /><input value={value.caption_color} onChange={e => set('caption_color', e.target.value)} /></span></label><label className="field-label">HIGHLIGHT COLOR<span className="color-input"><input type="color" value={value.highlight_color} onChange={e => set('highlight_color', e.target.value)} /><input value={value.highlight_color} onChange={e => set('highlight_color', e.target.value)} /></span></label></div><label className="field-label">WATERMARK FILE PATH<input value={value.watermark_path} onChange={e => set('watermark_path', e.target.value)} placeholder="Optional local image path" /></label><div className="notice notice-info"><AlertCircle size={16} /><span>Brand name and caption colors apply to future local renders. Logo image, intro and outro fields are saved but are not yet applied.</span></div><button className="primary-button" disabled={busy} onClick={() => onSave(value)}>{busy ? <LoaderCircle className="spin" size={17} /> : <Check size={17} />}Save brand settings</button></div><div className="branding-preview"><span className="eyebrow">PREVIEW</span><div className="preview-phone"><div className="preview-scene"><div className="preview-person" /><div className="preview-caption" style={{ color: value.caption_color, fontFamily: value.caption_font }}><span>MAKE EVERY</span><b style={{ color: value.highlight_color }}>MOMENT COUNT</b></div><span className="preview-watermark">{value.brand_name || 'YOUR BRAND'}</span></div></div><p>This is a style preview. Final captions are rendered with your selected style.</p></div></div></>
}

export default App
