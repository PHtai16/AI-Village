"""Phase 12 Unified FastAPI Application Factory, Background Task Executor, and Static UI Mount."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
import logging
import mimetypes
import os
from pathlib import Path
from typing import Any, Callable

mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("model/gltf+json", ".gltf")

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationContainer, ApplicationOverrides, build_application_container, shutdown_application
from api.realtime import create_realtime_router
from api.routes_learning import create_learning_router
from api.routes_mission import create_mission_router
from api.routes_resources import create_resources_vault_router
from core.runtime.container_contracts import ApplicationConfig, default_workspace_root

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[1]


class BackgroundTaskExecutor:
    """Bounded background thread executor running coordinator.execute_pipeline asynchronously."""

    def __init__(self, *, max_workers: int = 2) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="aiv-bg")
        self._futures: set[Future[Any]] = set()

    def submit(self, fn: Callable[[], Any]) -> Future[Any]:
        def _run() -> Any:
            try:
                return fn()
            except Exception as exc:
                logger.exception("Background pipeline execution raised unhandled error: %s", exc)
                raise

        fut = self._pool.submit(_run)
        self._futures.add(fut)
        fut.add_done_callback(lambda done: self._futures.discard(done))
        return fut

    def shutdown(self, *, wait: bool = True) -> None:
        self._pool.shutdown(wait=wait, cancel_futures=False)


def create_api_app(
    container: ApplicationContainer | None = None,
    *,
    config: ApplicationConfig | None = None,
    overrides: ApplicationOverrides | None = None,
    auth_resolver: Callable[[Request], Any] | None = None,
    static_ui_dir: Path | None = None,
    owns_container: bool | None = None,
    warm_probe_engines: bool = False,
) -> FastAPI:
    """Create the complete Phase 12 FastAPI application serving Mission Control API, SSE, and optional UI."""
    resolved_owns = owns_container if owns_container is not None else (container is None)
    bg_executor = BackgroundTaskExecutor(max_workers=2)
    resolved_auth = auth_resolver or LocalPolicyAuthResolver()

    state_holder: dict[str, ApplicationContainer | None] = {"container": container}

    def _get_container() -> ApplicationContainer:
        if state_holder["container"] is None:
            cfg = config or _default_config_from_env()
            state_holder["container"] = build_application_container(cfg, overrides=overrides)
        return state_holder["container"]

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        import threading
        from datetime import datetime, timezone

        _get_container()
        stop_tick = threading.Event()
        tick_thread: threading.Thread | None = None
        if warm_probe_engines:

            def _warm_probe_loop() -> None:
                # shortcut: daemon thread avoids blocking startup; relies on adapter probe timeout
                cont = state_holder.get("container")
                if cont is None:
                    return
                try:
                    from core.governance.models import TrustedAuthContext

                    warm_auth = TrustedAuthContext(
                        actor_id="core.master",
                        actor_kind="master_agent",
                        auth_source="application_boundary",
                        authenticated=True,
                        allowed_actions=["*"],
                        allowed_tools=[],
                    )
                    cont.read_service.list_engine_statuses(warm_auth, run_health_check=True)
                except Exception as exc:
                    logger.warning("Startup warm engine probe skipped: %s", exc)

            threading.Thread(target=_warm_probe_loop, name="aiv-warm-probe", daemon=True).start()
        if os.getenv("AI_VILLAGE_ENABLE_SCHEDULE_TICK") == "1":

            def _scheduler_tick_loop() -> None:
                while not stop_tick.wait(timeout=30.0):
                    cont = state_holder.get("container")
                    if cont is None:
                        continue
                    try:
                        from core.governance.models import TrustedAuthContext

                        tick_auth = TrustedAuthContext(
                            actor_id="core.master",
                            actor_kind="master_agent",
                            auth_source="application_boundary",
                            authenticated=True,
                            allowed_actions=["*"],
                            allowed_tools=[],
                        )
                        cont.scheduler_service.evaluate_due_schedules(
                            now=datetime.now(timezone.utc),
                            auth_context=tick_auth,
                        )
                    except Exception as exc:
                        logger.warning("Opt-in scheduler tick error: %s", exc)

            tick_thread = threading.Thread(target=_scheduler_tick_loop, name="aiv-sched-tick", daemon=True)
            tick_thread.start()
        try:
            yield
        finally:
            stop_tick.set()
            if tick_thread is not None:
                tick_thread.join(timeout=2.0)
            bg_executor.shutdown(wait=True)
            if resolved_owns and state_holder["container"] is not None:
                shutdown_application(state_holder["container"])
                state_holder["container"] = None

    app = FastAPI(
        title="AI Village Mission Control API",
        version="0.17.0",
        lifespan=lifespan,
    )
    app.state.background_executor = bg_executor
    app.state.get_container = _get_container

    app.include_router(
        create_mission_router(
            _get_container,
            auth_resolver=resolved_auth,
            background_submitter=bg_executor.submit,
        )
    )
    app.include_router(create_resources_vault_router(_get_container, auth_resolver=resolved_auth))
    app.include_router(
        create_learning_router(
            _get_container,
            auth_resolver=resolved_auth,
            background_submitter=bg_executor.submit,
        )
    )
    app.include_router(create_realtime_router(_get_container, auth_resolver=resolved_auth))

    ui_dist = static_ui_dir if static_ui_dir is not None else (REPO_ROOT / "ui" / "dist")
    if ui_dist.is_dir() and (ui_dist / "index.html").is_file():
        assets_dir = ui_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="ui-assets")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(ui_dist / "index.html")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str) -> Any:
            if full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": {"error_code": "NOT_FOUND", "message": "API endpoint not found."}})
            candidate = (ui_dist / full_path).resolve()
            if candidate.is_file() and ui_dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(ui_dist / "index.html")

    return app


def _default_config_from_env() -> ApplicationConfig:
    runtime_dir = Path(os.getenv("AI_VILLAGE_RUNTIME_DIR", str(REPO_ROOT / ".runtime")))
    db_path = Path(os.getenv("AI_VILLAGE_DB_PATH", str(runtime_dir / "ai_village.db")))
    return ApplicationConfig(
        db_path=db_path,
        workspace_root=default_workspace_root(),
        output_root=Path(os.getenv("AI_VILLAGE_OUTPUT_ROOT", str(REPO_ROOT / "output"))),
        managed_temp_root=runtime_dir / "tmp",
        runtime_dir=runtime_dir,
        agents_dir=REPO_ROOT / "agents",
        default_provider_id=os.getenv("AI_VILLAGE_DEFAULT_ENGINE", "antigravity"),
        default_connection_id=os.getenv("AI_VILLAGE_DEFAULT_CONNECTION", "default_antigravity"),
        auto_migrate=True,
        enable_startup_recovery=True,
    )


def create_default_app() -> FastAPI:
    """ASGI entrypoint factory for ``uvicorn api.app:create_default_app --factory``."""
    from api.launcher import load_dotenv_safe

    load_dotenv_safe(REPO_ROOT / ".env")
    return create_api_app(
        overrides=ApplicationOverrides(run_process_reconciler_on_startup=True),
        warm_probe_engines=True,
    )
