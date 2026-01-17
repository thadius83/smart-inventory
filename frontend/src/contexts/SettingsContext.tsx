import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../services/api';

interface ModuleStatus {
  module_name: string;
  enabled: boolean;
  description?: string;
}

interface Settings {
  modules: {
    [key: string]: boolean;
  };
  loading: boolean;
  error: string | null;
}

interface SettingsContextType {
  settings: Settings;
  isModuleEnabled: (moduleName: string) => boolean;
  enableModule: (moduleName: string) => Promise<void>;
  disableModule: (moduleName: string) => Promise<void>;
  refreshSettings: () => Promise<void>;
}

const SettingsContext = createContext<SettingsContextType | undefined>(undefined);

export const SettingsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [settings, setSettings] = useState<Settings>({
    modules: {},
    loading: true,
    error: null,
  });

  const fetchSettings = async () => {
    try {
      const response = await api.get<ModuleStatus[]>('/api/settings/modules/status');
      const modules: { [key: string]: boolean } = {};

      response.data.forEach((mod) => {
        modules[mod.module_name] = mod.enabled;
      });

      setSettings({
        modules,
        loading: false,
        error: null,
      });
    } catch (error: any) {
      console.error('Failed to fetch settings:', error);
      setSettings((prev) => ({
        ...prev,
        loading: false,
        error: error.message || 'Failed to load settings',
      }));
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const isModuleEnabled = (moduleName: string): boolean => {
    return settings.modules[moduleName] ?? false;
  };

  const enableModule = async (moduleName: string) => {
    try {
      await api.post(`/api/settings/modules/${moduleName}/enable`);
      setSettings((prev) => ({
        ...prev,
        modules: {
          ...prev.modules,
          [moduleName]: true,
        },
      }));
    } catch (error: any) {
      console.error(`Failed to enable module ${moduleName}:`, error);
      throw error;
    }
  };

  const disableModule = async (moduleName: string) => {
    try {
      await api.post(`/api/settings/modules/${moduleName}/disable`);
      setSettings((prev) => ({
        ...prev,
        modules: {
          ...prev.modules,
          [moduleName]: false,
        },
      }));
    } catch (error: any) {
      console.error(`Failed to disable module ${moduleName}:`, error);
      throw error;
    }
  };

  const refreshSettings = async () => {
    await fetchSettings();
  };

  return (
    <SettingsContext.Provider
      value={{
        settings,
        isModuleEnabled,
        enableModule,
        disableModule,
        refreshSettings,
      }}
    >
      {children}
    </SettingsContext.Provider>
  );
};

export const useSettings = () => {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error('useSettings must be used within a SettingsProvider');
  }
  return context;
};

// Convenience hook for checking if a specific module is enabled
export const useModuleEnabled = (moduleName: string): boolean => {
  const { isModuleEnabled } = useSettings();
  return isModuleEnabled(moduleName);
};
