"""Private wire provider and spawned workers for S04.5b; no external listener."""

import asyncio
import json
import multiprocessing
import os
import socket
from contextlib import suppress
from dataclasses import dataclass, field
from time import monotonic
from uuid import UUID, uuid4

from research.s04_5b_admission import Ledger, Observation, Permit


# Independent oracle. Never import Pin or inspect SQL to infer what the provider held.
WIRE_SCOPES = {
    'a': {'global', 'endpoint:proxy', 'pool:route', 'pool:A'},
    'b': {'global', 'endpoint:proxy', 'pool:route', 'pool:B'},
    'x': {'global', 'endpoint:alias', 'pool:A'},
    'y': {'global', 'endpoint:duplicate', 'pool:B'},
    'z': {'global', 'endpoint:other'},
}
RECEIPT = 'synthetic-result'
DEADLINE = 10


async def until(check):
    async with asyncio.timeout(DEADLINE):
        while not (value := check()):
            await asyncio.sleep(.01)
        return value


def frame(*values):
    return json.dumps(values).encode('ascii') + b'\n'


async def close_writer(writer):
    writer.close()
    with suppress(ConnectionError):
        await writer.wait_closed()


async def work(control, sock, op, actor, pin, fault, ttl):
    ledger = Ledger()
    writer = None
    try:
        control.send(('ready', os.getpid()))
        await until(control.poll)
        assert control.recv() == 'go'
        state = 'queued' if fault == 'resume-queued' else await ledger.submit(op, actor, pin, ttl)
        if fault == 'before-fence':
            os._exit(41)
        was_queued = False
        before_commit = (lambda: os._exit(42)) if fault == 'before-commit' else None
        while state == 'queued':
            anchor = monotonic()
            state = await ledger.authorize(op, before_commit=before_commit)
            if state == 'queued':
                requested = control.poll()
                if requested:
                    assert control.recv() == 'check'
                if not was_queued or requested:
                    control.send(('queued', None))  # The failed all-scope transaction has ended.
                    was_queued = True
                if fault == 'park-queued' and not requested:
                    await until(control.poll)
                    assert control.recv() == 'resume'
                await asyncio.sleep(.05)
        if not isinstance(state, Permit):
            control.send(('outcome', state))
            if state == 'received':
                control.send(('receipt', (await ledger.status(op))[1:]))
            return
        attempt = state.attempt
        if fault == 'before-write':
            control.send(('permit', attempt))
            os._exit(43)
        reader, writer = await asyncio.open_connection(sock=sock, limit=1024)
        if monotonic() >= anchor + state.remaining:
            control.send(('outcome', 'local-unsent'))
            return  # Keep the allocation until exact no-send/reset evidence is available.
        try:
            async with asyncio.timeout(.6 if fault == 'timeout' else 24):
                writer.write(frame(state.pin.route, str(op), str(attempt)))
                await writer.drain()
                if fault == 'live-reset':
                    writer.write_eof()
                    control.send(('parked', None))
                    await until(control.poll)
                    assert control.recv() == 'exit'
                    return
                first = await reader.readline()
                if first == frame('partial'):
                    if fault == 'crash-busy':
                        os._exit(44)
                    if fault == 'cancel':
                        asyncio.get_running_loop().call_soon(asyncio.current_task().cancel)
                    first = await reader.readline()
                if first != frame('done', str(op), str(attempt), RECEIPT):
                    control.send(('outcome', 'interrupted'))
                    return
                if fault == 'after-response':
                    os._exit(45)
        except TimeoutError:
            control.send(('outcome', 'timeout'))
            return
        except asyncio.CancelledError:
            control.send(('outcome', 'cancelled'))
            return
        observation = Observation(op, attempt, 'received', 'transport', 'exact-terminal-frame', RECEIPT)
        assert await ledger.resolve_observed(op, attempt, observation)
        control.send(('outcome', 'received'))
    finally:
        if writer is not None:
            await close_writer(writer)
        await ledger.close()


def entry(control, sock, *args):
    with control, sock:
        asyncio.run(work(control, sock, *args))


@dataclass
class Channel:
    fault: str
    request: tuple | None = None
    finish: asyncio.Event = field(default_factory=asyncio.Event)
    closed: asyncio.Event = field(default_factory=asyncio.Event)
    disposition: str = 'complete'


class Provider:
    def __init__(self):
        self.trace = []
        self.active = {}
        self.confirmed = {}
        self.cap_edits = {}

    async def serve(self, sock, channel):
        try:
            reader, writer = await asyncio.open_connection(sock=sock, limit=1024)
            try:
                request = await reader.readline()
                if not request:
                    return
                route, op, attempt = json.loads(request)
                key = (UUID(op), UUID(attempt))
                assert route in WIRE_SCOPES and key not in self.active and key not in self.confirmed
                channel.request = (route, *key)
                self.active[key] = route
                self.trace.append(('start', route, *key))
                if channel.fault in {'crash-busy', 'cancel', 'interrupted'}:
                    writer.write(frame('partial'))
                    await writer.drain()
                    if channel.fault == 'interrupted':
                        writer.write_eof()  # The wire ends; the provider deliberately does not stop.
                await channel.finish.wait()
                del self.active[key]
                self.trace.append(('end', route, *key))
                match channel.disposition:
                    case 'complete':
                        self.confirmed[key] = Observation(*key, 'received', 'provider', 'exact-completion', RECEIPT)
                        writer.write(frame('done', op, attempt, RECEIPT))
                        with suppress(ConnectionError):
                            await writer.drain()
                    case 'terminate':
                        self.confirmed[key] = Observation(*key, 'terminated', 'provider', 'exact-termination')
                    case 'reset':
                        # Isolated provider control stopped the work without a normal attributable receipt.
                        pass
                    case _:
                        raise AssertionError('unexpected provider finish')
                # Observe the full one-request channel until sender EOF, including
                # bytes buffered with the first frame and writes after the response.
                assert not await reader.read(1), 'extra request bytes on one-use channel'
            finally:
                await close_writer(writer)
        finally:
            sock.close()
            channel.closed.set()

    def starts(self):
        return [op for event, _, op, _ in self.trace if event == 'start']

    def assert_trace(self, caps, expected):
        """Reconstruct all overlaps from provider event order and independent wire scopes."""
        caps = caps.copy()
        active, starts, peak = {}, [], dict.fromkeys(caps, 0)
        for index, (kind, route, op, attempt) in enumerate(self.trace):
            caps.update(self.cap_edits.get(index, {}))
            if kind == 'start':
                assert op not in starts  # Canonical effect is not executed a second time.
                active[op] = (route, attempt)
                starts.append(op)
                for key in WIRE_SCOPES[route] & caps.keys():
                    n = sum(key in WIRE_SCOPES[r] for r, _ in active.values())
                    assert n <= caps[key], (key, n, caps[key])
                    peak[key] = max(peak[key], n)
            else:
                assert active.pop(op) == (route, attempt)
        assert set(starts) == set(expected) and not active
        return peak

    def verified_reset(self, worker, attempt):
        # The supervisor owns this exact subprocess and channel. Exit alone is insufficient.
        if worker.process.exitcode is None or not worker.channel.closed.is_set():
            return None
        request = worker.channel.request
        if request is None:
            # This one-use channel is closed, no request arrived, and its sole sender exited.
            # Match the durable attempt to the worker's own post-commit permit identity.
            if attempt != worker.permit:
                return None
            evidence = 'joined-sender-closed-unused-channel'
        else:
            if (worker.op, attempt) != request[1:] or worker.channel.disposition != 'reset':
                return None
            evidence = 'joined-sender-provider-controlled-stop'
        return Observation(worker.op, attempt, 'reset', 'synthetic-operator', evidence)


class Worker:
    def __init__(self, process, control, channel, op):
        self.process, self.control, self.channel, self.op = process, control, channel, op
        self.permit = None

    async def message(self, kind):
        await until(self.control.poll)
        try:
            actual, value = self.control.recv()
        except EOFError:
            raise AssertionError(f'worker exited before {kind}') from None
        assert actual == kind
        return value

    def go(self):
        self.control.send('go')

    def resume_queue(self):
        self.control.send('resume')

    async def still_queued(self):
        self.control.send('check')
        await self.message('queued')

    async def join(self, expected=0):
        await until(lambda: self.process.exitcode is not None)
        self.process.join(timeout=0)
        assert self.process.exitcode == expected

    async def started(self):
        return await until(lambda: self.channel.request)

    async def finish(self, disposition='complete'):
        self.channel.disposition = disposition
        self.channel.finish.set()
        await until(self.channel.closed.is_set)


class Harness:
    def __init__(self):
        self.provider = Provider()
        self.context = multiprocessing.get_context('spawn')
        self.workers = []
        self.tasks = []

    async def launch(self, pin, *, actor='admin', op=None, fault=None, ttl=18, go=True):
        assert sum(w.process.exitcode is None for w in self.workers) < 6
        op = op or uuid4()
        server, client = socket.socketpair()
        control, child = self.context.Pipe()
        channel = Channel(fault)
        process = self.context.Process(target=entry, args=(child, client, op, actor, pin, fault, ttl))
        try:
            process.start()
        except BaseException:
            server.close()
            control.close()
            raise
        finally:
            client.close()
            child.close()
        worker = Worker(process, control, channel, op)
        self.workers.append(worker)
        self.tasks.append(asyncio.create_task(self.provider.serve(server, channel)))
        assert await worker.message('ready') == process.pid
        if go:
            worker.go()
        return worker

    async def close(self):
        for worker in self.workers:
            worker.channel.finish.set()
            if worker.process.exitcode is None:
                worker.process.terminate()
        for worker in self.workers:
            await asyncio.to_thread(worker.process.join, 2)
            if worker.process.exitcode is None:
                worker.process.kill()
                await asyncio.to_thread(worker.process.join, 2)
            worker.control.close()
            worker.process.close()
        async with asyncio.timeout(DEADLINE):
            await asyncio.gather(*self.tasks)
