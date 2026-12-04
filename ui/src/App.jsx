import { useEffect, useState } from 'react';
import { AgentExplorerView } from './agents/AgentExplorerView.jsx';
import { ApprovalCenterView } from './approvals/ApprovalCenterView.jsx';
import { MasterChatView } from './chat/MasterChatView.jsx';
import { AppShell } from './components/AppShell.jsx';
import { MissionControlHome } from './dashboard/MissionControlHome.jsx';
import { ResourceAndSettingsView } from './dashboard/ResourceAndSettingsView.jsx';
import { SkillLibraryView } from './dashboard/SkillLibraryView.jsx';
import { TaskDashboardView } from './dashboard/TaskDashboardView.jsx';
import { MissionControlProvider } from './lib/missionControlStore.jsx';
import { parseHashRoute } from './lib/routes.js';
import { MeetingRoomView } from './meetings/MeetingRoomView.jsx';
import { VaultView } from './vault/VaultView.jsx';
import { Village3DView } from './village3d/Village3DView.jsx';

function ActivePage({ route, params }) {
  switch (route) {
    case 'village':
      return <Village3DView routeParams={params} />;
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
    default:
      return <MissionControlHome />;
  }
}

export default function App() {
  const [loc, setLoc] = useState(() => parseHashRoute(window.location.hash));

  useEffect(() => {
    if (!window.location.hash) {
      window.location.hash = '#/home';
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
