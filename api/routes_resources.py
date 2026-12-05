"""Phase 12 / P12.01 & P12.03 Resource, Engine, BYOK Provider, Settings, and Vault Artifact routes."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import mimetypes
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Callable
import unicodedata
import uuid

from fastapi import APIRouter, File, HTTPException, Query, Request, Response, UploadFile
from PIL import Image, UnidentifiedImageError

from api.auth import execute_governed_action, get_read_service, map_domain_exception
from api.schemas import (
    BulkTrashHttpRequest,
    CompareArtifactsHttpRequest,
    CreateConnectionHttpRequest,
    TrashActionHttpRequest,
    UpdateConnectionHttpRequest,
    UpdateSettingsHttpRequest,
)
from core.contracts.identifiers import reject_secret_text
from engines.antigravity.diagnostics import redact_secrets
from engines.connections import CredentialResolver, EngineConnectionRef
from tools.office.deliverable_renderer import (
    CONTENT_TYPES_BY_EXT,
    SUPPORTED_EXPORT_FORMATS,
    is_valid_binary_for_extension,
    render_deliverable_bytes,
    safe_export_filename,
)

_FORBIDDEN_SETTING_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "raw_key",
        "secret",
        "token",
        "password",
        "credential",
        "credential_ref",
        "disable_governance",
        "bypass_approval",
        "disable_qa",
        "allow_all_tools",
    }
)
_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_MAX_UPLOAD_BYTES = 20 * 1024 * 1024
_IMAGE_UPLOAD_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"})
_ALLOWED_UPLOAD_EXTS: frozenset[str] = _IMAGE_UPLOAD_EXTS | {
    ".svg",
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".csv",
    ".txt",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".html",
    ".xml",
    ".log",
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".css",
    ".sql",
    ".sh",
    ".ps1",
}
_FORBIDDEN_UPLOAD_NAMES: frozenset[str] = frozenset(
    {".env", "credentials.json", "token.json", "id_rsa", "id_ed25519"}
)
_UPLOAD_ID_RE = re.compile(r"^upl_[a-f0-9]{14}$")
_IMAGE_MIME_MAP: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}


def _sanitize_upload_filename(raw_name: str) -> tuple[str, str]:
    """Return safe ASCII basename and lowercase extension for an uploaded file."""
    leaf = Path((raw_name or "").replace("\\", "/")).name
    if not leaf:
        raise HTTPException(status_code=422, detail="Uploaded filename must not be empty.")
    if leaf.lower() in _FORBIDDEN_UPLOAD_NAMES:
        raise HTTPException(status_code=422, detail=f"Filename '{leaf}' is not permitted.")
    ext = Path(leaf).suffix.lower()
    if ext not in _ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=422, detail=f"File extension '{ext or '(none)'}' is not allowed.")
    stem = Path(leaf).stem
    norm = unicodedata.normalize("NFD", stem.replace("đ", "d").replace("Đ", "D"))
    ascii_stem = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    safe_stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", ascii_stem).strip("._")[:60] or "file"
    return f"{safe_stem}{ext}", ext


class EphemeralAwareCredentialResolver(CredentialResolver):
    """Wraps a base CredentialResolver with process-local ephemeral BYOK secret storage."""

    def __init__(self, base: CredentialResolver) -> None:
        self._base = base
        self._mem_secrets: dict[str, str] = {}

    def put_ephemeral_secret(self, handle: str, raw_secret: str) -> None:
        cleaned = raw_secret.strip()
        if not cleaned:
            raise ValueError("API key must not be blank.")
        self._mem_secrets[handle] = cleaned

    def is_configured(self, credential_ref: str) -> bool:
        if credential_ref in self._mem_secrets:
            return True
        return self._base.is_configured(credential_ref)

    def resolve_secret(self, credential_ref: str) -> str | None:
        if credential_ref in self._mem_secrets:
            return self._mem_secrets[credential_ref]
        return self._base.resolve_secret(credential_ref)


def _ensure_ephemeral_resolver(container: Any) -> EphemeralAwareCredentialResolver:
    pm = container.provider_manager
    if isinstance(pm._credentials, EphemeralAwareCredentialResolver):
        return pm._credentials
    wrapped = EphemeralAwareCredentialResolver(pm._credentials)
    pm._credentials = wrapped
    return wrapped


def create_resources_vault_router(
    container_getter: Callable[[], Any],
    *,
    auth_resolver: Callable[[Request], Any],
) -> APIRouter:
    """Create thin FastAPI router for Resources, Engines, BYOK Connections, Settings, and Vault."""
    router = APIRouter(prefix="/api/v1", tags=["resources-vault"])

    def _ctx(request: Request) -> tuple[Any, Any]:
        auth = auth_resolver(request)
        return container_getter(), auth

    @router.get("/resources/usage")
    def get_system_resources(
        request: Request,
        task_id: str | None = Query(default=None),
        provider_id: str | None = Query(default=None),
        connection_id: str | None = Query(default=None),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_system_resource_usage(
                auth,
                task_id=task_id,
                provider_id=provider_id,
                connection_id=connection_id,
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/engines/status")
    def list_engine_statuses(
        request: Request,
        check: bool = Query(default=False),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [
                item.model_dump(mode="json")
                for item in get_read_service(c).list_engine_statuses(auth, run_health_check=check)
            ]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/providers/connections")
    def list_connections(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [item.model_dump(mode="json") for item in get_read_service(c).list_provider_connections_safe(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/providers/connections", status_code=201)
    def create_connection(body: CreateConnectionHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            cred_ref: str | None = None
            if body.env_var_name:
                if not _ENV_NAME_RE.fullmatch(body.env_var_name.strip()):
                    raise ValueError("env_var_name must match ^[A-Z][A-Z0-9_]{2,63}$.")
                cred_ref = f"env:{body.env_var_name.strip()}"
            elif body.api_key:
                cred_ref = f"byok_mem:{body.connection_id}"

            params = {
                "provider_id": body.provider_id,
                "connection_id": body.connection_id,
                "enabled": body.enabled,
                "priority": body.priority,
                "default_model_id": body.default_model_id,
                "auth_configured": cred_ref is not None,
            }

            def _do_create() -> dict[str, Any]:
                if body.api_key and cred_ref is not None:
                    resolver = _ensure_ephemeral_resolver(c)
                    resolver.put_ephemeral_secret(cred_ref, body.api_key)
                conn_ref = EngineConnectionRef(
                    connection_id=body.connection_id,
                    provider_id=body.provider_id,
                    adapter_id=body.adapter_id,
                    display_name=body.display_name,
                    project_ref=body.project_ref,
                    account_ref=body.account_ref,
                    endpoint_url=body.endpoint_url,
                    default_model_id=body.default_model_id,
                    enabled=body.enabled,
                    priority=body.priority,
                    quota_scope_note=body.quota_scope_note,
                    credential_ref=cred_ref,
                )
                c.provider_manager.register_and_persist_connection(conn_ref)
                safe_list = get_read_service(c).list_provider_connections_safe(auth)
                matched = next((x for x in safe_list if x.connection_id == body.connection_id), None)
                assert matched is not None
                return matched.model_dump(mode="json")

            return execute_governed_action(
                c,
                auth_context=auth,
                action="connection.manage",
                resource=f"connection:{body.provider_id}:{body.connection_id}",
                parameters=params,
                risk_summary=f"Register provider connection '{body.connection_id}' ({body.provider_id})",
                approval_id=body.approval_id,
                action_fn=_do_create,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.patch("/providers/connections/{provider_id}/{connection_id}")
    def update_connection(
        provider_id: str,
        connection_id: str,
        body: UpdateConnectionHttpRequest,
        request: Request,
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            existing = c.provider_manager.connections.get(connection_id)
            if existing is None or existing.provider_id != provider_id:
                raise KeyError(f"Connection '{provider_id}/{connection_id}' not found.")

            cred_ref = existing.credential_ref
            if body.env_var_name is not None:
                if not _ENV_NAME_RE.fullmatch(body.env_var_name.strip()):
                    raise ValueError("env_var_name must match ^[A-Z][A-Z0-9_]{2,63}$.")
                cred_ref = f"env:{body.env_var_name.strip()}"
            elif body.api_key is not None:
                cred_ref = f"byok_mem:{connection_id}"

            params = {
                "provider_id": provider_id,
                "connection_id": connection_id,
                "enabled": body.enabled if body.enabled is not None else existing.enabled,
                "priority": body.priority if body.priority is not None else existing.priority,
                "default_model_id": body.default_model_id if body.default_model_id is not None else existing.default_model_id,
                "auth_rotated": body.api_key is not None or body.env_var_name is not None,
            }

            def _do_update() -> dict[str, Any]:
                if body.api_key is not None and cred_ref is not None:
                    resolver = _ensure_ephemeral_resolver(c)
                    resolver.put_ephemeral_secret(cred_ref, body.api_key)
                updated = existing.model_copy(
                    update={
                        "display_name": body.display_name if body.display_name is not None else existing.display_name,
                        "default_model_id": (
                            body.default_model_id if body.default_model_id is not None else existing.default_model_id
                        ),
                        "enabled": body.enabled if body.enabled is not None else existing.enabled,
                        "priority": body.priority if body.priority is not None else existing.priority,
                        "quota_scope_note": (
                            body.quota_scope_note if body.quota_scope_note is not None else existing.quota_scope_note
                        ),
                        "credential_ref": cred_ref,
                    }
                )
                c.provider_manager.register_and_persist_connection(updated)
                safe_list = get_read_service(c).list_provider_connections_safe(auth)
                matched = next((x for x in safe_list if x.connection_id == connection_id), None)
                assert matched is not None
                return matched.model_dump(mode="json")

            return execute_governed_action(
                c,
                auth_context=auth,
                action="connection.manage",
                resource=f"connection:{provider_id}:{connection_id}",
                parameters=params,
                risk_summary=f"Update provider connection '{connection_id}' ({provider_id})",
                approval_id=body.approval_id,
                action_fn=_do_update,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/providers/connections/{connection_id}/check")
    def check_connection(connection_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "connection.read", f"connection:{connection_id}:health")
            report = c.provider_manager.check_connection_health(connection_id)
            if report is None:
                raise KeyError(f"Connection '{connection_id}' not found.")
            # Refresh cached engine check timestamp on read_service
            get_read_service(c).list_engine_statuses(auth, run_health_check=True)
            return report.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/settings")
    def get_settings(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_system_settings(auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.patch("/settings")
    def update_settings(body: UpdateSettingsHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            for k in body.updates.keys():
                if str(k).lower() in _FORBIDDEN_SETTING_KEYS:
                    raise HTTPException(
                        status_code=403,
                        detail={
                            "error_code": "INVARIANT_VIOLATION",
                            "message": f"Setting key '{k}' is protected by Architectural Invariants.",
                        },
                    )
                reject_secret_text(str(k), "setting_key")

            def _do_update() -> dict[str, Any]:
                ts = datetime.now(timezone.utc)
                for k, v in body.updates.items():
                    c.store.metadata.upsert_app_setting(str(k), v, updated_by=auth.actor_id, updated_at=ts)
                return get_read_service(c).get_system_settings(auth).model_dump(mode="json")

            return execute_governed_action(
                c,
                auth_context=auth,
                action="settings.update",
                resource="settings:system",
                parameters={"keys": sorted(str(k) for k in body.updates.keys()), "updates": body.updates},
                risk_summary="Update Mission Control system settings",
                approval_id=body.approval_id,
                action_fn=_do_update,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/artifacts")
    def list_artifacts(
        request: Request,
        task_id: str | None = Query(default=None),
        logical_key: str | None = Query(default=None),
        include_trashed: bool = Query(default=False),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            entries = c.artifact_vault.list_artifacts(
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
                task_id=task_id,
                logical_key=logical_key,
                include_trashed=include_trashed,
            )
            rs = get_read_service(c)
            return [rs._artifact_to_detail_dto(e).model_dump(mode="json") for e in entries]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/artifacts/versions/{logical_key}")
    def get_artifact_versions(logical_key: str, request: Request, task_id: str | None = Query(default=None)) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            history = c.artifact_vault.get_version_history(
                logical_key,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
                task_id=task_id,
            )
            return history.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/artifacts/{artifact_id}")
    def get_artifact_metadata(artifact_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            entry = c.artifact_vault.get_artifact(
                artifact_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return entry.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/artifacts/{artifact_id}/preview")
    def preview_artifact(artifact_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            preview = c.artifact_vault.preview_artifact(
                artifact_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return preview.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/artifacts/{artifact_id}/download")
    def download_artifact(artifact_id: str, request: Request) -> Response:
        c, auth = _ctx(request)
        try:
            entry, raw_bytes = c.artifact_vault.read_verified_bytes(
                artifact_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            safe_filename = Path(entry.relative_path).name.replace('"', "") or f"{entry.artifact_id}.bin"
            return Response(
                content=raw_bytes,
                media_type=entry.content_type,
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_filename}"',
                    "X-Artifact-ID": entry.artifact_id,
                    "X-Artifact-Version": entry.version,
                    "X-Artifact-SHA256": entry.blob_sha256,
                    "Cache-Control": "no-store",
                },
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/export")
    def export_task_deliverable(
        task_id: str,
        request: Request,
        fmt: str = Query(..., min_length=2, max_length=8),
    ) -> Response:
        c, auth = _ctx(request)
        fmt_clean = fmt.strip().lower().lstrip(".")
        if fmt_clean not in SUPPORTED_EXPORT_FORMATS:
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported export format '{fmt}'. Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}",
            )
        try:
            bundle = get_read_service(c).get_task_deliverables(auth, task_id)
            safe_name = safe_export_filename(bundle.task_title, task_id, fmt_clean)
            for art in reversed(bundle.artifacts):
                if (art.relative_path or "").lower().endswith(f".{fmt_clean}"):
                    entry, raw_bytes = c.artifact_vault.read_verified_bytes(
                        art.artifact_id,
                        auth_context=auth,
                        timestamp=datetime.now(timezone.utc),
                    )
                    if is_valid_binary_for_extension(f".{fmt_clean}", raw_bytes):
                        return Response(
                            content=raw_bytes,
                            media_type=CONTENT_TYPES_BY_EXT.get(
                                f".{fmt_clean}", entry.content_type or "application/octet-stream"
                            ),
                            headers={
                                "Content-Disposition": f'attachment; filename="{safe_name}"',
                                "X-Artifact-ID": entry.artifact_id,
                                "Cache-Control": "no-store",
                            },
                        )

            source_text = (bundle.direct_answer or "").strip()
            if not source_text:
                text_parts = [it.text_preview for it in bundle.artifacts if it.text_preview]
                source_text = "\n\n---\n\n".join(text_parts).strip()
            if not source_text:
                raise HTTPException(status_code=404, detail="Task has no text deliverable available to export.")

            rendered = render_deliverable_bytes(
                f"export.{fmt_clean}",
                redact_secrets(source_text),
                title=bundle.task_title,
            )
            return Response(
                content=rendered.content_bytes,
                media_type=rendered.content_type,
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_name}"',
                    "Cache-Control": "no-store",
                },
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/uploads", status_code=201)
    async def upload_chat_attachment(
        request: Request,
        file: UploadFile = File(...),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "uploads:create")
            safe_name, ext = _sanitize_upload_filename(file.filename or "")
            raw = await file.read(_MAX_UPLOAD_BYTES + 1)
            if not raw:
                raise HTTPException(status_code=422, detail="Uploaded file is empty.")
            if len(raw) > _MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="Uploaded file exceeds 20 MB limit.")

            is_raster_img = ext in _IMAGE_UPLOAD_EXTS
            width: int | None = None
            height: int | None = None
            if is_raster_img:
                try:
                    with Image.open(io.BytesIO(raw)) as img:
                        img.verify()
                    with Image.open(io.BytesIO(raw)) as img2:
                        width, height = img2.size
                except (UnidentifiedImageError, OSError, ValueError) as exc:
                    raise HTTPException(status_code=422, detail="Invalid or corrupted image file.") from exc

            upload_id = f"upl_{uuid.uuid4().hex[:14]}"
            stored_name = f"{upload_id}_{safe_name}"
            uploads_dir = (c.config.workspace_root / "workspace" / "uploads").resolve()
            uploads_dir.mkdir(parents=True, exist_ok=True)
            dest_path = (uploads_dir / stored_name).resolve()
            if not dest_path.is_relative_to(uploads_dir):
                raise HTTPException(status_code=422, detail="Invalid upload destination path.")

            fd, tmp_name = tempfile.mkstemp(dir=uploads_dir, prefix=".tmp_upl_", suffix=ext)
            os.close(fd)
            tmp_path = Path(tmp_name)
            try:
                tmp_path.write_bytes(raw)
                os.replace(tmp_path, dest_path)
            except Exception:
                if tmp_path.exists():
                    tmp_path.unlink()
                raise

            digest = hashlib.sha256(raw).hexdigest()
            guessed_mime = (
                _IMAGE_MIME_MAP.get(ext)
                or CONTENT_TYPES_BY_EXT.get(ext)
                or mimetypes.guess_type(safe_name)[0]
                or "application/octet-stream"
            )
            return {
                "upload_id": upload_id,
                "filename": safe_name,
                "relative_path": f"workspace/uploads/{stored_name}",
                "content_type": guessed_mime,
                "byte_size": len(raw),
                "sha256": digest,
                "is_image": is_raster_img,
                "width": width,
                "height": height,
                "preview_url": f"/api/v1/uploads/{upload_id}",
            }
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/uploads/{upload_id}")
    def get_uploaded_attachment(upload_id: str, request: Request) -> Response:
        c, auth = _ctx(request)
        if not _UPLOAD_ID_RE.fullmatch(upload_id):
            raise HTTPException(status_code=422, detail="Invalid upload_id format.")
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"uploads:{upload_id}")
            uploads_dir = (c.config.workspace_root / "workspace" / "uploads").resolve()
            matches = sorted(uploads_dir.glob(f"{upload_id}_*")) if uploads_dir.is_dir() else []
            if not matches:
                raise HTTPException(status_code=404, detail=f"Upload '{upload_id}' not found.")
            target = matches[0].resolve()
            if not target.is_file() or not target.is_relative_to(uploads_dir):
                raise HTTPException(status_code=404, detail=f"Upload '{upload_id}' not found.")

            ext = target.suffix.lower()
            orig_name = target.name[len(upload_id) + 1 :] or target.name
            safe_disp = orig_name.replace('"', "")
            is_raster = ext in _IMAGE_UPLOAD_EXTS
            disposition = f'inline; filename="{safe_disp}"' if is_raster else f'attachment; filename="{safe_disp}"'
            media_type = (
                _IMAGE_MIME_MAP.get(ext)
                or CONTENT_TYPES_BY_EXT.get(ext)
                or mimetypes.guess_type(orig_name)[0]
                or "application/octet-stream"
            )
            return Response(
                content=target.read_bytes(),
                media_type=media_type,
                headers={
                    "Content-Disposition": disposition,
                    "X-Content-Type-Options": "nosniff",
                    "Cache-Control": "no-store",
                },
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/artifacts/compare")
    def compare_artifacts(body: CompareArtifactsHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            comp = c.artifact_vault.compare_artifacts(
                body.left_artifact_id,
                body.right_artifact_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return comp.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/artifacts/{artifact_id}/trash")
    def trash_artifact(artifact_id: str, body: TrashActionHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            res = c.artifact_vault.trash_artifact(
                artifact_id,
                auth_context=auth,
                reason=body.reason,
                timestamp=datetime.now(timezone.utc),
            )
            return res.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/trash")
    def list_trash(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [item.model_dump(mode="json") for item in get_read_service(c).list_trash(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/trash/{artifact_id}/restore")
    def restore_artifact(artifact_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            res = c.artifact_vault.restore_artifact(
                artifact_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return res.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/trash/{artifact_id}/purge")
    def purge_artifact(artifact_id: str, body: TrashActionHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            ts = datetime.now(timezone.utc)
            try:
                res = c.artifact_vault.purge_artifact(
                    artifact_id,
                    auth_context=auth,
                    approval_id=body.approval_id,
                    timestamp=ts,
                )
                return res.model_dump(mode="json")
            except Exception as inner_exc:
                # If VaultApprovalRequiredError, ensure a PENDING ApprovalRequest exists with matching fingerprint
                from storage.artifacts import VaultApprovalRequiredError

                if isinstance(inner_exc, VaultApprovalRequiredError):
                    execute_governed_action(
                        c,
                        auth_context=auth,
                        action="trash.purge",
                        resource=f"vault:artifact:{artifact_id}",
                        parameters={"artifact_id": artifact_id},
                        risk_summary=f"Permanently purge artifact '{artifact_id}'",
                        approval_id=None,
                        action_fn=lambda: None,
                        timestamp=ts,
                    )
                raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/trash/bulk-trash")
    def bulk_trash_action(body: BulkTrashHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            ts = datetime.now(timezone.utc)
            if body.action == "trash":
                rep = c.artifact_vault.safe_bulk_trash(
                    list(body.artifact_ids),
                    auth_context=auth,
                    reason=body.reason,
                    timestamp=ts,
                )
                return rep.model_dump(mode="json")
            if body.action == "restore":
                restored: list[str] = []
                errors: list[dict[str, Any]] = []
                for aid in body.artifact_ids:
                    try:
                        c.artifact_vault.restore_artifact(aid, auth_context=auth, timestamp=ts)
                        restored.append(aid)
                    except Exception as exc:
                        errors.append({"artifact_id": aid, "error": str(exc)})
                return {"action": "restore", "restored_ids": restored, "errors": errors}
            if not body.confirm_permanent:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error_code": "CONFIRMATION_REQUIRED",
                        "message": "Permanent bulk purge requires confirm_permanent=true.",
                    },
                )
            purged: list[str] = []
            skipped_protected: list[dict[str, Any]] = []
            errors = []
            for aid in body.artifact_ids:
                try:
                    res = c.artifact_vault.purge_artifact(
                        aid,
                        auth_context=auth,
                        approval_id=body.approval_id,
                        timestamp=ts,
                    )
                    purged.append(res.artifact_id)
                except Exception as exc:
                    from storage.artifacts import VaultApprovalRequiredError, VaultError

                    if isinstance(exc, VaultApprovalRequiredError):
                        raise
                    if isinstance(exc, VaultError) and exc.error_code == "SHARED_REFERENCE_PROTECTED":
                        skipped_protected.append({"artifact_id": aid, "reason": exc.message})
                    else:
                        errors.append({"artifact_id": aid, "error": str(exc)})
            return {
                "action": "purge",
                "purged_ids": purged,
                "skipped_protected": skipped_protected,
                "errors": errors,
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    return router
