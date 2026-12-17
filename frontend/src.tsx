import {createRoot} from 'react-dom/client'
import {useEffect,useState} from 'react'
import {Database, Layers3, Play, Sparkles, LogOut, Upload, Table2, ChartColumn, ArrowRight, History, Terminal} from 'lucide-react'
import './style.css'

type Space={name:string,tables:Record<string,string[]>,ai:boolean}
type Result={columns:string[],rows:(string|number|null)[][],truncated:boolean}
const initial='SELECT month, SUM(revenue) AS revenue\nFROM sales\nGROUP BY month\nORDER BY month'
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
 <p>{register?'Start with a private workspace and sample data.':'Sign in to your analytics workspace.'}</p>
 <label>Username<input name="username" required pattern="[A-Za-z0-9_\-]{3,32}" placeholder="Your username" autoComplete="username"/></label>
 <label>Password<input name="password" type="password" required minLength={10} maxLength={128} placeholder="At least 10 characters" autoComplete={register?'new-password':'current-password'}/></label>
 <button disabled={busy}>{register?'Create workspace':'Sign in'} <ArrowRight/></button>
 <button type="button" className="plain" onClick={()=>{mode(!register);warn('')}}>{register?'Already registered? Sign in':'New here? Create an account'}</button>
 </form></main>}</>
}

function Studio({space,run,refresh,busy}:{space:Space,run:(f:()=>Promise<void>)=>Promise<void>,refresh:()=>Promise<void>,busy:boolean}){
 const [sql,edit]=useState(initial),[question,ask]=useState(''),[result,show]=useState<Result>(),[chart,plot]=useState(true),[history,save]=useState<string[]>([])
 function change(value:string){edit(value);show(undefined)}
 function execute(text:string){
  void run(async()=>{const data=await api('query',{text});show(data);save(prev=>[text,...prev.filter(x=>x!==text)].slice(0,10))})
 }
 useEffect(()=>{execute(initial)},[])
 const bars=result?.rows.length && result.columns.length>=2 && result.rows.every(row=>typeof row[1]==='number' && row[1]>=0)
 const max=Math.max(1,...(result?.rows.map(row=>Number(row[1]))||[]))
 return <main className="workspace"><aside><Brand/><small><Database/> SQLITE · LOCAL</small>
 {Object.entries(space.tables).map(([name,cols])=><details key={name} open={name==='sales'}><summary>{name} {name==='sales'?'· sample':''}</summary>
 <button disabled={busy} onClick={()=>change('SELECT * FROM "'+name+'" LIMIT 50')}>View SQL</button>
 {cols.map(c=><div key={c}>{c}</div>)}</details>)}
 <label className="upload"><Upload/> Import CSV<input hidden disabled={busy} type="file" accept=".csv" onChange={e=>{
 const file=e.target.files?.[0];e.target.value=''
 if(file){const name=prompt('New table name',file.name.toLowerCase().replace(/\.csv$/,'').replace(/\W/g,'_'))
 if(name)void run(async()=>{await api('import/'+encodeURIComponent(name),file);await refresh();change('SELECT * FROM "'+name+'" LIMIT 50')})}
 }}/></label>
 <small><History/> THIS SESSION</small>
 {history.map(text=><button disabled={busy} key={text} onClick={()=>change(text)}>{text}</button>)}
 <button className="logout" disabled={busy} onClick={()=>run(async()=>{await api('logout',{});await refresh()})}><LogOut/> Sign out · {space.name}</button></aside>
 <article><small>WORKSPACE &nbsp; / &nbsp; QUERY EDITOR</small><h1>Explore your data</h1>
 <section className="box"><div className="row"><Sparkles/><input aria-label="Question" placeholder={space.ai?'Ask a question about your tables':'AI off · set OPENAI_API_KEY to enable'} value={question} disabled={!space.ai} onChange={e=>ask(e.target.value)}/>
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
 </article></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
