import { useState, useEffect } from 'react';
import api from '../services/api';

export default function WelcomeModal() {
  const [show, setShow] = useState(false);

  useEffect(() => {
    api.get('/api/first-run')
      .then(res => {
        if (res.data.first_run) {
          setShow(true);
        }
      })
      .catch(() => {
        // Silently ignore - not critical
      });
  }, []);

  if (!show) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-md w-full p-6">
        <div className="flex items-center mb-4">
          <div className="text-4xl mr-3">📦</div>
          <h2 className="text-xl font-bold text-gray-900 dark:text-white">
            Welcome to Inventory System!
          </h2>
        </div>

        <p className="text-gray-600 dark:text-gray-300 mb-4">
          I see it's your first time here. I've set up your database with:
        </p>

        <ul className="list-none text-gray-600 dark:text-gray-300 mb-4 space-y-2">
          <li className="flex items-center">
            <span className="text-green-500 mr-2">✓</span>
            A default inventory ("Main Inventory")
          </li>
          <li className="flex items-center">
            <span className="text-green-500 mr-2">✓</span>
            5 starter categories to organize your items
          </li>
          <li className="flex items-center">
            <span className="text-green-500 mr-2">✓</span>
            AI settings ready for configuration
          </li>
        </ul>

        <p className="text-gray-500 dark:text-gray-400 text-sm mb-6">
          You can customize these in <strong>Admin Settings</strong>, or start adding items right away using the <strong>Universal Input</strong> page.
        </p>

        <button
          onClick={() => setShow(false)}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-2.5 px-4 rounded-lg transition-colors"
        >
          Get Started
        </button>
      </div>
    </div>
  );
}
