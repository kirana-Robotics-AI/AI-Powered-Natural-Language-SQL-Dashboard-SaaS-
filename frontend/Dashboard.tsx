import {lazy,Suspense,useEffect,useState} from 'react'
const Explorer=lazy(()=>import('./Explorer'))
import {ArrowRight, Database, Upload, ChartColumn} from 'lucide-react'
import './dashboard.css'

type Item={name:string,rows:number,columns:number,stored:string|null}
type Profile={rows:number,total:number,score:number,duplicates:number,missing:number,completeness:number,uniqueness:number}
type Props={
 api:(path:string,body?:object)=>Promise<any>, tables:Record<string,string[]>, initial:string,
 inspect:(name:string)=>void, upload:()=>void, manage:()=>void, history:string[]
}
const number=(n:number)=>n.toLocaleString('en-US',{maximumFractionDigits:2})

export function Dashboard({api,tables,initial,inspect,upload,manage,history}:Props){
 const [items,list]=useState<Item[]>([])
 const [name,choose]=useState(initial)
 const [profile,set]=useState<Profile>()
 const [error,warn]=useState('')
 const [axis,group]=useState('month')
 const [sales,summary]=useState<{amount:number,orders:number,groups:[string|null,number][]}>()
 const columns=tables[name]||[]
 const business=['month','order_id','total_value','review_score','order_item_id'].every(x=>columns.includes(x))
 const [size,scale]=useState<'rows'|'columns'>('rows')
 useEffect(()=>{
  let live=true
  api('datasets').then(data=>{if(live)list(data.items)}).catch(e=>{if(live)warn(e.message)})
  return ()=>{live=false}
 },[])
 useEffect(()=>{
  if(!name)return
  let live=true
  set(undefined);warn('')
  api('profile/'+name).then(data=>{if(live)set(data)}).catch(e=>{if(live)warn(e.message)})
  return ()=>{live=false}
 },[name])
 useEffect(()=>{
  summary(undefined)
  if(!business)return
  let live=true
  const metric=(field:string,method:string)=>api('metric/'+name+'?group='+axis+'&field='+field+'&method='+method)
  Promise.all([metric('total_value','sum'),metric('order_id','distinct')]).then(([amount,orders])=>{
   if(!live)return
   if(amount.excluded||orders.excluded||!orders.total)throw Error('Incomplete values or order IDs. Check the source before reporting sales.')
   summary({amount:amount.total,orders:orders.total,groups:amount.groups})
  }).catch(e=>{if(live)warn(e.message)})
  return ()=>{live=false}
 },[name,axis,business])
 if(!Object.keys(tables).length)return <section className="welcome">
  <Database/><h2>Bring your first dataset into the workspace</h2>
  <p>Import files or a folder to see row counts, missing values and duplicate records.</p>
  <button onClick={upload}><Upload/> Import data files</button></section>
 const cards=sales?{'Total order value':number(sales.amount),'Unique orders':number(sales.orders),'Average order value':number(sales.amount/sales.orders)}:
 {'Dataset rows':profile?number(profile.total):'—','Columns':columns.length,'Workspace datasets':Object.keys(tables).length}
 const bars:[string,number][]=sales?sales.groups.map(([key,n])=>[key??'Missing',n]):
 [...items].sort((a,b)=>b[size]-a[size]).map(x=>[x.name,x[size]])
 const peak=Math.max(1,...bars.map(x=>Math.abs(x[1])))
 const latest=items.filter(x=>x.stored).sort((a,b)=>b.stored!.localeCompare(a.stored!)).slice(0,5)
 const select=(value:string)=>{set(undefined);summary(undefined);group('month');choose(value)}
 return <div className="home">
  <div className="homeActions"><select aria-label="Dashboard dataset" value={name} onChange={e=>select(e.target.value)}>
   {Object.keys(tables).map(t=><option key={t}>{t}</option>)}</select>
   <button onClick={()=>inspect(name)}>Explore dataset <ArrowRight/></button><button className="plain" onClick={upload}><Upload/> Import</button></div>
  {error&&<p role="alert">{error}</p>}
  <div className="cards">{Object.entries(cards).map(([key,value])=><section key={key}><span>{key}</span><strong>{value}</strong></section>)}</div>
  {sales&&<p>All items · Includes freight · Values in source currency</p>}
  <Suspense fallback={<p>Loading chart controls…</p>}><Explorer key={name} name={name} fields={columns} api={api}/></Suspense>
  <div className="homeGrid"><section>
   <div className="homeActions"><h3><ChartColumn/> {sales?'Order value':'Dataset size'}</h3>
   {sales?<select aria-label="Group sales by" value={axis} onChange={e=>{warn('');group(e.target.value)}}>
   {['month','customer_state','order_status'].filter(x=>columns.includes(x)).map(x=><option key={x}>{x}</option>)}</select>:
   <select aria-label="Compare by" value={size} onChange={e=>scale(e.target.value==='rows'?'rows':'columns')}><option>rows</option><option>columns</option></select>}</div>
   <div className="rank">{bars.map(([key,n])=><button key={key} disabled={!!sales} title={key} onClick={()=>select(key)}>
    <span>{key}</span><b>{number(n)}</b><i style={{width:Math.abs(n)/peak*100+'%',background:n<0?'#bc554c':undefined}}/>
   </button>)}</div>
  </section><section><h3>Data quality</h3>
  {profile?<><div className="ring" style={{background:'conic-gradient(#108572 '+profile.score+'%,#e6eff1 0)'}}><b>{profile.score}%</b></div>
  <p>{profile.rows<profile.total?'Sample · first '+number(profile.rows)+' rows':'All rows profiled'}</p>
  <div className="pair">Missing cells <b>{number(profile.missing)}</b></div>
  <div className="pair">Duplicate rows <b>{number(profile.duplicates)}</b></div>
  <p>Average of completeness and row uniqueness. Accuracy is unverified.</p></>:<p>{error?'Profile unavailable':'Loading profile…'}</p>}
  </section>
  <section><div className="homeActions"><h3>Recently stored</h3><button className="plain" onClick={manage}>View all</button></div>
  {latest.map(x=><button className="entry" key={x.name} onClick={()=>inspect(x.name)}><span>{x.name}</span><time>{new Date(x.stored!).toLocaleDateString()}</time></button>)}
  {!latest.length&&<p>No stored file timestamps available.</p>}</section>
  <section><h3>Recent queries</h3>{history.slice(0,4).map(q=><code key={q}>{q}</code>)}
  {!history.length&&<p>Queries you run in this session will appear here.</p>}</section></div>
 </div>
}
