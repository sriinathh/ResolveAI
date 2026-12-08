import { ArrowUpRight, Check, ChevronDown } from 'lucide-react'
import Avatar from './Avatar.jsx'

export default function ChatHeader({ conversation, onClose, onToggleDetails, canManage = true }) {
  return <header className="chat-header">
    <Avatar conversation={conversation} size="md" online={conversation.online}/>
    <div className="chat-customer"><div className="chat-customer-name">{conversation.name}<span className="online-label">{conversation.online?'Online':'Offline'}</span></div><div className="chat-subtitle">{conversation.topic} <span>·</span> {conversation.reference||conversation.id}</div></div>
    <div className="header-actions">{canManage&&<button className="close-ticket" onClick={onClose}><Check size={15}/>{conversation.status==='Closed'?'Reopen':'Close'}<ChevronDown size={13}/></button>}<button className="details-toggle" onClick={onToggleDetails}>Details <ArrowUpRight size={14}/></button></div>
  </header>
}
