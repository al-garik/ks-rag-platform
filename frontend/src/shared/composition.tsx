import { useId, type ReactNode, type Ref } from 'react'
import { Badge, Paper, Table, type TableProps } from '@mantine/core'
import { NavLink } from 'react-router'
import { Icon, type IconName } from './ui'

export function PageHeading({ title, description, icon, actions, headingRef }: {
  title: ReactNode; description?: ReactNode; icon?: IconName; actions?: ReactNode; headingRef?: Ref<HTMLHeadingElement>
}) {
  return <header className="page-heading">
    <div className="page-heading-main">
      {icon && <span className="page-emblem"><Icon name={icon} /></span>}
      <div><h1 ref={headingRef} tabIndex={-1}>{title}</h1>{description && <p>{description}</p>}</div>
    </div>
    {actions && <div className="page-heading-actions">{actions}</div>}
  </header>
}

export function DataSurface({ title, description, tools, footer, children }: {
  title: string; description?: string; tools?: ReactNode; footer?: ReactNode; children: ReactNode
}) {
  const id = useId()
  return <Paper component="section" withBorder className="data-surface" aria-labelledby={id}>
    <header className="data-header"><div><h2 id={id}>{title}</h2>{description && <p>{description}</p>}</div>{tools}</header>
    {children}
    {footer && <footer className="data-footer">{footer}</footer>}
  </Paper>
}

export function DataTable({ className, ...props }: TableProps) {
  return <Table {...props} withRowBorders highlightOnHover className={`data-table ${className ?? ''}`} />
}

export function StatusBadge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'positive' | 'attention' }) {
  return <Badge variant="light" radius="xl" className="status-badge" data-tone={tone}>{children}</Badge>
}

export function RecordLabel({ title, detail, emblem }: { title: ReactNode; detail?: ReactNode; emblem?: ReactNode }) {
  return <span className="record-label">{emblem}<span><strong><bdi>{title}</bdi></strong>{detail && <small><bdi>{detail}</bdi></small>}</span></span>
}

export function ListMessage({ children, status = true }: { children: ReactNode; status?: boolean }) {
  return <div className="list-message" role={status ? 'status' : undefined}>{children}</div>
}

export function SectionNav({ label, links }: { label: string; links: { to: string; label: string }[] }) {
  return <nav className="section-nav" aria-label={label}>{links.map(link => <NavLink key={link.to} to={link.to} end>{link.label}</NavLink>)}</nav>
}
