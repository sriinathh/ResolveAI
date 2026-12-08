import { CheckCircle2, Database, FileText, Layers3 } from 'lucide-react'
export default function KnowledgeBaseStats({stats}) {
 const cards=[['Documents',stats?.documents,FileText],['Indexed chunks',stats?.chunks,Layers3],['Ready',stats?.ready,CheckCircle2],['Vector store',stats?stats.vector_store_healthy?'Connected':'Unavailable':'Checking…',Database]]
 return <section className="knowledge-stats">{cards.map(([label,value,Icon])=><article key={label}><span><Icon size={16}/></span><div><small>{label}</small><b>{value??'—'}</b></div></article>)}</section>
}
