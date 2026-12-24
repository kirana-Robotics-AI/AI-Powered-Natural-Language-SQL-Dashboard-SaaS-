import Business from './Business'
import Statistics from './Statistics'
import {useEffect,useRef,useState} from 'react'
import * as charts from 'echarts'

type Result={rows:[string|number,string|number,number?][],used:number,excluded:number}
const options=(values:string[])=>values.map(v=><option key={v}>{v}</option>)
type Panel={kind:string,method:string,x:string,y:string,filter_by:string,value:string,color:string,wide:boolean}
type Props={name:string,fields:string[],api:(path:string,body?:object)=>Promise<any>}
function ChartEditor({name,fields,api,panel,pin}:Props & {panel?:Panel,pin?:(item:Panel)=>void}){
 const [kind,chart]=useState(panel?.kind??'Bar'),[method,aggregate]=useState(panel?.method??'Count')
 const [x,horizontal]=useState(panel?.x||['month','category','region','city'].find(c=>fields.includes(c))||fields[0])
 const [y,vertical]=useState(panel?.y||['total_value','price','qty'].find(c=>fields.includes(c))||fields[1]||fields[0])
 const [filter_by,filter]=useState(panel?.filter_by??''),[value,input]=useState(panel?.value??''),[color,paint]=useState(panel?.color??'#108572')
 const [data,set]=useState<Result>(),[error,warn]=useState(''),[busy,wait]=useState(false)
 const host=useRef<HTMLDivElement>(null)
 const grouped=['Bar','Line','Pie'].includes(kind)
 const measure=kind==='Heatmap'||kind==='Histogram'?'Count':kind==='Scatter'?y:method==='Count'?'Count':method+' of '+y
 useEffect(()=>{
  if(!host.current||!data)return
  const graph=charts.init(host.current)
  const rows=data.rows
  const heat=kind==='Heatmap',pie=kind==='Pie',scatter=kind==='Scatter'
  const xs=[...new Set(rows.map(r=>String(r[0])))],ys=[...new Set(rows.map(r=>String(r[1])))]
  const points=heat?rows.map(([a,b,n])=>[xs.indexOf(String(a)),ys.indexOf(String(b)),n]):
   pie?rows.map(([a,b])=>({name:String(a),value:b})):scatter?rows:rows.map(r=>r[1])
  graph.setOption({
   animation:false,color:[color,'#5278b5','#db984d','#995ca7','#59b1ce','#a2b559'],
   tooltip:{renderMode:'richText',trigger:kind==='Line'?'axis':'item'},
   toolbox:{feature:{saveAsImage:{title:'Save PNG',name:name+'-'+kind,pixelRatio:2}}},
   grid:{left:12,right:20,top:50,bottom:62,containLabel:true},
   legend:pie?{type:'scroll',bottom:0}:undefined,
   xAxis:pie?undefined:scatter?{type:'value',scale:true}:{type:'category',data:xs,axisLabel:{width:85,overflow:'truncate'}},
   yAxis:pie?undefined:heat?{type:'category',data:ys,axisLabel:{width:90,overflow:'truncate'}}:{type:'value',scale:scatter},
   visualMap:heat?{min:0,max:Math.max(...rows.map(r=>r[2]!)),orient:'horizontal',bottom:0,left:'center',inRange:{color:['#eef5f7',color]}}:undefined,
   dataZoom:!pie&&!heat&&rows.length>10?[{type:'slider',bottom:6},{type:'inside'}]:undefined,
   series:[{name:measure,type:kind==='Histogram'?'bar':kind.toLowerCase(),data:points,
    radius:pie?'60%':undefined,label:{show:false},barGap:0,barCategoryGap:kind==='Histogram'?'1%':'28%'}]
  })
  const resize=new ResizeObserver(()=>graph.resize())
  resize.observe(host.current)
  return ()=>{resize.disconnect();graph.dispose()}
 },[data,color])
 async function draw(){
  wait(true);warn('');set(undefined)
  try{set(await api('chart/'+name,{kind,x,y,method,filter_by,value}))}
  catch(e){warn((e as Error).message)}finally{wait(false)}
 }
 useEffect(()=>{if(panel)void draw()},[])
 return <section className={panel?'pinned':'explorer'}>
 {!panel&&<>
 <h3>Chart explorer</h3>
 <p>Build a chart from {name}. These filters apply only to this chart.</p>
 <fieldset disabled={busy} onChange={()=>{set(undefined);warn('')}} className="chartControls">
 <label>Chart type<select value={kind} onChange={e=>chart(e.target.value)}>{options(['Bar','Line','Pie','Histogram','Scatter','Heatmap'])}</select></label>
 <label>X field<select value={x} onChange={e=>horizontal(e.target.value)}>{options(fields)}</select></label>
 {grouped&&<label>Aggregation<select value={method} onChange={e=>aggregate(e.target.value)}>{options(['Count','Sum','Average'])}</select></label>}
 {kind!=='Histogram'&&(!grouped||method!=='Count')&&<label>Y field<select value={y} onChange={e=>vertical(e.target.value)}>{options(fields)}</select></label>}
 <label>Filter column<select value={filter_by} onChange={e=>{filter(e.target.value);input('')}}><option value="">All rows</option>{options(fields)}</select></label>
 {filter_by&&<label>Exact value<input value={value} maxLength={500} onChange={e=>input(e.target.value)}/></label>}
 <button onClick={draw}>{busy?'Calculating…':'Draw chart'}</button></fieldset></>}
 {error&&<p role="alert">{error}</p>}
 {data&&<><div className="homeActions"><b>{measure} by {x}{kind==='Heatmap'?' and '+y:''}</b>
 {pin&&<button onClick={()=>pin({kind,x,y,method,color,filter_by,value,wide:false})}>Pin chart</button>}
 <input type="color" hidden={!!panel} aria-label="Chart color" value={color} onChange={e=>paint(e.target.value)}/></div>
 <p>{kind==='Scatter'&&data.used>2000?'First 2,000 of ':''}{data.used.toLocaleString()} matching {data.used===1?"row":"rows"} · {data.excluded.toLocaleString()} excluded for blanks</p>
 {grouped&&<Insight rows={data.rows} measure={measure} x={x}/>}
 <div ref={host} style={{height:350,width:'100%',overflow:'hidden'}}/>
 <details><summary>View chart values</summary><div className="scroll"><table><tbody>{data.rows.map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div></details></>}
 </section>
}
function Insight({rows,measure,x}:Pick<Result,'rows'>&{measure:string,x:string}){
 const values=rows.map(r=>Number(r[1]))
 if(!values.length||!values.every(Number.isFinite))return null
 const high=Math.max(...values),low=Math.min(...values)
 const label=(n:number)=>rows.filter((_,i)=>values[i]===n).map(r=>r[0]).join(', ')
 return <p><b>Observed · {measure} by {x}</b> {high===low?
  high.toLocaleString(undefined,{maximumSignificantDigits:10})+' across '+rows.length+' group(s).':
  <>Highest in {label(high)} ({high.toLocaleString(undefined,{maximumSignificantDigits:10})}). Lowest in {label(low)} ({low.toLocaleString(undefined,{maximumSignificantDigits:10})}).</>}</p>
}

function Planner({props,pin}:{props:Props,pin?:(item:Panel)=>void}){
 const [prompt,type]=useState('Monthly sales and revenue by region')
 const [ai,toggle]=useState(false),[busy,wait]=useState(false)
 const [draft,set]=useState<Panel[]>([]),[notes,show]=useState<string[]>([])
 async function generate(){
  wait(true);set([]);show([])
  try{
   const result=await props.api('plan/'+props.name,{prompt,ai})
   set(result.panels);show(result.notes)
  }catch(e){show([(e as Error).message])}finally{wait(false)}
 }
 return <section>
 <h3>Dashboard suggestions</h3>
 <p>Try monthly sales, average reviews by state or row counts by status. Previews use all rows. Shared filters apply after pinning.</p>
 <fieldset className="chartControls" disabled={busy}>
 <label>Dashboard prompt<textarea maxLength={600} rows={3} value={prompt} onChange={e=>{type(e.target.value);set([]);show([])}}/></label>
 <label><input style={{width:18}} type="checkbox" checked={ai} onChange={e=>{toggle(e.target.checked);set([]);show([])}}/>Use AI (sends prompt and column names to OpenAI)</label>
 <button disabled={!prompt.trim()} onClick={generate}>{busy?'Planning…':'Generate preview'}</button>
 </fieldset>
 {notes.map(n=><p key={n}>{n}</p>)}
 {notes.length>0&&!draft.length&&<p>No charts generated. Check available fields or change the prompt.</p>}
 <div className="pinGrid">{draft.map((panel,i)=><article key={i}>
 <ChartEditor {...props} panel={panel} pin={pin}/>
 </article>)}</div>
 </section>
}

type Layout={panels:Panel[],filter_by:string,value:string}
export default function Explorer(props:Props){
 const [layout,set]=useState<Layout>(),[status,message]=useState(''),[saving,lock]=useState(false)
 const [field,choose]=useState(''),[value,input]=useState('')
 const drag=useRef<number|null>(null)
 const path='layout/'+props.name
 useEffect(()=>{
  let live=true
  props.api(path).then((data:Layout)=>{
   if(live){set(data);choose(data.filter_by);input(data.value)}
  }).catch(e=>{if(live)message(e.message)})
  return ()=>{live=false}
 },[path])
 if(!layout)return <><ChartEditor {...props}/><p>{status||'Loading dashboard…'}</p></>
 const {panels,filter_by}=layout
 function update(changes:Partial<Layout>){
  set({...layout!,...changes});message('Unsaved changes')
 }
 function move(from:number,to:number){
  const next=panels.slice()
  next.splice(to,0,next.splice(from,1)[0])
  update({panels:next})
 }
 async function save(){
  lock(true)
  try{await props.api(path,layout);message('Dashboard saved')}
  catch(e){message((e as Error).message)}finally{lock(false)}
 }
 return <>
 <ChartEditor {...props} pin={saving||panels.length>=12?undefined:p=>update({panels:[...panels,p]})}/>
 <Business {...props}/>
 <Statistics {...props}/>
 <Planner props={props} pin={saving||panels.length>=12?undefined:p=>update({panels:[...panels,p]})}/>
 <h3>Dashboard builder · {panels.length}/12</h3>
 <p>Pin charts above. Drag a chart by its title or use the arrows. Saving replaces this dataset’s layout.</p>
 <fieldset className="chartControls" disabled={saving}>
 <label>Shared filter<select value={field} onChange={e=>{choose(e.target.value);input('')}}>
 <option value="">Individual filters</option>{options(props.fields)}</select></label>
 {field&&<label>Shared value<input maxLength={500} value={value} onChange={e=>input(e.target.value)}/></label>}
 <button disabled={!field||!value} onClick={()=>update({filter_by:field,value})}>Apply to pins</button>
 <button onClick={()=>{choose('');input('');update({filter_by:'',value:''})}}>Restore individual filters</button>
 <button onClick={save}>Save dashboard</button>
 </fieldset>
 <p role="status">{saving?'Saving…':status}</p>
 {filter_by&&<p>All pins use {filter_by} = {layout.value} in place of individual filters.</p>}
 <div className="pinGrid">{panels.map((item,i)=>{
  const panel=filter_by?{...item,filter_by,value:layout.value}:item
  return <article key={i} className={item.wide?'full':''} onDragOver={e=>e.preventDefault()}
   onDrop={e=>{e.preventDefault();if(!saving&&drag.current!==null)move(drag.current,i);drag.current=null}}>
   <strong draggable={!saving} style={{cursor:'grab'}} onDragStart={e=>{drag.current=i;e.dataTransfer.setData('text/plain',item.kind)}} onDragEnd={()=>drag.current=null}>
   ⠿ {i+1}. {item.kind} {panel.filter_by&&' · '+panel.filter_by+' = '+panel.value}</strong>
   <fieldset disabled={saving} className="chartControls">
   <button aria-label="Move earlier" disabled={!i} onClick={()=>move(i,i-1)}>↑</button>
   <button aria-label="Move later" disabled={i===panels.length-1} onClick={()=>move(i,i+1)}>↓</button>
   <button onClick={()=>update({panels:panels.map(p=>p===item?{...p,wide:!p.wide}:p)})}>{item.wide?'Half width':'Full width'}</button>
   <button onClick={()=>update({panels:panels.filter(p=>p!==item)})}>Unpin</button>
   </fieldset>
   <ChartEditor key={JSON.stringify(panel)} {...props} panel={panel}/>
  </article>
 })}</div>
 </>
}
