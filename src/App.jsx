import { useCallback, useEffect, useRef, useState } from 'react'
import AppLayout from './components/AppLayout.jsx'
import AuthScreen from './components/AuthScreen.jsx'
import { aiService, apiErrorMessage, authService, dashboardService, notificationService, ticketService, userService } from './services/api.js'
import { normalizeMessage, normalizeTicket } from './services/normalize.js'

export default function App() {
  const [token,setToken]=useState(()=>localStorage.getItem('resolveai_token')),[user,setUser]=useState(null),[authReady,setAuthReady]=useState(false)
  const [conversations,setConversations]=useState([]),[selected,setSelected]=useState(null),[selectedFolder,setSelectedFolder]=useState('My inbox'),[filter,setFilter]=useState('Open'),[query,setQuery]=useState(''),[listSearch,setListSearch]=useState(''),[detailsCollapsed,setDetailsCollapsed]=useState(false)
  const [agents,setAgents]=useState([]),[customers,setCustomers]=useState([]),[teams,setTeams]=useState([]),[notifications,setNotifications]=useState([]),[unreadCount,setUnreadCount]=useState(0),[dashboardStats,setDashboardStats]=useState(null)
  const [classifications,setClassifications]=useState({}),[summaries,setSummaries]=useState({}),[widgetTicketId,setWidgetTicketId]=useState(null),[widgetMessages,setWidgetMessages]=useState([])
  const [loading,setLoading]=useState(true),[notice,setNotice]=useState(null)
  const [typingUser,setTypingUser]=useState('')
  const socketRef=useRef(null),typingTimeoutRef=useRef(null)
  const notify=(message,type='success')=>{setNotice({message,type});window.clearTimeout(notify.timer);notify.timer=window.setTimeout(()=>setNotice(null),3500)}
  useEffect(()=>{if(!token){setAuthReady(true);setLoading(false);return}let active=true;authService.me().then(value=>{if(active)setUser(value)}).catch(()=>{localStorage.removeItem('resolveai_token');if(active){setToken(null);setUser(null)}}).finally(()=>{if(active){setAuthReady(true);setLoading(false)}});return()=>{active=false}},[])

  const acceptSession=result=>{localStorage.setItem('resolveai_token',result.access_token);setToken(result.access_token);setUser(result.user);setAuthReady(true);setLoading(true)}
  const logout=()=>{localStorage.removeItem('resolveai_token');if(user)sessionStorage.removeItem('resolveai_widget_ticket_'+user.id);setWidgetTicketId(null);setWidgetMessages([]);setToken(null);setUser(null);setConversations([]);setSelected(null);setLoading(false)}

  const loadTickets=useCallback(async()=>{
    if(!user)return
    const params={page:1,page_size:100,search:query||undefined}
    if(filter&&filter!=='All')params.status=filter.toLowerCase()
    if(user.role!=='customer'){
      if(selectedFolder==='My inbox')params.assigned_agent_id=user.id
      if(selectedFolder==='Unassigned')params.unassigned=true
      if(selectedFolder==='Created by Me')params.created_by_me=true
      const team=teams.find(item=>item.name===selectedFolder)
      if(team)params.team_id=team.id
    }
    const result=await ticketService.list(params)
    const next=result.items.map(ticket=>normalizeTicket(ticket))
    setConversations(previous=>next.map(ticket=>({...ticket,messages:previous.find(item=>item.id===ticket.id)?.messages||[]})))
    setSelected(current=>next.some(ticket=>ticket.id===current)?current:(next[0]?.id??null))
  },[user,query,selectedFolder,filter,teams])
  const refreshStats=()=>dashboardService.stats().then(setDashboardStats).catch(()=>{})
  useEffect(()=>{if(user?.role!=='customer')return;const saved=Number(sessionStorage.getItem('resolveai_widget_ticket_'+user.id));if(!saved)return;setWidgetTicketId(saved);ticketService.messages(saved).then(rows=>setWidgetMessages(rows.map(normalizeMessage))).catch(()=>{sessionStorage.removeItem('resolveai_widget_ticket_'+user.id);setWidgetTicketId(null);setWidgetMessages([])})},[user])
  const refreshNotifications=()=>notificationService.list().then(rows=>{setNotifications(rows);setUnreadCount(rows.filter(item=>!item.is_read).length)}).catch(()=>{})
  const refreshConversation=async id=>{const [ticket,messages]=await Promise.all([ticketService.get(id),ticketService.messages(id)]);const normalized=normalizeTicket(ticket,messages);setConversations(previous=>previous.map(item=>item.id===id?normalized:item));return normalized}

  useEffect(()=>{
    if(!user)return;let active=true
    Promise.all([userService.agents(),userService.teams(),dashboardService.stats(),notificationService.list(),user.role==='customer'?Promise.resolve([]):userService.customers()])
      .then(([agentRows,teamRows,stats,notifs,customerRows])=>{if(!active)return;setAgents(agentRows);setTeams(teamRows);setDashboardStats(stats);setNotifications(notifs);setUnreadCount(notifs.filter(item=>!item.is_read).length);setCustomers(customerRows)})
      .catch(error=>{if(active)notify(apiErrorMessage(error),'error')})
    return()=>{active=false}
  },[user])

  useEffect(()=>{if(!user)return;let active=true;setLoading(true);loadTickets().catch(error=>{if(active)notify(apiErrorMessage(error),'error')}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[user,loadTickets])

  useEffect(()=>{
    if(!user||selected==null)return;let active=true
    ticketService.messages(selected).then(rows=>{if(active){const messages=rows.map(normalizeMessage);setConversations(previous=>previous.map(item=>item.id===selected?{...item,messages,preview:[...messages].reverse().find(message=>message.from!=='note')?.text||item.preview}:item))}}).catch(error=>{if(active)notify(apiErrorMessage(error),'error')})
    return()=>{active=false}
  },[user,selected])

  useEffect(()=>{
    if(!user||selected==null)return
    let active=true,retry=0,timer
    const connect=()=>{
      if(!active)return
      const base=import.meta.env.VITE_API_BASE_URL||window.location.origin
      const endpoint=new URL(`/api/ws/tickets/${selected}`,base)
      endpoint.protocol=endpoint.protocol==='https:'?'wss:':'ws:'
      const socket=new WebSocket(endpoint)
      socketRef.current=socket
      socket.onopen=()=>{retry=0;socket.send(JSON.stringify({type:'authenticate',token:localStorage.getItem('resolveai_token')||''}))}
      socket.onmessage=event=>{
        let payload;try{payload=JSON.parse(event.data)}catch{return}
        if(payload.type==='typing'){
          setTypingUser(payload.active?payload.name:'')
          window.clearTimeout(typingTimeoutRef.current)
          if(payload.active)typingTimeoutRef.current=window.setTimeout(()=>setTypingUser(''),1800)
        }
        if(['message_created','ticket_updated','ticket_escalated'].includes(payload.type)){
          Promise.all([ticketService.get(selected),ticketService.messages(selected)]).then(([ticket,rows])=>{
            if(!active)return
            const normalized=normalizeTicket(ticket,rows)
            setConversations(previous=>previous.map(item=>item.id===selected?normalized:item))
          }).catch(()=>{})
          refreshStats();refreshNotifications()
        }
      }
      socket.onclose=()=>{if(active)timer=window.setTimeout(connect,Math.min(1000*2**retry++,15000))}
      socket.onerror=()=>socket.close()
    }
    connect()
    return()=>{active=false;window.clearTimeout(timer);window.clearTimeout(typingTimeoutRef.current);socketRef.current?.close();socketRef.current=null;setTypingUser('')}
  },[user,selected])

  const sendTyping=active=>{const socket=socketRef.current;if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:'typing',active}))}

  useEffect(()=>{
    if(!user)return
    let active=true,retry=0,timer,socket
    const connect=()=>{
      if(!active)return
      const base=import.meta.env.VITE_API_BASE_URL||window.location.origin
      const endpoint=new URL('/api/ws/notifications',base)
      endpoint.protocol=endpoint.protocol==='https:'?'wss:':'ws:'
      socket=new WebSocket(endpoint)
      socket.onopen=()=>{retry=0;socket.send(JSON.stringify({type:'authenticate',token:localStorage.getItem('resolveai_token')||''}))}
      socket.onmessage=event=>{let payload;try{payload=JSON.parse(event.data)}catch{return}if(payload.type==='notification'){refreshNotifications();refreshStats();loadTickets().catch(()=>{})}}
      socket.onclose=()=>{if(active)timer=window.setTimeout(connect,Math.min(1000*2**retry++,15000))}
      socket.onerror=()=>socket.close()
    }
    connect()
    return()=>{active=false;window.clearTimeout(timer);socket?.close()}
  },[user,loadTickets])

  const updateTicket=async(id,payload)=>{
    try{const result=await ticketService.update(id,payload);const normalized=normalizeTicket(result);setConversations(previous=>previous.map(item=>item.id===id?{...item,...normalized,messages:item.messages}:item));refreshStats();refreshNotifications();notify('Ticket updated');return result}
    catch(error){notify(apiErrorMessage(error),'error');return null}
  }
  const sendMessage=async(id,text,type='agent')=>{
    try{
      if(user.role==='customer'&&type==='agent'){
        const result=await aiService.ragChat({ticket_id:id,message:text});await refreshConversation(id);refreshStats();refreshNotifications()
        if(result.escalation_required)notify('A support teammate has been notified.','success')
        else if(result.ai_status==='human_takeover')notify('A human teammate is handling this conversation.','success')
        return result
      }
      const saved=await ticketService.sendMessage(id,{message_text:text,message_type:type==='note'?'internal_note':undefined});const message=normalizeMessage(saved);setConversations(previous=>previous.map(item=>item.id===id?{...item,messages:[...item.messages,message],preview:text,unread:0}:item));refreshNotifications();notify(type==='note'?'Internal note added':'Reply sent');return saved
    }catch(error){const message=apiErrorMessage(error);notify(message,'error');throw new Error(message)}
  }
  const createTicket=async()=>{
    try{let payload
      if(user.role==='customer')payload={subject:'New support conversation',description:'New conversation started'}
      else{const customer=customers[0];if(!customer){notify('Create a customer account before opening a ticket.','error');return}payload={subject:'New customer conversation',description:'New conversation started by support.',customer_id:customer.id}}
      const ticket=await ticketService.create(payload);const normalized=normalizeTicket(ticket);setConversations(previous=>[normalized,...previous]);setSelected(ticket.id);refreshStats();refreshNotifications();notify('Conversation created')
    }catch(error){notify(apiErrorMessage(error),'error')}
  }
  const assignAgent=async(id,name)=>{const agent=agents.find(item=>item.full_name===name);await updateTicket(id,{assigned_agent_id:agent?.id??null})}
  const assignTeam=async(id,name)=>{const team=teams.find(item=>item.name===name);await updateTicket(id,{team_id:team?.id??null})}
  const markAllNotificationsRead=async()=>{try{await notificationService.markAllRead();setNotifications(previous=>previous.map(item=>({...item,is_read:true})));setUnreadCount(0)}catch(error){notify(apiErrorMessage(error),'error')}}
  const markNotificationRead=async(id)=>{try{const wasUnread=notifications.some(item=>item.id===id&&!item.is_read);const item=await notificationService.markRead(id);setNotifications(previous=>previous.map(n=>n.id===id?item:n));if(wasUnread)setUnreadCount(previous=>Math.max(0,previous-1));setSelected(item.ticket_id)}catch(error){notify(apiErrorMessage(error),'error')}}
  const classifyTicket=async id=>{try{const result=await aiService.classifyTicket(id);setClassifications(previous=>({...previous,[id]:result}));notify('Classification is ready for review');return result}catch(error){notify(apiErrorMessage(error),'error');throw error}}
  const applyClassification=async id=>{const result=classifications[id];if(!result)return;const priority={Low:'low',Medium:'medium',High:'high',Urgent:'urgent'}[result.priority];await updateTicket(id,{category:result.category,priority});setClassifications(previous=>({...previous,[id]:null}))}
  const summarizeTicket=async id=>{try{const result=await aiService.summarize(id);setSummaries(previous=>({...previous,[id]:result}));notify('Ticket summary generated');return result}catch(error){notify(apiErrorMessage(error),'error');throw error}}
  const suggestReplies=async id=>{try{return await aiService.suggestReply(id)}catch(error){notify(apiErrorMessage(error),'error');throw error}}
  const escalateTicket=async(id,reason='Support staff requested human follow-up')=>{try{const result=await aiService.escalate(id,reason);await refreshConversation(id);refreshStats();refreshNotifications();notify('Ticket escalated to the support team');return result}catch(error){notify(apiErrorMessage(error),'error');throw error}}
  const widgetChat=async text=>{try{let id=widgetTicketId;if(!id){const ticket=await ticketService.create({subject:'Website chat',description:'Website chat started.'});id=ticket.id;setWidgetTicketId(id);if(user?.id)sessionStorage.setItem('resolveai_widget_ticket_'+user.id,String(id))}const response=await aiService.ragChat({ticket_id:id,message:text});const normalized=await refreshConversation(id);setWidgetMessages(normalized.messages);setConversations(previous=>[normalized,...previous.filter(item=>item.id!==normalized.id)]);setSelected(id);refreshStats();refreshNotifications();return response}catch(error){notify(apiErrorMessage(error),'error');throw new Error(apiErrorMessage(error))}}

  if(!authReady||loading&&token&&!user)return <main className="auth-screen"><div className="auth-loading">Connecting to your ResolveAI workspaceâ€¦</div></main>
  if(!user)return <AuthScreen onLogin={async payload=>acceptSession(await authService.login(payload))} onRegister={async payload=>acceptSession(await authService.register(payload))}/>

  return <><AppLayout {...{conversations,setConversations,selected,setSelected,selectedFolder,setSelectedFolder,filter,setFilter,query,setQuery,listSearch,setListSearch,detailsCollapsed,setDetailsCollapsed,widgetChat,widgetMessages,agents,teams,customers,currentUser:user,typingUser,onTyping:sendTyping,unreadCount,dashboardStats,notifications,classifications,summaries,onClassifyTicket:classifyTicket,onApplyClassification:applyClassification,onSummarizeTicket:summarizeTicket,onSuggestReply:suggestReplies,onEscalateTicket:escalateTicket,onReadNotification:markNotificationRead,onReadAllNotifications:markAllNotificationsRead,onSend:(id,text)=>sendMessage(id,text,'agent'),onNote:(id,text)=>sendMessage(id,text,'note'),onClose:id=>{const item=conversations.find(c=>c.id===id);return updateTicket(id,{status:item?.status==='Closed'?'open':'closed'})},onPriority:id=>{const item=conversations.find(c=>c.id===id);const next={Low:'medium',Normal:'high',High:'urgent',Urgent:'low'}[item?.priority]||'medium';return updateTicket(id,{priority:next})},onAssignee:assignAgent,onTeam:assignTeam,onNew:createTicket,onLogout:logout}}/>{notice&&<div className={`app-toast toast-${notice.type}`} role="status">{notice.message}<button onClick={()=>setNotice(null)}>Ã—</button></div>}{loading&&conversations.length===0&&<div className="workspace-loading">Loading conversationsâ€¦</div>}</>
}



