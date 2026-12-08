export default function Avatar({ conversation, size = 'md', online = false }) {
  return <span className={`avatar avatar-${conversation?.color || 'purple'} avatar-${size} ${online ? 'avatar-online' : ''}`}>{conversation?.initials || 'RA'}</span>
}
