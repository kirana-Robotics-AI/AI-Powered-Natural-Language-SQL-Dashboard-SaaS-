import {useState} from 'react'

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
 async function run(){
  wait(true);warn('');set(undefined)
  try{set(await api('statistics/'+name,{measures,period}))}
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
 </>}
 </section>
}
