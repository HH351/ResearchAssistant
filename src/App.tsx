import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'sonner';
import { AuthProvider } from './contexts/AuthContext';
import WorkspacesPage from './pages/WorkspacesPage';
import WorkspaceDetailPage from './pages/WorkspaceDetailPage';
import PaperReadingPage from './pages/PaperReadingPage';
import IdeaCreatePage from './pages/IdeaCreatePage';
import IdeaDetailPage from './pages/IdeaDetailPage';

function AppRoutes() {
  return (
    <Routes>
      <Route path="/workspaces" element={<WorkspacesPage />} />
      <Route path="/workspaces/:id" element={<WorkspaceDetailPage />} />
      <Route path="/papers/:id" element={<PaperReadingPage />} />
      <Route path="/ideas/create" element={<IdeaCreatePage />} />
      <Route path="/ideas/:id" element={<IdeaDetailPage />} />
      <Route path="/" element={<Navigate to="/workspaces" />} />
    </Routes>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
        <Toaster richColors position="top-right" />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;