import { useEffect, useMemo, useRef, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';

let cachedCatalogPromise = null;

function loadSkillCatalogCached() {
  if (!cachedCatalogPromise) {
    cachedCatalogPromise = apiClient
      .listSkillCatalog()
      .then((res) => (Array.isArray(res) ? res : []))
      .catch(() => {
        cachedCatalogPromise = null;
        return [];
      });
  }
  return cachedCatalogPromise;
}

function formatByteSize(bytes) {
  if (typeof bytes !== 'number' || Number.isNaN(bytes)) return '';
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

function findSlashMatch(text, caretPos) {
  const before = (text || '').slice(0, caretPos);
  const match = /(?:^|[\s(\[,])\/([a-zA-Z0-9._-]*)$/.exec(before);
  if (!match) return null;
  const slashOffset = before.lastIndexOf('/');
  return {
    query: match[1] || '',
    start: slashOffset,
    end: caretPos,
  };
}

export function RichPromptComposer({
  id,
  value,
  onChange,
  selectedSkills = [],
  onSkillsChange,
  attachments = [],
  onAttachmentsChange,
  onSubmit,
  disabled = false,
  required = false,
  placeholder = 'Nhập yêu cầu... Gõ / để chọn Skill, dán Ctrl+V hoặc kéo thả ảnh/file.',
  ariaLabel = 'Nhập nội dung yêu cầu',
  rows = 2,
  compact = false,
  submitOnEnter = false,
  submitOnCtrlEnter = true,
  maxHeight = 200,
  rightControls = null,
  footerLeft = null,
  footerRight = null,
  children = null,
}) {
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);

  const [catalog, setCatalog] = useState([]);
  const [slashInfo, setSlashInfo] = useState(null);
  const [manualSlashOpen, setManualSlashOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const [dragActive, setDragActive] = useState(false);
  const [uploadingCount, setUploadingCount] = useState(0);
  const [uploadError, setUploadError] = useState('');

  useEffect(() => {
    let alive = true;
    loadSkillCatalogCached().then((items) => {
      if (alive) setCatalog(items);
    });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, maxHeight)}px`;
  }, [value, maxHeight]);

  const slashOpen = Boolean(slashInfo) || manualSlashOpen;

  const filteredSkills = useMemo(() => {
    const q = (slashInfo?.query || '').trim().toLowerCase();
    const list = catalog.filter((sk) => {
      if (!q) return true;
      return (
        sk.id.toLowerCase().includes(q) ||
        (sk.name || '').toLowerCase().includes(q) ||
        (sk.description || '').toLowerCase().includes(q)
      );
    });
    return list.slice(0, 10);
  }, [catalog, slashInfo]);

  useEffect(() => {
    setActiveIndex(0);
  }, [slashInfo?.query, manualSlashOpen]);

  async function handleFilesUpload(fileList) {
    const files = Array.from(fileList || []).filter(Boolean);
    if (!files.length) return;
    setUploadError('');
    setUploadingCount((c) => c + files.length);
    const uploaded = [];
    for (const file of files) {
      try {
        const meta = await apiClient.uploadFile(file);
        uploaded.push(meta);
      } catch (err) {
        setUploadError(err?.message || `Không tải lên được tệp ${file.name}.`);
      }
    }
    setUploadingCount((c) => Math.max(0, c - files.length));
    if (uploaded.length && onAttachmentsChange) {
      onAttachmentsChange((prev) => {
        const seen = new Set((prev || []).map((x) => x.relative_path));
        const next = [...(prev || [])];
        uploaded.forEach((u) => {
          if (!seen.has(u.relative_path)) {
            seen.add(u.relative_path);
            next.push(u);
          }
        });
        return next;
      });
    }
  }

  function applySelectedSkill(skill) {
    if (!skill) return;
    if (onSkillsChange) {
      onSkillsChange((prev) => (prev.includes(skill.id) ? prev : [...prev, skill.id]));
    }
    if (slashInfo) {
      const prefix = (value || '').slice(0, slashInfo.start);
      const suffix = (value || '').slice(slashInfo.end);
      const nextText = `${prefix}/${skill.id} ${suffix.replace(/^\s+/, '')}`;
      onChange(nextText);
    }
    setSlashInfo(null);
    setManualSlashOpen(false);
    textareaRef.current?.focus();
  }

  function handleTextChange(e) {
    const nextVal = e.target.value;
    onChange(nextVal);
    const caret = e.target.selectionStart ?? nextVal.length;
    setSlashInfo(findSlashMatch(nextVal, caret));
    if (manualSlashOpen && !nextVal.includes('/')) {
      setManualSlashOpen(false);
    }
  }

  function handleKeyDown(e) {
    if (slashOpen && filteredSkills.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setActiveIndex((idx) => (idx + 1) % filteredSkills.length);
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        setActiveIndex((idx) => (idx - 1 + filteredSkills.length) % filteredSkills.length);
        return;
      }
      if ((e.key === 'Enter' && !e.shiftKey) || e.key === 'Tab') {
        e.preventDefault();
        applySelectedSkill(filteredSkills[activeIndex] || filteredSkills[0]);
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        setSlashInfo(null);
        setManualSlashOpen(false);
        return;
      }
    } else if (e.key === 'Escape' && slashOpen) {
      e.preventDefault();
      setSlashInfo(null);
      setManualSlashOpen(false);
      return;
    }

    const composing = e.isComposing || e.nativeEvent?.keyCode === 229;
    if (composing) return;

    if (submitOnEnter && e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!disabled && (value || '').trim()) {
        onSubmit?.(e);
      }
      return;
    }

    if (submitOnCtrlEnter && (e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      if (!disabled && (value || '').trim()) {
        onSubmit?.(e);
      }
    }
  }

  function handlePaste(e) {
    const items = Array.from(e.clipboardData?.items || []);
    const filesToUpload = [];
    items.forEach((item) => {
      if (item.kind === 'file') {
        const f = item.getAsFile();
        if (f) {
          const finalFile =
            f.name && f.name !== 'image.png'
              ? f
              : new File([f], `screenshot_${Date.now()}.png`, { type: f.type || 'image/png' });
          filesToUpload.push(finalFile);
        }
      }
    });
    if (filesToUpload.length > 0) {
      e.preventDefault();
      handleFilesUpload(filesToUpload);
    }
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer?.files?.length) {
      handleFilesUpload(e.dataTransfer.files);
    }
  }

  return (
    <div
      className={`rpc-wrap${compact ? ' is-compact' : ''}${dragActive ? ' is-drag-active' : ''}`}
      onDragOver={(e) => {
        e.preventDefault();
        if (!dragActive) setDragActive(true);
      }}
      onDragLeave={() => setDragActive(false)}
      onDrop={handleDrop}
    >
      {/* Selected skills & uploaded files strip */}
      {selectedSkills.length > 0 || attachments.length > 0 || uploadingCount > 0 ? (
        <div className="rpc-chip-strip">
          {selectedSkills.map((sk) => (
            <span key={sk} className="rpc-skill-chip">
              /{sk}
              <button
                type="button"
                className="rpc-chip-x"
                aria-label={`Bỏ skill ${sk}`}
                onClick={() => onSkillsChange?.((prev) => prev.filter((x) => x !== sk))}
              >
                ×
              </button>
            </span>
          ))}
          {attachments.map((att) => (
            <span key={att.relative_path} className="rpc-file-chip" title={att.filename}>
              {att.is_image && att.preview_url ? (
                <img src={att.preview_url} alt={att.filename} className="rpc-thumb" />
              ) : (
                <span className="rpc-file-icon" aria-hidden="true">📄</span>
              )}
              <span className="rpc-file-meta">
                <strong>{att.filename}</strong>
                {att.byte_size ? <small>{formatByteSize(att.byte_size)}</small> : null}
              </span>
              <button
                type="button"
                className="rpc-chip-x"
                aria-label={`Gỡ ${att.filename}`}
                onClick={() =>
                  onAttachmentsChange?.((prev) => prev.filter((x) => x.relative_path !== att.relative_path))
                }
              >
                ×
              </button>
            </span>
          ))}
          {uploadingCount > 0 ? <span className="rpc-uploading">Đang tải {uploadingCount} tệp...</span> : null}
        </div>
      ) : null}

      {uploadError ? <div className="rpc-error">{uploadError}</div> : null}

      {/* Slash skill picker popover */}
      {slashOpen && filteredSkills.length > 0 ? (
        <div
          role="listbox"
          aria-label="Danh sách Skill gợi ý"
          className={`rpc-slash-popover${compact ? ' opens-up' : ' opens-down'}`}
        >
          <div className="rpc-slash-head">
            <span>Chọn Skill áp dụng ({filteredSkills.length})</span>
            <button
              type="button"
              className="rpc-chip-x"
              onClick={() => {
                setSlashInfo(null);
                setManualSlashOpen(false);
              }}
              aria-label="Đóng danh sách Skill"
            >
              ×
            </button>
          </div>
          {filteredSkills.map((sk, idx) => (
            <button
              key={sk.id}
              type="button"
              role="option"
              aria-selected={idx === activeIndex}
              className={`rpc-slash-item${idx === activeIndex ? ' is-active' : ''}`}
              onMouseDown={(e) => {
                e.preventDefault();
                applySelectedSkill(sk);
              }}
            >
              <div className="rpc-slash-title">
                <span className="mono">/{sk.id}</span>
                <span className="pill-meta">{sk.source}</span>
              </div>
              {sk.description ? <div className="rpc-slash-desc">{sk.description}</div> : null}
            </button>
          ))}
        </div>
      ) : null}

      {/* Main row: auto-growing textarea + optional inline rightControls */}
      <div className={compact ? 'v25-prompt-form' : 'rpc-input-row'}>
        <textarea
          ref={textareaRef}
          id={id}
          rows={rows}
          required={required}
          aria-label={ariaLabel}
          className={compact ? 'v25-prompt-input' : 'ws-prompt-input'}
          value={value}
          onChange={handleTextChange}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          placeholder={placeholder}
        />
        {rightControls}
      </div>

      {/* Extra custom slots (like legacy manual attachment input) */}
      {children}

      {/* Compact action toolbar: / Skill + 📎 Tệp / Ảnh + footer slots */}
      <div className="rpc-toolbar">
        <div className="rpc-toolbar-left">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            className="sr-only"
            aria-label="Chọn ảnh hoặc tệp đính kèm"
            accept="image/*,.pdf,.docx,.xlsx,.pptx,.csv,.txt,.md,.json,.yaml,.yml,.html,.xml,.log,.py,.js,.ts,.jsx,.tsx,.css,.sql"
            onChange={(e) => {
              handleFilesUpload(e.target.files);
              e.target.value = '';
            }}
          />
          <button
            type="button"
            className="btn btn-secondary btn-xs"
            onClick={() => {
              loadSkillCatalogCached().then((items) => setCatalog(items));
              setManualSlashOpen((v) => !v);
            }}
            title="Chọn kỹ năng (/skill)"
          >
            / Skill
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-xs"
            onClick={() => fileInputRef.current?.click()}
            title="Đính kèm ảnh hoặc tệp tài liệu (hỗ trợ kéo thả & Ctrl+V)"
          >
            📎 Ảnh / File
          </button>
          {footerLeft}
        </div>
        {footerRight ? <div className="rpc-toolbar-right">{footerRight}</div> : null}
      </div>
    </div>
  );
}
