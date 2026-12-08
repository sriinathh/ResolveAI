import { Bell, CheckCheck, X } from 'lucide-react'

export default function NotificationPanel({ notifications = [], onRead, onReadAll, onClose }) {
  const unread=notifications.some(item=>!item.is_read)
  return <section className="notification-panel"><header><span><Bell size={15}/> Notifications</span><div>{unread&&<button onClick={onReadAll}>Mark all read</button>}<button onClick={onClose} aria-label="Close notifications"><X size={15}/></button></div></header><div className="notification-list">{notifications.length?notifications.map(item=><button key={item.id} className={`notification-item ${item.is_read?'is-read':''}`} onClick={()=>onRead(item)}><span className="notification-icon"><CheckCheck size={14}/></span><span><b>{item.title}</b><small>{item.message}</small><time>{new Date(item.created_at).toLocaleString()}</time></span>{!item.is_read&&<i/>}</button>):<div className="notification-empty">You’re all caught up.</div>}</div></section>
}
