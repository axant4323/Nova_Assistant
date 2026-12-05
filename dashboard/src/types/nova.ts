export type DeviceStatus = 'online' | 'offline' | 'connecting' | 'unavailable';

export interface DeviceInfo {
  device_id: string;
  name: string;
  device_type: string;
  status: DeviceStatus;
  capabilities: string[];
  last_seen: string | null;
}

export interface CommandResponse {
  command_id: string;
  status: string;
  message: string;
  intent: string | null;
  target_device: string | null;
  requires_confirmation: boolean;
}

export interface CommandHistoryItem {
  command_id: string;
  source_device: string;
  intent: string | null;
  target_device: string | null;
  status: string;
  message: string;
  created_at: string;
}

