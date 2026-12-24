import {useEffect,useRef,useState} from 'react'

type Props={busy:boolean,run:(task:()=>Promise<void>)=>Promise<void>,done:(name:string)=>Promise<void>}
type Preview={fields:string[],rows:(string|null)[][]}
export function Sources({busy,run,done}:Props){
 const form=useRef<HTMLFormElement>(null)
 const [kind,choose]=useState('SQLite'),[servers,hosts]=useState<string[]>([])
 const [tables,list]=useState<string[]>(),[table,pick]=useState(''),[preview,show]=useState<Preview>()
 const [name,rename]=useState('')
 const [lookup,status]=useState('Loading servers...')
 useEffect(()=>{
  if(kind==='SQLite')return
  let live=true
  fetch('/api/servers?kind='+encodeURIComponent(kind),{headers:{'X-Studio':'1'}})
   .then(r=>{if(!r.ok)throw Error();return r.json()})
   .then(values=>{if(live){hosts(values);status('No configured servers')}})
   .catch(()=>{if(live)status('Could not load servers. Refresh the page.')})
  return ()=>{live=false}
 },[kind])
 function reset(){list(undefined);pick('');show(undefined)}
 function request(action:'discover'|'preview'|'import'){
  const body=new FormData(form.current!)
  if(action==='discover')reset()
  else body.set('table',table)
  if(action==='import')body.set('destination',name)
  void run(async()=>{
   const response=await fetch('/api/source',{method:'POST',headers:{'X-Studio':'1'},body})
   const data=await response.json()
   if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your database settings.')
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
 <label>Database type<select name="kind" value={kind} onChange={e=>{hosts([]);status('Loading servers...');choose(e.target.value)}}>
 {['SQLite','PostgreSQL','MySQL'].map(k=><option key={k}>{k}</option>)}</select></label>
 {kind==='SQLite'?<label>SQLite snapshot<input style={{width:'100%'}} type="file" name="upload" accept=".db,.sqlite,.sqlite3"/></label>:<>
 <label>Server<select aria-label="Server" name="server" disabled={!servers.length}>{!servers.length&&<option value="">{lookup}</option>}{servers.map(s=><option key={s}>{s}</option>)}</select></label>
 <label>Database name<input name="database"/></label>
 <label>Read-only user<input name="login"/></label>
 <label>Password<input type="password" name="password" autoComplete="new-password"/></label>
 </>}
 <button type="button" disabled={kind!=='SQLite'&&!servers.length} onClick={()=>request('discover')}>Test & discover tables</button>
 </fieldset></form>
 {kind==='SQLite'?<p>Use a standalone backup up to 500 MB. The file is sent again for preview and import.</p>:
 <p>Requires verified TLS and a read-only database account. {kind==='PostgreSQL'&&'Only the public schema is available. '}{lookup==='No configured servers'&&!servers.length&&'Configure STUDIO_DB_SERVERS on the application server and restart it. See LOCAL.md.'}</p>}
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
