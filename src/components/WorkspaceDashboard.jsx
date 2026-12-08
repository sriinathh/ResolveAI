import { useEffect, useState } from 'react'
import { Activity, AlertTriangle, CheckCircle2, Clock3, Ticket, Users } from 'lucide-react'
import { dashboardService, apiErrorMessage } from '../services/api.js'

const cards=[['Total tickets','total',Ticket],['Open','open',Activity],['Pending','pending',Clock3],['Resolved','resolved',CheckCircle2],['Urgent','urgent',AlertTriangle],['Escalated','escalated',AlertTriangle]]

export default function WorkspaceDashboard({user,stats,tickets=[],onOpenTicket}) {
  const [performance,setPerformance]=useState([]),[error,setError]=useState('')
  useEffect(()=>{if(user?.role==='customer')return;dashboardService.agentPerformance().then(setPerformance).catch(err=>setError(apiErrorMessage(err)))},[user])
  const values=user?.role==='customer'?cards.slice(0,4):cards
  return <main className="workspace-page"><header className="workspace-page-heading"><span>RESOLVEAI WORKSPACE</span><h1>{user?.role==='admin'?'Admin dashboard':user?.role==='agent'?'Agent overview':'Your support history'}</h1><p>{user?.role==='customer'?'Review your support requests and their current status.':'Live counts from tickets in your organization.'}</p></header>
    <section className="workspace-metric-grid">{values.map(([label,key,Icon])=><article key={key}><span><Icon size={16}/></span><small>{label}</small><b>{stats?.[key]??'—'}</b></article>)}</section>
    {user?.role!=='customer'&&<section className="workspace-panel"><header><div><h2>Agent workload</h2><p>Assigned and resolved tickets by active agent.</p></div></header>{error&&<div role="alert">{error}</div>}{performance.length?performance.map(agent=><div className="workload-row" key={agent.agent_id}><b>{agent.full_name}</b><span>{agent.ticket_count} assigned</span><span>{agent.resolved_count} resolved</span><i style={{'--workload':`${Math.min(agent.ticket_count*8,100)}%`}}/></div>):<p className="workspace-empty">No agent workload data yet.</p>}</section>}
    <section className="workspace-panel"><header><div><h2>{user?.role==='customer'?'Your recent tickets':'Recent tickets'}</h2><p>{tickets.length} recent records available</p></div></header>{tickets.length?<div className="workspace-ticket-list">{tickets.slice(0,10).map(ticket=><button key={ticket.id} onClick={()=>onOpenTicket(ticket.id)}><span>#{ticket.id} · {ticket.subject||ticket.topic}</span><small>{ticket.status} · {ticket.priority} · {ticket.name}</small></button>)}</div>:<p className="workspace-empty">No tickets to show yet.</p>}</section>
  </main>
}
