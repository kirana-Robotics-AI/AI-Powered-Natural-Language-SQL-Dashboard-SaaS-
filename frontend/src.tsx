import {Analytics} from './Analytics'
import {createRoot} from 'react-dom/client'
import {useEffect,useState} from 'react'
import {Database, Layers3, Play, Sparkles, LogOut, Upload, Table2, ChartColumn, ArrowRight, History, Terminal} from 'lucide-react'
import './style.css'

type Space={capacity:number,name:string,tables:Record<string,string[]>,ai:boolean}
type ImportItem={file:File,name:string,rows?:number,error?:string}
type Result={columns:string[],rows:(string|number|null)[][],truncated:boolean}
async function api(path:string,body?:object){
 const response=await fetch('/api/'+path,{method:body?'POST':'GET',headers:{'X-Studio':'1','Content-Type':body instanceof File?'text/csv':'application/json'},body:body instanceof File?body:JSON.stringify(body)})
 if(response.status===401 && path==='workspace')return null
 const data=await response.json()
 if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your input and try again.')
 return data
}
function Brand(){return <h2><Layers3/> Query Studio</h2>}
function App(){
 const [space,set]=useState<Space|null>(null),[register,mode]=useState(false),[error,warn]=useState(''),[busy,wait]=useState(false)
 async function run(task:()=>Promise<void>){
  wait(true);warn('')
  try{await task()}catch(e){warn((e as Error).message)}finally{wait(false)}
 }
 const refresh=async()=>set(await api('workspace'))
 useEffect(()=>{void run(refresh)},[])
 return <>{error&&<button className="error" onClick={()=>warn('')}>{error} ×</button>}
 {space?<Studio {...{space,run,refresh,busy}}/>:
 <main className="login"><section><Brand/><div><small>ANALYTICS WORKSPACE</small>
 <h1>Ask better questions.<br/><em>See the numbers.</em></h1>
 <p>Explore datasets, write SQL and visualize results in one place.</p>
 <div className="preview">{[26,40,34,57,51,70,64,84,75,96,89,115].map(n=><i key={n} style={{height:n}}/>)}</div></div>
 <footer>Query Studio &nbsp; / &nbsp; Local edition</footer></section>
 <form onSubmit={e=>{e.preventDefault();const values=Object.fromEntries(new FormData(e.currentTarget));void run(async()=>{await api('auth/'+(register?'register':'login'),values);await refresh()})}}>
 <h1>{register?'Create account':'Welcome back'}</h1>
 <p>{register?'Start with an empty private workspace.':'Sign in to your analytics workspace.'}</p>
 <label>Username<input name="username" required pattern="[A-Za-z0-9_\-]{3,32}" placeholder="Your username" autoComplete="username"/></label>
 <label>Password<input name="password" type="password" required minLength={10} maxLength={128} placeholder="At least 10 characters" autoComplete={register?'new-password':'current-password'}/></label>
 <button disabled={busy}>{register?'Create workspace':'Sign in'} <ArrowRight/></button>
 <button type="button" className="plain" onClick={()=>{mode(!register);warn('')}}>{register?'Already registered? Sign in':'New here? Create an account'}</button>
 </form></main>}</>
}

function Studio({space,run,refresh,busy}:{space:Space,run:(f:()=>Promise<void>)=>Promise<void>,refresh:()=>Promise<void>,busy:boolean}){
 const [sql,edit]=useState(''),[question,ask]=useState(''),[result,show]=useState<Result>(),[chart,plot]=useState(true),[history,save]=useState<string[]>([])
 const [analysis,analyze]=useState(true)
 const [source,select]=useState(Object.keys(space.tables)[0]||'')
 const [summaries,record]=useState<Record<string,string>>({})
 function inspect(name:string){
  select(name);analyze(true)
  change('SELECT * FROM "'+name+'" LIMIT 50')
 }
 async function summarize(name:string){
  try{
   const r=await api('profile/'+name)
   record(old=>({...old,[name]:r.total+' rows · '+(r.total>r.rows?'first '+r.rows+' profiled · ':'')+r.columns.length+' columns · '+r.missing+' missing cells · '+r.duplicates+' duplicate rows · '+r.score+' / 100'}))
  }catch{record(old=>({...old,[name]:'Analysis failed. Select to retry.'}))}
 }
 const [progress,track]=useState('')
 function send(item:ImportItem){
  return new Promise<number>((resolve,reject)=>{
   const xhr=new XMLHttpRequest()
   xhr.open('POST','/api/import/'+item.name)
   xhr.setRequestHeader('X-Studio','1')
   xhr.setRequestHeader('Content-Type','text/csv')
   xhr.responseType='json'
   track('Uploading '+item.name)
   xhr.upload.onprogress=e=>track(item.name+' · '+Math.floor(100*e.loaded/item.file.size)+'% uploaded')
   xhr.upload.onload=()=>track('Processing '+item.name+' into Parquet…')
   xhr.onload=()=>xhr.status===200?resolve(xhr.response):reject(Error(xhr.response?.detail||'Import failed'))
   xhr.onerror=()=>reject(Error('Upload interrupted. Check the server.'))
   xhr.send(item.file)
  })
 }
 const [batch,queue]=useState<ImportItem[]>([])
 function selectFiles(files:File[]){
  files=files.filter(f=>/\.csv$/i.test(f.name))
  if(!files.length){if(!batch.length)alert('No CSV files found.');return}
  const used=new Set([...Object.keys(space.tables),...batch.map(item=>item.name)])
  const added=files.map(file=>{
   let base=file.name.toLowerCase().replace(/\.csv$/,'').replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'')||'dataset'
   if(!/^[a-z]/.test(base)||base.startsWith('sqlite_'))base='data_'+base
   let name=base.slice(0,32)
   for(let n=2;used.has(name);n++){
    const suffix='_'+n
    name=base.slice(0,32-suffix.length)+suffix
   }
   used.add(name)
   return {file,name}
  })
  queue([...batch,...added])
 }
 function issue(item:ImportItem){
  if(item.rows!==undefined)return ''
  if(!/\.csv$/i.test(item.file.name)||!item.file.size||item.file.size>500000000)return 'Choose a nonempty CSV up to 500 MB.'
  if(!/^[a-z][a-z0-9_]{0,31}$/.test(item.name)||item.name.startsWith('sqlite_'))return 'Use lowercase letters, numbers and underscores. Start with a letter.'
  if(Object.hasOwn(space.tables,item.name)||batch.some(other=>other!==item&&other.name===item.name))return 'Choose a unique table name.'
  return ''
 }
 const pending=batch.filter(item=>item.rows===undefined)
 const oversized=pending.reduce((sum,item)=>sum+item.file.size,0)>2000000000
 const capacity=space.capacity-Object.keys(space.tables).length
 function importFiles(){
  void run(async()=>{
   const updated=[...batch]
   let first=''
   for(const item of pending){
    const index=batch.indexOf(item)
    try{
     const rows=await send(item)
     updated[index]={...item,rows,error:undefined}
     first ||= item.name
     track('Profiling '+item.name+'…')
     await summarize(item.name)
    }catch(e){updated[index]={...item,error:(e as Error).message}}
    track('')
    queue([...updated])
   }
   await refresh()
   if(first){
    inspect(first)
    queue(updated.filter(item=>item.rows===undefined))
   }
  })
 }
 function change(value:string){edit(value);show(undefined)}
 function execute(text:string){
  void run(async()=>{const data=await api('query',{text});show(data);save(prev=>[text,...prev.filter(x=>x!==text)].slice(0,10))})
 }
 useEffect(()=>{if(source)change('SELECT * FROM "'+source+'" LIMIT 50')},[])
 const bars=result?.rows.length && result.columns.length>=2 && result.rows.every(row=>typeof row[1]==='number' && row[1]>=0)
 const max=Math.max(1,...(result?.rows.map(row=>Number(row[1]))||[]))
 return <main className="workspace"><aside><Brand/><small><Database/> SQLITE · LOCAL</small>
 <label className="upload"><Upload/> Add CSV folder<input hidden multiple ref={node=>{node?.setAttribute('webkitdirectory','')}} disabled={busy} type="file" onChange={e=>{
 selectFiles(Array.from(e.target.files??[]));e.target.value=''
 }}/></label>
 <label className="upload"><Upload/> Add CSV files<input hidden multiple disabled={busy} type="file" accept=".csv" onChange={e=>{
 selectFiles(Array.from(e.target.files??[]));e.target.value=''
 }}/></label>
 {Object.keys(space.tables).map(name=><button disabled={busy} key={name} onClick={()=>inspect(name)}><Database/> {name}</button>)}
 <small><History/> THIS SESSION</small>
 {history.map(text=><button disabled={busy} key={text} onClick={()=>{analyze(false);change(text)}}>{text}</button>)}
 <button className="logout" disabled={busy} onClick={()=>run(async()=>{await api('logout',{});await refresh()})}><LogOut/> Sign out · {space.name}</button></aside>
 <article><div className="row"><small>WORKSPACE</small><button onClick={()=>analyze(!analysis)}>{analysis?"SQL editor":"Analytics"}</button></div><h1>{analysis?"Analytics":"Explore your data"}</h1>
 {batch.length>0&&<section className="box imports">
 <div className="row"><Upload/> CSV import · {batch.length-pending.length} of {batch.length} imported
 <button className="plain" disabled={busy} onClick={()=>queue([])}>{pending.length?'Clear list':'Done'}</button></div>
 <p>One table per file. Up to 500 MB per CSV. Use Add CSV files to include more.</p>
 {batch.map((item,index)=><div className="fileRow" key={index}>
 <span>{item.file.webkitRelativePath||item.file.name} · {Math.ceil(item.file.size/1000)} KB</span>
 <input aria-label={'Table name for '+item.file.name} value={item.name} maxLength={32} disabled={busy||item.rows!==undefined}
 onChange={e=>queue(batch.map(x=>x===item?{...x,name:e.target.value,error:undefined}:x))}/>
 {item.rows!==undefined?<button className="plain" disabled={busy} onClick={()=>{plot(false);const text='SELECT * FROM "'+item.name+'" LIMIT 50';change(text);execute(text)}}>{item.rows} imported · Preview</button>:
 <button className="plain" disabled={busy} onClick={()=>queue(batch.filter(x=>x!==item))}>Remove</button>}
 {(issue(item)||item.error)&&<strong role="alert">{issue(item)||item.error}</strong>}
 </div>)}
 {progress&&<p role="status">{progress}</p>}
 {oversized&&<p>Batch exceeds 2 GB. Remove files and import in batches.</p>}
 {pending.length>capacity&&<p>Only {capacity} table slots available. Remove some files to continue.</p>}
 {pending.length>0&&<button disabled={busy||oversized||pending.length>capacity||pending.some(issue)} onClick={importFiles}>Import &amp; analyze {pending.length} {pending.length===1?'file':'files'}</button>}
 </section>}
 {analysis&&Object.keys(summaries).length>0&&<section className="box"><h3>Import analysis</h3>{Object.entries(summaries).map(([key,label])=><button key={key} className="plain" onClick={()=>inspect(key)}>{key} · {label}</button>)}</section>}
 {!Object.keys(space.tables).length?<section className="box"><h2>Start with your own data</h2><p>Choose Add CSV folder or Add CSV files. Review the list, then select Import &amp; analyze. Each CSV becomes a separate dataset. Subfolders are included.</p></section>:analysis?<Analytics key={source} {...{api,tables:space.tables,refresh,initialSource:source||Object.keys(space.tables)[0]}}/>:<><section className="box"><div className="row"><Sparkles/><input aria-label="Question" placeholder={space.ai?'Ask a question about your tables':'AI off · set OPENAI_API_KEY to enable'} value={question} disabled={!space.ai} onChange={e=>ask(e.target.value)}/>
 <button disabled={!space.ai||busy||!question.trim()} onClick={()=>run(async()=>change(await api('generate',{text:question})))}>Generate SQL</button></div>
 {space.ai&&<p>Generation sends your question and schema to OpenAI. Review the SQL before running.</p>}</section>
 <section className="box"><div className="row"><Terminal/> SQL editor <button disabled={busy||!sql.trim()} onClick={()=>execute(sql)}><Play/> Run query</button></div>
 <textarea aria-label="SQL" spellCheck={false} disabled={busy} value={sql} onChange={e=>change(e.target.value)}/></section>
 {busy&&<p>Working…</p>}
 {result&&<section className="box"><div className="row">Results · {result.truncated?'First 200':result.rows.length} rows
 <button className="plain" onClick={()=>plot(false)}><Table2/> Table</button>
 <button className="plain" disabled={!bars} onClick={()=>plot(true)}><ChartColumn/> Chart</button></div>
 <div className="scroll">{chart&&bars?<><small>{result.columns[1]} by {result.columns[0]}</small>
 <div className="bars">{result.rows.map(([key,n],i)=><div key={i}><b>{Number(n).toLocaleString()}</b><i style={{height:145*Number(n)/max}}/>{String(key)}</div>)}</div></>:
 <table><thead><tr>{result.columns.map((c,i)=><th key={i}>{c}</th>)}</tr></thead><tbody>{result.rows.map((r,i)=><tr key={i}>{r.map((x,j)=><td key={j}>{x??'NULL'}</td>)}</tr>)}</tbody></table>}</div></section>}
 </>}</article></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
