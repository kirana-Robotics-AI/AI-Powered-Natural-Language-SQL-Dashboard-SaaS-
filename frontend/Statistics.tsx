import {useRef,useState} from 'react'

type Summary=Partial<Record<keyof typeof labels,number>> & {examples?:number[]}
type Results={
 summaries:Summary[]
 cells:{i:number,j:number,n:number,r:number|null}[]
 trend:{month:string,n:number,total:number,change:number|null}[]
 omitted:number
}
type Props={name:string,fields:string[],api:(path:string,body?:object)=>Promise<Results>}
const format=(n?:number|null)=>n==null?'—':n.toLocaleString('en-US',{maximumSignificantDigits:7})
const labels={n:'Valid rows',missing:'Missing',mean:'Mean',median:'Median',minimum:'Minimum',maximum:'Maximum',sd:'Sample SD',variance:'Sample variance',q1:'Q1',q3:'Q3',iqr:'IQR',low:'Lower fence',high:'Upper fence',flagged:'Potential outliers'}

export default function Statistics({name,fields,api}:Props){
 const [measures,select]=useState([fields.find(f=>['total_value','revenue','sales'].includes(f))||fields.find(f=>f==='price')||fields[0]])
 const [period,choose]=useState(fields.includes('month')?'month':'')
 const [data,set]=useState<Results>(),[error,warn]=useState(''),[busy,wait]=useState(false)
 const body=useRef<HTMLDivElement>(null)
 const [at,stamp]=useState('')
 const first=data?.summaries[0]
 const latest=data?.trend[data.trend.length-1]
 const summary=first?[
  measures[0]+' averaged '+format(first.mean)+' across '+format(first.n)+' valid '+(first.n===1?'row':'rows')+'. The median was '+format(first.median)+'.',
  ...data!.summaries.flatMap((s,i)=>s.missing||s.flagged?
   [measures[i]+': '+format(s.missing)+' missing. '+(s.flagged==null?'Too few values for outlier screening.':'Potential outliers: '+format(s.flagged)+'.')]:[]),
  ...(latest?['The latest observed month ('+latest.month+') totaled '+format(latest.total)+' for '+measures[0]+
   (latest.change==null?'. No comparable prior month with a positive total.':', a change of '+format(latest.change)+'% from the previous month.')]:[])
 ]:[]
 function download(type:'html'|'json'){
  if(!data||!body.current)return
  const content=type==='json'?JSON.stringify({
   dataset:name,analyzedAt:at,filters:[],measures,period:period||null,summary,
   definitions:{monthly:'Sum of first measure by calendar month',change:'Percentage vs positive previous calendar month',
    flagged:'Beyond inclusive quartiles by more than 1.5 IQR, minimum four observations',r:'Pairwise Pearson, zero-based measure indices, minimum three pairs'},
   limitations:'All rows, blanks excluded per calculation. Months may be partial. No causal or accuracy claims.',...data
  },null,2):`<!doctype html><html lang="en"><head><meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Analysis report</title><style>
  body{font:16px/1.55 system-ui;color:#173344;margin:4vw auto;padding:0 4vw;max-width:1000px;overflow-wrap:anywhere}
  h2,h4{color:#08685d;border-top:2px solid #108572;padding-top:12px;break-after:avoid}
  h4{font-size:19px;margin-bottom:6px}table{width:100%;border-collapse:collapse;font-size:14px}
  th,td{border-bottom:1px solid #c9d7dd;text-align:right;padding:8px}th:first-child{text-align:left}
  thead{background:#e4f4ef}tr{break-inside:avoid}.scroll{overflow:auto}
  @media print{.scroll{overflow:visible}body{font-size:11pt;padding:0}table{font-size:9pt;table-layout:fixed}td,th{padding:4px}}
  </style></head><body><main>${body.current.innerHTML}</main></body></html>`
  const url=URL.createObjectURL(new Blob([content],{type:type==='html'?'text/html;charset=utf-8':'application/json'}))
  const a=document.createElement('a')
  a.href=url
  a.download=name+'-analysis-'+at.slice(0,10)+'.'+type
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
 }
 async function run(){
  wait(true);warn('');set(undefined)
  try{set(await api('statistics/'+name,{measures,period}));stamp(new Date().toISOString())}
  catch(e){warn((e as Error).message)}finally{wait(false)}
 }
 return <section className="stats">
 <h3>Statistics & monthly trends</h3>
 <p>Choose up to five numeric measures from {name}. Uses all rows, independent of dashboard filters. Limit 250,000 rows.</p>
 <fieldset className="chartControls" disabled={busy} onChange={()=>{set(undefined);warn('')}}>
 {measures.map((m,i)=><label key={i}>Measure {i+1}<select aria-label={"Measure "+(i+1)} value={m} onChange={e=>select(measures.map((v,k)=>k===i?e.target.value:v))}>
 {fields.map(f=><option key={f} disabled={f!==m&&measures.includes(f)}>{f}</option>)}</select></label>)}
 {measures.length<Math.min(5,fields.length)&&<button onClick={()=>{set(undefined);select([...measures,fields.find(f=>!measures.includes(f)&&f!==period) || fields.find(f=>!measures.includes(f))!])}}>Add measure</button>}
 {measures.length>1&&<button onClick={()=>{set(undefined);select(measures.slice(0,-1))}}>Remove last</button>}
 <label>Monthly date field<select value={period} onChange={e=>choose(e.target.value)}><option value="">No trend</option>{fields.map(f=><option key={f}>{f}</option>)}</select></label>
 <button onClick={run}>{busy?'Calculating…':'Run statistics'}</button>
 </fieldset>
 {error&&<p role="alert">{error}</p>}
 {data&&<>
 <div className="chartControls"><button onClick={()=>download('html')}>Download HTML report</button><button onClick={()=>download('json')}>Download JSON report</button></div>
 <p>For a PDF, open the HTML file and choose Print, then Save as PDF.</p>
 <div ref={body}>
 <h2>Executive summary</h2>
 <p>Source: {name} | Analysis completed {at} | All rows, no dashboard filters{period&&' | Date field: '+period}</p>
 <ul>{summary.map((line,i)=><li key={i}>{line}</li>)}</ul>
 <p>These observations describe the selected data. Source accuracy has not been independently verified. Monthly totals may include partial months.</p>
 <h4>Distribution & outliers</h4>
 <p>Blanks are excluded per measure. Sample spread requires two observations. With four or more, values beyond Q1 − 1.5 × IQR or Q3 + 1.5 × IQR are flagged for review. No rows are removed.</p>
 <div className="scroll"><table><thead><tr><th>Statistic</th>{measures.map(m=><th key={m}>{m}</th>)}</tr></thead>
 <tbody>{Object.entries(labels).map(([key,title])=><tr key={key}><th>{title}</th>{data.summaries.map((s,i)=><td key={i}>{format(s[key as keyof typeof labels])}</td>)}</tr>)}
 <tr><th>Flagged values (first 5 sorted)</th>{data.summaries.map((s,i)=><td key={i}>{s.examples?.map(format).join(', ')||'—'}</td>)}</tr></tbody></table></div>
 {measures.length>1&&<>
 <h4>Pearson correlation</h4>
 <p>Orange indicates negative correlation and teal positive. Each cell uses complete pairs. A dash means fewer than three pairs or no variation. Correlation does not establish causation.</p>
 <div className="scroll"><table><thead><tr><th>r</th>{measures.map(m=><th key={m}>{m}</th>)}</tr></thead><tbody>
 {measures.map((m,i)=><tr key={m}><th>{m}</th>{measures.map((field,j)=>{
 const cell=data.cells.find(c=>c.i===Math.max(i,j)&&c.j===Math.min(i,j))!
 const r=cell.r
 return <td key={field} style={{backgroundColor:r==null?'transparent':'rgba('+(r<0?'231,132,44':'18,160,142')+','+Math.abs(r)*0.48+')'}}>{r==null?'—':r.toFixed(3)} · n={cell.n}</td>
 })}</tr>)}</tbody></table></div></>}
 {period&&<>
 <h4>Monthly sum of {measures[0]}</h4>
 <p>Check that this measure can be added across rows. {data.omitted} rows omitted for missing dates or amounts. Growth requires a positive total in the preceding calendar month.</p>
 {!data.trend.length?<p>No complete monthly observations.</p>:<div className="scroll"><table><thead><tr><th>Month</th><th>Rows</th><th>Total</th><th>Month over month</th></tr></thead>
 <tbody>{data.trend.map(t=><tr key={t.month}><th>{t.month}</th><td>{format(t.n)}</td><td>{format(t.total)}</td><td>{t.change==null?'—':format(t.change)+'%'}</td></tr>)}</tbody></table></div>}
 </>}
 </div></>}
 </section>
}
