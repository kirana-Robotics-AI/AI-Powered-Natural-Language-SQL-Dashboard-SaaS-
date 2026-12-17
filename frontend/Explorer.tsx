import {useEffect,useRef,useState} from 'react'
import * as charts from 'echarts'

type Result={rows:[string|number,string|number,number?][],used:number,excluded:number}
const options=(values:string[])=>values.map(v=><option key={v}>{v}</option>)
export default function Explorer({name,fields,api}:{name:string,fields:string[],api:(path:string,body:object)=>Promise<Result>}){
 const [kind,chart]=useState('Bar'),[method,aggregate]=useState('Count')
 const [x,horizontal]=useState(['month','category','region','city'].find(c=>fields.includes(c))||fields[0])
 const [y,vertical]=useState(['total_value','price','qty'].find(c=>fields.includes(c))||fields[1]||fields[0])
 const [filter_by,filter]=useState(''),[value,input]=useState(''),[color,paint]=useState('#108572')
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
 return <section className="explorer">
 <h3>Chart explorer</h3>
 <p>Build a chart from {name}. These filters apply only to this chart.</p>
 <fieldset disabled={busy} onChange={()=>{set(undefined);warn('')}} className="chartControls">
 <label>Chart type<select value={kind} onChange={e=>chart(e.target.value)}>{options(['Bar','Line','Pie','Histogram','Scatter','Heatmap'])}</select></label>
 <label>X field<select value={x} onChange={e=>horizontal(e.target.value)}>{options(fields)}</select></label>
 {grouped&&<label>Aggregation<select value={method} onChange={e=>aggregate(e.target.value)}>{options(['Count','Sum','Average'])}</select></label>}
 {kind!=='Histogram'&&(!grouped||method!=='Count')&&<label>Y field<select value={y} onChange={e=>vertical(e.target.value)}>{options(fields)}</select></label>}
 <label>Filter column<select value={filter_by} onChange={e=>{filter(e.target.value);input('')}}><option value="">All rows</option>{options(fields)}</select></label>
 {filter_by&&<label>Exact value<input value={value} maxLength={500} onChange={e=>input(e.target.value)}/></label>}
 <button onClick={draw}>{busy?'Calculating…':'Draw chart'}</button></fieldset>
 {error&&<p role="alert">{error}</p>}
 {data&&<><div className="homeActions"><b>{measure} by {x}{kind==='Heatmap'?' and '+y:''}</b>
 <input type="color" aria-label="Chart color" value={color} onChange={e=>paint(e.target.value)}/></div>
 <p>{kind==='Scatter'&&data.used>2000?'First 2,000 of ':''}{data.used.toLocaleString()} matching {data.used===1?"row":"rows"} · {data.excluded.toLocaleString()} excluded for blanks</p>
 <div ref={host} style={{height:350,width:'100%',overflow:'hidden'}}/>
 <details><summary>View chart values</summary><div className="scroll"><table><tbody>{data.rows.map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div></details></>}
 </section>
}
