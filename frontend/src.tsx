import {DeleteAccount} from './DeleteAccount'
import {RecoveryEmail} from './RecoveryEmail'
import {Sources} from './Sources'
import {collect,validate} from './imports'
import {Analytics} from './Analytics'
import {Dashboard} from './Dashboard'
import {createRoot} from 'react-dom/client'
import {useEffect,useState} from 'react'
import {Database, Layers3, Play, Sparkles, LogOut, Upload, Table2, ChartColumn, ArrowRight, History, Terminal} from 'lucide-react'
import './style.css'

type Space={canBuild:boolean,revision:string,capacity:number,name:string,tables:Record<string,string[]>,ai:boolean}
type ImportItem={file:File,name:string,rows?:number,error?:string}
type Result={columns:string[],rows:(string|number|null)[][],truncated:boolean,numeric:string[]}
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
 const [forgot,recover]=useState(false),[notice,notify]=useState('')
 const [signup,step]=useState(''),[sent,delivered]=useState(false)
 const refresh=async()=>set(await api('workspace'))
 useEffect(()=>{void run(refresh)},[])
 return <>{error&&<button className="error" onClick={()=>warn('')}>{error} ×</button>}
 {space?<Studio deleted={async message=>{warn("");notify(message);mode(false);set(null)}} {...{space,run,refresh,busy}}/>:
 <main className="login"><section><Brand/><div><small>ANALYTICS WORKSPACE</small>
 <h1>Ask better questions.<br/><em>See the numbers.</em></h1>
 <p>Explore datasets, write SQL and visualize results in one place.</p>
 <div className="preview">{[26,40,34,57,51,70,64,84,75,96,89,115].map(n=><i key={n} style={{height:n}}/>)}</div></div>
 <footer>Query Studio &nbsp; / &nbsp; Local edition</footer></section>
 {signup?<form key="verify" onSubmit={e=>{
  e.preventDefault()
  const code=new FormData(e.currentTarget).get('code')
  void run(async()=>{await api('recovery/verify',{code});step('');await refresh()})
 }}>
 <h1>{sent?'Verify your email':'Account created'}</h1>
 <p>{signup}</p>
 {sent&&<><label>Verification code<input required name="code" autoComplete="one-time-code"/></label>
 <button disabled={busy}>Verify email</button></>}
 <p>Only verified addresses can receive password reset codes. You can finish setup from Recovery email in the sidebar.</p>
 <button type="button" className="plain" disabled={busy} onClick={()=>void run(async()=>{step('');await refresh()})}>Continue to workspace</button>
 </form>:forgot?<form key="reset" onSubmit={e=>{
  e.preventDefault()
  const values=Object.fromEntries(new FormData(e.currentTarget))
  if(values.password!==values.confirm){warn('Passwords do not match.');return}
  void run(async()=>{
   await api('recovery/reset',{username:values.username,code:values.code,password:values.password})
   recover(false);notify('Password reset. Sign in with your new password.')
  })
 }}>
 <h1>Reset password</h1>
 <p>Enter your one-time code. Resetting signs you out on every device.</p>
 <label>Username<input name="username" autoComplete="username" required/></label>
 <button type="button" className="plain" disabled={busy} onClick={e=>{
  const username=new FormData(e.currentTarget.form!).get('username')
  if(!username){warn('Enter your username first.');return}
  notify('')
  void run(async()=>{await api('recovery/request',{username});notify('If this account has a verified email, check your inbox for a code. It expires in 15 minutes.')})
 }}>Email me a reset code</button>
 {notice&&<p role="status">{notice}</p>}
 <label>Recovery code<input name="code" autoComplete="one-time-code" required/></label>
 <label>New password<input name="password" type="password" autoComplete="new-password" required minLength={10} maxLength={128} placeholder="At least 10 characters"/></label>
 <label>Confirm password<input name="confirm" type="password" autoComplete="new-password" required minLength={10} maxLength={128}/></label>
 <button disabled={busy}>Reset password</button>
 <details><summary>No recovery code?</summary><p>If signed in elsewhere, select Recovery code in the sidebar. Otherwise ask the local server owner to run the recovery command in LOCAL.md.</p></details>
 <button type="button" className="plain" disabled={busy} onClick={()=>{recover(false);notify('');warn('')}}>Back to sign in</button>
 </form>:<form key={register?'signup':'login'} onSubmit={e=>{
  e.preventDefault()
  const values=Object.fromEntries(new FormData(e.currentTarget))
  if(register&&values.password!==values.confirm){warn('Passwords do not match.');return}
  void run(async()=>{
   const {username,password,email}=values
   await api('auth/'+(register?'register':'login'),{username,password,email})
   notify('')
   if(!register){await refresh();return}
   mode(false);delivered(false)
   try{
    await api('recovery/enroll',{email,password})
    delivered(true);step('Enter the code sent to '+email+'. It expires in 15 minutes.')
   }catch(e){step('Your email is unverified. '+(e as Error).message)}
  })
 }}>
 {notice&&<p role="status">{notice}</p>}
 <h1>{register?'Create account':'Welcome back'}</h1>
 <p>{register?'Start with an empty private workspace.':'Sign in to your analytics workspace.'}</p>
 <label>Username<input name="username" required pattern="[A-Za-z0-9_\-]{3,32}" placeholder="Your username" autoComplete="username"/></label>
 {register&&<label>Email address<input name="email" type="email" required maxLength={254} placeholder="you@example.com" autoComplete="email"/></label>}
 <label>Password<input name="password" type="password" required minLength={10} maxLength={128} placeholder="At least 10 characters" autoComplete={register?'new-password':'current-password'}/></label>
 {register&&<label>Confirm password<input name="confirm" type="password" required minLength={10} maxLength={128} autoComplete="new-password" placeholder="Repeat your password"/></label>}
 <button disabled={busy}>{register?'Create workspace':'Sign in'} <ArrowRight/></button>
 {!register&&<button type="button" className="plain" disabled={busy} onClick={()=>{recover(true);notify('');warn('')}}>Forgot password?</button>}
 <button type="button" className="plain" onClick={()=>{notify('');mode(!register);warn('')}}>{register?'Already registered? Sign in':'New here? Create an account'}</button>
 </form>}</main>}</>
}

function Studio({space,run,refresh,busy,deleted}:{deleted:(message:string)=>Promise<void>,space:Space,run:(f:()=>Promise<void>)=>Promise<void>,refresh:()=>Promise<void>,busy:boolean}){
 const [code,saveCode]=useState('')
 const [sql,edit]=useState(''),[question,ask]=useState(''),[result,show]=useState<Result>(),[chart,plot]=useState(true),[history,save]=useState<string[]>([])
 const [panel,navigate]=useState('Dashboard')
 const analysis=panel==='Analytics'
 function go(page:string){navigate(page);setCatalog(undefined);window.scrollTo(0,0)}
 const master=Object.keys(space.tables).reverse().find(t=>['order_id','order_item_id','total_value','review_score'].every(f=>space.tables[t].includes(f)))
 const needsBuild=space.canBuild&&!master
 const [source,select]=useState(master||Object.keys(space.tables)[0]||'')
 const [summaries,record]=useState<Record<string,string>>({})
 const datasets=Object.keys(space.tables)
 const [catalog,setCatalog]=useState<{storage:number,items:{name:string,columns:number,rows:number,original:number|null,parquet:number|null,stored:string|null}[]}>()
 const [filter,search]=useState('')
 const [editing,rename]=useState(''),[newName,typeName]=useState('')
 const [notice,notify]=useState('')
 const base=newName.trim().replace(/\.csv$/i,'').toLowerCase().replace(/[^a-z0-9_]+/g,'_').replace(/^_+|_+$/g,'')
 const target=/^\d/.test(base)?'data_'+base:base
 const problem=!target?'Enter a name containing letters or digits.':target.length>63?'Shorten the name to 63 characters.':target.startsWith('sqlite_')?'The sqlite_ prefix is reserved.':target===editing?'Choose a different name.':datasets.includes(target)?'That name is already in use.':''
 const bytes=(n:number|null)=>n==null?'—':n<1000?n+' B':n<1000000?(n/1000).toFixed(1)+' KB':(n/1000000).toFixed(2)+' MB'
 function openCatalog(){
  void run(async()=>{await refresh();navigate('Manage datasets');setCatalog(await api('datasets'));search('');rename('');notify('')})
 }
 function submitRename(){
  void run(async()=>{
   if(problem)return
   await api('datasets/rename',{source:editing,name:target,revision:space.revision})
   search('');notify('Renamed '+editing+' to '+target+'.')
   rename('');setCatalog(undefined)
   await refresh()
   save([]);record({});inspect(target)
   navigate('Manage datasets');setCatalog(await api('datasets'))
  })
 }
 function removeDataset(single?:string){
  const names=single?[single]:datasets
  const action=single?'Remove "'+single+'"?':'Clear all '+names.length+' datasets from this account?'
  if(!window.confirm(action+'\n\n'+names.join(', ')+'\n\nThis permanently removes the listed datasets from Query Studio. Original CSV files and project briefs stay intact. This tab’s query history and upload queue will reset.'))return
  void run(async()=>{
   await api('datasets/remove',{names,revision:space.revision,confirm:true})
   window.location.reload()
  })
 }
 function inspect(name:string){
  select(name);go('Analytics')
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
   xhr.open('POST','/api/import/'+item.name+'?format='+item.file.name.split('.').pop()?.toLowerCase())
   xhr.setRequestHeader('X-Studio','1')
   xhr.setRequestHeader('Content-Type','application/octet-stream')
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
  const added=collect(files,batch,Object.keys(space.tables))
  if(!added.length){alert('No supported files found.');return}
  queue([...batch,...added])
 }
 const issue=(item:ImportItem)=>validate(item,batch,space.tables)
 const pending=batch.filter(item=>item.rows===undefined)
 const ready=pending.filter(item=>!issue(item))
 const oversized=ready.reduce((sum,item)=>sum+item.file.size,0)>2000000000
 const capacity=space.capacity-Object.keys(space.tables).length
 async function processOlist(){
  track('Validating order items and building the processed dataset…')
  try{
   const {dataset}=await api('process',{})
   if(!dataset)throw Error('Check the required Olist source columns.')
   await refresh()
   inspect(dataset)
   await summarize(dataset)
  }finally{track('')}
 }
 function importFiles(){
  void run(async()=>{
   const updated=[...batch]
   let first=''
   for(const item of ready){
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
    const imported=updated.filter(x=>x.rows!==undefined)
    const combined=imported.find(x=>x.name==='olist_powerbi_dataset')
    inspect(combined?.name||first)
    queue(updated.filter(item=>item.rows===undefined))
    const sources=['orders','order_items','customers','products','order_reviews'].map(k=>'olist_'+k+'_dataset')
    if(!combined && imported.some(x=>sources.includes(x.name)) && sources.every(t=>datasets.includes(t)||imported.some(x=>x.name===t))){
     await processOlist()
    }
    if(updated.some(x=>x.rows===undefined))go("Import data")
   }
  })
 }
 function change(value:string){edit(value);show(undefined)}
 function execute(text:string){
  show(undefined)
  void run(async()=>{const data=await api('query',{text});show(data);save(prev=>[text,...prev.filter(x=>x!==text)].slice(0,10))})
 }
 useEffect(()=>{if(source)change('SELECT * FROM "'+source+'" LIMIT 50')},[])
 const bars=result?.rows.length && result.columns.length>=2 && result.rows.every(row=>typeof row[1]==='number' && row[1]>=0)
 const max=Math.max(1,...(result?.rows.map(row=>Number(row[1]))||[]))
 return <main className="workspace"><aside><Brand/><small><Database/> SQLITE · LOCAL</small>
 <nav className="panelNav" aria-label="Workspace">
 <button aria-current={panel==='Dashboard'?'page':undefined} disabled={busy} onClick={()=>go('Dashboard')}><Layers3/> Dashboard</button>
 <button aria-current={panel==='Import data'?'page':undefined} disabled={busy} onClick={()=>go('Import data')}><Upload/> Import data {pending.length||''}</button>
 <button aria-current={catalog?'page':undefined} disabled={busy} onClick={openCatalog}><Database/> Manage datasets</button>
 <button aria-current={analysis?'page':undefined} disabled={busy||!datasets.length} onClick={()=>go('Analytics')}><ChartColumn/> Analytics</button>
 <button aria-current={panel==='SQL editor'?'page':undefined} disabled={busy||needsBuild||!datasets.length} onClick={()=>go('SQL editor')}><Terminal/> SQL editor</button>
 </nav>
 {datasets.length>0&&<div className="datasetHeading"><small>DATASETS ({datasets.length})</small><button disabled={busy} onClick={()=>removeDataset()}>Clear all</button></div>}
 {datasets.map(name=><div key={name} className="datasetItem">
 <button title={name} disabled={busy} onClick={()=>inspect(name)}><Database/> {name}</button>
 <button aria-label={'Remove '+name} disabled={busy} onClick={()=>removeDataset(name)}>Remove</button>
 </div>)}
 <small><History/> THIS SESSION</small>
 {history.map(text=><button disabled={busy} key={text} onClick={()=>{if(!needsBuild){go('SQL editor');change(text)}}}>{text}</button>)}
 <RecoveryEmail api={api}/>
 <button disabled={busy} onClick={()=>{if(window.confirm('Create a recovery code? This replaces any previous code.'))void run(async()=>saveCode((await api('recovery/code',{})).code))}}>Recovery code</button>
 {code&&<dialog className="recoveryDialog" ref={node=>{if(node&&!node.open)node.showModal()}} onClose={()=>saveCode('')}>
 <h2>Save your recovery code</h2><p>Store this code privately. It works once within 90 days and replaces your previous code.</p>
 <code>{code}</code><button onClick={()=>saveCode('')}>Done</button></dialog>}
 <DeleteAccount name={space.name} api={api} done={deleted}/>
 <button className="logout" disabled={busy} onClick={()=>run(async()=>{await api('logout',{});await refresh()})}><LogOut/> Sign out · {space.name}</button></aside>
 <article><div className="trail"><small>WORKSPACE &nbsp; / &nbsp; {panel.toUpperCase()}</small><span>{datasets.length} / {space.capacity} datasets</span></div>
 <h1>{panel}</h1>
 {panel==='Dashboard'&&<Dashboard api={api} tables={space.tables} initial={master||source||datasets[0]} inspect={inspect} upload={()=>go('Import data')} manage={openCatalog} history={history}/>}
 {panel==='Import data'&&<Sources busy={busy} run={run} done={async name=>{
   await refresh()
   if((await api('workspace')).canBuild)await processOlist()
   else {inspect(name);await summarize(name)}
 }}/>}
 {panel==='Import data'&&<section className="dropZone" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy)selectFiles(Array.from(e.dataTransfer.files))}}>
 <Upload/><h2>Drop data files here</h2>
 <p>CSV, Excel (.xlsx or .xls), JSON, JSON Lines and Parquet. Excel uses the first worksheet and cached formula values. JSON and Parquet require flat records. Review table names before processing.</p>
 <div className="uploadActions"> <label className="upload"><Upload/> Add folder<input hidden multiple ref={node=>{node?.setAttribute('webkitdirectory','')}} disabled={busy} type="file" onChange={e=>{
 selectFiles(Array.from(e.target.files??[]));e.target.value=''
 }}/></label>
 <label className="upload"><Upload/> Add files<input hidden multiple disabled={busy} type="file" accept=".csv,.xlsx,.xls,.json,.jsonl,.ndjson,.parquet" onChange={e=>{
 selectFiles(Array.from(e.target.files??[]));e.target.value=''
 }}/></label>
</div>
 <p>500 MB per file · 2 GB per batch · UTF-8</p></section>}
 {progress&&<p role="status">{progress}</p>}
 {needsBuild&&<section className="box"><h3>Process Olist before querying</h3><p>Validate keys and combine items, orders, customers, products and the first review per order. Your source tables stay available.</p><button disabled={busy} onClick={()=>run(processOlist)}>Process data</button></section>}
 {catalog&&<section className="box">
 <div className="row"><h3>Manage datasets</h3><button className="plain" onClick={()=>go(datasets.length?"Analytics":"Import data")}>Close</button></div>
 <p>{catalog.items.length} datasets · {bytes(catalog.storage)} allocated across SQLite and active Parquet files</p>
 <input type="search" placeholder="Search datasets" aria-label="Search datasets" value={filter} onChange={e=>search(e.target.value)}/>
 {editing&&<form style={{width:'100%',marginTop:15}} onSubmit={e=>{e.preventDefault();submitRename()}}>
 <label>Rename {editing}<input autoFocus required value={newName} onFocus={e=>e.target.select()} onChange={e=>typeName(e.target.value)}/></label>
 <p aria-live="polite">SQL table name · <b>{target||'—'}</b> {problem}</p>
 <p>Your original file stays unchanged. Update saved SQL manually. This clears this tab’s query history.</p>
 <button disabled={busy||!!problem}>Save name</button><button type="button" className="plain" onClick={()=>rename('')}>Cancel</button></form>}
 {!editing&&notice&&<p role="status">{notice}</p>}
 <div className="scroll"><table><thead><tr>{['Dataset','Rows','Columns','Normalized size','Parquet','Stored','Actions'].map(x=><th key={x}>{x}</th>)}</tr></thead>
 <tbody>{catalog.items.filter(x=>x.name.includes(filter.trim().toLowerCase())).map(x=><tr key={x.name}>
 <td><button className="plain" onClick={()=>{setCatalog(undefined);inspect(x.name)}}>{x.name}</button></td>
 <td>{x.rows.toLocaleString()}</td><td>{x.columns}</td><td>{bytes(x.original)}</td><td>{bytes(x.parquet)}</td><td>{x.stored?new Date(x.stored).toLocaleString():'—'}</td>
 <td><button disabled={busy} className="plain" onClick={()=>{rename(x.name);typeName(x.name)}}>Rename</button><a href={'/api/datasets/'+x.name+'/csv'} download>Export CSV</a></td>
 </tr>)}</tbody></table></div>
 <p>Select a dataset name to preview it. Stored shows the Parquet file timestamp. A dash means unavailable. CSV exports use current table headers and values. Open untrusted files as text to avoid spreadsheet formulas.</p>
 </section>}
 {panel==="Import data"&&batch.length>0&&<section className="box imports">
 <div className="row"><Upload/> File import · {batch.length-pending.length} of {batch.length} imported
 <button className="plain" disabled={busy} onClick={()=>queue([])}>{pending.length?'Clear list':'Done'}</button></div>
 <p>One table per file. Up to 500 MB per file and converted table. Use Add files to include more.</p>
 {batch.map((item,index)=><div className="fileRow" key={index}>
 <span>{item.file.webkitRelativePath||item.file.name} · {Math.ceil(item.file.size/1000)} KB</span>
 <input aria-label={'Table name for '+item.file.name} value={item.name} maxLength={63} disabled={busy||item.rows!==undefined}
 onChange={e=>queue(batch.map(x=>x===item?{...x,name:e.target.value,error:undefined}:x))}/>
 {item.rows!==undefined?<button className="plain" disabled={busy} onClick={()=>{go('SQL editor');plot(false);const text='SELECT * FROM "'+item.name+'" LIMIT 50';change(text);execute(text)}}>{item.rows} imported · Preview</button>:
 <button className="plain" disabled={busy} onClick={()=>queue(batch.filter(x=>x!==item))}>Remove</button>}
 {(issue(item)||item.error)&&<strong role="alert">{issue(item)||item.error}</strong>}
 </div>)}

 {pending.length>ready.length&&<p role="status">{pending.length-ready.length} files need attention and will be skipped. Valid files can still be imported.</p>}
 {oversized&&<p>Batch exceeds 2 GB. Remove files and import in batches.</p>}
 {ready.length>capacity&&<p>Only {capacity} table slots available. Remove some files to continue.</p>}
 {pending.length>0&&<button disabled={busy||oversized||ready.length>capacity||!ready.length} onClick={importFiles}>Import &amp; process {ready.length} {ready.length===1?'file':'files'}</button>}
 </section>}
 {panel==="Import data"&&Object.keys(summaries).length>0&&<section className="box"><h3>Import analysis</h3>{Object.entries(summaries).map(([key,label])=><button key={key} className="plain" onClick={()=>inspect(key)}>{key} · {label}</button>)}</section>}
 {(!datasets.length||catalog||panel==='Dashboard'||panel==='Import data')?null:analysis?<Analytics key={space.tables[source]?source:Object.keys(space.tables)[0]} {...{api,tables:space.tables,refresh,initialSource:space.tables[source]?source:Object.keys(space.tables)[0]}}/>:<><section className="box"><label>Dataset for counts <select value={source} onChange={e=>{select(e.target.value);change('')}}>{datasets.map(t=><option key={t}>{t}</option>)}</select></label>
 {datasets.includes('olist_order_items_dataset')&&<p>Olist shortcuts use orders with items, prices including freight and first reviews weighted by item count.</p>}
 <div className="row"><Sparkles/><input aria-label="Question" placeholder="How many rows?" value={question} disabled={busy} onChange={e=>{ask(e.target.value);show(undefined)}}/>
 <button disabled={busy||!question.trim()} onClick={()=>run(async()=>{change('');change(await api('generate',{text:question,selected:source}))})}>Generate SQL</button></div>
 {space.ai&&<p>Generation sends your question and schema to OpenAI. Review the SQL before running.</p>}</section>
 <section className="box"><div className="row"><Terminal/> SQL editor <button disabled={busy||!sql.trim()} onClick={()=>execute(sql)}><Play/> Run query</button></div>
 <textarea aria-label="SQL" spellCheck={false} disabled={busy} value={sql} onChange={e=>change(e.target.value)}/></section>
 {busy&&<p>Working…</p>}
 {result&&<section className="box"><div className="row">Results · {result.truncated?'First 200':result.rows.length} rows
 <button className="plain" onClick={()=>plot(false)}><Table2/> Table</button>
 <button className="plain" disabled={!bars} onClick={()=>plot(true)}><ChartColumn/> Chart</button></div>
 {result.numeric?.length>0&&<p>Numeric input columns · {result.numeric.join(', ')}</p>}
 {/\bjoin\b/i.test(sql)&&<p>Check join keys before using totals. Multiple matches can repeat values.</p>}
 <div className="scroll">{chart&&bars?<><small>{result.columns[1]} by {result.columns[0]}</small>
 <div className="bars">{result.rows.map(([key,n],i)=><div key={i}><b>{Number(n).toLocaleString()}</b><i style={{height:145*Number(n)/max}}/>{String(key)}</div>)}</div></>:
 <table><thead><tr>{result.columns.map((c,i)=><th key={i}>{c}</th>)}</tr></thead><tbody>{result.rows.map((r,i)=><tr key={i}>{r.map((x,j)=><td key={j}>{x??'NULL'}</td>)}</tr>)}</tbody></table>}</div></section>}
 </>}</article></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
