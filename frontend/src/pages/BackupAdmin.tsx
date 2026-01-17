import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { formatDateTime } from '../utils/date';

interface Backup {
  filename: string;
  size_mb: number;
  created_at: string;
}

interface DatabaseStats {
  items: number;
  transactions: number;
  categories: number;
  orders: number;
  locations: number;
  inventories: number;
}

export default function BackupAdmin() {
  const [backups, setBackups] = useState<Backup[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [unlocking, setUnlocking] = useState(false);
  const [stats, setStats] = useState<DatabaseStats | null>(null);
  const [showResetModal, setShowResetModal] = useState(false);
  const [resetConfirmation, setResetConfirmation] = useState('');

  useEffect(() => {
    loadBackups();
    loadStats();
  }, []);

  const loadBackups = async () => {
    try {
      const response = await api.get<{ backups: Backup[], total: number, max_backups: number }>('/api/admin/backup/list');
      setBackups(response.data.backups);
    } catch (error) {
      console.error('Failed to load backups:', error);
    }
  };

  const handleCreateBackup = async () => {
    try {
      setCreating(true);
      await api.post('/api/admin/backup/create');
      await loadBackups();
    } catch (error: any) {
      alert(`Failed to create backup: ${error.message}`);
    } finally {
      setCreating(false);
    }
  };

  const handleDownloadCurrent = async () => {
    try {
      setLoading(true);
      const response = await api.get('/api/admin/backup/download/current', {
        responseType: 'blob'
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `inventory_current_${new Date().toISOString().split('T')[0]}.db`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error: any) {
      alert(`Download failed: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadBackup = async (filename: string) => {
    try {
      setLoading(true);
      const response = await api.get(`/api/admin/backup/download/${filename}`, {
        responseType: 'blob'
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error: any) {
      alert(`Download failed: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleRestoreBackup = async (filename: string) => {
    if (!confirm(`⚠️ Restore from ${filename}? This will replace your current database. A backup will be created first. Continue?`)) {
      return;
    }

    try {
      setLoading(true);
      await api.post(`/api/admin/backup/restore/${filename}`);
      alert('✅ Database restored successfully! Please refresh the page.');
      window.location.reload();
    } catch (error: any) {
      alert(`Restore failed: ${error.response?.data?.detail || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleUploadRestore = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!confirm('⚠️ This will replace your current database. A backup will be created first. Continue?')) {
      event.target.value = '';
      return;
    }

    try {
      setLoading(true);
      const formData = new FormData();
      formData.append('file', file);

      await api.post('/api/admin/backup/restore/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      alert('✅ Database restored successfully! Please refresh the page.');
      window.location.reload();
    } catch (error: any) {
      alert(`Restore failed: ${error.response?.data?.detail || error.message}`);
    } finally {
      setLoading(false);
      event.target.value = '';
    }
  };

  const loadStats = async () => {
    try {
      const response = await api.get<DatabaseStats>('/api/admin/database/stats');
      setStats(response.data);
    } catch (error) {
      console.error('Failed to load stats:', error);
    }
  };

  const handleResetDatabase = async () => {
    if (resetConfirmation !== 'DELETE ALL DATA') {
      return;
    }

    try {
      setLoading(true);
      const response = await api.post<{ success: boolean, message: string, backup_created: string }>('/api/admin/database/reset', {
        confirmation: resetConfirmation
      });

      alert(`✅ ${response.data.message}\n\nBackup created: ${response.data.backup_created}\n\nPage will reload now.`);
      window.location.reload();
    } catch (error: any) {
      alert(`Reset failed: ${error.response?.data?.detail || error.message}`);
    } finally {
      setLoading(false);
      setShowResetModal(false);
      setResetConfirmation('');
    }
  };

  return (
    <div className="px-4 py-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <Link to="/admin" className="text-blue-600 dark:text-blue-400 hover:underline mb-2 inline-block">
          ← Back to Admin
        </Link>
        <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Database Backup & Restore</h1>
        <p className="mt-2 text-gray-600 dark:text-gray-400">Manage database backups and restore operations</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Section 1: Manual Actions */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Manual Operations</h2>
          <div className="space-y-3">
            <button
              onClick={handleCreateBackup}
              disabled={creating || loading}
              className="w-full px-4 py-2 bg-green-600 hover:bg-green-700 disabled:bg-gray-400 text-white rounded font-medium transition-colors"
            >
              {creating ? 'Creating...' : 'Create Backup'}
            </button>
            <button
              onClick={handleDownloadCurrent}
              disabled={loading}
              className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white rounded font-medium transition-colors"
            >
              {loading ? 'Downloading...' : 'Download Current DB'}
            </button>
            <button
              onClick={async () => {
                try {
                  setUnlocking(true);
                  const res = await api.post('/api/admin/aliexpress/unlock');
                  alert(`Unlock complete: ${res.data.message || 'done'} (jobs unlocked: ${res.data.jobs_unlocked ?? '?'})`);
                } catch (error: any) {
                  alert(`Unlock failed: ${error.response?.data?.detail || error.message}`);
                } finally {
                  setUnlocking(false);
                }
              }}
              disabled={unlocking || loading}
              className="w-full px-4 py-2 bg-red-600 hover:bg-red-700 disabled:bg-gray-400 text-white rounded font-medium transition-colors"
            >
              {unlocking ? 'Unlocking...' : 'Force Unlock (clear write lock)'}
            </button>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Create saves to server. Download gets the live database.
            </p>
          </div>
        </div>

        {/* Section 2: Server Backups */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 lg:col-span-2">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">
            Server Backups ({backups.length}/5)
          </h2>
          {backups.length === 0 ? (
            <p className="text-gray-500 dark:text-gray-400 text-sm">No backups available. Create one to get started.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                <thead>
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                      Filename
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                      Size
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                      Created
                    </th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                  {backups.map((backup) => (
                    <tr key={backup.filename} className="hover:bg-gray-50 dark:hover:bg-gray-700">
                      <td className="px-4 py-3 text-sm text-gray-900 dark:text-gray-100 font-mono">
                        {backup.filename}
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-600 dark:text-gray-400">
                        {backup.size_mb} MB
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-600 dark:text-gray-400">
                        {formatDateTime(backup.created_at)}
                      </td>
                      <td className="px-4 py-3 text-sm text-right space-x-2">
                        <button
                          onClick={() => handleDownloadBackup(backup.filename)}
                          disabled={loading}
                          className="text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 disabled:opacity-50"
                          title="Download"
                        >
                          ⬇️
                        </button>
                        <button
                          onClick={() => handleRestoreBackup(backup.filename)}
                          disabled={loading}
                          className="text-orange-600 dark:text-orange-400 hover:text-orange-800 dark:hover:text-orange-300 disabled:opacity-50"
                          title="Restore"
                        >
                          ↩️
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-4">
            Auto-rotates: keeps 5 most recent backups
          </p>
        </div>
      </div>

      {/* Section 3: External Restore */}
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 mt-6">
        <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Restore from External File</h2>
        <div className="space-y-3">
          <label className="block w-full max-w-xs px-4 py-2 bg-orange-600 hover:bg-orange-700 text-white rounded font-medium text-center cursor-pointer transition-colors">
            {loading ? 'Processing...' : 'Upload & Restore from File'}
            <input
              type="file"
              accept=".db"
              onChange={handleUploadRestore}
              disabled={loading}
              className="hidden"
            />
          </label>
          <p className="text-xs text-gray-500 dark:text-gray-400">
            Upload a .db file from your computer to restore the database
          </p>
        </div>
      </div>

      {/* Section 4: Dangerous Operations */}
      <div className="bg-red-50 dark:bg-red-900/20 border-2 border-red-300 dark:border-red-700 rounded-lg shadow p-6 mt-6">
        <div className="flex items-center mb-4">
          <div className="text-3xl mr-3">⚠️</div>
          <div>
            <h2 className="text-xl font-bold text-red-900 dark:text-red-200">Dangerous Operations</h2>
            <p className="text-sm text-red-700 dark:text-red-300">These operations cannot be undone easily</p>
          </div>
        </div>

        {/* Database Stats */}
        {stats && (
          <div className="bg-white dark:bg-gray-800 rounded p-4 mb-4">
            <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">Current Database Contents</h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-sm">
              <div><span className="font-medium">Items:</span> {stats.items.toLocaleString()}</div>
              <div><span className="font-medium">Transactions:</span> {stats.transactions.toLocaleString()}</div>
              <div><span className="font-medium">Categories:</span> {stats.categories}</div>
              <div><span className="font-medium">Orders:</span> {stats.orders}</div>
              <div><span className="font-medium">Locations:</span> {stats.locations}</div>
              <div><span className="font-medium">Inventories:</span> {stats.inventories}</div>
            </div>
          </div>
        )}

        {/* Reset Button */}
        <button
          onClick={() => setShowResetModal(true)}
          disabled={loading}
          className="px-4 py-2 bg-red-600 hover:bg-red-700 disabled:bg-gray-400 text-white rounded font-medium transition-colors"
        >
          Reset Database
        </button>
        <p className="text-xs text-red-700 dark:text-red-300 mt-2">
          Deletes all data and reinitializes with default categories
        </p>
      </div>

      {/* Reset Confirmation Modal */}
      {showResetModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-md w-full p-6">
            <h3 className="text-xl font-bold text-red-600 dark:text-red-400 mb-4">
              ⚠️ Confirm Database Reset
            </h3>
            <p className="text-gray-700 dark:text-gray-300 mb-4">
              This will <strong>DELETE ALL DATA</strong> including:
            </p>
            <ul className="list-disc list-inside text-sm text-gray-600 dark:text-gray-400 mb-4 space-y-1">
              <li>{stats?.items.toLocaleString()} items</li>
              <li>{stats?.transactions.toLocaleString()} transactions</li>
              <li>{stats?.orders} orders</li>
              <li>All user-created categories and locations</li>
            </ul>
            <p className="text-gray-700 dark:text-gray-300 mb-4">
              A backup will be created first. Default categories will be restored.
            </p>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Type <span className="font-mono font-bold">DELETE ALL DATA</span> to confirm:
              </label>
              <input
                type="text"
                value={resetConfirmation}
                onChange={(e) => setResetConfirmation(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                placeholder="DELETE ALL DATA"
                autoFocus
              />
            </div>
            <div className="flex justify-end space-x-3">
              <button
                onClick={() => {
                  setShowResetModal(false);
                  setResetConfirmation('');
                }}
                className="px-4 py-2 bg-gray-300 hover:bg-gray-400 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-800 dark:text-white rounded font-medium transition-colors"
                disabled={loading}
              >
                Cancel
              </button>
              <button
                onClick={handleResetDatabase}
                disabled={resetConfirmation !== 'DELETE ALL DATA' || loading}
                className="px-4 py-2 bg-red-600 hover:bg-red-700 disabled:bg-gray-400 disabled:cursor-not-allowed text-white rounded font-medium transition-colors"
              >
                {loading ? 'Resetting...' : 'Reset Database'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
