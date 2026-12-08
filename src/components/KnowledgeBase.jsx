import { useCallback, useEffect, useState } from 'react'
import { knowledgeService, apiErrorMessage } from '../services/api.js'
import DocumentUpload from './DocumentUpload.jsx'
import DocumentTable from './DocumentTable.jsx'
import KnowledgeBaseStats from './KnowledgeBaseStats.jsx'
import DocumentPreview from './DocumentPreview.jsx'

export default function KnowledgeBase({currentUser}) {
  const [documents,setDocuments]=useState([]),[stats,setStats]=useState(null),[selected,setSelected]=useState(null),[search,setSearch]=useState(''),[loading,setLoading]=useState(true),[error,setError]=useState(''),[notice,setNotice]=useState('')
  const refresh=useCallback(async()=>{setLoading(true);try{const [rows,summary]=await Promise.all([knowledgeService.documents(),knowledgeService.stats()]);setDocuments(rows);setStats(summary);setError('')}catch(err){setError(apiErrorMessage(err))}finally{setLoading(false)}},[])
  useEffect(()=>{refresh()},[refresh])
  useEffect(()=>{if(!documents.some(doc=>['processing','pending'].includes(doc.processing_status)))return;const timer=setInterval(refresh,2500);return()=>clearInterval(timer)},[documents,refresh])
  const upload=async(files,onProgress)=>{setNotice('');const result=await knowledgeService.upload(files,onProgress);setDocuments(previous=>[...result.documents,...previous]);if(result.errors?.length)setNotice(result.errors.map(e=>`${e.filename}: ${e.error}`).join(' · '));else setNotice(`${result.documents.length} document${result.documents.length===1?'':'s'} uploaded and queued for processing.`);refresh()}
  const action=async(doc,kind)=>{if(kind==='delete'&&!window.confirm(`Delete “${doc.original_filename}” and its indexed content?`))return;setError('');setNotice('');try{if(kind==='delete'){await knowledgeService.remove(doc.id);setDocuments(items=>items.filter(item=>item.id!==doc.id));setSelected(null);setNotice('Document deleted.')}else{await knowledgeService.reprocess(doc.id);setNotice(`Reprocessing ${doc.original_filename}.`)}await refresh()}catch(err){setError(apiErrorMessage(err))}}
  const openPreview=async doc=>{try{setSelected(await knowledgeService.get(doc.id))}catch(err){setError(apiErrorMessage(err))}}
  const visible=documents.filter(doc=>doc.original_filename.toLowerCase().includes(search.toLowerCase()))
  return <main className="knowledge-page"><header className="knowledge-header"><div><span className="knowledge-eyebrow">RESOLVEAI WORKSPACE</span><h1>Knowledge base</h1><p>Manage the documents ResolveAI can use when answering policy questions.</p></div><span className="knowledge-access">{currentUser?.role==='admin'?'Admin access':'Read only'}</span></header><KnowledgeBaseStats stats={stats}/>{currentUser?.role==='admin'&&<DocumentUpload onUpload={upload}/ >}{error&&<div className="knowledge-alert knowledge-error" role="alert">{error}</div>}{notice&&<div className="knowledge-alert" role="status">{notice}</div>}<DocumentTable documents={visible} loading={loading} search={search} setSearch={setSearch} canManage={currentUser?.role==='admin'} onOpen={openPreview} onDelete={doc=>action(doc,'delete')} onReprocess={doc=>action(doc,'reprocess')}/>{selected&&<DocumentPreview document={selected} onClose={()=>setSelected(null)}/>}</main>
}

