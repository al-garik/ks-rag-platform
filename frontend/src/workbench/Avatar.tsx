import type { Profile } from '../identity/api'
import { Icon } from '../shared/ui'

export type AvatarAccount = { login: string; profile: Omit<Profile, 'contact_email'> }
export const accountName = ({ login, profile }: AvatarAccount) => profile.display_name || login

function initials(account: AvatarAccount) {
  const words = accountName(account).match(/[\p{L}\p{N}]+/gu) ?? [account.login]
  return (words.length === 1 ? Array.from(words[0]).slice(0, 2).join('')
    : Array.from(words[0])[0] + Array.from(words[words.length - 1])[0]).toUpperCase()
}

export function Avatar({ account }: { account: AvatarAccount }) {
  const { avatar_icon: icon, avatar_color: color } = account.profile
  return <span className="avatar" data-color={color} aria-hidden="true">{icon === 'initials' ? initials(account)
    : <Icon name={icon === 'person' ? 'account' : icon} />}</span>
}
