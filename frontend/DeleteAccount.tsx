import {useState} from 'react'

type Props={name:string,api:(path:string,body?:object)=>Promise<any>,done:(message:string)=>Promise<void>}

export function DeleteAccount({name,api,done}:Props){
 const [open,toggle]=useState(false),[busy,wait]=useState(false),[email,setEmail]=useState('')
 const [error,warn]=useState(''),[sent,mark]=useState(false),[phrase,type]=useState('')
 const required='DELETE '+name
 async function run(task:()=>Promise<void>){
  wait(true);warn('')
  try{await task()}catch(e){warn((e as Error).message)}finally{wait(false)}
 }
 function close(){toggle(false);type('');mark(false);warn('');setEmail('')}
 return <>
 <button className="deleteLink" disabled={busy} onClick={()=>run(async()=>{
  toggle(true)
  const status=await api('recovery/email')
  setEmail(status.email||'-')
 })}>Delete account</button>
 {open&&<dialog className="recoveryDialog mailDialog deletion" aria-labelledby="deleteTitle"
 ref={node=>{if(node&&!node.open)node.showModal()}} onCancel={e=>{if(busy)e.preventDefault()}} onClose={close}>
 <h2 id="deleteTitle">Delete account for {name}?</h2>
 <p>This permanently removes your workspace, imported datasets, dashboards, saved connections and recovery settings. All sessions will end.</p>
 <p>Original files and external databases stay unchanged. Export anything you need before continuing.</p>
 {email&&<form onSubmit={e=>{
  e.preventDefault()
  const body=Object.fromEntries(new FormData(e.currentTarget))
  void run(async()=>{
   const result=await api('account/delete',body)
   await done(result.cleanupPending?'Account deleted. Workspace file cleanup is pending. Contact the local server owner.':'Account deleted. All sessions ended.')
  })
 }}>
 <label>Current password<input required type="password" name="password" autoComplete="current-password" maxLength={128}/></label>
 {email!=='-'&&<>
 <button type="button" disabled={busy} onClick={e=>{
  const password=new FormData(e.currentTarget.form!).get('password')
  if(!password){warn('Enter your current password first.');return}
  void run(async()=>{await api('account/deletion-code',{password});mark(true)})
 }}>Send deletion code</button>
 {sent&&<small>Check {email}. The deletion code expires in 15 minutes.</small>}
 <label>Deletion code<input required name="code" autoComplete="one-time-code"/></label>
 </>}
 <label>Type {required} to confirm<input name="confirmation" required autoComplete="off" value={phrase} onChange={e=>type(e.target.value)}/></label>
 <button className="destroy" disabled={busy||phrase!==required}>Permanently delete account</button>
 </form>}
 {error&&<p role="alert">{error}</p>}
 <button type="button" disabled={busy} onClick={close}>Cancel</button>
 </dialog>}
 </>
}
