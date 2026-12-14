#!/usr/bin/env python3
"""Assert the effective dev/test Compose configuration and root build-context exclusions.

Uses `docker compose config --format json` for both fixed projects and exports a
synthetic-only build-context fixture. No real credential or corpus file is read.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEV_PROJECT = "ks-rag-dev"
TEST_PROJECT = "ks-rag-test"
REQUIRED_SERVICES = ("postgres", "arcadedb", "clickhouse")
ALL_SERVICES = (*REQUIRED_SERVICES, "valkey")

ACCEPTED_IMAGES = {
    "postgres": "postgres:18.7-alpine3.24@sha256:ac1095d3d8f13389d89c7e136adc59e9052b550bb5be1cd5f32348e81502a35a",
    "arcadedb": "arcadedata/arcadedb:26.12.1@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892",
    "clickhouse": "clickhouse/clickhouse-server:26.11.16.15@sha256:c022323edbf6b5ca624226ba3f8b0aa7065ad8ce7ff907f9c66e61c0e7982e5d",
    "valkey": "valkey/valkey:9.2.2-alpine@sha256:ae04a5023e8dcdcf6aee74542ca38e1e55769bad888e7b2fb99c232b6a63b21a",
}

EXPECTED_LIMITS = {
    "postgres": ("2", 1 * 1024**3),
    "arcadedb": ("4", 2 * 1024**3),
    "clickhouse": ("4", 2 * 1024**3),
    "valkey": ("1", 256 * 1024**2),
}

SYNTHETIC_EXCLUDED = (
    "test-corpus/sentinel.txt",
    "test-corpus-results/sentinel.txt",
    "config/model-endpoints.local.env",
    "config/model-endpoints.local.json",
    ".env",
    ".env.local",
    ".runtime/sentinel.txt",
    "node_modules/sentinel.txt",
    "frontend/node_modules/sentinel.txt",
    ".venv/sentinel.txt",
    ".local/sentinel.txt",
)
PUBLIC_CONTROL = "public-control.txt"

FAILURES: list[str] = []


def check(condition: bool, message: str) -> None:
    if condition:
        print(f"PASS: {message}")
    else:
        FAILURES.append(message)
        print(f"FAIL: {message}")


def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=True, **kwargs)


def effective_config(project: str) -> dict[str, Any]:
    args = ["docker", "compose", "-p", project, "-f", "compose.yaml"]
    env = {"POSTGRES_PASSWORD": "synthetic-check", "ARCADEDB_ROOT_PASSWORD": "synthetic-check", "CLICKHOUSE_PASSWORD": "synthetic-check"}
    if project == TEST_PROJECT:
        args += ["-f", "compose.test.yaml"]
    args += ["--profile", "queue-candidate", "config", "--format", "json"]
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=True, env={**os.environ, **env})
    return json.loads(result.stdout)


def host_memory_bytes() -> int:
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        if line.startswith("MemTotal:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("cannot read MemTotal from /proc/meminfo")


def assert_project(config: dict[str, Any], project: str) -> tuple[int, int]:
    check(config.get("name") == project, f"{project}: effective project name is {project}")
    services = config.get("services", {})
    check(set(services) == set(ALL_SERVICES), f"{project}: services are exactly {', '.join(ALL_SERVICES)}")
    required_memory = optional_memory = 0
    for name, service in services.items():
        check(service.get("image") == ACCEPTED_IMAGES.get(name), f"{project}/{name}: exact accepted image tag and index digest")
        check(not service.get("ports"), f"{project}/{name}: no published host ports")
        check(bool(service.get("healthcheck", {}).get("test")), f"{project}/{name}: has a real health check")
        limits = service.get("deploy", {}).get("resources", {}).get("limits", {})
        expected_cpus, expected_bytes = EXPECTED_LIMITS[name]
        check(str(limits.get("cpus")) == expected_cpus, f"{project}/{name}: CPU limit is {expected_cpus}")
        check(int(limits.get("memory", 0)) == expected_bytes, f"{project}/{name}: memory limit is {expected_bytes // 1024**2} MiB")
        if name == "valkey":
            optional_memory += expected_bytes
        else:
            required_memory += expected_bytes
        if name in REQUIRED_SERVICES:
            check("queue-candidate" not in (service.get("profiles") or []), f"{project}/{name}: required service is not profile-gated")
    check("queue-candidate" in (services.get("valkey", {}).get("profiles") or []), f"{project}: valkey is gated behind the queue-candidate profile")
    networks = config.get("networks", {})
    check(all(network.get("internal") is True for network in networks.values()) and bool(networks), f"{project}: every network is internal")
    volumes = config.get("volumes", {})
    names = {key: value.get("name") for key, value in volumes.items()}
    expected = {
        key: f"{project}-{key}"
        for key in (
            "pgdata",
            "arcadedb-config",
            "arcadedb-databases",
            "arcadedb-replication",
            "arcadedb-backups",
            "arcadedb-log",
            "clickhouse-data",
            "valkey-data",
        )
    }
    check(names == expected, f"{project}: volume names are fixed to {project}-* ({names})")
    for name, service in services.items():
        for mount in service.get("volumes", []):
            if mount.get("type") == "volume":
                check(mount.get("source") in volumes, f"{project}/{name}: volume mount {mount.get('source')} is a declared named volume")
            else:
                check(False, f"{project}/{name}: unexpected non-volume mount {mount}")
    return required_memory, optional_memory


def assert_separation(dev: dict[str, Any], test: dict[str, Any]) -> None:
    dev_names = {value.get("name") for value in dev.get("volumes", {}).values()}
    test_names = {value.get("name") for value in test.get("volumes", {}).values()}
    check(dev_names.isdisjoint(test_names), "dev and test projects share no named volume")


def report_memory_budget(dev_limits: tuple[int, int], test_limits: tuple[int, int]) -> None:
    host_total = host_memory_bytes()
    reference = (host_total * 2) // 3
    required, optional = (dev + test for dev, test in zip(dev_limits, test_limits, strict=True))
    combined = required + optional
    mib = 1024**2
    level = "WARNING" if combined > reference else "INFO"
    relation = "exceed" if combined > reference else "fit within"
    print(
        f"{level}: dev+test memory limits total {combined // mib} MiB "
        f"({required // mib} MiB required + {optional // mib} MiB optional Valkey across both stacks) "
        f"and {relation} the advisory two-thirds reference ({reference // mib} MiB of {host_total // mib} MiB RAM). "
        "These are limits, not measured usage. Check available RAM, swap activity and OOM events "
        "when changing the host or workload."
    )


def assert_build_context_exclusions() -> None:
    token = uuid.uuid4().hex[:12]
    with tempfile.TemporaryDirectory(prefix="ks-rag-context-") as temp:
        fixture = Path(temp) / "fixture"
        fixture.mkdir()
        shutil.copyfile(ROOT / ".dockerignore", fixture / ".dockerignore")
        for relative in (*SYNTHETIC_EXCLUDED, PUBLIC_CONTROL):
            target = fixture / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"synthetic-sentinel-{token} {relative}\n", encoding="utf-8")
        (fixture / "Dockerfile").write_text("FROM scratch\nCOPY . /context/\n", encoding="utf-8")
        exported = Path(temp) / "export"
        run([
            "docker", "buildx", "build", "--progress=plain",
            "--output", f"type=local,dest={exported}", str(fixture),
        ])
        context = exported / "context"
        check((context / PUBLIC_CONTROL).is_file(), "build context exports the public control file")
        for relative in SYNTHETIC_EXCLUDED:
            check(not (context / relative).exists(), f"build context excludes synthetic {relative}")
        leaked = [
            str(path.relative_to(context))
            for path in context.rglob("*")
            if path.is_file() and token in path.read_text(encoding="utf-8", errors="replace")
        ]
        check(leaked == [PUBLIC_CONTROL], f"only the public control sentinel is exported (found: {leaked})")


def main() -> int:
    dev = effective_config(DEV_PROJECT)
    test = effective_config(TEST_PROJECT)
    dev_memory = assert_project(dev, DEV_PROJECT)
    test_memory = assert_project(test, TEST_PROJECT)
    assert_separation(dev, test)
    report_memory_budget(dev_memory, test_memory)
    assert_build_context_exclusions()
    if FAILURES:
        print(f"\n{len(FAILURES)} assertion(s) failed", file=sys.stderr)
        return 1
    print("\nAll Compose configuration and build-context assertions passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
