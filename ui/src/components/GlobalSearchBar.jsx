import { useEffect, useRef, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { navigateTo } from '../lib/routes.js';
import { StatusBadge } from './StateBanner.jsx';

export function GlobalSearchBar() {
  const [query, setQuery] = useState('');
  const [entityType, setEntityType] = useState('');
  const [results, setResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);
  const wrapperRef = useRef(null);

  useEffect(() => {
    if (!results && !error) return undefined;
    function onKey(e) {
      if (e.key === 'Escape') {
        setResults(null);
        setError(null);
      }
    }
    function onOutside(e) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setResults(null);
        setError(null);
      }
    }
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onOutside);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onOutside);
    };
  }, [results, error]);

  async function handleSearch(e) {
    e.preventDefault();
    setSearching(true);
    setError(null);
    try {
      const data = await apiClient.search(query, entityType);
      setResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setSearching(false);
    }
  }

  return (
    <div ref={wrapperRef} className="global-search" data-component-id="mc.global_search">
      <form className="search-form" onSubmit={handleSearch}>
        <input
          type="search"
          aria-label="Tìm kiếm toàn hệ thống"
          placeholder="Tìm Task, Project, Agent, Artifact, Run..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select aria-label="Lọc loại thực thể" value={entityType} onChange={(e) => setEntityType(e.target.value)}>
          <option value="">Tất cả</option>
          <option value="task">Task</option>
          <option value="project">Project</option>
          <option value="agent">Agent</option>
          <option value="artifact">Artifact</option>
          <option value="meeting">Meeting</option>
          <option value="skill">Skill</option>
        </select>
        <button type="submit" className="btn btn-secondary btn-sm" disabled={searching}>
          {searching ? 'Đang tìm...' : 'Tìm'}
        </button>
      </form>
      {error ? (
        <div className="search-dropdown error-text" role="alert">
          {error}
        </div>
      ) : null}
      {results ? (
        <div className="search-dropdown" role="region" aria-label="Kết quả tìm kiếm">
          <div className="search-dropdown-header">
            <span>Tìm thấy {results.total} kết quả</span>
            <button type="button" className="btn-link" onClick={() => setResults(null)}>
              Đóng
            </button>
          </div>
          {results.hits.length === 0 ? (
            <div className="muted-text">Không có kết quả phù hợp.</div>
          ) : (
            <ul className="search-hit-list">
              {results.hits.map((hit) => (
                <li key={`${hit.entity_type}-${hit.entity_id}`}>
                  <button
                    type="button"
                    className="search-hit-btn"
                    onClick={() => {
                      setResults(null);
                      navigateTo(hit.target_path);
                    }}
                  >
                    <div>
                      <strong>{hit.title}</strong>
                      <div className="muted-text">{hit.subtitle}</div>
                    </div>
                    <StatusBadge status={hit.status || hit.entity_type} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
