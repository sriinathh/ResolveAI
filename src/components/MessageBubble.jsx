import { Bot, CheckCheck, Paperclip } from 'lucide-react'
import Avatar from './Avatar.jsx'
import SourceReferences from './SourceReferences.jsx'
export default function MessageBubble({ message, conversation }) {
  const mine=message.from==='agent', ai=message.from==='ai', note=message.from==='note'
  return <div className={`message-row ${mine?'message-mine':''} ${ai?'message-ai':''} ${note?'message-note':''}`}>{!mine&&<Avatar conversation={ai?{initials:'âœ¦',color:'purple'}:note?{initials:'N',color:'gold'}:conversation} size="sm"/>}<div className="message-stack">{(mine||ai||note)&&<span className="message-author">{ai?<><Bot size={12}/> Resolve AI</>:note?'Internal note':(message.author||'You')}</span>}<div className={`message-bubble ${mine?'bubble-mine':''} ${ai?'bubble-ai':''} ${note?'bubble-note':''}`}>{message.text}{message.attachment&&<div className="attachment-preview"><span className="attachment-icon"><Paperclip size={16}/></span><span><b>{message.attachment}</b><small>Preview attachment Â· 1.2 MB</small></span></div>}</div>{ai&&<SourceReferences sources={message.sources}/>}<div className="message-time">{message.time}{mine&&<CheckCheck size={13} className="read-check"/>}</div></div></div>
}


