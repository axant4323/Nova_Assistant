import type { CommandHistoryItem, CommandResponse, DeviceInfo } from '../types/nova';

const DEFAULT_BASE_URL = 'http://localhost:8000';

export function getApiBaseUrl(): string {
  return localStorage.getItem('nova_api_url') || DEFAULT_BASE_URL;
}

export function getAuthToken(): string {
  return localStorage.getItem('nova_token') || 'nova-dev-bootstrap-token';
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${getAuthToken()}`,
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const novaApi = {
  health: () => fetch(`${getApiBaseUrl()}/health`).then((r) => r.json()),
  listDevices: () => request<DeviceInfo[]>('/devices'),
  listHistory: (limit = 20) => request<CommandHistoryItem[]>(`/commands/history?limit=${limit}`),
  sendCommand: (payload: {
    source_device?: string;
    raw_text?: string;
    intent?: string;
    target_device?: string;
    parameters?: Record<string, unknown>;
    confirmed?: boolean;
  }) =>
    request<CommandResponse>('/commands', {
      method: 'POST',
      body: JSON.stringify({
        source_device: payload.source_device || 'nova_dashboard',
        ...payload,
      }),
    }),
};

