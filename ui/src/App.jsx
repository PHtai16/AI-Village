import { lazy, Suspense, useEffect, useState } from 'react';
import { AgentExplorerView } from './agents/AgentExplorerView.jsx';
import { ApprovalCenterView } from './approvals/ApprovalCenterView.jsx';
import { MasterChatView } from './chat/MasterChatView.jsx';
import { AppShell } from './components/AppShell.jsx';
import { LoadingState } from './components/StateBanner.jsx';
import { MissionControlHome } from './dashboard/MissionControlHome.jsx';
import { ResourceAndSettingsView } from './dashboard/ResourceAndSettingsView.jsx';
import { SkillLibraryView } from './dashboard/SkillLibraryView.jsx';
import { TaskDashboardView } from './dashboard/TaskDashboardView.jsx';
import { FlowLibraryView } from './flows/FlowLibraryView.jsx';
import { MissionControlProvider } from './lib/missionControlStore.jsx';
import { parseHashRoute } from './lib/routes.js';
import { MeetingRoomView } from './meetings/MeetingRoomView.jsx';
import { SystemHubView } from './system/SystemHubView.jsx';
import { VaultView } from './vault/VaultView.jsx';
import { WorkspaceView } from './workspace/WorkspaceView.jsx';

const loadVillage3D = () =>
  import('./village3d/Village3DView.jsx').then((m) => ({ default: m.Village3DView }));

if (typeof window !== 'undefined' && window.location.hash.startsWith('#/village')) {
  loadVillage3D();
}

const Village3DView = lazy(loadVillage3D);

function ActivePage({ route, params }) {
  switch (route) {
    case 'village':
      return (
        <Suspense fallback={<LoadingState label="Đang tải không gian Làng 3D..." />}>
          <Village3DView routeParams={params} />
        </Suspense>
      );
    case 'chat':
      return <MasterChatView routeParams={params} />;
    case 'tasks':
      return <TaskDashboardView routeParams={params} />;
    case 'agents':
      return <AgentExplorerView routeParams={params} />;
    case 'meetings':
      return <MeetingRoomView routeParams={params} />;
    case 'approvals':
      return <ApprovalCenterView routeParams={params} />;
    case 'vault':
      return <VaultView routeParams={params} />;
    case 'resources':
      return <ResourceAndSettingsView routeParams={params} />;
    case 'skills':
      return <SkillLibraryView />;
    case 'home':
      return <MissionControlHome />;
    case 'flows':
      return <FlowLibraryView routeParams={params} />;
    case 'system':
      return <SystemHubView routeParams={params} />;
    case 'workspace':
    default:
      return <WorkspaceView routeParams={params} />;
  }
}

export default function App() {
  const [loc, setLoc] = useState(() => parseHashRoute(window.location.hash));

  useEffect(() => {
    if (!window.location.hash) {
      window.location.hash = '#/workspace';
    }
    const onHash = () => setLoc(parseHashRoute(window.location.hash));
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  return (
    <MissionControlProvider>
      <AppShell activeRoute={loc.route}>
        <ActivePage route={loc.route} params={loc.params} />
      </AppShell>
    </MissionControlProvider>
  );
}
