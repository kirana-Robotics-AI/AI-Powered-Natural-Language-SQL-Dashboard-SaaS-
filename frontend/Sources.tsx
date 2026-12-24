import {useEffect,useRef,useState} from 'react'

type Props={busy:boolean,run:(task:()=>Promise<void>)=>Promise<void>,done:(name:string)=>Promise<void>}
type Connection={id:string,label:string,server:string,kind:string,login:string,dbname:string,remembered:number}
type Activity={profile:string,stamp:number,action:string,outcome:string}
type Preview={fields:string[],rows:(string|null)[][]}
export function Sources({busy,run,done}:Props){
 const form=useRef<HTMLFormElement>(null)
 const [kind,choose]=useState('SQLite'),[servers,hosts]=useState<string[]>([])
 const [tables,list]=useState<string[]>(),[table,pick]=useState(''),[preview,show]=useState<Preview>()
 const [name,rename]=useState('')
 const [items,saveItems]=useState<Connection[]>([]),[events,history]=useState<Activity[]>([])
 const [profile,select]=useState(''),[server,pickServer]=useState(''),[version,reload]=useState(0)
 const [lookup,status]=useState('Loading servers...')
 const custom=server==="custom"
 const current=items.find(item=>item.id===profile&&item.kind===kind)
 useEffect(()=>{
  if(kind==='SQLite')return
  let live=true
  fetch('/api/connections').then(r=>{if(!r.ok)throw Error();return r.json()})
   .then(data=>{if(live){saveItems(data.items);history(data.events)}})
   .catch(()=>{if(live)status('Unable to load saved connections')})
  return ()=>{live=false}
 },[kind,version])
 useEffect(()=>{
  if(kind==='SQLite')return
  let live=true
  fetch('/api/servers?kind='+encodeURIComponent(kind),{headers:{'X-Studio':'1'}})
   .then(r=>{if(!r.ok)throw Error();return r.json()})
   .then(values=>{if(live){hosts(values);pickServer(values[0]||'custom');status('Ready')}})
   .catch(()=>{if(live)status('Could not load servers. Refresh the page.')})
  return ()=>{live=false}
 },[kind])
 function reset(){list(undefined);pick('');show(undefined)}
 function request(action:'discover'|'preview'|'import'|'save'|'remove'){
  if(action==='remove'&&!window.confirm('Delete this connection and any saved password? Imported data will remain.'))return
  const body=new FormData(form.current!)
  if(!current&&custom)body.set('server',String(body.get('host')).trim()+':'+body.get('port'))
  if(action==='discover'||action==='save'||action==='remove')reset()
  else body.set('table',table)
  if(action==='import')body.set('destination',name)
  if(action==='remove'||(action==='save'&&!body.has('remember')))body.delete('password')
  void run(async()=>{
   const path=action==='save'?'/api/connections':action==='remove'?'/api/connections/'+profile+'/remove':'/api/source'
   const response=await fetch(path,{method:'POST',headers:{'X-Studio':'1'},body})
   if(kind!=='SQLite'&&action!=='save'&&action!=='remove')reload(n=>n+1)
   const data=await response.json()
   if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your database settings.')
   if(action==='save'){saveItems(old=>[...old,{id:data.id,kind,label:String(body.get('label')),login:String(body.get('login')),server:String(body.get('server')),dbname:String(body.get('database')),remembered:body.has('remember')?1:0}]);select(data.id)}
   if(action==='remove'){select('');saveItems(old=>old.filter(item=>item.id!==profile))}
   if(action==='discover')list(data.tables)
   if(action==='preview')show(data)
   if(action==='import'){form.current?.reset();reset();await done(name)}
  })
 }
 return <section className="stats">
 <h2>Import from a database</h2>
 <p>Preview a table and copy it into this workspace for processing. NULL values become blanks. Queries use the copy.</p>
 <form ref={form} onSubmit={e=>e.preventDefault()} autoComplete="off">
 <fieldset className="chartControls" disabled={busy} onChange={reset}>
 <label>Database type<select name="kind" value={kind} onChange={e=>{select('');pickServer('');hosts([]);status('Loading servers...');choose(e.target.value)}}>
 {['SQLite','PostgreSQL','MySQL'].map(k=><option key={k}>{k}</option>)}</select></label>
 {kind==='SQLite'?<label>SQLite snapshot<input style={{width:'100%'}} type="file" name="upload" accept=".db,.sqlite,.sqlite3"/></label>:<>
 <label>My connections<select aria-label="My connections" name="profile" value={profile} onChange={e=>select(e.target.value)}>
 <option value="">New connection</option>
 {items.filter(item=>item.kind===kind).map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
 </select></label>
 {current?<div><b>{current.label}</b><p>{current.login} @ {current.server} / {current.dbname}</p>
 {current.remembered?<small>Password saved with encryption</small>:<small>Enter the password to connect.</small>}</div>:
 <div key={kind} className="chartControls">
 <label>Connection name<input name="label" maxLength={64} placeholder="Sales database"/></label>
 <label>Server<select aria-label="Server" name="server" value={server} onChange={e=>pickServer(e.target.value)}>
 {servers.map(s=><option key={s}>{s}</option>)}<option value="custom">Custom host</option></select></label>
 {custom&&<>
 <label>Host<input name="host" placeholder="db.example.com"/></label>
 <label>Port<input type="number" name="port" min={1024} max={65535} defaultValue={kind==='MySQL'?3306:5432}/></label>
 </>}
 <label>Database name<input name="database"/></label>
 <label>Read-only user<input name="login"/></label>
 </div>}
 {!current?.remembered&&<label key={'password-'+kind+profile+server}>Password<input type="password" name="password" autoComplete="new-password"/></label>}
 {!current&&<label><input style={{width:18}} type="checkbox" name="remember" value="yes"/>Remember encrypted password</label>}
 {current?<button type="button" onClick={()=>request('remove')}>Delete connection</button>:<button type="button" onClick={()=>request('save')}>Save connection</button>}
 </>}
 <button type="button" onClick={()=>request('discover')}>Test & discover tables</button>
 </fieldset></form>
 {kind==='SQLite'?<p>Use a standalone backup up to 500 MB. The file is sent again for preview and import.</p>:
 <>
 <p>Use a read-only account with verified TLS. Custom hosts must be public. Private servers require administrator approval. Localhost refers to the app server. {kind==='PostgreSQL'&&'Only the public schema is available.'}</p>
 {lookup!=='Ready'&&<p>{lookup}</p>}
 {events.length>0&&<details><summary>Recent database activity</summary>
 <div className="scroll"><table><thead><tr><th>When</th><th>Connection</th><th>Action</th><th>Result</th></tr></thead>
 <tbody>{events.map((ev,i)=><tr key={i}><td>{new Date(ev.stamp*1000).toLocaleString()}</td>
 <td>{items.find(item=>item.id===ev.profile)?.label||(ev.profile?'Deleted':'One-time')}</td><td>{ev.action}</td><td>{ev.outcome}</td></tr>)}</tbody></table></div></details>}
 </>}
 {tables&&!tables.length&&<p>No accessible base tables found.</p>}
 {!!tables?.length&&<fieldset className="chartControls" disabled={busy}>
 <label>Source table<select value={table} onChange={e=>{
  const value=e.target.value;pick(value);show(undefined)
  rename(value.toLowerCase().replace(/[^a-z0-9_]+/g,'_').replace(/^(?![a-z])|^(?=sqlite_)/,'db_').slice(0,63))
 }}><option value="">Choose table</option>{tables.map(t=><option key={t}>{t}</option>)}</select></label>
 <button disabled={!table} onClick={()=>request('preview')}>Preview table</button>
 </fieldset>}
 {preview&&<>
 <p>First five rows at most. Preview values are limited to 200 characters.</p>
 <div className="scroll"><table><thead><tr>{preview.fields.map(f=><th key={f}>{f}</th>)}</tr></thead>
 <tbody>{preview.rows.map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v??'NULL'}</td>)}</tr>)}</tbody></table></div>
 <fieldset className="chartControls" disabled={busy}>
 <label>New dataset name<input value={name} onChange={e=>rename(e.target.value)}/></label>
 <button disabled={!name||!preview.rows.length} onClick={()=>request('import')}>Import & process table</button>
 </fieldset></>}
 </section>
}
