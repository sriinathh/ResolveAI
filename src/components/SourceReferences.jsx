import { useState } from 'react'
import { ChevronDown, FileText } from 'lucide-react'
export default function SourceReferences({sources=[]}) {
 const [open,setOpen]=useState(false)
 if(!sources.length)return null
 return <section className="source-references"><button onClick={()=>setOpen(v=>!v)} aria-expanded={open}><FileText size={13}/>{sources.length} {sources.length===1?'source':'sources'}<ChevronDown size={13}/></button>{open&&<div className="source-reference-list">{sources.map((source,index)=><article key={`${source.document_id}-${source.chunk_index}-${index}`}><b>{source.filename}</b><small>{source.page_number?`Page ${source.page_number} · `:''}Excerpt</small><p>{source.excerpt}</p></article>)}</div>}</section>
}
