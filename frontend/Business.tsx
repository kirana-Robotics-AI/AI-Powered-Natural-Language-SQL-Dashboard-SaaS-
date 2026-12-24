import {useState} from 'react'

type Amount=number|string
type Outlook={reason:string}|{
 start:string,end:string,target:string,estimate:number,mae:number,tests:number,screened:number,
 flags:{month:string,actual:number,estimate:number}[]
}
type Report={
 outlook:Outlook
 months:string[],month:string,previous:string,segments:number[],customers:number,orders:number,
 overall:Amount,active:number,amount:Amount,volume:number,products:[string,Amount][],
 retained?:number,base?:number,prior?:Amount,priorVolume?:number,delta?:Amount,
 drivers?:[string,Amount,Amount,Amount][][]
}
const money=(n:Amount)=>Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
const percent=(a:number,b:number)=>(100*a/b).toFixed(2)+'%'

function Forecast({result}:{result:Outlook}){
 return <>
 <h4>Next-month forecast & unusual months</h4>
 <p>Uses history through the selected month or the last available month of the selected year. Choose the last complete month. Earlier years may contribute to the forecast.</p>
 {'reason' in result?<p>{result.reason}</p>:<>
 <p>Estimated item value for {result.target}: <strong>{money(result.estimate)}</strong></p>
 <p>Mean absolute error: <b>{money(result.mae)}</b> over {result.tests} historical predictions. This measures past errors, not a guaranteed range.</p>
 <p>History: {result.start} to {result.end}. Each prediction averages the preceding three monthly totals. This baseline does not adjust for seasonality or incomplete months.</p>
 {result.screened===0?<p>One more month is needed for anomaly screening.</p>:<>
 <p>{result.flags.length} of {result.screened} screened months flagged for review.</p>
 {result.flags.length>0&&<div className="scroll"><table><thead><tr><th>Month</th><th>Actual</th><th>Estimate</th><th>Difference</th></tr></thead>
 <tbody>{result.flags.map(f=><tr key={f.month}><th>{f.month}</th><td>{money(f.actual)}</td><td>{money(f.estimate)}</td><td>{money(f.actual-f.estimate)}</td></tr>)}</tbody></table></div>}
 <details><summary>How months are flagged</summary>
 <p>We compare each actual minus estimated value with the median of the previous 6 to 12 errors. A difference above 4.5 median absolute deviations and half a cent triggers review. Changes in coverage can also cause flags.</p></details>
 </>}
 </>}
 </>
}

export default function Business({name,fields,api}:{name:string,fields:string[],api:(path:string,body?:object)=>Promise<Report>}){
 const [data,set]=useState<Report>(),[busy,wait]=useState(false),[error,warn]=useState('')
 const missing='order_id order_item_id customer_unique_id month total_value product_id product_category_name customer_state'.split(' ').filter(f=>!fields.includes(f))
 async function run(month=''){
  wait(true);warn('')
  try{set(await api('business/'+name,{month}))}
  catch(e){set(undefined);warn((e as Error).message)}finally{wait(false)}
 }
 return <section className="stats">
 <h3>Customer & product performance</h3>
 {missing.length?<p>Choose a processed item dataset. Missing fields: {missing.join(', ')}.</p>:<>
 <p>Uses all order statuses for the selected period in {name}, independent of dashboard filters. Item value is total_value, including freight in the Olist workflow. Limit 250,000 items.</p>
 <div className="chartControls">
 <button disabled={busy} onClick={()=>run(data?.month)}>{busy?'Analyzing...':'Analyze customers and products'}</button>
 {data&&<>
 <label>Year<select aria-label="Business year" disabled={busy} value={data.month.slice(0,4)} onChange={e=>run(e.target.value)}>
 <option value="all">All years</option>
 {[...new Set(data.months.map(m=>m.slice(0,4)))].map(y=><option key={y}>{y}</option>)}
 </select></label>
 {data.month!=='all'&&<label>Comparison month<select aria-label="Comparison month" disabled={busy} value={data.month} onChange={e=>run(e.target.value)}>
 <option value={data.month.slice(0,4)}>Full year</option>
 {data.months.filter(m=>m.startsWith(data.month.slice(0,4))).map(m=><option key={m}>{m}</option>)}</select></label>}
 </>}
 </div>
 {error&&<p role="alert">{error}</p>}
 {data&&!busy&&<>
 <h4>Purchase frequency · {data.month==='all'?'All years':data.month}</h4>
 <p>{data.customers.toLocaleString()} unique customers placed {data.orders.toLocaleString()} distinct orders. Selected period average order value: <b>{money(Number(data.overall)/data.orders)}</b>. Repeat purchase rate: {percent(data.segments[1]+data.segments[2],data.customers)}.</p>
 <div className="scroll"><table><thead><tr><th>Orders per customer</th><th>Customers</th><th>Share</th></tr></thead>
 <tbody>{data.segments.map((n,i)=><tr key={i}><th>{['One','Two','Three or more'][i]}</th><td>{n.toLocaleString()}</td><td>{percent(n,data.customers)}</td></tr>)}</tbody></table></div>
 <h4>Performance · {data.month==='all'?'All years':data.month}</h4>
 <p>{data.active.toLocaleString()} active customers · {data.volume.toLocaleString()} orders · Total item value {money(data.amount)} · Average order value {money(Number(data.amount)/data.volume)}</p>
 {data.volume===1&&<p role="alert"><strong>Only one order in this period.</strong> Check coverage or select another period before drawing conclusions.</p>}
 <p>Periods may be incomplete. Compare coverage before interpreting changes.</p>
  {data.month==='all'?null:data.drivers?<>
 <p>Retention from {data.previous}: <b>{percent(data.retained!,data.base!)}</b> ({data.retained} of {data.base} previous customers ordered again).</p>
 <p>Item value changed by <b>{money(data.delta!)}</b> from {money(data.prior!)}. Previous orders: {data.priorVolume}. Previous average order value: {money(Number(data.prior)/data.priorVolume!)}.</p>
 <h4>What contributed to the change?</h4>
 <p>Each table independently breaks down the same change by absolute impact. These amounts show where value changed. They cannot establish why.</p>
 {data.drivers.map((rows,i)=><div className="scroll" key={i}><table><thead><tr><th>{i?'Customer state':'Product category'}</th><th>{data.previous}</th><th>{data.month}</th><th>Change</th></tr></thead>
 <tbody>{rows.map(([key,a,b,d],j)=><tr key={j}><th>{key}</th><td>{money(a)}</td><td>{money(b)}</td><td>{money(d)}</td></tr>)}</tbody></table></div>)}
 </>:<p>No data for {data.previous}. Retention and period changes are unavailable.</p>}
 <Forecast result={data.outlook}/>
 <h4>Top products by item value</h4>
 <div className="scroll"><table><thead><tr><th>Product ID</th><th>{data.month}</th></tr></thead>
 <tbody>{data.products.map(([key,value])=><tr key={key}><th>{key}</th><td>{money(value)}</td></tr>)}</tbody></table></div>
 </>}
 </>}
 </section>
}
