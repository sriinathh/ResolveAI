const colors = ['coral', 'green', 'purple', 'blue', 'pink', 'gold', 'teal']
const initials = name => (name || '?').split(/\s+/).slice(0, 2).map(part => part[0]?.toUpperCase()).join('')
const timeLabel = value => value ? new Date(value).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''

export function normalizeMessage(message) {
  const types = { customer: 'customer', agent: 'agent', AI: 'ai', internal_note: 'note' }
  return { from: types[message.message_type] || 'customer', text: message.message_text, time: timeLabel(message.created_at), author: message.sender?.full_name, attachment: message.attachment_url || null, sources: message.source_references || [] }
}

export function normalizeTicket(ticket, messages = []) {
  const customer = ticket.customer || {}
  const team = ticket.team?.name || ticket.category || 'Customer'
  const messagesNormalized = messages.map(normalizeMessage)
  const last = [...messagesNormalized].reverse().find(message => message.from !== 'note')
  const latest = ticket.latest_message
  const name = customer.full_name || 'Customer'
  const colorIndex = [...name].reduce((sum, character) => sum + character.charCodeAt(0), 0) % colors.length
  const priority = { low: 'Low', medium: 'Normal', high: 'High', urgent: 'Urgent' }[ticket.priority] || 'Normal'
  const status = { open: 'Open', pending: 'Pending', resolved: 'Resolved', closed: 'Closed' }[ticket.status] || 'Open'
  return {
    id: ticket.id, createdById: ticket.created_by_id, updatedAt: ticket.updated_at, createdAt: ticket.created_at ? new Date(ticket.created_at).toLocaleDateString() : '', reference: `RA-${String(ticket.id).padStart(4, '0')}`, name, initials: initials(name), color: colors[colorIndex], company: team,
    email: customer.email || '', phone: 'â€”', customerId: ticket.customer_id, assignedAgentId: ticket.assigned_agent_id, teamId: ticket.team_id,
    isEscalated: ticket.is_escalated || false, aiEnabled: ticket.ai_enabled ?? true, escalationReason: ticket.escalation_reason || '',
    preview: last?.text || latest?.message_text || ticket.description, time: last?.time || timeLabel(latest?.created_at || ticket.updated_at), unread: 0, status, priority,
    team, assignee: ticket.assigned_agent?.full_name || 'Unassigned', online: false, topic: ticket.subject, messages: messagesNormalized,
  }
}

