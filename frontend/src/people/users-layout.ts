import { useLayoutEffect, useState } from 'react'
import { useMatch } from 'react-router'

export const usersRoute = '/admin/users'

export function useUsersTask(allowed: boolean) {
  return useAdminTask(usersRoute, allowed)
}

// An authorized task retains its current location off-route within the session generation.
export function useAdminTask(route: string, allowed: boolean) {
  const match = useMatch(`${route}/:id?`)
  const active = allowed && !!match
  const [last, remember] = useState<{ id?: string }>()
  const id = active ? match.params.id : allowed ? last?.id : undefined
  useLayoutEffect(() => { if (active) remember({ id }) }, [active, id])
  return { active, mounted: allowed && (active || !!last), id, href: id ? `${route}/${id}` : route }
}
