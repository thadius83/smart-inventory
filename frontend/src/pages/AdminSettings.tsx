import React, { useState, useEffect } from 'react';
import { useSettings } from '../contexts/SettingsContext';
import api from '../services/api';
import { SettingGroup } from '../types';

// Configuration for settings that should use dropdowns instead of text inputs
const SETTING_DROPDOWNS: Record<string, Array<{ value: string; label: string }>> = {
  'OPENAI_PROVIDER': [
    { value: 'azure', label: 'Azure OpenAI' },
    { value: 'openai', label: 'OpenAI' },
    { value: 'ollama', label: 'Ollama (Local)' },
  ],
  // Add more dropdown settings here as needed
};

// AI provider-specific fields configuration
const AI_PROVIDER_FIELDS = {
  azure: ['AZURE_OPENAI_ENDPOINT', 'AZURE_OPENAI_API_KEY', 'AZURE_OPENAI_DEPLOYMENT', 'AZURE_OPENAI_API_VERSION'],
  openai: ['OPENAI_API_KEY', 'OPENAI_MODEL'],
  ollama: ['OLLAMA_BASE_URL', 'OLLAMA_MODEL']
};

// Common AI fields that are always visible
const AI_COMMON_FIELDS = [
  'AI_MAX_RETRIES',
  'AI_RETRY_DELAY',
  'AI_BATCH_SIZE',
  'AI_REQUEST_TIMEOUT',
  'AI_MAX_TOKENS_CATEGORIZATION',
  'AI_MAX_TOKENS_ORDER_PARSING',
  'AI_MAX_TOKENS_ITEM_PARSING',
  'AI_TEMPERATURE'
];

export default function AdminSettings() {
  const { settings, enableModule, disableModule } = useSettings();
  const [toggling, setToggling] = useState<string | null>(null);
  const [settingGroups, setSettingGroups] = useState<SettingGroup[]>([]);
  const [loadingSettings, setLoadingSettings] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [editingSetting, setEditingSetting] = useState<{ key: string; value: string; valueType: string; isSensitive: boolean } | null>(null);
  const [editValue, setEditValue] = useState('');
  const [revealedKeys, setRevealedKeys] = useState<Set<string>>(new Set());
  const [expandedCategories, setExpandedCategories] = useState<Set<string>>(new Set());
  const [showMcpInstructions, setShowMcpInstructions] = useState(false);
  const [testingConnection, setTestingConnection] = useState(false);
  const [connectionResult, setConnectionResult] = useState<any>(null);

  useEffect(() => {
    fetchSettings();
  }, []);

  const fetchSettings = async () => {
    try {
      setLoadingSettings(true);
      const response = await api.get<SettingGroup[]>('/api/settings/by-category');
      setSettingGroups(response.data);
    } catch (error: any) {
      console.error('Failed to fetch settings:', error);
    } finally {
      setLoadingSettings(false);
    }
  };

  const handleSeedFromEnv = async () => {
    if (!confirm('Import settings from .env file to database? This will not overwrite existing settings.')) {
      return;
    }

    setSeeding(true);
    try {
      const response = await api.post('/api/settings/seed-from-env');
      alert(response.data.message);
      await fetchSettings(); // Reload settings
    } catch (error: any) {
      alert(`Failed to seed settings: ${error.response?.data?.detail || error.message}`);
    } finally {
      setSeeding(false);
    }
  };

  const generateApiKey = (): string => {
    const prefix = 'sk_inv_';
    const chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
    let key = prefix;
    for (let i = 0; i < 32; i++) {
      key += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return key;
  };

  const handleGenerateKey = async (key: string, valueType: string) => {
    if (!confirm(`Generate a new API key for ${key}? The old key will be replaced.`)) {
      return;
    }

    const newKey = generateApiKey();
    try {
      await api.put(`/api/settings/${key}`, {
        value: newKey,
        value_type: valueType,
      });
      alert(`New key generated:\n${newKey}\n\nCopy this now - it won't be shown again.`);
      await fetchSettings();
    } catch (error: any) {
      alert(`Failed to generate key: ${error.response?.data?.detail || error.message}`);
    }
  };

  const toggleReveal = (key: string) => {
    setRevealedKeys((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const toggleCategory = (category: string) => {
    setExpandedCategories((prev) => {
      const next = new Set(prev);
      if (next.has(category)) {
        next.delete(category);
      } else {
        next.add(category);
      }
      return next;
    });
  };

  const handleEditSetting = (key: string, currentValue: string, valueType: string, isSensitive: boolean) => {
    setEditingSetting({ key, value: currentValue, valueType, isSensitive });
    setEditValue(currentValue || '');
  };

  const handleSaveEdit = async () => {
    if (!editingSetting) return;

    try {
      await api.put(`/api/settings/${editingSetting.key}`, {
        value: editValue,
        value_type: editingSetting.valueType,
      });
      setEditingSetting(null);
      await fetchSettings();
    } catch (error: any) {
      alert(`Failed to update setting: ${error.response?.data?.detail || error.message}`);
    }
  };

  const handleResetSetting = async (key: string) => {
    if (!confirm(`Reset ${key} to .env or default value? This will delete the database override.`)) {
      return;
    }

    try {
      await api.delete(`/api/settings/${key}`);
      await fetchSettings();
    } catch (error: any) {
      alert(`Failed to reset setting: ${error.response?.data?.detail || error.message}`);
    }
  };

  const handleModuleToggle = async (moduleName: string, currentlyEnabled: boolean) => {
    if (!confirm(`Are you sure you want to ${currentlyEnabled ? 'disable' : 'enable'} the ${moduleName} module?`)) {
      return;
    }

    setToggling(moduleName);
    try {
      if (currentlyEnabled) {
        await disableModule(moduleName);
      } else {
        await enableModule(moduleName);
      }
    } catch (error: any) {
      alert(`Failed to toggle module: ${error.message}`);
    } finally {
      setToggling(null);
    }
  };

  const SourceBadge: React.FC<{ source?: string }> = ({ source }) => {
    if (!source) return null;

    const config = {
      database: { label: 'Database', color: 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300' },
      environment: { label: 'Environment', color: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300' },
      default: { label: 'Default', color: 'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300' },
    };

    const { label, color } = config[source as keyof typeof config] || config.default;

    return (
      <span className={`inline-block px-2 py-0.5 text-xs font-medium rounded ${color}`}>
        📍 {label}
      </span>
    );
  };

  const handleTestAIConnection = async () => {
    setTestingConnection(true);
    setConnectionResult(null);
    try {
      const response = await api.post('/api/settings/ai/test-connection');
      setConnectionResult(response.data);
    } catch (error: any) {
      setConnectionResult({
        success: false,
        message: error.response?.data?.detail || error.message
      });
    } finally {
      setTestingConnection(false);
    }
  };

  const modules = [
    {
      name: 'projects',
      displayName: 'Projects & BOM',
      description: 'Enable project tracking and Bill of Materials management. Allows you to create projects, define parts lists, and track costs.',
    },
    {
      name: 'agents',
      displayName: 'MCP / Agent API',
      description: 'Enable Model Context Protocol (MCP) API access for AI agents. Allows external AI tools to interact with your inventory.',
    },
  ];

  return (
    <div className="px-4 py-6 max-w-5xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">System Settings</h1>
        <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">Configure system defaults and module features</p>
      </div>

      <div className="space-y-6">
        {/* Module Toggles */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">Feature Modules</h2>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
            Enable or disable optional system modules. Disabling a module will hide its features from the UI.
          </p>

          {settings.loading ? (
            <div className="text-center py-8 text-gray-500 dark:text-gray-400">
              Loading module settings...
            </div>
          ) : settings.error ? (
            <div className="text-center py-8 text-red-600 dark:text-red-400">
              Error loading settings: {settings.error}
            </div>
          ) : (
            <div className="space-y-4">
              {modules.map((module) => {
                const isEnabled = settings.modules[module.name] ?? false;
                const isToggling = toggling === module.name;

                return (
                  <div key={module.name}>
                    <div className="flex items-start justify-between p-4 border border-gray-200 dark:border-gray-700 rounded-lg">
                      <div className="flex-1">
                        <h3 className="text-base font-medium text-gray-900 dark:text-white">
                          {module.displayName}
                        </h3>
                        <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                          {module.description}
                        </p>
                        {module.name === 'agents' && (
                          <button
                            onClick={() => setShowMcpInstructions(!showMcpInstructions)}
                            className="mt-2 text-xs text-blue-600 dark:text-blue-400 hover:underline"
                          >
                            {showMcpInstructions ? '▼ Hide' : '▶ Show'} connection instructions
                          </button>
                        )}
                      </div>
                      <div className="ml-4 flex items-center">
                        <button
                          onClick={() => handleModuleToggle(module.name, isEnabled)}
                          disabled={isToggling}
                          className={`
                            relative inline-flex h-6 w-11 items-center rounded-full transition-colors
                            ${isEnabled ? 'bg-blue-600' : 'bg-gray-300 dark:bg-gray-600'}
                            ${isToggling ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
                          `}
                        >
                          <span
                            className={`
                              inline-block h-4 w-4 transform rounded-full bg-white transition-transform
                              ${isEnabled ? 'translate-x-6' : 'translate-x-1'}
                            `}
                          />
                        </button>
                        <span className="ml-3 text-sm font-medium text-gray-700 dark:text-gray-300">
                          {isToggling ? 'Updating...' : isEnabled ? 'Enabled' : 'Disabled'}
                        </span>
                      </div>
                    </div>

                    {/* MCP Connection Instructions Dropdown */}
                    {module.name === 'agents' && showMcpInstructions && (
                      <div className="mt-2 ml-4 p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-300 dark:border-blue-700 rounded">
                        <h4 className="text-sm font-semibold text-blue-900 dark:text-blue-300 mb-2">
                          🔌 MCP API Connection
                        </h4>
                        <div className="space-y-2 text-xs text-blue-800 dark:text-blue-300">
                          <div>
                            <strong>Endpoint:</strong> <code className="bg-blue-100 dark:bg-blue-900/40 px-1 rounded">http://your-server:8080/api/</code>
                          </div>
                          <div>
                            <strong>Authentication:</strong> Include API key in <code className="bg-blue-100 dark:bg-blue-900/40 px-1 rounded">X-API-Key</code> header
                          </div>
                          <div className="mt-3">
                            <strong>Example Request:</strong>
                            <pre className="mt-1 p-2 bg-blue-100 dark:bg-blue-900/40 rounded overflow-x-auto text-xs">
{`curl -H "X-API-Key: YOUR_API_KEY" \\
  http://your-server:8080/api/items`}
                            </pre>
                          </div>
                          <div className="mt-2">
                            <strong>Access Levels:</strong>
                            <ul className="list-disc list-inside ml-2 space-y-1 mt-1">
                              <li><strong>Read-Only:</strong> Search items, view inventory</li>
                              <li><strong>Standard:</strong> + Stock operations, imports</li>
                              <li><strong>Admin:</strong> + Create categories, modify items</li>
                            </ul>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* All Settings with Source Tracking */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-bold text-gray-900 dark:text-white">Application Settings</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                Configure system-wide settings. Values can come from database, environment (.env), or defaults.
              </p>
            </div>
            <button
              onClick={handleSeedFromEnv}
              disabled={seeding}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm rounded font-medium disabled:opacity-50"
            >
              {seeding ? 'Importing...' : 'Import from .env'}
            </button>
          </div>

          {loadingSettings ? (
            <div className="text-center py-8 text-gray-500 dark:text-gray-400">
              Loading settings...
            </div>
          ) : settingGroups.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-gray-500 dark:text-gray-400 mb-4">No settings found in database.</p>
              <button
                onClick={handleSeedFromEnv}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm rounded font-medium"
              >
                Import from .env
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {settingGroups.map((group) => {
                // Get current AI provider for conditional field visibility
                const currentProvider = group.category === 'ai'
                  ? group.settings.find(s => s.key === 'OPENAI_PROVIDER')?.value || 'azure'
                  : null;

                const filteredSettings = group.settings.filter(
                  (setting) => {
                    // Filter out obsolete settings
                    if (['module.ai_builder.enabled'].includes(setting.key)) {
                      return false;
                    }

                    // For AI category, filter based on selected provider
                    if (group.category === 'ai' && currentProvider) {
                      // Always show provider selector
                      if (setting.key === 'OPENAI_PROVIDER') {
                        return true;
                      }

                      // Always show common fields
                      if (AI_COMMON_FIELDS.includes(setting.key)) {
                        return true;
                      }

                      // Show provider-specific fields based on selection
                      const providerFields = AI_PROVIDER_FIELDS[currentProvider as keyof typeof AI_PROVIDER_FIELDS] || [];
                      return providerFields.includes(setting.key);
                    }

                    return true;
                  }
                );
                if (filteredSettings.length === 0) {
                  return null;
                }
                const isExpanded = expandedCategories.has(group.category);
                return (
                  <div key={group.category}>
                    <button
                      onClick={() => toggleCategory(group.category)}
                      className="w-full flex items-center justify-between text-left px-3 py-2 bg-gray-100 dark:bg-gray-700 rounded hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                    >
                      <h3 className="text-sm font-semibold text-gray-900 dark:text-white uppercase tracking-wide">
                        {group.category || 'Uncategorized'} ({group.settings.length})
                      </h3>
                      <span className="text-gray-600 dark:text-gray-400">
                        {isExpanded ? '▼' : '▶'}
                      </span>
                    </button>
                    {isExpanded && (
                      <div className="space-y-2 mt-2">
                        {filteredSettings.map((setting) => {
                          const isRevealed = revealedKeys.has(setting.key);
                          const isApiKey = setting.key.includes('API_KEY');
                          return (
                      <div
                        key={setting.id}
                        className="flex items-start justify-between p-3 border border-gray-200 dark:border-gray-700 rounded bg-gray-50 dark:bg-gray-900/30"
                      >
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <code className="text-sm font-mono text-gray-900 dark:text-white">
                              {setting.key}
                            </code>
                            <SourceBadge source={setting.source} />
                          </div>
                          {setting.description && (
                            <p className="text-xs text-gray-600 dark:text-gray-400 mb-1">
                              {setting.description}
                            </p>
                          )}
                          <div className="text-sm text-gray-700 dark:text-gray-300 font-mono">
                            {setting.is_sensitive && !isRevealed ? (
                              <span className="text-gray-500 dark:text-gray-500">••••••••</span>
                            ) : (
                              setting.value || <span className="text-gray-400 italic">not set</span>
                            )}
                          </div>
                        </div>
                        <div className="ml-4 flex items-center gap-2">
                          <span className="text-xs text-gray-500 dark:text-gray-500 px-2 py-1 bg-gray-200 dark:bg-gray-700 rounded">
                            {setting.value_type}
                          </span>
                          {isApiKey && (
                            <button
                              onClick={() => handleGenerateKey(setting.key, setting.value_type)}
                              className="px-2 py-1 text-xs bg-green-600 hover:bg-green-700 text-white rounded"
                              title="Generate new API key"
                            >
                              Generate
                            </button>
                          )}
                          {setting.is_sensitive && (
                            <button
                              onClick={() => toggleReveal(setting.key)}
                              className="px-2 py-1 text-xs bg-yellow-600 hover:bg-yellow-700 text-white rounded"
                            >
                              {isRevealed ? 'Hide' : 'Reveal'}
                            </button>
                          )}
                          <button
                            onClick={() => handleEditSetting(setting.key, setting.value || '', setting.value_type, setting.is_sensitive)}
                            className="px-2 py-1 text-xs bg-blue-600 hover:bg-blue-700 text-white rounded"
                          >
                            Edit
                          </button>
                          {setting.source === 'database' && (
                            <button
                              onClick={() => handleResetSetting(setting.key)}
                              className="px-2 py-1 text-xs bg-gray-500 hover:bg-gray-600 text-white rounded"
                            >
                              Reset
                            </button>
                          )}
                        </div>
                      </div>
                          );
                        })}

                        {/* AI Connection Test (only in AI category) */}
                        {group.category === 'ai' && (
                          <div className="mt-4 p-4 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
                            <h4 className="font-semibold text-gray-900 dark:text-white mb-2">Connection Test</h4>
                            <button
                              onClick={handleTestAIConnection}
                              disabled={testingConnection}
                              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                              {testingConnection ? 'Testing...' : 'Test AI Connection'}
                            </button>
                            {connectionResult && (
                              <div className={`mt-3 p-3 rounded ${connectionResult.success ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300' : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300'}`}>
                                <p className="font-semibold">{connectionResult.message}</p>
                                {connectionResult.provider && (
                                  <p className="text-sm mt-1">
                                    Provider: {connectionResult.provider} | Model: {connectionResult.model}
                                  </p>
                                )}
                                {connectionResult.response_time_ms && (
                                  <p className="text-sm">Response time: {connectionResult.response_time_ms}ms</p>
                                )}
                                {connectionResult.error && (
                                  <p className="text-sm mt-1">Error: {connectionResult.error}</p>
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Database Info */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <h2 className="text-lg font-bold text-gray-900 dark:text-white mb-4">Database</h2>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            <div>Location: data/inventory.db</div>
            <div className="mt-2">Backup: Manual backup recommended before major changes</div>
          </div>
        </div>

        <div className="p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded">
          <p className="text-sm text-blue-800 dark:text-blue-300">
            <strong>Source Priority:</strong> Settings are resolved in order: Database → Environment (.env) → Default.
            Bootstrap settings (DATABASE_URL, SETTINGS_ENCRYPTION_KEY, CORS_ORIGINS) always come from .env.
          </p>
        </div>
      </div>

      {/* Edit Setting Modal */}
      {editingSetting && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl p-6 max-w-md w-full mx-4">
            <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-4">
              Edit Setting
            </h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Key
              </label>
              <code className="block px-3 py-2 bg-gray-100 dark:bg-gray-900 rounded text-sm">
                {editingSetting.key}
              </code>
            </div>
            {editingSetting.isSensitive && (
              <div className="mb-4 p-3 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-300 dark:border-yellow-700 rounded">
                <p className="text-xs text-yellow-800 dark:text-yellow-300">
                  ⚠️ This is a sensitive value. It will be encrypted in the database.
                </p>
              </div>
            )}
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Value ({editingSetting.valueType})
              </label>
              {editingSetting.valueType === 'boolean' ? (
                <select
                  value={editValue}
                  onChange={(e) => setEditValue(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                >
                  <option value="true">true</option>
                  <option value="false">false</option>
                </select>
              ) : SETTING_DROPDOWNS[editingSetting.key] ? (
                <select
                  value={editValue}
                  onChange={(e) => setEditValue(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                >
                  {SETTING_DROPDOWNS[editingSetting.key].map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  type={editingSetting.valueType === 'integer' || editingSetting.valueType === 'float' ? 'number' : 'text'}
                  step={editingSetting.valueType === 'float' ? '0.1' : '1'}
                  value={editValue}
                  onChange={(e) => setEditValue(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              )}
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setEditingSetting(null)}
                className="px-4 py-2 bg-gray-500 hover:bg-gray-600 text-white rounded"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveEdit}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded"
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
