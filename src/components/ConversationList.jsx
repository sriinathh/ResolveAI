import { Plus, Search } from 'lucide-react'
import ConversationItem from './ConversationItem.jsx'

export default function ConversationList({ conversations, selectedId, onSelect, filter, setFilter, sort, setSort, listSearch, setListSearch, onNew }) {
  return <section className="conversation-list"><div className="list-header"><div><h2>Messages</h2><span className="result-count">{conversations.length} conversations</span></div><button className="icon-btn" onClick={onNew} aria-label="New conversation"><Plus size={17}/></button></div>
    <div className="list-tools"><label className="filter-select">Status<select value={filter} onChange={event=>setFilter(event.target.value)}><option>All</option><option>Open</option><option>Pending</option><option>Resolved</option><option>Closed</option></select></label><label className="filter-select">Sort<select value={sort} onChange={event=>setSort(event.target.value)}><option>Recent</option><option>Oldest</option></select></label></div>
    <label className="list-search"><Search size={15}/><input placeholder="Search conversations" value={listSearch} onChange={event=>setListSearch(event.target.value)}/></label>
    <div className="conversation-scroll">{conversations.length?conversations.map(conversation=><ConversationItem key={conversation.id} conversation={conversation} selected={selectedId===conversation.id} onClick={()=>onSelect(conversation.id)}/>):<div className="empty-list">No conversations found</div>}</div>
    <div className="list-footer"><span className="live-dot"/> Showing {conversations.length} accessible conversations</div>
  </section>
}
