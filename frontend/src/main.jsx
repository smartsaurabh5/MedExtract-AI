import React,{useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Activity,ArrowDownToLine,ArrowLeft,ArrowRight,BookOpen,Check,CheckCircle2,ChevronRight,ClipboardList,Cloud,FileSearch,FileText,FlaskConical,Info,LayoutDashboard,LoaderCircle,Plus,ScanLine,ShieldCheck,UploadCloud,X,AlertTriangle,Braces,Trash2} from 'lucide-react';
import './style.css';

const samples=[{id:'prescription',name:'Prescription',file:'prescription.png',sub:'Scanned image · 2 medication rows',icon:FileText},{id:'lab',name:'Lab report',file:'lab_report.pdf',sub:'Digital PDF · 2 test results',icon:FlaskConical}];
const fields=[['patient_name','Patient name'],['patient_id','Patient ID'],['clinician','Clinician'],['date','Document date']];
const columns={medications:[['name','Medication'],['strength','Strength'],['directions','Directions (as written)'],['duration','Duration']],lab_results:[['test','Test name'],['result','Result'],['unit','Unit'],['reference','Reference (as written)']]};
const emptyRow=group=>Object.fromEntries(columns[group].map(([k])=>[k,null]));
const readable=k=>k==='local_rules'?'Local rules':k==='gemini'?'Gemini':'—';

async function api(path,params){
  const response=await fetch(path,params);
  const body=await response.json().catch(()=>({detail:'Invalid server response.'}));
  if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'The request could not be completed.');
  return body;
}

function App(){
  const [health,setHealth]=useState(null),[selected,setSelected]=useState(null),[file,setFile]=useState(null),[preview,setPreview]=useState(''),
    [consent,setConsent]=useState(false),[ai,setAi]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),
    [result,setResult]=useState(null),[record,setRecord]=useState(null),[tab,setTab]=useState('review'),[confirmed,setConfirmed]=useState(false),
    [saved,setSaved]=useState(null),[saving,setSaving]=useState(false),[view,setView]=useState('workbench'),[history,setHistory]=useState([]),
    [drag,setDrag]=useState(false),[changed,setChanged]=useState({}),[notice,setNotice]=useState('');
  const input=useRef(null);
  useEffect(()=>{api('/api/health').then(setHealth).catch(()=>setError('Could not connect to the API. Start the FastAPI server.'));},[]);
  useEffect(()=>{if(!file)return;const link=URL.createObjectURL(file);setPreview(link);return()=>URL.revokeObjectURL(link);},[file]);
  const resetResult=()=>{setResult(null);setRecord(null);setConfirmed(false);setSaved(null);setChanged({});setTab('review');setError('');setNotice('');};
  const chooseSample=id=>{if(busy)return;resetResult();setSelected(id);setFile(null);setPreview('/api/samples/'+id);setConsent(true);setView('workbench');};
  const chooseFile=f=>{if(!f||busy||health?.demo_only)return;if(f.size>8*1024*1024){setError('File exceeds the 8 MB limit.');return;}if(!/\.(pdf|png|jpe?g|webp)$/i.test(f.name)){setError('Choose a PDF, PNG, JPG or WEBP file.');return;}resetResult();setFile(f);setSelected(null);setConsent(false);};
  const clear=()=>{resetResult();setSelected(null);setFile(null);setPreview('');setConsent(false);if(input.current)input.current.value='';};
  const run=async()=>{
    if(!selected&&!file)return;
    if(!consent){setError('Confirm this is synthetic data before extracting.');return;}
    setBusy(true);setError('');setNotice('');
    try{
      let output;
      if(selected){output=await api('/api/extract/sample/'+selected+'?use_ai='+ai,{method:'POST'});}
      else{const form=new FormData();form.append('file',file);form.append('synthetic_only',String(consent));form.append('use_ai',String(ai));output=await api('/api/extract',{method:'POST',body:form});}
      setResult(output);setRecord(output.record);setChanged({});setConfirmed(false);setSaved(null);setTab('review');
    }catch(e){setError(e.message);}finally{setBusy(false);}
  };
  const update=(key,value)=>{setRecord(r=>({...r,[key]:value||null}));setChanged(c=>({...c,[key]:true}));setConfirmed(false);setSaved(null);};
  const editRow=(group,i,key,value)=>{setRecord(r=>({...r,[group]:r[group].map((row,j)=>j===i?{...row,[key]:value||null}:row)}));setChanged(c=>({...c,[group+'.'+i+'.'+key]:true}));setConfirmed(false);setSaved(null);};
  const changeRows=(group,index)=>{setRecord(r=>({...r,[group]:index===undefined?[...r[group],emptyRow(group)]:r[group].filter((_,i)=>i!==index)}));setChanged(c=>({...c,[group]:true}));setConfirmed(false);setSaved(null);};
  const payload=()=>({schema_version:'1.0',source_name:result.source_name,extraction_method:result.extraction_method,review_status:confirmed?'human_confirmed':'pending',reviewed_at:confirmed?new Date().toISOString():null,record,original_extraction:result.record,original_evidence:result.evidence,edited_fields:Object.keys(changed),disclaimer:'Synthetic demonstration only. Not for clinical use.'});
  const exportJson=()=>{const blob=new Blob([JSON.stringify(payload(),null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='medextract-'+(confirmed?'reviewed':'draft')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);setNotice('JSON exported to your downloads.');};
  const save=async()=>{if(!confirmed||saving)return;setSaving(true);setError('');try{const out=await api('/api/reviews',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({record,confirmed:true,source_name:result.source_name,synthetic_only:consent})});setSaved(out);setHistory(h=>[{...out,name:result.source_name,record},...h]);setNotice('Reviewed record saved to '+out.storage+'.');}catch(e){setError(e.message);}finally{setSaving(false);}};
  const selectedName=file?.name||samples.find(s=>s.id===selected)?.file;
  const pdf=(file?.name||selectedName||'').toLowerCase().endsWith('.pdf');
  const ocr=result?.pages.filter(p=>p.ocr_confidence!==null)??[];
  const ocrScore=ocr.length?Math.round(ocr.reduce((s,p)=>s+p.ocr_confidence,0)/ocr.length):null;
  const evidence=(path)=>changed[path]||changed[path.split('.')[0]]?'Edited — verify manually':result?.evidence[path]?.status==='source_match'?'Source match':result?.evidence[path]?.status==='low_ocr_quality'?'Low OCR quality':'Review needed';
  return <div className="app">
    <aside className="sidebar">
      <div className="brand"><div className="brand-symbol"><ScanLine size={23}/></div><div>MedExtract <span>AI</span><small>Document intelligence</small></div></div>
      <div className="nav-title">WORKSPACE</div>
      <button className={'nav-item '+(view==='workbench'?'active':'')} onClick={()=>setView('workbench')}><LayoutDashboard size={18}/> Workbench</button>
      <button className={'nav-item '+(view==='history'?'active':'')} onClick={()=>setView('history')}><ClipboardList size={18}/> Reviewed records <span className="nav-count">{history.length}</span></button>
      <div className="nav-title second">RESOURCES</div>
      <a className="nav-item" href="/docs" target="_blank" rel="noreferrer"><Braces size={18}/> API reference <ChevronRight className="nav-arrow" size={15}/></a>
      <div className="side-bottom"><div className="side-info"><ShieldCheck size={20}/><div><strong>Synthetic data only</strong><p>Not for clinical use. Human verification is required.</p></div></div><div className="version"><span className="online-dot"/> Prototype workspace <span>v1.0</span></div></div>
    </aside>
    <main>
      <header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14}/> <strong>{view==='workbench'?'Document extraction':'Reviewed records'}</strong></div><div className="system"><span className={'dot '+(health?'green':'')}/>{health?'API connected':'Connecting'}<span className="system-divider"/><ShieldCheck size={16}/><span>{health?.demo_only?'Public demo':'Local prototype'}</span></div></header>
      <div className="content">
        {view==='history'?<><div className="page-head"><div><h1>Reviewed records</h1><p>Records saved during this browser session.</p></div><button className="primary" onClick={()=>setView('workbench')}><Plus size={18}/> New extraction</button></div>
        <section className="card history">{history.length===0?<div className="empty-state"><ClipboardList size={35}/><h2>No reviewed records yet</h2><p>Extract a synthetic document, verify its fields and save the reviewed record.</p><button className="secondary" onClick={()=>setView('workbench')}>Open workbench</button></div>:history.map(h=><div className="history-row" key={h.id}><CheckCircle2 size={21}/><div><strong>{h.name}</strong><p>{h.record.patient_name||'No patient name'} · {new Date(h.reviewed_at).toLocaleString()}</p></div><span className="status good">Reviewed</span></div>)}</section></>:<>
        <div className="page-head"><div><h1>Document extraction</h1><p>Turn prescription images and lab reports into structured, reviewable records.</p></div>{(selected||file)&&<button className="secondary" onClick={clear} disabled={busy}><Plus size={17}/> New document</button>}</div>
        <div className="workflow"><div className="step current"><span className="step-number">{result?<Check size={16}/>:1}</span><div><strong>Choose document</strong><small>PDF or image</small></div></div><div className="step-line"/><div className={'step '+(busy||result?'current':'')}><span className="step-number">{result?<Check size={16}/>:2}</span><div><strong>Extract data</strong><small>OCR + structured fields</small></div></div><div className="step-line"/><div className={'step '+(result?'current':'')}><span className="step-number">{confirmed?<Check size={16}/>:3}</span><div><strong>Review &amp; export</strong><small>Human verification</small></div></div></div>
        {error&&<div className="alert error" role="alert"><AlertTriangle size={18}/><span>{error}</span><button aria-label="Dismiss error" onClick={()=>setError('')}><X size={17}/></button></div>}
        {notice&&<div className="alert success" role="status"><CheckCircle2 size={18}/><span>{notice}</span><button aria-label="Dismiss" onClick={()=>setNotice('')}><X size={17}/></button></div>}
        <div className={'workspace '+(result?'has-result':'')}>
        <section className="card source-card"><div className="card-heading"><div className="heading-icon"><FileSearch size={19}/></div><div><h2>Source document</h2><p>Choose a synthetic file to start extraction.</p></div></div>
        {selectedName?<div className="source-preview"><div className="file-bar"><FileText size={18}/><strong title={selectedName}>{selectedName}</strong><button aria-label="Remove document" onClick={clear} disabled={busy}><X size={17}/></button></div>
          <div className="document-preview">{pdf?<div className="pdf-preview"><FileText size={48}/><strong>PDF document</strong><a href={preview} target="_blank" rel="noreferrer">Open source PDF <ArrowRight size={14}/></a></div>:<img src={preview} alt="Selected synthetic prescription or document"/>}</div></div>:<>
          <div className={'dropzone '+(drag?'drag':'')} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);chooseFile(e.dataTransfer.files[0]);}}>
          <div className="upload-icon"><UploadCloud size={26}/></div><strong>{health?.demo_only?'Select a bundled sample':'Drag and drop your document here'}</strong><p>{health?.demo_only?'Custom uploads are disabled in the public demo.':'PNG, JPG, WEBP or PDF · up to 8 MB / 5 pages'}</p>
          {!health?.demo_only&&<button className="secondary" onClick={()=>input.current.click()}><UploadCloud size={16}/> Browse files</button>}<input type="file" ref={input} accept=".png,.jpg,.jpeg,.webp,.pdf" hidden onChange={e=>chooseFile(e.target.files[0])}/>
          </div></>}
          <div className="sample-title"><span>TRY A SAMPLE</span><span>Fictional records</span></div>
          <div className="samples">{samples.map(s=><button disabled={busy} className={'sample '+(selected===s.id?'selected':'')} key={s.id} onClick={()=>chooseSample(s.id)}><span className={'sample-icon '+s.id}><s.icon size={21}/></span><span className="sample-text"><strong>{s.name}</strong><small>{s.sub}</small></span>{selected===s.id?<CheckCircle2 size={18} className="selected-check"/>:<ChevronRight size={17}/>}</button>)}</div>
          <div className="config"><div className="config-title"><Activity size={16}/> Extraction engine</div><label className="option"><input type="radio" name="engine" checked={!ai} onChange={()=>setAi(false)} disabled={busy}/><span>Local OCR + rules<small>No external API calls</small></span></label><label className={'option '+(!health?.gemini_configured?'disabled':'')}><input type="radio" name="engine" checked={ai} onChange={()=>setAi(true)} disabled={!health?.gemini_configured||busy}/><span>Gemini-assisted extraction<small>{health?.gemini_configured?'Sends synthetic OCR text to Google':'Configure GEMINI_API_KEY to enable'}</small></span></label></div>
          {file&&<label className="consent"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} disabled={busy}/> I confirm this document contains fictional data only.</label>}
          <button className="primary full" disabled={!selectedName||!consent||busy} onClick={run}>{busy?<LoaderCircle className="spin" size={18}/>:<ScanLine size={18}/>} {busy?'Extracting document…':result?'Run extraction again':'Extract document'}{!busy&&<ArrowRight size={17}/>}</button>
          <p className="privacy"><ShieldCheck size={14}/> Source uploads are processed in memory or temporary files, not saved.</p>
        </section>
        <section className="card review-card">
          <div className="card-heading"><div className="heading-icon"><ClipboardList size={19}/></div><div><h2>Extraction results</h2><p>Review source-grounded values before exporting.</p></div>{result&&<span className={'status '+(confirmed?'good':'pending')}>{confirmed?'Reviewed':'Pending review'}</span>}</div>
          {!result?<div className="result-empty"><div className="empty-illustration"><div className="doc-illustration"><div/><div/><div/><div/></div><div className="mini-scan"><ScanLine size={25}/></div></div><h2>{busy?'Extracting your document':'No extraction yet'}</h2><p>{busy?'Reading text and checking fields against the source.':'Upload a synthetic document or select one of the provided samples, then run extraction.'}</p><div className="empty-features"><span><CheckCircle2 size={15}/> Source evidence</span><span><CheckCircle2 size={15}/> Editable fields</span><span><CheckCircle2 size={15}/> JSON export</span></div></div>:<>
          <div className="metrics"><div><small>Extraction</small><strong>{readable(result.extraction_method)}</strong></div><div><small>OCR quality</small><strong>{ocrScore===null?'PDF text':ocrScore+'%'}<Info size={13} title="Mean Tesseract word confidence; not a medical accuracy score."/></strong></div><div><small>Source matches</small><strong>{Object.keys(result.evidence).length}</strong></div></div>
          <div className="tabs" role="tablist">{[['review','Review fields'],['ocr','Source text'],['json','JSON']].map(([k,label])=><button role="tab" aria-selected={tab===k} className={tab===k?'on':''} onClick={()=>setTab(k)} key={k}>{label}</button>)}</div>
          {tab==='review'?<div className="review-body"><div className="review-note"><Info size={16}/><span>All fields are candidates. Verify them against the original. Missing values are kept blank.</span></div>
          <div className="section-title">Document details</div><label className="field doc-type"><span>Document type</span><select aria-label="Document type" value={record.document_type} onChange={e=>update('document_type',e.target.value)}><option value="prescription">Prescription</option><option value="lab_report">Lab report</option><option value="unknown">Unknown</option></select></label><div className="field-grid">{fields.map(([key,label])=><label className="field" key={key}><span>{label}</span><input aria-label={label} value={record[key]??''} placeholder="Not extracted" onChange={e=>update(key,e.target.value)}/><small title={result.evidence[key]?.source||''} className={evidence(key)==='Source match'?'match':'needs'}>{evidence(key)==='Source match'?<Check size={12}/>:<AlertTriangle size={12}/>} {evidence(key)}</small></label>)}</div>
          {Object.entries(columns).map(([group,cols])=><div className="record-group" key={group}><div className="section-title"><span>{group==='medications'?'Medications (as written)':'Lab results (as written)'}</span><button className="text-button" onClick={()=>changeRows(group)}><Plus size={15}/> Add row</button></div>{record[group].length===0?<p className="muted empty-row">No rows extracted.</p>:record[group].map((row,i)=><div className="record-row" key={i}><div className="row-title"><strong>Row {i+1}</strong><button className="icon-btn" aria-label={'Delete row '+(i+1)} onClick={()=>changeRows(group,i)}><Trash2 size={16}/></button></div><div className="field-grid">{cols.map(([k,label])=><label className="field" key={k}><span>{label}</span><input aria-label={label} value={row[k]??''} onChange={e=>editRow(group,i,k,e.target.value)} placeholder="Not extracted"/><small title={result.evidence[group+'.'+i+'.'+k]?.source||''} className={evidence(group+'.'+i+'.'+k)==='Source match'?'match':'needs'}>{evidence(group+'.'+i+'.'+k)}</small></label>)}</div></div>)}</div>)}
          <details className="warnings"><summary><AlertTriangle size={15}/> Extraction notes ({result.warnings.length})</summary><ul>{result.warnings.map((w,i)=><li key={i}>{w}</li>)}</ul></details>
          </div>:tab==='ocr'?<div className="text-pane">{result.pages.map(p=><div key={p.page}><div className="page-label">Page {p.page} · {p.method==='pdf_text'?'Native PDF text':'Tesseract OCR'}</div><pre>{p.text}</pre></div>)}<h3>Original extraction evidence</h3>{Object.entries(result.evidence).map(([path,e])=><div className="evidence-row" key={path}><small>{path} · Page {e.page}</small><p>{e.source}</p></div>)}</div>:<div className="text-pane"><pre>{JSON.stringify(payload(),null,2)}</pre></div>}
          <footer className="review-footer"><label className="confirm"><input type="checkbox" checked={confirmed} onChange={e=>{setConfirmed(e.target.checked);setSaved(null)}}/><span>I have checked the extracted values against the synthetic source.</span></label><div className="footer-actions"><button className="secondary" onClick={exportJson}><ArrowDownToLine size={17}/> Export {confirmed?'reviewed':'draft'} JSON</button><button className="primary" disabled={!confirmed||saving||!!saved||health?.demo_only} onClick={save}>{saving?<LoaderCircle size={17} className="spin"/>:<CheckCircle2 size={17}/>} {saved?'Saved':health?.demo_only?'Storage disabled':'Save reviewed record'}</button></div></footer>
          </>}
        </section>
        </div>
        <div className="bottom-note"><ShieldCheck size={16}/> Prototype for extraction and review only — not a diagnosis, prescribing, or clinical decision-making tool.</div>
        </>}
      </div>
    </main>
  </div>
}
createRoot(document.getElementById('root')).render(<App/>);
