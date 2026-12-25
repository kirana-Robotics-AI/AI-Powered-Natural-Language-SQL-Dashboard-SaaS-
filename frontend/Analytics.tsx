import {useState,useEffect} from 'react'
import './analytics.css'

type Field={choice:string,unit?:string,warning?:string,name:string,type:string,missing:number,complete:number,distinct:number,candidate_key:boolean,frequent:[string,number][],mean?:number,median?:number,outliers?:number}
type Report={total:number,columns:Field[],rows:number,duplicates:number,missing:number,score:number,completeness:number,uniqueness:number,sample:unknown[][],history:unknown[],affected:number}
type Metric={groups:[string|null,number][],total:number,excluded:number}
const empty={name:'',industry:'',objective:'',questions:'',metric:'',target:null as number|null}
type Brief=typeof empty
type Props={api:(path:string,body?:object)=>Promise<any>,tables:Record<string,string[]>,refresh:()=>Promise<void>}
const fmt=(x:number)=>x.toLocaleString(undefined,{maximumFractionDigits:5})
const choices=(items:string[])=>items.map(x=><option key={x}>{x}</option>)
function Sample({data}:{data:Report}){
 return <div className="scroll sourceGrid" role="region" aria-label="Source rows" tabIndex={0}><table><thead><tr>{data.columns.map(x=><th key={x.name}>{x.name}</th>)}</tr></thead>
 <tbody>{data.sample.map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{String(v??'')||'—'}</td>)}</tr>)}</tbody></table></div>
}
export function Analytics({api,tables,refresh,initialSource}:Props & {initialSource:string}){
 const [source,select]=useState(initialSource), [report,set]=useState<Report>(),[field,pick]=useState(''),[group,dimension]=useState('')
 const [op,action]=useState('trim'),[value,fill]=useState(''),[output,name]=useState(''),[preview,review]=useState<Report>()
 const [error,warn]=useState(''),[busy,wait]=useState(false),[method,aggregate]=useState('sum'),[metric,measure]=useState<Metric>()
 const [brief,write]=useState(empty),[projects,list]=useState<Brief[]>([]),[saved,confirm]=useState(false)
 async function run(fn:()=>Promise<void>){
  wait(true);warn('')
  try{await fn()}catch(e){warn((e as Error).message)}finally{wait(false)}
 }
 function load(table:string){
  select(table);set(undefined);review(undefined);measure(undefined);name('');fill('')
  void run(async()=>{
   const r:Report=await api('profile/'+table)
   pick((r.columns.find(x=>x.mean!==undefined)||r.columns[0]).name)
   dimension(r.columns[0].name);set(r)
   list(await api('projects'))
  })
 }
 useEffect(()=>{load(source)},[])
 const active=report?.columns.find(x=>x.name===field)
 const rule={field,op,value:op==='fill'?value:''}
 const max=Math.max(1,...(metric?.groups.map(x=>Math.abs(x[1]))||[]))
 function download(){
  const payload={report,brief,metric,field,group,method,filters:'All rows',limitations:'Accuracy unverified. Numeric summaries use floating point. Blank measures excluded.'}
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}))
  const link=document.createElement('a');link.href=url;link.download=source+'-analysis.json';link.click();URL.revokeObjectURL(url)
 }
 return <fieldset className="analysis" disabled={busy}>
 <details className="box"><summary>Project brief · {brief.name||'New project'}</summary>
 <div className="tools"><select aria-label="Saved projects" value="" onChange={e=>{write(projects.find(p=>p.name===e.target.value)||empty);confirm(false)}}>
 <option value="" disabled>Open project</option><option value="-">New project</option>{choices(projects.map(p=>p.name))}</select>
 {(['name','industry','objective','questions','metric','target'] as const).map(k=><label key={k}>{k}
 <input type={k==='target'?'number':'text'} value={brief[k]??''} onChange={e=>{write({...brief,[k]:k==='target'?(e.target.value?Number(e.target.value):null):e.target.value});confirm(false)}}/></label>)}
 <button disabled={!brief.name.trim()} onClick={()=>run(async()=>{await api('projects',brief);list(await api('projects'));confirm(true)})}>{saved?'Saved':projects.some(p=>p.name===brief.name)?'Update brief':'Save project'}</button></div></details>
 <div className="tools"><label>Dataset<select value={source} onChange={e=>load(e.target.value)}>{choices(Object.keys(tables))}</select></label>
 <button disabled={!report} onClick={download}>Export JSON</button><button className="plain" onClick={()=>window.print()}>Print report</button></div>
 {busy&&<p>Calculating…</p>}{error&&<p role="alert">{error}</p>}
 {report&&active&&<>
 {report.total>report.rows&&<section className="box"><b>Sample profile · first {fmt(report.rows)} of {fmt(report.total)} rows</b><p>Quality, missing cells, duplicates and column statistics describe this sample only. Metric explorer uses all rows. Use SQL for large joins and transformations.</p></section>}
 <div className="metrics">{Object.entries({'Total rows':report.total,'Columns':report.columns.length,'Missing cells':report.missing,'Duplicate rows':report.duplicates,'Quality / 100':report.score}).map(([k,v])=><div key={k}><small>{k}</small><b>{fmt(v)}</b></div>)}</div>
 <section className="box"><h3>What stands out in {source}</h3>
 {report.missing>0&&<p>Most missing values · {[...report.columns].sort((a,b)=>b.missing-a.missing)[0].name}. Review blanks before aggregating.</p>}
 {report.duplicates>0&&<p>{report.duplicates} repeated rows. Check whether they represent separate events before removing them.</p>}
 {report.columns.filter(c=>c.mean!=null).slice(0,5).map(c=><p key={c.name}><b>{c.name}</b> · Mean {fmt(c.mean!)} · Median {fmt(c.median!)} · {c.outliers} potential outliers</p>)}
 {report.columns.filter(c=>c.mean==null&&c.distinct>0&&c.distinct<report.rows-c.missing).slice(0,3).map(c=><p key={c.name}><b>{c.name}</b> · Most frequent: {String(c.frequent[0][0])} ({c.frequent[0][1]} rows)</p>)}
 <details open><summary>Source preview · first 8 rows</summary><Sample data={report}/></details></section>
 <section className="box"><h3>Dataset profile</h3>
 <p>Quality averages completeness ({report.completeness}%) and unique rows ({report.uniqueness}%). Accuracy is unverified. Repeated rows may be legitimate.</p>
 <p>Change a type to update this profile only. Auto restores detection. Currency uses the displayed unit and percentages use percentage points. Raw values, SQL and metric calculations stay unchanged.</p>
 <div className="scroll"><table><thead><tr>{choicesText(['Column','Profile type','Complete','Missing','Distinct','Mean','Median','IQR flags'])}</tr></thead>
 <tbody>{report.columns.map(f=><tr key={f.name}><td>{f.name}{f.candidate_key?' · unique':''}</td><td>
 <select aria-label={'Profile type for '+f.name} value={f.choice} onChange={e=>{
 const kind=e.target.value
 void run(async()=>{
 await api('types/'+source,{column:f.name,kind})
 set(await api('profile/'+source))
 review(undefined)
 })
 }}>
 <option value="Auto">Auto ({f.choice==='Auto'?f.type:'detect'})</option>
 {choices(['Text','Identifier','Category','Geographic','Integer','Decimal','Percentage','Currency','Boolean','Date','DateTime'])}
 </select> {f.unit}
 {f.warning&&<p role="alert">{f.warning}</p>}</td><td><meter max={100} value={f.complete}/> {f.complete}%</td><td>{f.missing}</td><td>{f.distinct}</td><td>{f.mean==null?'—':fmt(f.mean)}</td><td>{f.median??'—'}</td><td>{f.outliers??'—'}</td></tr>)}</tbody></table></div>

 {!!report.history.length&&<details><summary>Version history</summary><pre>{JSON.stringify(report.history,null,2)}</pre></details>}</section>
 <section className="box"><div className="tools"><label>Analysis column<select value={field} onChange={e=>{pick(e.target.value);review(undefined);measure(undefined)}}>{choices(tables[source])}</select></label>
 <div>Most frequent · {active.frequent.map(([v,n])=>String(v).slice(0,24)+' ('+n+')').join(', ')||'No values'}</div></div>
 <details><summary>Column statistics</summary><pre>{JSON.stringify(active,null,2)}</pre></details>
 <Relationship key={source+':'+field} {...{api,tables,source,field}}/>
 <h3>Prepare a new version</h3>
 <div className="tools"><select aria-label="Cleaning rule" value={op} onChange={e=>{action(e.target.value);review(undefined)}}>{choices(['trim','lower','upper','remove blanks','fill','mean','median','mode','forward','backward','deduplicate'])}</select>
 {op==='fill'&&<input aria-label="Replacement" value={value} onChange={e=>{fill(e.target.value);review(undefined)}}/>}
 <button onClick={()=>run(async()=>review(await api('prepare/'+source,rule)))}>Preview changes</button></div>
 <p>{op==='deduplicate'?'Exact duplicate rows across all columns. First occurrence kept.':'Mean, median, mode and directional fills replace blanks only. Direction follows stored row order.'}</p>
 {preview&&<><b>{preview.affected} rows affected · Quality {report.score} → {preview.score} · {preview.rows} rows after</b>
 <Sample data={preview}/><div className="tools"><input placeholder="New table name" value={output} onChange={e=>name(e.target.value)}/>
 <button disabled={!preview.affected||!output} onClick={()=>run(async()=>{await api('prepare/'+source,{...rule,output});await refresh();load(output)})}>Approve and save copy</button></div></>}
 </section>
 <section className="box"><h3>Metric explorer</h3><div className="tools">
 <select aria-label="Aggregation" value={method} onChange={e=>{aggregate(e.target.value);measure(undefined)}}>{choices(['sum','average','count','distinct'])}</select>
 <b>{field} by</b><select aria-label="Group" value={group} onChange={e=>{dimension(e.target.value);measure(undefined)}}>{choices(tables[source])}</select>
 <button onClick={()=>run(async()=>measure(await api('metric/'+source+'?'+new URLSearchParams({group,method,field}))))}>Calculate</button></div>
 {metric&&<><h2>{fmt(metric.total)} overall</h2><p>{metric.excluded} blank measures excluded · Bars show magnitude. Group differences do not establish causes.</p>
 {metric.groups.map(([key,v],i)=><div className="comparison" key={i}><span>{key??'(missing)'}</span><i style={{width:Math.abs(v)/max*100+'%',background:v<0?'#b4554f':'#098472'}}/><b>{fmt(v)}</b></div>)}</>}</section>
 </>}</fieldset>
}
function choicesText(labels:string[]){return labels.map(x=><th key={x}>{x}</th>)}

function Relationship({api,tables,source,field}:Omit<Props,'refresh'>&{source:string,field:string}){
 const options=Object.keys(tables).filter(t=>t!==source)
 const [other,choose]=useState(options.find(t=>tables[t].includes(field))||options[0])
 const [column,pick]=useState(''),[message,status]=useState('')
 if(!other)return null
 const key=column||(tables[other].includes(field)?field:tables[other][0])
 return <details><summary>Check join risk for {field}</summary>
 <p>Estimate only. Compares exact text keys, ignoring blanks. SQL type conversions may change matches.</p>
 <div className="tools"><select aria-label="Related table" value={other} onChange={e=>{choose(e.target.value);pick('');status('')}}>{choices(options)}</select>
 <select aria-label="Related key" value={key} onChange={e=>{pick(e.target.value);status('')}}>{choices(tables[other])}</select>
 <button onClick={async()=>{
 try{
 const r=await api('relationship/'+source+'?'+new URLSearchParams({field,other,key}))
 status((r.extra||r.unmatched?'Warning · ':'')+r.cardinality+' · '+r.left+' left rows → '+r.inner+' inner join rows. '+r.unmatched+' left rows lost, '+r.extra+' extra matches.')
 }catch(e){status((e as Error).message)}
 }}>Check relationship</button></div><p role="status">{message}</p></details>
}
