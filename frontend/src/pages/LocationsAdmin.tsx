import { useState, useEffect } from 'react';
import { locationsApi } from '../services/api';
import { Location } from '../types';

export default function LocationsAdmin() {
  const [locations, setLocations] = useState<Location[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadLocations();
  }, []);

  const loadLocations = async () => {
    try {
      setLoading(true);
      const data = await locationsApi.getAll();
      setLocations(data);
    } catch (error) {
      console.error('Failed to load locations:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="p-6 text-gray-600 dark:text-gray-400">Loading...</div>;
  }

  return (
    <div className="px-4 py-6 max-w-5xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Manage Locations</h1>
        <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">Configure storage locations</p>
      </div>

      <div className="bg-white dark:bg-gray-800 rounded-lg shadow">
        <div className="p-6">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200 dark:border-gray-700">
                <th className="text-left pb-3 text-sm font-medium text-gray-700 dark:text-gray-300">ID</th>
                <th className="text-left pb-3 text-sm font-medium text-gray-700 dark:text-gray-300">Name</th>
                <th className="text-left pb-3 text-sm font-medium text-gray-700 dark:text-gray-300">Description</th>
              </tr>
            </thead>
            <tbody>
              {locations.map(loc => (
                <tr key={loc.id} className="border-b border-gray-100 dark:border-gray-700">
                  <td className="py-3 text-sm text-gray-900 dark:text-white">{loc.id}</td>
                  <td className="py-3 text-sm text-gray-900 dark:text-white font-medium">{loc.name}</td>
                  <td className="py-3 text-sm text-gray-600 dark:text-gray-400">{loc.description || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mt-6 p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded">
        <p className="text-sm text-blue-800 dark:text-blue-300">
          Location management (create/edit/delete) will be added in a future update.
        </p>
      </div>
    </div>
  );
}
