import {useState} from 'react'

export function RecoveryEmail({api}:{api:(path:string,body?:object)=>Promise<any>}){
 const [pending,prefill]=useState('')
 const [open,toggle]=useState(false),[email,set]=useState(''),[enabled,enable]=useState(false)
 const [message,note]=useState(''),[busy,wait]=useState(false)
 async function perform(action:()=>Promise<void>){
  wait(true);note('')
  try{await action()}catch(e){note((e as Error).message)}finally{wait(false)}
 }
 return <>
 <button disabled={busy} onClick={()=>perform(async()=>{
  toggle(true);enable(false);set('')
  const data=await api('recovery/email')
  prefill(data.pending);set(data.email);enable(data.configured)
 })}>Recovery email</button>
 {open&&<dialog className="recoveryDialog mailDialog" ref={el=>{if(el&&!el.open)el.showModal()}} onClose={()=>toggle(false)}>
 <h2>Recovery email</h2>
 <p>{email?'Verified email: '+email:pending?'Unverified email: '+pending:'No verified email yet.'}</p>
 {!enabled&&!busy&&!message&&<p>Email delivery needs SMTP settings. See LOCAL.md. Your saved recovery code still works.</p>}
 {enabled&&<>
 <form onSubmit={e=>{
  e.preventDefault()
  const form=e.currentTarget
  const body=Object.fromEntries(new FormData(form))
  void perform(async()=>{await api('recovery/enroll',body);form.reset();note('Check your inbox. The code expires in 15 minutes.')})
 }}>
 <label>Email address<input type="email" name="email" defaultValue={pending} required autoComplete="email"/></label>
 <label>Current password<input type="password" name="password" required autoComplete="current-password"/></label>
 <button disabled={busy}>Send verification code</button></form>
 <form onSubmit={e=>{
  e.preventDefault()
  const form=e.currentTarget
  const body=Object.fromEntries(new FormData(form))
  void perform(async()=>{const data=await api('recovery/verify',body);set(data.email);prefill('');form.reset();note('Recovery email verified.')})
 }}>
 <label>Verification code<input name="code" required autoComplete="one-time-code"/></label>
 <button disabled={busy}>Verify email</button></form></>}
 <p role="status">{message}</p>
 <button type="button" disabled={busy} onClick={()=>toggle(false)}>Close</button>
 </dialog>}
 </>
}
