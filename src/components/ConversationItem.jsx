import { CheckCheck } from 'lucide-react'
import Avatar from './Avatar.jsx'
export default function ConversationItem({ conversation:c, selected, onClick }) {
  return <button className={`conversation-item ${selected?'conversation-selected':''}`} onClick={onClick}><Avatar conversation={c} size="md" online={c.online}/><span className="conversation-copy"><span className="conversation-name">{c.name}<span className="conversation-company">{c.company}</span></span><span className="conversation-preview"><CheckCheck size={12}/>{c.preview}</span></span><span className="conversation-meta"><time>{c.time}</time>{c.unread>0&&<i className="unread-dot"/>}</span></button>
}
