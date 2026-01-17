import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { DarkModeProvider } from './contexts/DarkModeContext';
import { SettingsProvider } from './contexts/SettingsContext';
import ErrorBoundary from './components/ErrorBoundary';
import WelcomeModal from './components/WelcomeModal';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import UniversalInput from './pages/UniversalInput';
import Items from './pages/Items';
import DeletedItems from './pages/DeletedItems';
import StockOperations from './pages/StockOperations';
import Reports from './pages/Reports';
import ReportDetail from './pages/ReportDetail';
import Admin from './pages/Admin';
import CategoriesAdmin from './pages/CategoriesAdmin';
import InventoriesAdmin from './pages/InventoriesAdmin';
import LocationsAdmin from './pages/LocationsAdmin';
import AdminSettings from './pages/AdminSettings';
import DuplicateMerge from './pages/DuplicateMerge';
import BackupAdmin from './pages/BackupAdmin';
import AliExpressImport from './pages/AliExpressImport';
import AmazonImport from './pages/AmazonImport';
import Projects from './pages/Projects';
import ProjectDetail from './pages/ProjectDetail';

function App() {
  return (
    <ErrorBoundary>
      <SettingsProvider>
        <DarkModeProvider>
        <Toaster
          position="bottom-right"
          toastOptions={{
            duration: 10000,
            style: {
              background: '#363636',
              color: '#fff',
            },
            success: {
              duration: 10000,
              iconTheme: {
                primary: '#10b981',
                secondary: '#fff',
              },
            },
            error: {
              duration: 5000,
              iconTheme: {
                primary: '#ef4444',
                secondary: '#fff',
              },
            },
          }}
        />
        <WelcomeModal />
        <BrowserRouter>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="import" element={<UniversalInput />} />
            <Route path="items" element={<Items />} />
            <Route path="items/deleted" element={<DeletedItems />} />
            <Route path="stock-operations" element={<StockOperations />} />
            <Route path="projects" element={<Projects />} />
            <Route path="projects/:id" element={<ProjectDetail />} />
            <Route path="reports" element={<Reports />} />
            <Route path="reports/:reportType" element={<ReportDetail />} />
            <Route path="admin" element={<Admin />} />
            <Route path="admin/inventories" element={<InventoriesAdmin />} />
            <Route path="admin/categories" element={<CategoriesAdmin />} />
            <Route path="admin/locations" element={<LocationsAdmin />} />
            <Route path="admin/settings" element={<AdminSettings />} />
            <Route path="admin/duplicates" element={<DuplicateMerge />} />
            <Route path="admin/backup" element={<BackupAdmin />} />
            <Route path="admin/aliexpress-import" element={<AliExpressImport />} />
            <Route path="admin/amazon-import" element={<AmazonImport />} />
          </Route>
        </Routes>
        </BrowserRouter>
      </DarkModeProvider>
      </SettingsProvider>
    </ErrorBoundary>
  );
}

export default App;
