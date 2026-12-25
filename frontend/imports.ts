type ImportItem={file:File,name:string,rows?:number,error?:string}
export function collect(files:File[],batch:ImportItem[],existing:string[]){
  files=files.filter(f=>/\.(csv|xlsx|xls|json|jsonl|ndjson|parquet)$/i.test(f.name))
  const used=new Set([...existing,...batch.map(item=>item.name)])
  const added=files.map(file=>{
   let base=file.name.toLowerCase().replace(/\.(csv|xlsx|xls|json|jsonl|ndjson|parquet)$/,'').replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'')||'dataset'
   if(!/^[a-z]/.test(base)||base.startsWith('sqlite_'))base='data_'+base
   let name=base.slice(0,63)
   for(let n=2;used.has(name);n++){
    const suffix='_'+n
    name=base.slice(0,63-suffix.length)+suffix
   }
   used.add(name)
   return {file,name}
  })
  return added
}
 export function validate(item:ImportItem,batch:ImportItem[],tables:Record<string,string[]>){
  if(item.rows!==undefined)return ''
  if(!item.file.size)return 'Empty file. Add a header and at least one data row.'
  if(item.file.size>500000000)return 'Exceeds 500 MB. Split this file into smaller files.'
  if(!/^[a-z][a-z0-9_]{0,62}$/.test(item.name)||item.name.startsWith('sqlite_'))return 'Use lowercase letters, numbers and underscores. Start with a letter.'
  if(Object.hasOwn(tables,item.name)||batch.some(other=>other!==item&&other.name===item.name))return 'Choose a unique table name.'
  return ''
 }
