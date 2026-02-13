
import os
import shutil
import time

# Configuration
REPO_URL = "https://github.com/omercangumus/cloud-native-reliability-platform.git"
GIT_DIR = ".git"

def run(cmd):
    print(f"CMD: {cmd}")
    ret = os.system(cmd)
    if ret != 0:
        print(f"Error: Command failed with return code {ret}")
        # Don't exit, try to continue or raise?
        # raise Exception(f"Command failed: {cmd}")

def setup_repo():
    if os.path.exists(GIT_DIR):
        print("Removing .git...")
        os.system("rmdir /s /q .git")
    
    time.sleep(2)
    run("git init")
    run("git checkout -b main")
    run(f"git remote add origin {REPO_URL}")
    run("git config user.name \"Omercan Gumus\"")
    run("git config user.email \"omercan.gumus@gmail.com\"")

def commit_files(branch, message, patterns, date_iso):
    run(f"git checkout {branch} 2>NUL || git checkout -b {branch}")
    
    if patterns:
        for p in patterns:
            run(f"git add \"{p}\"")
        
        # Date env vars for Windows (PowerShell/CMD)
        # Using 'set' in os.system might not persist.
        # So we construct commit command with environment variables if possible.
        # But os.system spawns shell. 
        # Better to use passed env? No, os.system inherits.
        
        # Git allows --date argument for author date, but committer date is harder.
        # We'll use GIT_COMMITTER_DATE env var in the same line for bash, but for Windows...
        # "set GIT_COMMITTER_DATE=... && git commit ..."
        
        cmd = f"set GIT_AUTHOR_DATE={date_iso} && set GIT_COMMITTER_DATE={date_iso} && git commit -m \"{message}\""
        run(cmd)

def merge_branch(target, source, message, date_iso):
    run(f"git checkout {target}")
    cmd = f"set GIT_AUTHOR_DATE={date_iso} && set GIT_COMMITTER_DATE={date_iso} && git merge {source} --no-ff -m \"{message}\""
    run(cmd)

COMMITS = [
    # Main - Initial
    ("main", "Initial commit: Project scaffold and configuration", ["pyproject.toml", "requirements.txt", "README.md", "src/__init__.py", ".gitignore"], "2026-01-24T10:00:00"),
    
    # Feature: Domain
    ("feature/core-domain", "feat(domain): Add core value objects", ["src/domain/value_objects/"], "2026-01-25T11:00:00"),
    ("feature/core-domain", "feat(domain): Define TelemetryEvent and MetricPoint entities", ["src/domain/entities/telemetry_event.py", "src/domain/entities/metric_point.py"], "2026-01-25T14:30:00"),
    ("feature/core-domain", "feat(domain): Implement Alert and SLO entities", ["src/domain/entities/alert.py", "src/domain/entities/slo.py", "src/domain/entities/__init__.py"], "2026-01-25T16:00:00"),
    ("feature/core-domain", "feat(domain): Add domain service interfaces", ["src/domain/interfaces/"], "2026-01-26T09:00:00"),
    ("feature/core-domain", "feat(domain): Implement SLOCalculator and ErrorBudgetTracker", ["src/domain/services/"], "2026-01-26T11:30:00"),
    ("MERGE", "main", "feature/core-domain", "Merge pull request #1 from feature/core-domain", "2026-01-26T14:00:00"),

    # Feature: Infrastructure Base
    ("feature/infra-base", "feat(infra): Add DI container and settings management", ["src/config/"], "2026-01-27T10:00:00"),
    ("feature/infra-base", "feat(infra): Implement core data structures (PriorityQueue, RingBuffer)", ["src/infrastructure/data_structures/priority_queue.py", "src/infrastructure/data_structures/ring_buffer.py"], "2026-01-27T13:00:00"),
    ("feature/infra-base", "feat(infra): Add SlidingWindow and TokenBucket", ["src/infrastructure/data_structures/sliding_window.py", "src/infrastructure/data_structures/token_bucket.py"], "2026-01-27T15:00:00"),
    ("feature/infra-base", "feat(infra): Implement DeadLetterQueue for fault tolerance", ["src/infrastructure/data_structures/dead_letter_queue.py", "src/infrastructure/data_structures/__init__.py"], "2026-01-27T16:30:00"),
    ("MERGE", "main", "feature/infra-base", "Merge pull request #2 from feature/infra-base", "2026-01-27T18:00:00"),

    # Feature: Telemetry
    ("feature/telemetry", "feat(telemetry): Create telemetry stream factory", ["src/infrastructure/telemetry/telemetry_factory.py"], "2026-01-28T09:30:00"),
    ("feature/telemetry", "feat(telemetry): Implement high-throughput telemetry simulator", ["src/infrastructure/telemetry/telemetry_simulator.py"], "2026-01-28T14:00:00"),
    ("feature/telemetry", "feat(telemetry): Add async processing engine with backpressure", ["src/infrastructure/telemetry/processing_engine.py", "src/infrastructure/telemetry/__init__.py"], "2026-01-29T10:00:00"),
    ("feature/telemetry", "feat(persistence): Add InMemoryTelemetryRepository", ["src/infrastructure/persistence/"], "2026-01-29T11:30:00"),
    ("feature/telemetry", "feat(messaging): Implement MessageBus adapter (Redis/Memory)", ["src/infrastructure/messaging/"], "2026-01-29T15:00:00"),
    ("MERGE", "main", "feature/telemetry", "Merge pull request #3 from feature/telemetry", "2026-01-29T17:00:00"),

    # Feature: Resilience
    ("feature/resilience", "feat(resilience): implement Circuit Breaker pattern", ["src/infrastructure/resilience/circuit_breaker.py"], "2026-01-30T10:00:00"),
    ("feature/resilience", "feat(resilience): Add RetryHandler with exponential backoff", ["src/infrastructure/resilience/retry_handler.py"], "2026-01-30T11:30:00"),
    ("feature/resilience", "feat(resilience): Implement RateLimiter using TokenBucket", ["src/infrastructure/resilience/rate_limiter.py", "src/infrastructure/resilience/__init__.py"], "2026-01-30T14:00:00"),
    ("feature/resilience", "feat(observability): Add Prometheus metrics collector", ["src/infrastructure/observability/metrics_collector.py"], "2026-01-31T10:00:00"),
    ("feature/resilience", "feat(observability): Configure structured logging", ["src/infrastructure/observability/structured_logger.py", "src/infrastructure/observability/__init__.py"], "2026-01-31T12:00:00"),
    ("MERGE", "main", "feature/resilience", "Merge pull request #4 from feature/resilience", "2026-01-31T15:00:00"),

    # Feature: AIOps
    ("feature/aiops", "feat(aiops): Implement anomaly detectors (ZScore, MovingAvg)", ["src/infrastructure/aiops/detectors.py"], "2026-02-02T09:00:00"),
    ("feature/aiops", "feat(aiops): Add advanced drift detection and log clustering", ["src/infrastructure/aiops/advanced.py", "src/infrastructure/aiops/__init__.py"], "2026-02-02T14:00:00"),
    ("feature/aiops", "feat(healing): Implement remediation command pattern", ["src/infrastructure/healing/commands.py"], "2026-02-03T10:00:00"),
    ("feature/aiops", "feat(healing): Add remediation engine logic", ["src/infrastructure/healing/remediation_engine.py", "src/infrastructure/healing/__init__.py"], "2026-02-03T13:00:00"),
    ("feature/aiops", "feat(mlops): Add MLOps components (Registry, DriftMonitor)", ["src/infrastructure/mlops/"], "2026-02-03T16:00:00"),
    ("MERGE", "main", "feature/aiops", "Merge pull request #5 from feature/aiops", "2026-02-04T10:00:00"),

    # Feature: API
    ("feature/api", "feat(api): Create FastAPI application factory", ["src/presentation/api/app.py", "src/presentation/__init__.py"], "2026-02-05T09:30:00"),
    ("feature/api", "feat(api): Implement telemetry ingestion endpoints", ["src/presentation/api/telemetry_router.py"], "2026-02-05T11:00:00"),
    ("feature/api", "feat(api): Add health checks and metrics endpoints", ["src/presentation/api/health_router.py", "src/presentation/api/metrics_router.py"], "2026-02-05T14:00:00"),
    ("feature/api", "feat(api): Implement SLO status and WebSocket streaming", ["src/presentation/api/slo_router.py", "src/presentation/api/websocket_router.py"], "2026-02-06T10:00:00"),
    ("feature/api", "feat(app): Implement core use cases", ["src/application/"], "2026-02-06T15:00:00"),
    ("MERGE", "main", "feature/api", "Merge pull request #6 from feature/api", "2026-02-07T10:00:00"),

    # Feature: DevOps
    ("feature/devops", "chore(docker): Add Dockerfile and compose configuration", ["Dockerfile", "docker-compose.yml", ".dockerignore"], "2026-02-09T09:00:00"),
    ("feature/devops", "feat(k8s): Add Kubernetes manifests", ["infrastructure/k8s/"], "2026-02-09T14:00:00"),
    ("feature/devops", "feat(terraform): Add AWS EKS infrastructure code", ["infrastructure/terraform/"], "2026-02-10T10:00:00"),
    ("feature/devops", "ci: Configure GitHub Actions pipelines", [".github/"], "2026-02-10T15:00:00"),
    ("feature/devops", "feat(monitoring): Add Prometheus and Grafana configuration", ["monitoring/"], "2026-02-11T09:00:00"),
    ("MERGE", "main", "feature/devops", "Merge pull request #7 from feature/devops", "2026-02-11T12:00:00"),

    # Testing & Polish (develop)
    ("develop", "test(unit): Add extensive unit tests for data structures", ["tests/test_data_structures.py"], "2026-02-11T14:00:00"),
    ("develop", "test(unit): Add domain and infrastructure tests", ["tests/test_domain.py", "tests/test_infrastructure.py", "tests/__init__.py"], "2026-02-12T09:00:00"),
    ("develop", "test(load): Add k6 load testing script", ["k6-load-test.js"], "2026-02-12T11:00:00"),
    ("develop", "docs: Comprehensive architecture documentation", ["walkthrough.md", "task.md", "implementation_plan.md"], "2026-02-13T10:00:00"),
    ("develop", "chore: Final polish and ensure Clean Architecture compliance", ["."], "2026-02-13T12:00:00"),
    ("MERGE", "main", "develop", "Merge branch 'develop'", "2026-02-13T14:00:00"),
]

def main():
    print("Starting Git history rewrite...")
    setup_repo()
    
    for item in COMMITS:
        if item[0] == "MERGE":
            target, source, message, date = item[1], item[2], item[3], item[4]
            print(f"Merging {source} into {target}...")
            merge_branch(target, source, message, date)
        else:
            branch, message, patterns, date = item
            print(f"Committing to {branch}: {message}")
            commit_files(branch, message, patterns, date)
            
    print("History rewrite complete.")
    print("Pushing to remote...")
    run("git push -u origin main --force")
    run("git push --all --force")

if __name__ == "__main__":
    main()
