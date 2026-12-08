import { Sparkles } from 'lucide-react'
import { useEffect, useRef } from 'react'
import ChatHeader from './ChatHeader.jsx'
import MessageBubble from './MessageBubble.jsx'
import MessageComposer from './MessageComposer.jsx'
export default function ChatWorkspace({ conversation, onClose, onSend, onNote, onSuggest, mode, setMode, onToggleDetails, mobileBack, canManage = true, typingUser, onTyping }) {
  const bottom=useRef(null)
  useEffect(()=>{bottom.current?.scrollIntoView({behavior:'smooth'})},[conversation.messages])
  return <main className="chat-workspace"><div className="mobile-chat-back"><button onClick={mobileBack}>‹ All messages</button></div><ChatHeader conversation={conversation} onClose={onClose} onToggleDetails={onToggleDetails} canManage={canManage}/>{conversation.isEscalated&&<div className="ai-escalation-banner" role="status">A support teammate has been notified. AI replies are paused while a person handles this conversation.</div>}<div className="thread-scroll"><div className="thread-date"><span/>Today<span/></div><div className="topic-chip"><Sparkles size={12}/> Conversation started · {conversation.topic}</div>{conversation.messages.map((m,i)=><MessageBubble key={`${conversation.id}-${i}`} message={m} conversation={conversation}/>)}{typingUser&&<div className="typing-indicator" role="status">{typingUser} is typing...</div>}<div ref={bottom}/></div><div className="composer-wrap"><MessageComposer onSend={onSend} onNote={onNote} onSuggest={onSuggest} onTyping={onTyping} mode={mode} setMode={setMode} allowNotes={canManage}/></div></main>
}
