import { useLayoutEffect, useState } from 'react'
import { useElementSize, useMediaQuery } from '@mantine/hooks'
import { useMatch } from 'react-router'
import { usePanelPreference } from '../workbench/geometry'

export const usersRoute = '/admin/users'
export const listMinimum = 300
export const detailBounds = { min: 280, max: 600, initial: 360 }
const detailPreferenceKey = 'ks-workbench:users-detail'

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

export function useUsersLayout(hasDetail: boolean, focused: boolean, restoreWorkspace: () => void) {
  const detail = usePanelPreference(detailPreferenceKey, detailBounds, { key: 'ks-workbench:layout', field: 'detail' })
  const { ref, width } = useElementSize<HTMLDivElement>()
  const narrowViewport = useMediaQuery('(max-width: 899px)', false, { getInitialValueInEffect: false })
  const narrow = narrowViewport || (width > 0 && width < listMinimum + detailBounds.min)
  const [narrowBack, setNarrowBack] = useState(false)
  useLayoutEffect(() => { if (!narrow) setNarrowBack(false) }, [narrow])
  return {
    ref, narrow, detailOpen: hasDetail && !focused && detail.open && !(narrow && narrowBack),
    width: detail.width, resize: detail.setWidth,
    show(open: boolean) {
      setNarrowBack(false)
      detail.setOpen(open)
      if (open) restoreWorkspace()
    },
    backToList() { setNarrowBack(true) },
    reset() { setNarrowBack(false); detail.reset() },
  }
}

export type UsersLayout = ReturnType<typeof useUsersLayout>
