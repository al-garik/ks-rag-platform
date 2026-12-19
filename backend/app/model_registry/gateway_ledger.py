"""PostgreSQL effect records. Mutations use the installation transaction fence."""

from sqlalchemy import text


_FIELDS = '''id, actor_id, CAST(pin AS text) AS pin, approval, probe, expires_at,
             attempt_id, sender_id, completed_at, cancel_requested, code'''
_OPERATION = f'SELECT {_FIELDS} FROM model_gateway_operation WHERE id=:id'


async def operation(db, operation_id):
    return (await db.execute(text(_OPERATION), {'id': operation_id})).one_or_none()


async def recent(db, actor, endpoint, binding, *, limit=12):
    # The immutable pin contains the original queue duration, so subtract it
    # from the saved deadline to recover the submission time without a new ledger.
    scope = ("probe='model-list' AND pin#>>'{endpoint,id}'=:target" if binding is None else
             "probe='basic' AND pin#>>'{binding,id}'=:target")
    statement = f"""SELECT {_FIELDS},
        expires_at - (CAST(pin#>>'{{connection,queue_ms}}' AS integer) * interval '1 millisecond') AS submitted_at
        FROM model_gateway_operation WHERE actor_id=:actor AND {scope}
        ORDER BY submitted_at DESC, id DESC LIMIT :limit"""
    return (await db.execute(text(statement), dict(actor=actor, target=str(binding or endpoint), limit=limit))).all()


async def create(db, operation_id, actor, pin, approval, probe, expires, *, code=None):
    await db.execute(text('''INSERT INTO model_gateway_operation (id, actor_id, pin, approval, probe, expires_at, code)
        VALUES (:id, :actor, CAST(:pin AS jsonb), CAST(:approval AS jsonb), :probe, :expires, :code)'''),
        dict(id=operation_id, actor=actor, pin=pin.model_dump_json(), approval=approval, probe=probe, expires=expires, code=code))


async def capacity(db, installation_id, pin):
    """None: a scope is unavailable; False: saturated; True: all scopes fit."""
    return await db.scalar(text('''
        WITH scopes AS (
            SELECT 'global' AS scope, CAST(:installation AS uuid) AS resource_id, concurrency_cap
            FROM model_gateway_limit WHERE singleton AND enabled
            UNION ALL
            SELECT 'endpoint', endpoint_id, concurrency_cap FROM model_endpoint_revision
            WHERE endpoint_id=:endpoint AND version=:version
            UNION ALL
            SELECT 'pool', id, concurrency_cap FROM model_capacity_pool
            WHERE id=ANY(CAST(:pools AS uuid[])) AND enabled
        )
        SELECT CASE WHEN count(*)<>:expected THEN NULL ELSE bool_and(
            (SELECT count(*) FROM model_gateway_reservation r
             WHERE r.scope=s.scope AND r.resource_id=s.resource_id) < s.concurrency_cap) END
        FROM scopes s
    '''), dict(installation=installation_id, endpoint=pin.endpoint.id, version=pin.endpoint.version,
              pools=list(pin.pool_ids), expected=2 + len(pin.pool_ids)))


async def claim_inspector(db, operation_id):
    # Persist drive consumption even if the request dies before the send fence.
    return await db.scalar(text("""UPDATE model_gateway_operation SET code='drive-started'
        WHERE id=:id AND attempt_id IS NULL AND completed_at IS NULL AND code='inspector-prepared' RETURNING id"""),
        {'id': operation_id}) is not None


async def authorize(db, installation_id, pin, operation_id, attempt_id, sender_id):
    row = await db.scalar(text('''UPDATE model_gateway_operation
        SET attempt_id=:attempt, sender_id=:sender, authorized_at=clock_timestamp(), code=NULL
        WHERE id=:id AND attempt_id IS NULL AND completed_at IS NULL AND expires_at>clock_timestamp()
        RETURNING attempt_id'''), dict(id=operation_id, attempt=attempt_id, sender=sender_id))
    if row is None:
        return False
    await db.execute(text('''INSERT INTO model_gateway_reservation (attempt_id, scope, resource_id)
        VALUES (:attempt, :scope, :resource)'''), [
        dict(attempt=attempt_id, scope=scope, resource=resource)
        for scope, resource in [('global', installation_id), ('endpoint', pin.endpoint.id),
                                *(('pool', p) for p in pin.pool_ids)]
    ])
    return True


async def finish(db, operation_id, attempt_id, code):
    """A receipt must match the exact state and attempt. Free only on a terminal receipt."""
    done = await db.scalar(text('''UPDATE model_gateway_operation SET code=:code, completed_at=clock_timestamp()
        WHERE id=:id AND attempt_id IS NOT DISTINCT FROM CAST(:attempt AS uuid) AND completed_at IS NULL
        RETURNING id'''), dict(id=operation_id, attempt=attempt_id, code=code))
    if done is not None and attempt_id is not None:
        await db.execute(text('DELETE FROM model_gateway_reservation WHERE attempt_id=:attempt'),
                         {'attempt': attempt_id})
    return done is not None


async def note_uncertain(db, operation_id, attempt_id, code):
    await db.execute(text('''UPDATE model_gateway_operation SET code=:code
        WHERE id=:id AND attempt_id=:attempt AND completed_at IS NULL AND code IS NULL'''),
        dict(id=operation_id, attempt=attempt_id, code=code))


async def cancel(db, row):
    if row.attempt_id is None:
        await finish(db, row.id, None, 'cancelled-before-send')
    elif row.completed_at is None:
        await db.execute(text('UPDATE model_gateway_operation SET cancel_requested=true WHERE id=:id'),
                         {'id': row.id})


async def occupied(db, endpoints=(), pools=()):
    """Used by registry edits that would change the physical capacity assignment."""
    return await db.scalar(text('''SELECT EXISTS (SELECT 1 FROM model_gateway_reservation WHERE
        (scope='endpoint' AND resource_id=ANY(CAST(:endpoints AS uuid[]))) OR
        (scope='pool' AND resource_id=ANY(CAST(:pools AS uuid[]))))'''),
        {'endpoints': list(endpoints), 'pools': [p for p in pools if p is not None]})
