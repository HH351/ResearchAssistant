import { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'sonner';
import { AuthProvider } from './contexts/AuthContext';
import { TourProvider } from './components/tour';
import WorkspacesPage from './pages/WorkspacesPage';
import WorkspaceDetailPage from './pages/WorkspaceDetailPage';
import PaperReadingPage from './pages/PaperReadingPage';

function AppRoutes() {
  return (
    <Routes>
      <Route path="/workspaces" element={<WorkspacesPage />} />
      <Route path="/workspaces/:id" element={<WorkspaceDetailPage />} />
      <Route path="/papers/:id" element={<PaperReadingPage />} />
      <Route path="/" element={<Navigate to="/workspaces" />} />
    </Routes>
  );
}

function App() {
  // Enable dark mode by default
  useEffect(() => {
    document.documentElement.classList.add('dark');
  }, []);

  return (
    <BrowserRouter>
      <AuthProvider>
        <TourProvider>
          <AppRoutes />
          <Toaster richColors position="top-right" theme="dark" />
        </TourProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;