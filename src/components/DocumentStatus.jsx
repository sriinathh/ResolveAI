export default function DocumentStatus({status}) {
 const labels={pending:'Queued',processing:'Processing',ready:'Ready',failed:'Failed'}
 return <span className={`document-status status-${status}`}><i/>{labels[status]||status}</span>
}
