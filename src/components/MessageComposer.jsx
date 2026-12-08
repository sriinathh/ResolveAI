import { FilePlus2, Send, Sparkles } from 'lucide-react'
import { useRef, useState } from 'react'

export default function MessageComposer({ onSend, onNote, onSuggest, onTyping, mode, setMode, allowNotes = true }) {
  const [text,setText]=useState(''),[error,setError]=useState(''),[errorKind,setErrorKind]=useState(''),[suggestions,setSuggestions]=useState([]),[busy,setBusy]=useState(false)
  const typingTimer=useRef(null)
  const submit=async event=>{event.preventDefault();if(!text.trim()||busy)return;setError('');setBusy(true);onTyping?.(false);try{await (mode==='Note'?onNote:onSend)(text.trim());setText('')}catch(err){setErrorKind('send');setError(err?.message||'Could not send. Your draft is still here.')}finally{setBusy(false)}}
  const suggest=async()=>{if(!onSuggest)return;setBusy(true);setError('');setErrorKind('suggest');try{const result=await onSuggest();setSuggestions([result.professional,result.friendly,result.short].filter(Boolean))}catch(err){setError(err?.message||'Could not generate suggestions. Retry when ready.')}finally{setBusy(false)}}
  const changeText=value=>{setText(value);onTyping?.(Boolean(value.trim()));window.clearTimeout(typingTimer.current);if(value.trim())typingTimer.current=window.setTimeout(()=>onTyping?.(false),1200)}
  return <form className={`composer ${mode==='Note'?'composer-note':''}`} onSubmit={submit}>
    <div className="composer-mode"><button type="button" className={mode==='Reply'?'mode-active':''} onClick={()=>setMode('Reply')}><Send size={13}/> Reply</button>{allowNotes&&<button type="button" className={mode==='Note'?'mode-active':''} onClick={()=>setMode('Note')}><FilePlus2 size={13}/> Note</button>}<span className="mode-divider"/>{onSuggest&&<button type="button" className="mode-assist" title="Generate editable reply suggestions" onClick={suggest} disabled={busy}><Sparkles size={14}/> {busy?'Generating…':'AI assist'}</button>}</div>
    {suggestions.length>0&&<div className="ai-suggestions" aria-label="Suggested replies">{suggestions.map((reply,i)=><button type="button" key={i} onClick={()=>{setText(reply);setSuggestions([])}}>{reply}</button>)}</div>}
    {error&&<div className="composer-error" role="alert">{error} <button type="button" onClick={errorKind==='send'?submit:suggest}>Retry</button></div>}
    <textarea rows="2" value={text} onChange={event=>changeText(event.target.value)} onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();submit(event)}}} placeholder={mode==='Note'?'Add an internal note...':'Write a reply...'} aria-label={mode==='Note'?'Internal note':'Reply message'}/>
    <div className="composer-footer"><span className="composer-hint">Enter to send · Shift+Enter for new line</span><button className="send-button" type="submit" disabled={!text.trim()||busy}>{mode==='Note'?'Add note':'Send'} <Send size={14}/></button></div>
  </form>
}
